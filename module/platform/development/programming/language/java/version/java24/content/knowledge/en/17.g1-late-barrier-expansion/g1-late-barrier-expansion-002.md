# G1 Write Barriers, Card Table, and Remembered Sets

## 1. Purpose and Scope

**G1 (Garbage-First Garbage Collector)** divides the Java heap into many **regions** and typically collects a selected set of regions (*collection set*, abbreviated **CSet**) rather than scanning the entire heap on every GC. As the application continuously mutates references between objects, G1 needs to know **which locations outside the CSet may be pointing into the CSet**. Without this information, the collector could fail to update a reference to a moved object.

The three components of this mechanism are:

1. **Write barrier:** auxiliary work performed by the JVM when Java code writes an object reference; in G1, there are **pre-write** and **post-write** mechanisms serving two distinct purposes.
2. **Card table:** a metadata table dividing the heap into small regions called **cards**, used to mark where a reference change may have occurred.
3. **Remembered set (RSet):** data tracking **locations outside the region(s) being collected** that may point into them, enabling G1 to find *heap roots* without traversing every object in the heap.

This lesson belongs to the **Optimizing G1 Barriers** chapter in the `JAVA_VERSION_JAVA24` module. We use **JEP 475 — Late Barrier Expansion for G1**, introduced in **Java 24**, to understand how HotSpot makes write-barrier execution and code compilation more efficient. The goal is not to modify JVM internals or code against `jdk.internal.*` APIs, but to understand GC behavior, observe the right metrics, and avoid outdated tuning advice.

### Current Status

| Topic | Java 24 | Modern JDKs, including JDK 26–27 |
| --- | --- | --- |
| G1 | Official, default GC in common HotSpot builds | Continues to be supported and widely used |
| Pre-write/SATB and post-write/card tracking | Foundational G1 mechanisms | Principles remain valid |
| JEP 475 | **Delivered**: defers *barrier expansion* to a late stage of **C2 JIT** | Knowledge of the JIT/GC boundary still applies; not a preview API |
| Card size | **512 bytes by default** in G1 documentation | JDK 27 documentation also states 512 bytes by default |
| Remembered set organization | Java 24 docs describe it largely per region, with special handling for young regions | JDK 26–27 docs describe **remembered sets per group of regions** to reduce overhead; do not rigidly equate an RSet with a single region |

**Important:** JEP 475 is an **internal HotSpot/C2 implementation change**, not Java syntax or a preview feature. Normal applications **do not need `--enable-preview`** to benefit from JDK builds containing this improvement; nor is there **any promise** that merely upgrading the JDK will make every application faster by a fixed percentage.

## 2. Why Does G1 Need to Track Cross-Region References?

Consider a heap with three regions:

```text
                     Java heap
┌────────────────────┐ ┌────────────────────┐ ┌────────────────────┐
│ Region A (old)     │ │ Region B (young)   │ │ Region C (old)     │
│                    │ │                    │ │                    │
│  Owner ────────────┼─┼───→ Child          │ │ Other              │
│                    │ │                    │ │                    │
└────────────────────┘ └────────────────────┘ └────────────────────┘
         outside CSet          inside CSet
```

If G1 decides to evacuate **region B**:

- `Child` may be copied to another destination region.
- The reference `Owner.child` in **region A** must be updated to the new address.
- Scanning **only objects inside B** is not enough: the reference in A lies outside B.
- G1 needs to know **which locations in A to check** so it does not have to scan the entire heap.

That is the role of the remembered set: it holds **candidate locations outside the CSet that may reference into the CSet**. In practice, an entry usually identifies a **card spanning multiple bytes/objects**, not always the exact address of a single field.

### 2.1. The Collection Set Is Not Necessarily a Single Region

G1 collects multiple regions in a single pause. In a **young collection**, the CSet contains mostly young regions; in a **mixed collection**, it can also include selected old regions. Remembered-set information for the selected regions must be combined to locate references from the heap **outside the CSet**.

**Do not equate** the remembered set with “the set of all live objects.” G1 also needs other root sources such as thread stacks, static fields, JNI handles, and collector metadata. The RSet focuses on one specific problem: **heap references outside the CSet pointing into the CSet**.

### 2.2. A Reference Is Mutated Continuously

In Java:

