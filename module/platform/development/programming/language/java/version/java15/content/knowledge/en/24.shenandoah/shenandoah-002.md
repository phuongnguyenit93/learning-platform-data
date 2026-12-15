# Shenandoah: Concurrent Marking, Evacuation, and Reference Updating (Java 15 and Modern Java)

> **Goal:** Understand how the **Shenandoah Garbage Collector** finds live objects (*concurrent marking*), selects regions to reclaim, **relocates live objects while the application continues running** (*concurrent evacuation*), and **fixes references still pointing to old locations** (*concurrent update references*). This lesson belongs to the **Shenandoah** topic in the **Java 15** module, but focuses on knowledge **that still applies to modern OpenJDK/Java**: distinguishing Shenandoah **SATB single-generation** from **Generational Shenandoah** standardized in JDK 25, and avoiding mistaking phase names or flags from older releases for immutable API contracts. The two **Java 17+** programs below were compiled, executed with Shenandoah, and verified against GC logs on OpenJDK 24.

## 1. Why does Shenandoah need marking, evacuation, and update references?

A garbage collector must solve two major tasks:

1. **Determine which objects are still reachable** from the program, so an object still in use is not reclaimed.
2. **Reuse heap space** occupied by unreachable objects; if memory is fragmented, **live objects may need to be relocated** so entire regions can be returned to the free pool.

In many collectors, major tracing and compaction phases can cause long **Stop-The-World (STW) pauses**, especially with large heaps and many references. Shenandoah is a **low-latency** collector that moves most marking, evacuation, and reference updating into **concurrent phases** running simultaneously with **mutator threads** (threads executing Java application code).

~~~text
Application / mutators: |---------------------------------------------|
GC controller:         |pause|mark concurrently|pause|evacuate|update refs|...
                                  ^                        ^
                                  |                        |
                         still read/write objects   still read/write objects
~~~

**Properties that must not be confused:**

- **Concurrent** does not mean zero STW pauses. Shenandoah has brief synchronization points and may fall back to STW phases when resources run low.
- **Evacuation** does not mean “deleting dead objects”: it **copies/relocates live objects** out of regions to be reclaimed.
- **Update references** is not an API called by developers: the JVM repairs or redirects references still pointing to old locations.
- **Java object identity is preserved** when the collector moves an object. `==` and object access rules remain valid.
- **Low pause time** is a design goal/property; it does not mean every request has low p99 latency or that GC consumes no CPU or heap headroom.

A service with high allocation rates, a large heap, and a requirement to reduce GC-induced latency spikes may consider Shenandoah. However, any performance evaluation must be based on **GC pauses, allocation stalls, memory, CPU, and application tail latency** for that exact workload.

## 2. Placing Java 15 in historical context without teaching outdated configurations

| Version | Shenandoah milestone | Significance when reading documentation |
| --- | --- | --- |
| **JDK 12** | **JEP 189** introduced Shenandoah into OpenJDK as **experimental** | Some older guides require `-XX:+UnlockExperimentalVMOptions`, or describe barriers and root scanning from the initial version |
| **JDK 14–16** | Many improvements to concurrent roots, unloading, and reference processing | Details that used to be STW may have moved to concurrent across releases |
| **JDK 15** | Shenandoah available in supporting OpenJDK distributions; **SATB/non-generational** model widely used | Shenandoah **was not newly invented in Java 15** |
| **JDK 24** | **JEP 404: Generational Shenandoah (Experimental)** | Generational mode in this specific version still required opt-in for experimental features |
| **JDK 25** | **JEP 521: Generational Shenandoah** became a **product feature** | Enable generational with `-XX:ShenandoahGCMode=generational` when supported by the distribution |
| **JDK 25/26/27** | In verified documentation and configurations, `satb` remains Shenandoah's **default** mode | Do not infer from “generational exists” that “generational is the default” |

**Especially important distinction from ZGC:** ZGC removed its non-generational mode in JDK 24; **Shenandoah did not follow that same path in JDK 25**. Shenandoah retains **SATB single-generation** as the default mode and **generational** as an option. Do not copy GC flags or definitions from ZGC over to Shenandoah.

### Practical way to enable on JDK 25+ with Shenandoah

~~~bash
java -XX:+UseShenandoahGC -Xms128m -Xmx512m -jar application.jar
~~~

This example selects Shenandoah, **defaulting to SATB/single-generation** per current documentation; heap sizes are illustrative.

To select **Generational Shenandoah, a product feature since JDK 25**:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xms128m -Xmx512m -jar application.jar
~~~

**Do not need** `-XX:+UnlockExperimentalVMOptions` for generational Shenandoah on **JDK 25+**. On **JDK 24**, generational mode was experimental and had separate requirements, so do not copy the command above verbatim onto JDK 24 and expect it to work. If the JVM reports it does not recognize `UseShenandoahGC`, the **JDK distribution may not build this collector**: choose a supporting distribution or another collector as required, and never load internal classes or try to “enable” Shenandoah via Java code.

**Note:** The detailed phase model in sections 4–9 uses **SATB, mark–evac–update** because it is a clear flow that remains present in modern Shenandoah. Generational Shenandoah keeps the concurrent low-pause goal while dividing work into young/old generations; phase scheduling, heap layout, and barriers can differ.

## 3. Heap regions, GC roots, and live set

Shenandoah divides the heap into **regions**. A region can contain both live objects and garbage; after marking, the collector estimates **live data** and selects suitable regions as the **collection set (cset)** for evacuation and reclamation.

Reachability diagram:

~~~text
GC roots
   |
   +--> static Holder[] ------------+
   |                                |
   |                       +--> Payload A ----> byte[]
   |                       +--> Payload B ----> byte[]
   |
   +--> stack/local reference ------> InFlightRequest
   |
   +--> JVM/JNI reachable handles --> NativeReferencedObject

No root path remaining ----> UnreachablePayload (garbage candidate)
~~~

**Roots** can come from references on thread stacks, static fields, JNI handles, compiled code/runtime structures, and other relevant sources. **Marking** follows references from roots to determine the set of objects to keep during a GC cycle.

- **Reachable:** has a path through appropriate strong references to roots and must be protected from improper reclamation.
- **Unreachable:** has no path from roots and can be reclaimed whenever GC decides, though this does not mean it is deleted immediately after `obj = null`.
- **Weak/soft/phantom references:** have their own reachability rules and require appropriate reference processing. Do not equate `WeakReference.get() == null` with all marking/evacuation being finished.
- **Region:** a unit managed by the GC, not a Java class/object. A region with lots of garbage is often a candidate for reclamation/evacuation; not every region is compacted in every cycle.

### Object graph example

~~~java
final class Node {
    Node next;
    final byte[] payload = new byte[8192];
}

Node head = new Node();
head.next = new Node(); // reachable via head
head.next = null;       // old node may become unreachable
~~~

This is an **illustrative snippet inside a method**, not a standalone program. `head.next = null` removes a reference, but the collector may be running concurrently with that code; no API guarantees the old object is collected the instant that statement executes.

## 4. Concurrent marking and the SATB (Snapshot at the Beginning) principle

**Marking** traces the graph of reachable objects. In a single-threaded world with the application stopped, traversing the reference tree is straightforward. With Shenandoah, **mutators can modify edges in the graph at the exact moment GC is traversing it**.

Example:

~~~java
Holder holder = ...;
Payload oldValue = holder.current;
holder.current = new Payload(123);
~~~

If the GC has not yet marked `oldValue` when the mutator overwrites the pointer, the collector could miss an object that belonged to the **logical snapshot at the start of the cycle**. Shenandoah SATB maintains this invariant using **write barriers**: when a mutator overwrites a reference, the collector can record the **old reference** into a buffer/queue to finish tracing properly.

SATB model:

~~~text
Cycle start:
    GC establishes a logical snapshot of the graph (SATB).
    Mutators continue changing field references.

Mutator: old = holder.current
Mutator: holder.current = newValue
                  |
             SATB write barrier
                  |
             enqueue old reference that must be preserved into marking queue

GC threads:
    concurrently traverse roots + marking queues
    process references before final mark completes
~~~

**Precise explanation:**

- SATB does not mean HotSpot “copies the entire heap into a physical snapshot.”
- The collector preserves the **reachable set of the snapshot under the SATB algorithm** via bookkeeping, without stopping the application for the entire marking phase.
- Barriers are **logic implemented by the JIT/JVM**, not `synchronized`, not `Lock`, and not something developers call manually.
- An object that just became unreachable may **still be retained in the current cycle** due to the snapshot policy; a subsequent collection reclaims it. This is **correctness**, not a memory leak.
- Allocation of new objects while marking is underway is handled by the collector/JVM according to the mode's invariants; do not infer from a conceptual model that new objects must be scanned in a fixed order.

### Distinguishing SATB barriers and load-reference barriers

The **SATB write barrier** supports the correctness of **concurrent marking** when an old reference is overwritten. The **Load reference barrier (LRB)** supports the correctness of **concurrent evacuation/relocation** when a reference points to an object that may be moving.

The two barriers handle **two different situations**. They can coexist in Shenandoah SATB; in generational mode there is also additional bookkeeping for cross-generation references. Do not use the phrase “write barrier” to guess the purpose of every barrier.

## 5. Init Mark, Concurrent Mark, and Final Mark — what is actually happening?

In a **SATB single-generation cycle**, a conceptual breakdown:

| Phase / phase group | Are mutators paused? | Role |
| --- | --- | --- |
| **Pause Init Mark** | **Yes**, brief pause | Starts the cycle, sets up appropriate state for marking |
| **Concurrent marking roots** | **No** during the concurrent portion | Traces roots using Shenandoah's coordination/barriers |
| **Concurrent marking** | **No** during the concurrent portion | Traverses the graph, marks reachable objects |
| **Pause Final Mark** | **Yes**, pause | Finishes/drains marking queues, confirms live set, and prepares the collection set |
| **Concurrent cleanup** | **No** | May reclaim regions that no longer contain live objects |
| **Concurrent evacuation** | **No** during the main portion | Relocates live objects out of selected regions |
| **Pause Init Update Refs** | **Yes**, very brief in flows with update refs | Transitions/synchronizes state before the reference-updating phase |
| **Concurrent update references** | **No** | Walks references that need updating to point to new object locations |
| **Pause Final Update Refs** | **Yes**, pause | Finishes fixing roots / allows safe reclamation of old regions |
| **Concurrent cleanup** | **No** | Completes reclamation of evacuated regions |

**This is a typical flow, not a fixed schedule.** If the collection set **has no regions needing evacuation**, the evacuation/update-refs phases **may be skipped**. Some releases add or remove subphases, use different log names, perform concurrent root processing, and have fallback phases. Generational mode has young/old cycles with their own sequencing.

**Do not add `Concurrent marking 0.5ms` and `Concurrent evacuation 0.7ms` and claim the application paused for ~1.2ms.** Only `Pause ...` lines represent STW synchronization time in the log's meaning.

## 6. Collection set: why relocate only some regions?

Once **live occupancy** is known, Shenandoah can pick a **collection set (cset)** containing regions that reclaim substantial memory after moving a reasonable amount of live data.

~~~text
Region R1: [dead][dead][live A][dead][live B][dead]
Region R2: [live C][live D][live E][live F][live G]
Region R3: [dead][dead][dead][dead][dead]

Concurrent marking:
    R1 has few live bytes -> evacuation candidate.
    R2 has many live bytes -> may not be worth moving right now.
    R3 has no live objects -> can be reclaimed directly.

Selected cset:
    R1 -> evacuate live A and live B to new locations.
    R3 -> can be reclaimed without copying objects.
~~~

**Goal:** trade the effort of copying live objects for reclaimed memory and reduced fragmentation. A cycle does not necessarily have to move **every** live object. Cset selection depends on heuristics, free headroom, fragmentation, and allocation pressure.

### Why is extra memory needed during evacuation?

During copying, both **the old and new copies** of some objects may exist until forwarding/references are resolved. The collector needs **to-space/free regions** to move data safely while mutators continue allocating.