```java
final class Node {
    Node next;
}

// Illustrative snippet, not a standalone program.
Node owner = /* object in one region */;
Node child = /* object in another region */;
owner.next = child;
```

At the program level, the last statement simply assigns a reference. However, **the JVM may need to perform additional GC bookkeeping** around that write. Exactly what executes depends on the collector, heap state, target region, and JIT optimizations. Never infer that one Java assignment always produces exactly one card write, one RSet entry, or one GC log line.

## 3. Write Barrier: Auxiliary Work Around a Reference Write

A **write barrier** is code arranged by the runtime/JIT to preserve GC invariants when the application modifies a reference. It is **not** `java.util.concurrent.CyclicBarrier`, `CountDownLatch`, or a Java Memory Model “memory barrier” used for cross-thread data synchronization.

G1 has **two primary goals** for write barriers:

| Type | What does it track? | Which mechanism does it support? |
| --- | --- | --- |
| **Pre-write barrier** | The **old** reference about to be overwritten during concurrent marking | Maintains **snapshot-at-the-beginning (SATB)** |
| **Post-write barrier** | The location where a reference was just written, when tracking is needed | **Card marking**, dirty-card queues, and updating remembered sets |

Conceptual ordering when executing `owner.next = newValue`:

```text
        oldValue = owner.next
                  │
                  ▼
           [Pre-write]       ← may record oldValue for SATB
                  │
                  ▼
           owner.next = newValue
                  │
                  ▼
           [Post-write]      ← may mark the card containing the write
                  │
                  ▼
            code continues
```

**This diagram shows semantics only**, not assembly instructions or all fast/slow paths. The optimizer can eliminate unnecessary barriers, merge operations, emit separate slow paths, or use specialized handling for `arraycopy`, object initialization, and other cases.

### 3.1. Why Not Update the Exact RSet Immediately on Every Write?

An application can write millions of references per second. If every write had to update full remembered-set structures with expensive operations, overhead on **mutator threads** (threads running application code) would increase.

G1's design uses **card marking and refinement processing**: the fast write path records that a memory region changed; other steps scan cards and update the required tracking data. How work is divided among mutators, concurrent refinement, and GC pauses is an **implementation detail** that can evolve across JDKs.

## 4. Card Table: A “Map” of Heap Areas to Inspect

### 4.1. What Is a Card?

A card corresponds to **a small contiguous address range in the Java heap**. Oracle's G1 documentation notes a **default size of 512 bytes per card**; the card table is metadata telling the runtime which parts of the heap need examination.

```text
                A portion of region A
┌───────────┬───────────┬───────────┬───────────┐
│ Card #100 │ Card #101 │ Card #102 │ Card #103 │
│  512 B    │  512 B    │  512 B    │  512 B    │
└───────────┴───────────┴───────────┴───────────┘
                  │
                  │ reference inside card #101 changes
                  ▼
          card table entry #101
               [DIRTY]
```

**512 bytes is the default**, not a guarantee for every configuration or implementation. Here a card is a **heap address unit**, not a `HeapRegion` and not an object itself. One card can span parts of multiple objects or a slice of a large object.

### 4.2. Why a Dirty Card Does Not Guarantee a Cross-Region Reference Exists

A card is an **approximate** unit. After a card is marked dirty:

- It may contain one or more reference fields.
- A field may have changed multiple times before the card is processed.
- The newly written reference may have been overwritten again or set to `null` before scanning.
- Inside the card, a reference might point **within the same region**, or no relevant reference may remain.

Therefore, **a dirty card is a hint to inspect**, not an exact reference edge. Refinement/GC must scan the relevant area and **filter** it down to a useful set of candidates.

> **Avoid a common misconception:** the card table is not a “live object count table.” It tracks which parts of the heap changed and assists reference tracing; actual liveness is determined by other GC algorithms.

### 4.3. Card Table vs. Remembered Set

| Structure | Perspective | Core data |
| --- | --- | --- |
| **Card table** | By **source location** in the heap | Which cards are dirty / need inspection |
| **Dirty-card queue / refinement** | By **processing work** | Cards that need to be scanned/filtered to update tracking |
| **Remembered set** | By **collection target / region group** | Cards **outside the target** that may contain references into the target |