If the heap is too tight and the allocation rate is high, Shenandoah may fail to finish a cycle in time or run out of to-space. This is one source of **allocation failures, degenerated GC, or full GC fallbacks** and latency spikes—not because marking/evacuation was “not concurrent.”

## 7. Concurrent evacuation and forwarding pointers

When the collector moves object `A` from **from-space** to **to-space**:

~~~text
Before:
  object reference --> [ A at address OLD ]

Evacuation:
  1. Copy/live A to [ A' at address NEW ].
  2. Record forwarding from OLD to NEW.
  3. A mutator may still hold a reference pointing to OLD.

Load Reference Barrier:
  ref = holder.current
            |
            v
       still using OLD address?
            |
       look up forwarding / resolve new location
            |
            v
       return valid object A'

After:
  all access paths are preserved under Java object semantics
~~~

Shenandoah uses **forwarding information** and **load-reference barriers** (with appropriate coordination) so mutators can read/write objects while evacuation is underway.

### Why isn't this a race that “copies 2 independent objects”?

If two threads (GC and application) both see an object needing evacuation, the implementation must prevent **two “official” copies with distinct identities**. The collector uses atomic operations / a forwarding protocol appropriately so only one destination is recognized. Implementation details can change across versions; developers must not rely on specific object header/forwarding pointer layouts as an API.

**Java semantics do not change:**

~~~java
Object x = new Object();
Object alias = x;

System.out.println(x == alias); // true
~~~

After any valid GC relocation, **both references still describe the exact same Java object**. Java has no portable public API to query “physical address before/after” or guarantee when an object will be relocated.

**Do not write code modifying raw addresses with `Unsafe`/JNI** to “assist Shenandoah.” Operations bypassing the object reference model can break GC invariants and memory safety.

## 8. Concurrent update references: a distinct step to understand

After evacuation, some references in the heap/roots **may still point to old locations**. Load-reference barriers ensure immediate accesses are **resolved** so the application works correctly, yet the collector still needs to clean up old pointers and safely reclaim from-space.

In **SATB three-pass mark–evac–update**, **Concurrent Update References** scans locations/references in scope, rewriting references pointing to relocated objects so they point to **to-space**. This runs **concurrently with mutators** for its main portion.

~~~text
Before evacuation:
  Holder1.child ------> Object A @ OLD
  Holder2.child ------> Object A @ OLD

During evacuation:
  Object A @ OLD ---> forwarding ---> Object A @ NEW

During concurrent update references:
  Holder1.child ------> Object A @ NEW
  Holder2.child ------> Object A @ NEW

Final update references:
  finish remaining roots/states
  old regions can be safely reclaimed
~~~

**Distinguish the three concepts:**

- **Marking:** what is still reachable?
- **Evacuation:** where do live objects move in new memory regions?
- **Update references:** which fields/roots need updating from the old location to the new location?

**Do not omit update refs** when explaining SATB Shenandoah: even though forwarding barriers allow the app to read correctly during relocation, old regions can only become free after the required invariants have been completed.

**At the same time, do not claim every generational cycle on every JDK scans the full heap on the same schedule.** Generational mode has its own policies/metadata and phases depending on young/old; descriptions of whole-heap reference updating come from the SATB/single-gen flow.

## 9. Four commonly observed pauses and why Shenandoah is not called “zero pause”

In traditional SATB mode, you may encounter:

- **Pause Init Mark:** synchronization to begin marking.
- **Pause Final Mark:** finishes marking / sets up the collection set.
- **Pause Init Update Refs:** prepares to transition to updating references after evacuation.
- **Pause Final Update Refs:** finishes fixing references and recycles eligible regions.

Heavy work such as **Concurrent marking**, **Concurrent evacuation**, and **Concurrent update references** runs concurrently with the application. Thus, heap size **does not force** all marking/relocation into one long STW pause as in a purely STW compacting collector.

However, actual pauses can still be affected by:

- Number and types of roots requiring synchronization.
- Safepoint/handshake coordination, nmethods, references, and class loading.
- Workloads creating too many live objects or leaving too little free/to-space.
- CPU scheduling, GC thread count, contention, and kernel/system conditions.
- An abnormal **degenerated/full GC** phase having to finish STW to preserve correctness.

**Never guarantee absolute sub-1ms pauses.** Observed latency in a service also includes allocation stalls, application locks, CPU saturation, I/O, and container limits.

## 10. How does Generational Shenandoah (JDK 25+) differ from SATB single-generation?

**JEP 521** made Generational Shenandoah a **product feature starting in JDK 25**. It remains a concurrent low-pause collector, but divides objects into **young** and **old generations** to reclaim short-lived garbage more efficiently.

| Criterion | `satb` (default per JDK 25 docs) | `generational` (product since JDK 25) |
| --- | --- | --- |
| Generations | **Single generation** | **Young and old** |
| Marking concept | SATB concurrent tracing | SATB/concurrent marking scoped by generation |
| Evacuation | Concurrent, cset-based | Concurrent evacuation per appropriate cycle/generation |
| Update references | Clear mark–evac–update flow | Bookkeeping, barriers, and strategies tailored for multiple generations |
| Cross-generation references | No old→young boundary | Must maintain info on **old→young references** so young tracing does not miss objects |
| Heuristics | `adaptive` is commonly default; other choices exist | **`adaptive` is the supported heuristic** in JDK 25 docs |
| Enable | `-XX:+UseShenandoahGC` | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |

### Why is old → young remembered information needed?

~~~text
GC root ------> CachedState (old generation)
                        |
                        +----> FreshRequest (young generation)
~~~

If a young collection ignores all old objects without remembering the **cross-generational edge** from `CachedState` to `FreshRequest`, it could **mistake FreshRequest for garbage**, violating memory safety. Generational Shenandoah therefore maintains barriers/remembered metadata to preserve the needed information.

This is **not** a public Java API; developers do not need to detect which generation an object belongs to via reflection. Minimize unnecessary allocation pressure and measure GC results instead of trying to force a specific object into young or old.

**Important regarding chronology:** **JDK 24** had experimental generational Shenandoah (JEP 404); **JDK 25** has product generational Shenandoah (JEP 521). Do not conclude that generational is already the default in JDK 25: the default `ShenandoahGCMode` parameter is **`satb`** per verified JDK 25 documentation. This may change in the future, so always check the docs/flags of your deployed runtime.

## 11. Why doesn't every GC cycle have concurrent evacuation?

An especially important observation when reading logs:

- **Marking** may identify regions that are already empty or completely garbage.
- The collector can **reclaim those regions directly** without **copying** any object.
- There are cycles where heuristics choose no cset to relocate, because the memory reclaimable from evacuation is not worth the effort or current conditions are unsuitable.
- When there is **no evacuation**, **Init/Concurrent/Final Update Refs** phases may also not appear in that cycle's log.
- **Absence of “Concurrent evacuation” in a log** does not prove Shenandoah lacks evacuation capability.

During testing, a workload that only swapped references to create large amounts of short-lived garbage **recorded concurrent marking without showing evacuation/update refs**. After adjusting the workload to retain **some live objects interspersed with garbage across regions**, the logs showed all three: **concurrent marking, concurrent evacuation, and concurrent update references**.

**Testing lesson:** To observe a phase, you must create suitable workload/heap pressure; still, never assert the **count or sequence of GC phases** as an application contract. Collector heuristics are entitled to change decisions to optimize performance.

## 12. Java 17+ Program #1: creating mixed live/garbage and observing the three phases

This program creates many 4 KiB `Payload` objects while retaining only **every 10th object** in a static array. Live objects interspersed with short-lived garbage produce regions containing both live and dead data, often creating opportunities for evacuation.

Create **ShenandoahRelocationProbe.java**:

~~~java
import java.lang.management.ManagementFactory;

public class ShenandoahRelocationProbe {
    static final Payload[] retained = new Payload[6000];
    static volatile long checksum;

    static final class Payload {
        final int id;
        final byte[] bytes = new byte[4096];

        Payload(int id) {
            this.id = id;
            bytes[0] = (byte) id;
        }
    }

    public static void main(String[] args) {
        int kept = 0;

        for (int i = 0; i < 60000; i++) {
            Payload p = new Payload(i);
            checksum += p.bytes[0];
            if (i % 10 == 0) {
                retained[kept++] = p;
            }
        }

        int valid = 0;
        for (Payload p : retained) {
            if (p != null && p.bytes[0] == (byte) p.id) {
                valid++;
            }
        }

        System.out.println("retained=" + valid);
        System.out.println("checksumNonZero=" + (checksum != 0));
        System.out.println("usedHeapPositive="
                + (ManagementFactory.getMemoryMXBean()
                    .getHeapMemoryUsage().getUsed() > 0));
    }
}
~~~

Run with a **Java 17+ runtime supporting Shenandoah**:

~~~bash
javac --release 17 -encoding UTF-8 ShenandoahRelocationProbe.java
java -XX:+UseShenandoahGC -Xms64m -Xmx128m -Xlog:gc*:file=shenandoah.log:uptime,level,tags ShenandoahRelocationProbe
~~~

**Actual stdout observed on OpenJDK/Zulu 24.0.2:**

~~~text
retained=6000
checksumNonZero=true
usedHeapPositive=true
~~~

**Log inspection output from the verified run:**

~~~text
logLines=971
concurrentMarkSeen=True
concurrentEvacuationSeen=True
concurrentUpdateRefsSeen=True
initUpdateRefsSeen=True
finalUpdateRefsSeen=True
~~~

These five boolean log-check lines **are the output of a script searching phase names in the file**, not stdout printed by the Java class above. File names and line counts vary by run; **do not use `logLines=971` as a fixed pass criterion**.

Excerpt of observed log lines:

~~~text
[0.008s][info][gc     ] Using Shenandoah
[0.063s][info][gc,start    ] GC(0) Pause Final Mark (unload classes)
[0.064s][info][gc          ] GC(0) Pause Final Mark (unload classes) 0.239ms
[0.064s][info][gc,start    ] GC(0) Concurrent evacuation
[0.065s][info][gc          ] GC(0) Concurrent evacuation 0.673ms
[0.065s][info][gc,start    ] GC(0) Pause Init Update Refs
[0.065s][info][gc          ] GC(0) Pause Init Update Refs 0.039ms
[0.065s][info][gc,start    ] GC(0) Concurrent update references
[0.065s][info][gc          ] GC(0) Concurrent update references 0.377ms
[0.065s][info][gc,start    ] GC(0) Pause Final Update Refs
[0.065s][info][gc          ] GC(0) Pause Final Update Refs 0.043ms
~~~

**Correct interpretation:**

- Having `Concurrent marking` in the log file means the collector traced the live graph concurrently.
- `Concurrent evacuation` reflects the cycle's relocation/copying work, not a 0.673 ms STW pause.
- `Concurrent update references` reflects concurrent reference updating, not a 0.377 ms STW pause.
- `Pause Init Update Refs` 0.039 ms and `Pause Final Update Refs` 0.043 ms are **GC pauses by phase name**.
- `retained=6000` confirms 6,000 `Payload` instances remained in the static array at check time; it does not prove **exactly how many of them moved**, nor does it measure GC effectiveness for a production workload.

**Deployment note:** Workload, CPU, JDK heuristics, and heap size can cause GC to behave differently. Not seeing all three phases on the first try does not mean the exercise or code is wrong. You can run longer or adjust heap headroom in a **lab environment**, or inspect more logs; **do not change production `-Xmx` just to force a log to contain phase names**.

## 13. Java 17+ Program #2: preserving correctness during concurrent mutator reads/writes

The second example spawns a **reader** thread while the main thread continuously **allocates + publishes** new `Payload` instances into 64 holders. The reader verifies invariant data on reachable payloads. Goal: show that a Java application continues reading consistent data **while Shenandoah operates**, without asserting that a specific object was just relocated.

Create **ShenandoahConcurrentDemo.java**:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

public class ShenandoahConcurrentDemo {
    static final int ROOT_COUNT = 64;
    static final Holder[] roots = new Holder[ROOT_COUNT];

    static final class Holder {
        volatile Payload current;
    }

    static final class Payload {
        final int sequence;
        final byte[] data;

        Payload(int sequence) {
            this.sequence = sequence;
            this.data = new byte[8192];
            data[0] = (byte) sequence;
            data[data.length - 1] = (byte) (sequence ^ 0x5a);
        }

        boolean intact() {
            return data[0] == (byte) sequence
                    && data[data.length - 1]
                            == (byte) (sequence ^ 0x5a);
        }
    }

    public static void main(String[] args) throws Exception {
        for (int i = 0; i < ROOT_COUNT; i++) {
            roots[i] = new Holder();
            roots[i].current = new Payload(i);
        }

        AtomicBoolean running = new AtomicBoolean(true);
        AtomicBoolean broken = new AtomicBoolean(false);
        AtomicLong observations = new AtomicLong();

        Thread reader = new Thread(() -> {
            while (running.get()) {
                for (Holder holder : roots) {
                    Payload snapshot = holder.current;
                    if (snapshot != null) {
                        if (!snapshot.intact()) {
                            broken.set(true);
                        }
                        observations.incrementAndGet();
                    }
                }
                Thread.onSpinWait();
            }
        }, "reader");

        reader.start();

        final int allocations = 30_000;
        for (int i = 0; i < allocations; i++) {
            roots[i % ROOT_COUNT].current =
                    new Payload(i + ROOT_COUNT);
            if (i % 1000 == 0) {
                Thread.yield();
            }
        }

        running.set(false);
        reader.join();

        int validRoots = 0;
        for (Holder holder : roots) {
            if (holder.current != null
                    && holder.current.intact()) {
                validRoots++;
            }
        }

        System.out.println("allocated=" + allocations);
        System.out.println("roots=" + ROOT_COUNT);
        System.out.println("validRoots=" + validRoots);
        System.out.println("readerObserved="
                + (observations.get() > 0));
        System.out.println("dataPreserved=" + !broken.get());

        boolean shenandoahBean = false;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            if (bean.getName().toLowerCase()
                    .contains("shenandoah")) {
                shenandoahBean = true;
            }
        }
        System.out.println("shenandoahBean=" + shenandoahBean);
    }
}
~~~