For example: a card in old region A holds a reference to young region B. The card table records the state of **A**'s card; the remembered set serving the collection of **B** needs to record that this card in **A** may be a source of references into **B**.

## 5. Post-Write Barrier and the Path to the Remembered Set

Conceptually, a reference write may follow this chain:

```text
Java reference store
        |
        v
Post-write barrier
        |
        | If tracking is required
        v
Record source card (dirty / queue)
        |
        v
Concurrent refinement / GC-time processing
        |
        v
Scan card, identify cross-region references
        |
        v
Update / refine remembered-set information
        |
        v
Evacuation pause: identify heap roots from outside CSet
        |
        v
Scan and update references while copying objects
```

Some writes do not need the entire chain above:

- Writing `null` or writing without creating a tracked reference can skip costly processing paths.
- Writing a reference to an object in the **same region** does not create a new *cross-region edge*.
- Writes to **newly initialized** objects, certain writes to **young regions**, or cards already marked dirty can use specialized optimizations.
- Writing `int` or `long` values to a primitive field is **not a reference store** requiring cross-region pointer tracking.

**Do not turn the list above into fixed conditions written manually in Java:** barriers are decided and optimized by HotSpot based on context. Specific fast paths, slow paths, and filters can change across JDK releases.

### 5.1. Why Remembered Sets Are Needed During Evacuation

G1 can copy objects out of the CSet into other regions. References **outside the CSet** must still point to the right objects after relocation. Using remembered sets, the GC identifies source cards to scan without traversing the entire heap.

**A remembered-set entry can be a false positive** (a candidate card that no longer points into the CSet), which adds extra work; the design must avoid missing **real cross-region pointers** that need updating. Changing card size or processing strategy affects the trade-off between **metadata memory ↔ number of cards scanned ↔ update cost**.

### 5.2. Do Not Fixate on “One RSet per Region” Across All JDKs

In many older articles and diagrams, each old region is drawn with its own RSet. **Oracle JDK 24 documentation** still describes organization mostly per region, except that **young regions share a single remembered set**.

However, **Oracle JDK 26–27 documentation** describes G1 managing remembered sets **per group of regions**: a single RSet can cover multiple regions that are advantageous to collect together, reducing metadata consumption. When GC occurs, G1 merges information for the collection set, deduplicating and filtering out unnecessary candidates.

**The invariant stays the same:** G1 still must identify *addresses outside the CSet that may point into the CSet*. When studying and tuning newer JDKs, say “**remembered sets serving the region(s)/group being evacuated**” rather than claiming every region always owns a single fixed RSet.

## 6. Pre-Write Barrier and Snapshot-At-The-Beginning (SATB)

A post-write barrier does not solve **every** problem when G1 marks live objects **concurrently** with the application. During concurrent marking, the application can **delete or overwrite a reference** that existed at the start of the marking cycle.

Consider this scenario:

```text
At the start of concurrent mark:
    root ──→ A ──→ B

Application mutates:
    A.next = null

If only the new graph is read:
    root ──→ A       B is no longer reachable through A
```

G1 uses the **SATB — Snapshot-At-The-Beginning** algorithm: objects considered live at the start of marking must be logically preserved for that marking cycle. Thus, on relevant overwrites during marking, the **pre-write barrier** can record the **old reference** (e.g., `B`) in a buffer so the GC can continue processing it.

### 6.1. Conceptual Pseudocode

```text
old = A.next
if concurrent_marking_is_active && old != null:
    record_old_reference_for_SATB(old)
A.next = newValue
```

This is **semantic pseudocode only**, not the exact generated assembly or every optimization condition. In practice, G1 uses buffers and supporting mechanisms; the GC may skip pre-barriers for operations proven safe.

**Note on “liveness”:** SATB can retain some objects that have become unreachable **until the end of the current marking cycle**. This is not a permanent memory leak; such objects can be reclaimed in subsequent cycles. In return, SATB helps keep marking completion pauses short.

### 6.2. Clearly Distinguish SATB and Remembered Sets

| Question | SATB pre-write barrier | Post-write / card / RSet |
| --- | --- | --- |
| Goal | Do not miss the live graph from the start of concurrent marking | Do not miss references from **outside the CSet into the CSet** during evacuation |
| Cares about | **The old reference value** being overwritten | **The write location / source card** and current references |
| Critical when | Concurrent marking is active | Tracking cross-region references across GC cycles |
| Conceptual output | SATB buffers / marking work | Dirty cards, refinement, remembered-set information |

Do not use the two terms interchangeably: *pre-barriers preserve old values* while *post-barriers track write locations*—these are two different jobs.

## 7. What Does JEP 475 Change in Java 24?

### 7.1. “Expansion” Does Not Mean Card Marking or Heap Scanning

JEP 475 is titled **Late Barrier Expansion for G1**. “**Barrier expansion**” refers to **how the C2 JIT generates machine code for required barriers**, **not** the algorithm that chooses which regions to collect, nor an application manually calling `CardTable.mark()`.

Before JEP 475, G1 used **early barrier expansion** in C2: barriers were expanded relatively early into many intermediate representation (IR) nodes. C2 optimization passes had to inspect and process that large volume of nodes while optimizing application code.

JEP 475 moves G1 barrier expansion **to a later stage of the C2 pipeline**, reducing IR complexity while the optimizer runs:

```text
C2 before JEP 475
  Reference store
       |
       v
  Expand G1 barrier early into many IR nodes
       |
       v
  C2 passes must process app IR + barrier IR
       |
       v
  Emit machine code

C2 from JDK 24 (JEP 475)
  Reference store + abstract barrier form
       |
       v
  C2 optimizes app code with less barrier IR overhead
       |
       v
  Late barrier expansion
       |
       v
  Emit machine code with barrier functionality preserved
```

**JEP goal:** simplify maintaining and optimizing G1 inside C2 and **reduce compilation overhead**. This is an **internal HotSpot change**, requiring no changes to `Node.next = child` and no new source API.

### 7.2. Measurable Impact, Not a Blanket Throughput Promise

Previously, C2 expanded many barrier operations into IR early; optimizing them consumed compilation effort. Experiments published during design work noted that barrier-related C2 work could be costly and that **moving to late expansion reduced compilation overhead** without observing significant application performance regressions in those benchmarks.

**Do not infer that**:

- Every application will have shorter GC pauses because of JEP 475.
- Every `System.gc()` call runs faster.
- Every reference write executes a fixed smaller number of instructions.
- A 10–20% JIT speedup in certain cases translates to 10–20% faster/slower end-to-end request latency.
- Other collectors like ZGC or Shenandoah share the exact same G1 barrier sequence.

Actual benefit depends on **how much code C2 compiles, heap/GC workload, CPU, JDK build, and application profile**. Measure compilation metrics and application throughput separately rather than collapsing them into one number.

### 7.3. No JVM Flag Needed in Application Code to “Enable Late Barrier”

On a modern HotSpot JDK that includes JEP 475, **simply use G1 normally**:

```bash
java -XX:+UseG1GC -version
```

G1 is the default collector on many current HotSpot builds, though passing `-XX:+UseG1GC` in examples makes intent explicit. Do not use `--enable-preview` or an undocumented experimental flag to “turn on” JEP 475.

## 8. Hands-On Exercise: Generating Reference Churn to Observe G1

We cannot use pure Java source code to force “object A is in region X and object B is in region Y,” because **heap placement is decided by the JVM**. Still, we can create a workload that **overwrites references on long-lived holders**, giving G1 opportunities to maintain these tracking structures across GC cycles.

### 8.1. Standalone Example: `BarrierGraphDemo.java`

```java
public class BarrierGraphDemo {
    static final int HOLDERS = 4_096;
    static final Holder[] ROOTS = new Holder[HOLDERS];

    static final class Holder {
        Payload child;
    }

    static final class Payload {
        final byte[] bytes = new byte[128];
        final int id;

        Payload(int id) {
            this.id = id;
        }
    }

    public static void main(String[] args) {
        // ROOTS strongly retains Holders so they survive across multiple GCs.
        for (int i = 0; i < ROOTS.length; i++) {
            ROOTS[i] = new Holder();
        }

        long observed = 0;
        for (int round = 0; round < 200; round++) {
            for (int i = 0; i < ROOTS.length; i++) {
                // Reference store; may require G1 pre/post barriers.
                ROOTS[i].child = new Payload(round * HOLDERS + i);
            }

            // Create bounded allocation pressure to trigger observable GC cycles.
            byte[][] scratch = new byte[8][];
            for (int j = 0; j < scratch.length; j++) {
                scratch[j] = new byte[128 * 1024];
            }

            observed += ROOTS[round % HOLDERS].child.id;
            if (round % 40 == 0) {
                System.out.println("round=" + round + ", value=" + observed);
            }
        }

        // Read at the end so the program does not collapse into dead writes.
        System.out.println("last=" + ROOTS[0].child.id);
        System.out.println("observed=" + observed);
    }
}
```