Commands:

~~~bash
javac --release 17 -encoding UTF-8 ShenandoahConcurrentDemo.java
java -XX:+UseShenandoahGC -Xms64m -Xmx160m -Xlog:gc*:file=shenandoah.log:uptime,level,tags ShenandoahConcurrentDemo
~~~

**Verified stdout on OpenJDK/Zulu 24.0.2:**

~~~text
allocated=30000
roots=64
validRoots=64
readerObserved=true
dataPreserved=true
shenandoahBean=true
~~~

### Why are `volatile` and atomic types present?

- `Holder.current` is a **volatile reference**: the main thread publishes new payloads to the reader per the Java Memory Model, avoiding application-level data races.
- `Payload.sequence` and `Payload.data` are initialized in the constructor and the object is safely published; `intact()` checks two invariant bytes.
- `AtomicBoolean` and `AtomicLong` coordinate stopping the reader and counting observations without races.
- `volatile`/`Atomic*` here **do not implement Shenandoah GC barriers**; GC barriers are supplied automatically by the JVM/JIT independently of application synchronization.

**Do not misattribute credit:** If you remove `volatile`/`Atomic*` and introduce a data race, **Shenandoah will not fix your application's multithreading bugs**. Shenandoah guarantees memory safety under the Java object model; JMM/synchronization remains the developer's responsibility.