Observations:

- `ROOTS` is a static field keeping `Holder` instances alive across many rounds; depending on the GC, those holders may be promoted to old regions.
- Each assignment `ROOTS[i].child = ...` mutates a **reference field**, involving the write-barrier mechanism.
- Overwriting references also helps illustrate the **SATB pre-barrier** when concurrent marking is active.
- `scratch` increases allocation rate, producing young collections observable in logs.
- The code **does not prove** that a specific barrier ran on every individual assignment. The compiler can optimize code, and object placement is a runtime detail.

### 8.2. Running with GC Logging

Linux/macOS:

```bash
# Use a supported JDK 24+. Check the version first:
java --version

# G1 with a heap small enough for multiple GCs to occur:
java -Xms64m -Xmx64m -XX:+UseG1GC \
  -Xlog:gc*=info \
  BarrierGraphDemo.java
```

Windows PowerShell:

```powershell
java --version
java -Xms64m -Xmx64m -XX:+UseG1GC -Xlog:gc*=info BarrierGraphDemo.java
```

**Sample output is illustrative** and does not promise a fixed GC count:

```text
[...][info][gc] Using G1
round=0, value=0
[...][info][gc,start] GC(...) Pause Young (Normal) (G1 Evacuation Pause)
...
last=...
observed=...
```

Look for **event types** such as `Pause Young`, `Pause Remark`, `Pause Cleanup`, and `Pause Young (Mixed)` **when present**; for a short workload, seeing no concurrent mark or mixed GC is completely normal.

### 8.3. Viewing More Remembered-Set / Refinement Detail

If your workload and JDK build emit more detail, try:

```bash
java -Xms64m -Xmx64m -XX:+UseG1GC \
  -Xlog:gc*=debug \
  BarrierGraphDemo.java
```

To filter tags precisely, check supported tags first:

```bash
java -Xlog:help
```

Modern HotSpot JDKs include tags such as **`gc`**, **`remset`**, **`refine`**, and **`phases`**. For example:

```bash
java -Xms64m -Xmx64m -XX:+UseG1GC \
  -Xlog:gc=info,gc+phases=debug,gc+remset=debug,gc+refine=debug \
  BarrierGraphDemo.java
```

**There is no guarantee** that every selector prints identical lines across all JDKs or workloads: tags control **which log categories are enabled**, not which GC phases the JVM is forced to execute. Run debug logging in test environments, as `gc*=debug` can produce heavy output and skew latency measurements.

### 8.4. What If “Dirty Card” Does Not Appear in the Log?

That **does not prove write barriers are inactive**. Card activity may have been filtered or aggregated, there may be no event matching that log level, or execution took a fast path not logged there. **Never treat unified GC logging as a per-assignment reference trace.**

## 9. Interpreting GC Phases Without Guessing

Useful phrases when reading G1 logs:

| Phase / log | What does it describe? | What it does NOT mean |
| --- | --- | --- |
| `Pause Young (G1 Evacuation Pause)` | Pause collecting young regions | Does not guarantee old → young references occurred in the sample |
| `Pause Young (Mixed)` | Pause that may include young and selected old regions | Not a Full GC scanning the entire heap |
| `Merge Heap Roots` | Merging/preparing reference information from outside the CSet | Not the time spent by Java code writing fields |
| `Scan Heap Roots` | Scanning candidate heap root sources/cards | Not proof that one card corresponds to one field |
| `Concurrent Mark` and `Remark` | Live-object marking process; SATB plays a role | Not the same function as the card table |
| `Pause Full (G1 Compaction Pause)` | Full GC when G1 cannot reclaim enough space normally or for another reason | Not a default side effect of JEP 475 |