**Limitation:** `validRoots=64` and `dataPreserved=true` only prove the application test ran correctly on this run. They **do not themselves prove every object was evacuated** or that every run has exactly one GC cycle. To see GC phases, inspect the `gc,phases` log.

## 14. Reading GC logs: what is guaranteed and what is not

With Unified JVM Logging:

~~~bash
java -XX:+UseShenandoahGC -Xms64m -Xmx128m -Xlog:gc*:file=shenandoah.log:uptime,level,tags ShenandoahRelocationProbe
~~~

Using a **PowerShell** filter:

~~~powershell
Select-String -Path .\shenandoah.log -Pattern 'Using Shenandoah','Concurrent marking','Concurrent evacuation','Concurrent update references','Pause '
~~~

Or on **Linux/macOS**:

~~~bash
grep -E 'Using Shenandoah|Concurrent marking|Concurrent evacuation|Concurrent update references|Pause ' shenandoah.log
~~~

When reading logs:

| Indicator | Meaning |
| --- | --- |
| `Using Shenandoah` | The JVM actually selected Shenandoah |
| `Pause Init Mark` | STW synchronization to start marking |
| `Concurrent marking roots` | Concurrent root processing |
| `Concurrent marking` | Tracing the live set while the application keeps running |
| `Pause Final Mark` | Completes marking and prepares the cset |
| `Concurrent evacuation` | Relocates live objects concurrently |
| `Pause Init Update Refs` | Brief synchronization before reference updating |
| `Concurrent update references` | Updates necessary references concurrently |
| `Pause Final Update Refs` | Completes updating / allows reclaiming from-space |
| `Degenerated GC` | A cycle fell back to STW mode when a concurrent phase failed to make enough progress |
| `Full GC` | Stop-the-world/full collection fallback, capable of causing large pauses |
| `Allocation Failure` | Sign that the JVM lacked available space during allocation; investigate cause and GC phase |

**Do not look at `Concurrent ... 20ms` and report a 20ms STW pause.** That is GC work overlapping with the application. To evaluate response-time impact, compare with the application's own tracing/metrics, CPU, and the count of allocation stalls/GC fallbacks.

**Log levels/tags and phase strings can change across JDK modes/versions.** Do not write business code that relies on an exact phase name string as a public API. The `grep`/`Select-String` commands above are strictly for **experiments/learning**, not a version-independent production monitoring system.

## 15. Degenerated GC and Full GC: when concurrent work falls behind

Shenandoah **cannot work magic** if the heap is extremely tight or mutators allocate too fast relative to concurrent GC. When there is not enough memory for both the live set and evacuation while the application keeps allocating:

~~~text
Application allocation pressure ↑
      |
      v