**Oracle JDK 24–27 documentation** suggests investigating `Merge Heap Roots` and `Scan Heap Roots` when those two phases account for a large share of GC pause time. Those phases are affected by the volume of cards/entries to process; **a single log line cannot prove that one specific application field write is the sole cause**.

### 9.1. Mutator Overhead and Pause Time Do Not Overlap

Separate three cost categories:

1. **Mutator write-barrier overhead**: auxiliary code running on the application's reference-write path; can affect throughput/CPU.
2. **Concurrent refinement / metadata overhead**: processing dirty cards and updating tracking structures; competes for resources with the application.
3. **Pause-time scan overhead**: merging and scanning heap roots / candidate cards before or during evacuation; affects pause latency.

An optimization reducing mutator work can shift effort to refinement/GC. JEP 475 primarily changes **how the JIT compiles barriers**, not as a guarantee to reduce all three costs above.

## 10. Reasonable Tuning and Configuration Choices

### 10.1. Start from Defaults and Measure

For HotSpot G1 on current JDKs, prefer starting with:

```bash
java -XX:+UseG1GC -Xmx2g -XX:MaxGCPauseMillis=200 -jar app.jar
```

This is a **syntax example**, not an optimal configuration for every application. `MaxGCPauseMillis` is a **soft goal**, not a guaranteed SLA. Before tuning, record JDK version/vendor, heap size, CPU limit, allocation rate, throughput, p95/p99 latency, and per-phase GC times.

Oracle documentation recommends **starting with G1 defaults**, setting `-Xmx` and a pause goal if needed. Avoid locking young generation size with `-Xmn` as a default optimization: G1 resizes the young generation dynamically to meet pause targets.

### 10.2. When Scan Heap Roots / Merge Heap Roots Are High

If logs show these two phases take a large fraction of time, consider:

- **Reducing cross-region references at the data-design level** where sensible—for example, avoiding huge mutable object graphs spanning generations unnecessarily, without breaking correctness just to “dodge barriers.”
- **Evaluating `-XX:G1HeapRegionSize`**: larger regions can reduce some cross-region references, but also change heap layout, humongous-object thresholds, and evacuation work. Change only after measuring on a real workload.
- **Evaluating card size `-XX:GCCardSizeInBytes`** if your documentation/JVM build supports it and your problem truly requires it. Smaller cards can reduce redundant scanning **at the cost of extra metadata**. This is not a flag to apply broadly.
- **Measuring object lifetimes and promotions**; how the application allocates and retains data often outweighs JIT barrier expansion details.

Oracle suggests adjustments when Merge/Scan Heap Roots cost is very high, but **does not recommend wholesale GC flag tuning**. Without clear data, keep defaults.

### 10.3. Never “Disable Write Barriers” for Speed

**There is no standard Java API** allowing an application to turn off G1 write barriers at will. These checks are preconditions for GC correctness. Attempting to poke HotSpot internals or `Unsafe` to bypass barriers can corrupt data, crash the JVM, or cause irreproducible bugs.

At the application level, the right approach is **designing less mutable data structures where appropriate**, avoiding needless reference overwrites, and monitoring performance—**never interfering with GC invariants**.

## 11. Common Misconceptions

### “G1 only needs to remember old-to-young references”

Old → young is the classic generational GC case, but G1 collects by **region** and performs mixed collections. Thus tracking references **across regions** and **from outside the CSet into the CSet** is the fuller model. Do not describe the entire RSet solely in terms of one generation pair.

### “One dirty card equals one modified object”

**False.** A card is a byte range of the heap that can contain multiple fields/objects; it merely identifies an area to inspect.

### “Every region always has its own separate remembered set”

**No longer an accurate general description for modern JDKs.** JDK 26–27 documentation describes **RSets per group of regions**, whereas the per-region model appears in older articles and parts of Java 24 documentation. Focus on **the role** rather than assuming a fixed metadata layout.

### “Pre-write and post-write barriers do the same thing”

**False.** Pre-write serves SATB marking by caring about the **old** value; post-write serves cards/RSets by caring about **where the update occurred** and resulting references.

### “Using `volatile` replaces GC write barriers”

**False.** Java Memory Model synchronization and GC tracking are **two separate problems**. `volatile`/`synchronized` do not remove the GC's need to track heap references.

### “JEP 475 reduces all GC pauses by 20%”

**False.** JEP 475 moves barrier expansion later in the **C2 compilation pipeline**. Experimental figures relate to compilation overhead, not a guaranteed performance gain or pause reduction.

### “Applications must write code to update the card table”

**False.** `Owner.child = value` is ordinary Java. The JVM manages write barriers, the card table, remembered sets, and C2 optimizations. Do not call HotSpot internal packages to update them directly.

## 12. Thought Exercises, Verification Prompts, and Suggested Answers

### Exercise 1 — Identify the Reference Source

Region A holds an object `Owner` with a field pointing to an object in region B. B is in the CSet while A is outside the CSet. When evacuating B, what memory area does G1 need to know about?

**Hint:** the card/reference address in **A**, which is the source outside the CSet pointing into B; the remembered set identifies candidate locations to scan.

### Exercise 2 — Trace the Card Processing Path

Diagram the chain `reference store → post-write barrier → dirty card → refinement → RSet → evacuation scan`. State which steps happen synchronously with the write, which can happen later, and why a single RSet entry cannot be assumed exact for every assignment.

### Exercise 3 — Describe SATB

At the start of concurrent marking, `root → A → B` exists. The application then writes `A.next = null`. If B has not been marked yet, why is the pre-write barrier needed?

**Hint:** to record **the old reference B** so the logical snapshot is preserved and an object live at the start of marking is not missed.

### Exercise 4 — Evaluate JEP 475

Compare **early barrier expansion** with **late barrier expansion** in C2. Name one compilation-related metric and one GC-pause-related metric, and explain why they are not interchangeable.

### Exercise 5 — Read Version-Specific Documentation

An old slide states: “G1 guarantees every region has exactly one permanent RSet.” Compare Oracle JDK 24 and JDK 27 documentation to correct this statement.

**Hint:** newer documentation describes **remembered sets per group of regions**, while the invariant of tracking references from outside the CSet remains unchanged.

### Exercise 6 — Test the Workload

Run `BarrierGraphDemo.java` with G1 and GC logs. Explain why:

- Some runs show many `Pause Young` events but no `Pause Young (Mixed)`.
- Having no dirty-card log lines **does not prove** barriers do not exist.
- Phase durations change when holder count, heap size, and hardware change.

### Exercise 7 — Safe Tuning

GC logs show `Scan Heap Roots` is higher than expected. Which metrics would you measure before trying `-XX:G1HeapRegionSize` or changing card size? State at least one risk of changing region size.

**Hint:** measure phase times across many cycles, p95/p99 latency, memory footprint, allocation/promotion rates, CPU limits, and cross-region references; larger regions can alter the humongous-object threshold, CSet granularity, and evacuation times.

## 13. Official Documentation and Enduring References

- [OpenJDK — JEP 475: Late Barrier Expansion for G1](https://openjdk.org/jeps/475): rationale for moving barrier expansion from early to late in C2 JIT, Java 24.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms JEP 475 as a **performance/runtime** improvement, not a preview API.
- [Oracle JDK 24 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-g1-garbage-collector1.html): regions, collection set, remembered sets, SATB marking, and default card size.
- [Oracle JDK 27 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html): remembered sets **per group of regions** and their role during evacuation, avoiding assumptions from older layouts.
- [Oracle JDK 24 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-garbage-collector-tuning.html): interpreting `Merge Heap Roots` / `Scan Heap Roots` and tuning from logs.
- [Oracle JDK 27 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html): current tuning guidance on newer JDKs.
- [Inside Java — When should a compiler expand garbage collection barriers?](https://inside.java/2024/02/16/when-should-a-compiler-expand-gc-barriers/): intuition behind early/late expansion, compilation cost, and machine-code quality trade-offs.
- [Oracle — `java -Xlog` / Unified Logging](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): log selector syntax for analyzing G1 behavior in real runs.

**Summary:** **write barriers** preserve GC invariants when the application writes references. **Pre-write** helps preserve SATB information for old values; **post-write** supports card marking and tracking references outside the CSet. The **card table** marks where mutations occurred, while **remembered sets** identify source cards to scan during collection. **JEP 475 (Java 24)** optimizes **how C2 compiles barriers** without changing application developers' coding responsibilities. On modern JDKs, keep in mind that **RSets can be organized per group of regions** and performance must always be measured on real workloads.