Shenandoah concurrent cycle running
      |
      +--> Enough free headroom --> mark/evac/update completes
      |
      +--> Cannot keep up / low to-space / allocation failure
                   |
                   +--> Degenerated GC: finish remaining work STW
                   |
                   +--> Full GC if needed: heavier STW reclaim/compaction
                              |
                              +--> possible OOME if live set exceeds limit
~~~

**Degenerated GC** occurs when the collector must “stop being concurrent” under pressure to finish work safely. **Full GC** is a heavier fallback that typically causes substantial pauses. A GC log containing `Degenerated GC` or `Full GC` **must not be advertised as proof that Shenandoah keeps ultra-low pauses under all conditions**.

### How to reduce the risk

- Provision sufficient **heap headroom** for the live set, ongoing allocations, and copying during evacuation.
- Inspect **allocation rate** and long-lived objects such as unbounded caches, leaks, and retention bugs.
- Measure **CPU saturation** and concurrent GC thread counts; if GC lacks CPU, it may fail to reclaim in time.
- Check container/RSS limits, native memory, direct buffers, and class metadata; `-Xmx` caps only the Java heap, **not total process RSS**.
- Do not force `System.gc()` on hot paths to trigger a cycle; it can cause unwanted GC work and does not fix lack of headroom.

## 16. Flags and tuning still worth using on JDKs supporting Shenandoah

| Option | Purpose | Caution |
| --- | --- | --- |
| `-XX:+UseShenandoahGC` | Select Shenandoah | Some vendors/builds omit the collector; verify at runtime |
| `-XX:ShenandoahGCMode=satb` | Select SATB, single generation | Per JDK 25 documentation, `satb` is the default |
| `-XX:ShenandoahGCMode=generational` | Select generational | **Product since JDK 25**; requires a supporting build |
| `-XX:ShenandoahGCHeuristics=adaptive` | Adaptive policy deciding cycles/cset | Default; in generational mode this is the supported heuristic |
| `-Xms<size>` / `-Xmx<size>` | Initial/min and max heap | Size according to memory budget, live set, and allocation pressure |
| `-XX:ConcGCThreads=<n>` | Limit concurrent GC worker count | Deep tuning; do not adjust before measuring CPU/latency |
| `-Xlog:gc*` | Write Unified GC log | Verbose logging has CPU/disk cost; choose measurement scope carefully |
| `-XX:StartFlightRecording=...` | Collect JFR | Use when analyzing allocations, pauses, CPU, and safepoints |

**Complex production configurations are not recommended up front.** A sensible baseline is:

~~~bash
java -XX:+UseShenandoahGC -Xmx2g -Xlog:gc*:file=gc.log:time,level,tags -jar application.jar
~~~

The `2g` value is illustrative; size for your actual system. If your target needs generational and JDK 25+ supports it, add `-XX:ShenandoahGCMode=generational` and **A/B benchmark** against SATB on the same JDK/build.

**Do not put `-XX:+UnlockExperimentalVMOptions` in “mandatory” commands for JDK 25+ generational Shenandoah**—that requirement belonged to JDK 24 experimental. Once a feature is productized, the unlock flag is unnecessary and creates confusion about feature status.

## 17. JMX, JFR, application metrics, and how to measure “Is GC performing well?”

**JMX** can expose `GarbageCollectorMXBean` instances:

~~~java
for (GarbageCollectorMXBean bean :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.println(bean.getName());
    System.out.println(bean.getCollectionCount());
}
~~~

This snippet belongs inside a method with `java.lang.management.*` imports. MXBean names and semantics (cycles, pauses, modes) **depend on the JDK/provider**. `getCollectionCount()` may return **-1** if unsupported; do not treat a bean named “Shenandoah” as meaning every cycle performed evacuation.

**JFR** can be enabled via:

~~~bash
java -XX:+UseShenandoahGC -Xmx1g -XX:StartFlightRecording=filename=shenandoah.jfr,settings=profile -jar application.jar
~~~

Use JDK Mission Control or the `jfr` tool to analyze **GC phases, application allocations, CPU, and latency**. Event names and detail levels may differ across distributions/JDK versions; test on the deployed JDK.

**The application must separately measure:** p50/p95/p99/p99.9 request latency, throughput, CPU saturation, allocation rate, GC pauses, fallback full GCs, and memory footprint. Even if `Pause Final Mark` is only a few hundred microseconds, an application can still be slow due to network, disk I/O, locks, CPU contention, or allocation stalls.

**Core measurement rule:** **Duration of a concurrent phase ≠ application pause duration**. Never pick the best GC from a single screenshot showing `Concurrent Mark 1.0ms`.

## 18. Reachability, weak references, and thread stacks

Part of concurrent marking involves processing **GC roots** and references with special semantics:

- **Strong references** keep objects reachable; GC must not reclaim live objects.
- **WeakReference** does not maintain strong reachability; the referent may be cleared by GC at non-deterministic times.
- **SoftReference/PhantomReference** have different semantics; GC handling must adhere to `java.lang.ref`.
- **ReferenceQueue** serves the reference API's notification protocol, **not as a log of marking/evacuation phases**.
- **Concurrent root processing** reduces STW work needed for thread stacks, compiled code, and root sets when supported by the implementation. Do not rigidly assume all roots are scanned while stopping the entire application as described in early Shenandoah versions.

**Developers should not use `finalize()`** to “observe Shenandoah”; finalization is obsolete/being removed. For resources such as files/sockets, use `AutoCloseable`/`try-with-resources`; when phantom cleanup is needed, use `Cleaner` properly with clear resource ownership.

**`Reference.reachabilityFence(obj)`** is useful in some native resource-handling code to preserve strong reachability up to a point, but it **does not pin physical addresses** and does not disable evacuation. Do not rely on `WeakReference.get() == null` occurring within a fixed number of milliseconds to assert “GC has finished.”

## 19. Comparing Shenandoah with ZGC and other collectors

| Question | Shenandoah | ZGC | G1 / throughput-oriented GC |
| --- | --- | --- | --- |
| Prominent goal | Concurrent compacting, low pauses | Concurrent compacting, low pauses | Balance throughput/pauses via its own strategy |
| Concurrent marking? | Yes | Yes | Depends on phase/collector |
| Concurrent relocation? | Yes in Shenandoah normal cycles | Yes | G1 compaction typically happens during evacuation pauses |
| Reference correctness mechanism | Forwarding, load-reference barriers, SATB/store barriers | Colored pointers, barriers/forwarding | Barriers/remembered sets, different pause/concurrent strategies |
| Generational on JDK 25? | **Yes, opt-in mode; SATB default** | **Yes, the sole remaining mode since JDK 24** | G1 is already generational |
| Can fall back to STW under resource shortage? | Yes | Has its own stalls/fallback mechanisms | Yes |
| Guarantees low p99? | **No, must measure real workload** | **No** | **No** |

**Never conclude one collector always wins.** Shenandoah has different performance trade-offs than ZGC and G1 depending on Java vendor, CPU, heap, live set, application, and goals. Bit-layout/barrier details are implementation internals, not a Java-language ABI.

**Do not carry ZGC-specific flags over to Shenandoah:** `-XX:+UseZGC` differs from `-XX:+UseShenandoahGC`; `ShenandoahGCMode=generational` belongs to Shenandoah; there is no basis to treat them as sharing flags or timelines.

## 20. Common misconceptions (and corrections)

1. **“Shenandoah was first added in Java 15.”** False: JEP 189 was in JDK 12; Java 15 was just a milestone in its evolution.
2. **“On JDK 25, generational Shenandoah is already the default.”** False per current documentation: `satb` is default; generational is an opt-in product mode.
3. **“JDK 24 generational mode was already product.”** False: JEP 404 in JDK 24 was experimental; JEP 521 in JDK 25 made it product.
4. **“Shenandoah = ZGC so flags are the same.”** False: two collectors with different implementations and generational timelines.
5. **“Concurrent marking is just another name for Full GC.”** False: marking is tracing during a normal cycle, mostly concurrent.
6. **“Marking deletes dead objects immediately when found.”** False: marking determines reachability; reclamation happens via cleanup/evacuation.
7. **“SATB copies the entire heap into RAM.”** False: logical snapshot + barrier bookkeeping.
8. **“No barriers are needed because Java has automatic GC.”** False: barriers are a critical component allowing GC to run concurrently and correctly.
9. **“Load-reference barrier is like synchronized.”** False: GC barriers do not provide data-race freedom under the Java Memory Model.
10. **“Evacuation = deleting garbage.”** False: evacuation moves **live objects** to reclaim regions.
11. **“Shenandoah moves every object on every cycle.”** False: cset is chosen by heuristics, and sometimes no evacuation is needed.
12. **“Update references occurs before objects exist in to-space.”** False: the right order is mark → cset → evac → update refs, with appropriate coordination.
13. **“Because forwarding exists, updating references is unnecessary.”** False for the SATB three-pass flow; forwarding supports correct access, while update refs completes remapping/reclamation.
14. **“Concurrent phase duration is STW pause time.”** False: only “Pause” phases represent GC STW intervals.
15. **“Once concurrent, there is never stop-the-world.”** False: Init/Final Mark, Init/Final Update Refs, and fallbacks have pauses.
16. **“Not seeing Concurrent evacuation in a log means GC is broken.”** False: the collector may have chosen no cset in that cycle.
17. **“Generational young collection doesn't need to care about old objects.”** False: old→young edges must be tracked to protect reachable young objects.
18. **“Concurrent object reads/writes across threads are always safe because of Shenandoah.”** False: `volatile`/locks/atomics are still required per JMM.
19. **“GC moving an object makes `x == alias` false.”** False: Java object identity is preserved.
20. **“You can save an object's address with `Unsafe` and reuse it after GC.”** False: non-portable, dangerous, breaks memory safety.
21. **“`System.gc()` guarantees object X will be relocated.”** False: the runtime decides.
22. **“Full GC cannot happen with Shenandoah.”** False: fallback can occur when memory/to-space is exhausted.
23. **“If pause is under 1ms, application p99 is guaranteed under 1ms.”** False: allocation stalls, CPU, I/O, and locks remain.
24. **“Increasing `ConcGCThreads` always improves latency.”** False: GC threads compete with mutators for CPU; measure first.
25. **“`-Xmx` is the JVM's entire RSS.”** False: non-heap/native memory also counts.
26. **“JMX bean names are fixed Java API constants.”** False: GC bean names depend on VM/version.
27. **“G1, Shenandoah, and ZGC have identical evacuation semantics.”** False: they share memory reclamation goals but have different algorithms, pauses, and barriers.
28. **“Every JDK accepts the `UseShenandoahGC` flag.”** False: distributions may not build Shenandoah.
29. **“A live object surviving a test means it definitely relocated.”** False: an object remaining reachable does not prove its internal address moved.
30. **“Using experimental flags from JDK 24 in JDK 25 production is right.”** False: use the product flags matching the running version and verify documentation.

## 21. Checklist for evaluating a GC cycle and application

| Question | What to check |
| --- | --- |
| Is the runtime actually using Shenandoah? | `Using Shenandoah` log, flags of the exact process |
| Java version/vendor? | `java -version`, distribution support matrix |
| Current mode? | `ShenandoahGCMode=satb` or `generational` |
| Large GC roots/live set? | Targeted JFR/JMX/heap analysis |
| Concurrent Mark present? | Marking logs; separate STW from concurrent |
| Selected cset/evacuation present? | Evacuation logs when needed by cycle; do not force |
| Update References present? | Logs when evacuation/update flow occurs |
| Allocation Failure / Degenerated / Full GC? | Investigate heap headroom and allocation rate |
| Pause distribution? | From `Pause ...` events; do not sum total GC elapsed time |
| Application p99 and throughput? | Service metrics, not GC logs alone |
| CPU headroom? | GC threads vs mutators and host/container resources |
| Heap sizing? | `-Xms/-Xmx`, actual live set, allocation bursts, native memory |
| Concurrent reader/writer data races? | Java Memory Model, proper publication/reference ownership |
| JDK upgrade? | Re-run A/B tests; do not hardcode phase or bean names |
| Unsupported mode? | Fail explicitly; do not silently select another collector against policy |

## 22. Practical exercises with pass criteria

**Exercise 1 — Correct timeline.** Document JEP 189, JEP 404, and JEP 521 for JDK 12, JDK 24, and JDK 25. **Pass** when distinguishing experimental vs product and not claiming generational is default in JDK 25.

**Exercise 2 — Roots and reachability.** Draw the graph `Holder[]` → `Payload` → `byte[]` alongside an unreferenced Payload. **Pass** when recognizing the unreachable object is only a *candidate* for reclamation, not collected until safe.

**Exercise 3 — SATB.** A mutator changes `holder.current=another` mid-marking. **Pass** when explaining why the collector must record the **old reference** of the logical snapshot rather than only seeing the new value.

**Exercise 4 — Marking vs evacuation.** Given a region containing 80% garbage and 20% live objects. **Pass** when explaining that marking identifies the live set while evacuation moves live objects out so the region can be reclaimed.

**Exercise 5 — Forwarding.** A thread holds a reference to an object currently being relocated. **Pass** when explaining how load-reference barriers/forwarding keep the Java reference valid and preserve identity.

**Exercise 6 — Update refs.** After copying an object from OLD to NEW, two fields still point to OLD. **Pass** when describing concurrent reference updating and final coordination before reusing from-space.

**Exercise 7 — Reading actual logs.** Run `ShenandoahRelocationProbe` with `-Xlog:gc*`. **Pass** when locating marking, evacuation, and update references names, and separating each concurrent duration from pause duration.

**Exercise 8 — Cycle without evacuation.** Run a test that allocates purely unreachable garbage with no interspersed live objects. **Pass** when understanding the cycle may reclaim directly or have no cset, and that you cannot assert every GC cycle performs evacuation.

**Exercise 9 — Concurrent reader.** Run `ShenandoahConcurrentDemo` and observe `dataPreserved=true`. **Pass** when identifying the application role of `volatile`/atomics rather than calling them GC barriers.

**Exercise 10 — Failover.** Raise the retained live set close to `-Xmx` in a bounded test environment. **Pass** when identifying the risk of allocation failures, degenerated/full GC, or OOME without trying to force production into the same state.

**Exercise 11 — Generational mode.** On JDK 25+ with Shenandoah, run `satb` and `generational` in turn. **Pass** when recognizing generational mode is production and benchmarking under identical workload/settings.

**Exercise 12 — Old→young edge.** An old cache field holds a young object. **Pass** when explaining how remembered metadata/barriers in a generational collector protect reachable young objects.

**Exercise 13 — Heap headroom.** Compare two runs at `-Xmx128m` and `-Xmx256m` with the same live set. **Pass** when reporting cycles, pauses, fallbacks, throughput, and memory footprint rather than concluding the largest heap is always best.

**Exercise 14 — GC vs application latency.** A sample shows Pause Final Mark 0.2ms while service p99 is 150ms. **Pass** when checking CPU contention, allocation stalls, locks/I/O, and traces before blaming GC pauses entirely.

**Exercise 15 — Root liveness.** Distinguish strong, weak, and phantom references; test `WeakReference` in a unit test. **Pass** when not asserting GC must clear a referent within a fixed time.

**Exercise 16 — JDK upgrade.** An old report states generational Shenandoah is experimental from Java 24. **Pass** when updating to JDK 25 JEP 521 product, checking SATB remains default, and removing experimental flags from JDK 25 commands.

**Exercise 17 — Safe tuning.** Design an A/B test comparing G1, Shenandoah SATB, and Shenandoah generational on the same JDK 25 build. **Pass** when reporting p99, CPU, GC pauses, allocation stalls, RSS, throughput, and error rate rather than comparing a single GC cycle.

## 23. Official sources and still-useful references

- [JEP 189 — Shenandoah: A Low-Pause-Time Garbage Collector (Experimental)](https://openjdk.org/jeps/189): history of bringing Shenandoah into OpenJDK in JDK 12.
- [OpenJDK Shenandoah Wiki — Main](https://wiki.openjdk.org/display/shenandoah/Main): describes the SATB cycle with concurrent mark, evacuation and update references, cset, forwarding/barriers, pauses, and fallbacks. **Some sections describe historical architecture; do not treat every phase name or bit detail as fixed for later JDKs.**
- [JEP 404 — Generational Shenandoah (Experimental), JDK24](https://openjdk.org/jeps/404): experimental step toward multiple generations.
- [JEP 521 — Generational Shenandoah, JDK25](https://openjdk.org/jeps/521): promotion of generational mode to a product feature.
- [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:+UseShenandoahGC`, `-XX:ShenandoahGCMode=satb/generational`, and heuristics. **These options only apply if the Java build includes Shenandoah.**
- [Inside Java — What's New in JDK25](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/): explicitly notes Generational Shenandoah is production in JDK 25.
- [Red Hat — OpenJDK 25 release notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features): opt-in product generational command, noting JDK 24 experimental milestone.
- [OpenJDK/Shenandoah source](https://github.com/openjdk/shenandoah): implementation of concurrent marking, evacuation, update references, barriers, and generational mode; **not a public Java API contract**.
- [Red Hat Developer — Concurrent Reference Processing](https://developers.redhat.com/articles/2021/05/20/shenandoah-garbage-collection-openjdk-16-concurrent-reference-processing): understanding concurrent reference processing and load-reference barriers, noting JDK version milestones.
- [Java SE 25 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): API for identifying GC beans and observing cycles/counts.
- [Java SE 25 — MemoryMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap memory usage and JVM management data.

**Key takeaway:** In Shenandoah, **concurrent marking** finds live objects across the reference graph, **concurrent evacuation** moves live objects to reclaim heap regions, and **concurrent update references** adjusts pointers still targeting old locations so from-space can be reclaimed. **SATB write barriers** preserve the logical snapshot when Java code mutates references; **load-reference barriers/forwarding** keep object accesses valid during relocation. Concurrent phases **are not STW pauses**, and some cycles do not need evacuation. **JDK 25+ provides opt-in product generational Shenandoah**, while SATB remains the default mode per verified docs. Only decide to enable or tune GC after measuring **application latency, heap headroom, CPU, and GC fallbacks** in the target environment.
