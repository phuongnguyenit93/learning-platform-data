# Parallel G1 Full GC: Marking Live Objects and Compacting Memory in Full GC (Java 10+)

## 1. Goals and Key Conclusions

When a Java application uses the **Garbage-First Garbage Collector (G1)**, most normal collections are **young GCs** or **mixed GCs** over subsets of *regions*, combined with a **concurrent marking** cycle to track live objects. However, when G1 cannot reclaim memory fast enough or encounters a severe situation, it may have to perform a **Full GC**: a collection of the entire heap, usually causing a significant **stop-the-world (STW)** pause.

Since **Java 10**, **JEP 307 — Parallel Full GC for G1** enables G1 to execute Full GC work as a **parallel mark–sweep–compact**, improving upon the earlier situation where many Full GC steps had to run on a single thread.

**Two concepts not to confuse:**

- **Parallel**: multiple **GC worker threads** work together while **application threads are paused** during Full GC.
- **Concurrent with the application**: GC performs part of its work **while application threads continue running** — describing certain other G1 stages, **not meaning Full GC stops being STW**.

**Remember:** G1 Full GC on current HotSpot is still an **expensive fallback mechanism**, even after parallelization. A good operational goal is to **avoid frequent repeated Full GCs**, not to force Full GC repeatedly to "clean the heap."

### Four Core Phases to Understand

~~~text
[1] Mark live objects
    Find objects still reachable from GC roots
          |
          v
[2] Prepare for compaction
    Determine target regions/addresses, plan compaction of live objects
          |
          v
[3] Adjust pointers
    Update references to new addresses according to the plan
          |
          v
[4] Compact heap
    Move/compact live data, freeing empty space
          |
          v
    Restore/update VM structures and resume the application
~~~

These are the **four main phases** of the G1 Full GC algorithm that learners need to understand. On modern JDKs, logs may also print an additional internal phase such as **`Phase 5: Reset Metadata`**; **do not hardcode the assumption that every JDK version only outputs four log lines**.

## 2. Background: G1 Divides the Heap into Regions

G1 manages the Java heap using contiguous areas called **heap regions**. Regions can belong to groups:

- **Eden**: where normal object allocation usually begins.
- **Survivor**: stores objects surviving a few young GCs.
- **Old**: stores longer-lived objects.
- **Humongous**: very large objects occupying one or more regions under G1 rules.
- **Free**: unused or reclaimed regions.

G1 mostly cleans **by region**, rather than scanning/compacting the entire heap every time. During young/mixed GC, G1 picks a **collection set** and normally **evacuates** live objects from source regions into new destination regions. Once a region is evacuated successfully, the source region can be freed.

**Full GC differs in scope and cost**: it is a fallback collection path across the **whole heap**, performing marking and compaction to reclaim free regions when the normal incremental process cannot resolve memory pressure.

### Why Does Full GC Happen?

Several common cause groups:

1. **Allocation pressure**: the application creates objects or promotes objects into the old generation faster than G1 can reclaim them.
2. **Evacuation failure**: lack of suitable destination space to copy live objects when a collection set is processed.
3. **Concurrent marking finishes too late**: fails to identify/reclaim enough old regions before the application needs more memory.
4. **Humongous allocation and fragmentation**: large objects need contiguous regions, leaving the heap with free total bytes but without a suitable layout.
5. **Explicit Full GC request from the application or a tool**, such as `System.gc()` in a HotSpot configuration that honors that request.

In practice, **read GC logs to confirm the cause**. Not every Full GC comes from `OutOfMemoryError`; and `OutOfMemoryError` does not necessarily mean a useful Full GC just completed.

### Is G1 Always the Default Collector?

On modern JDKs, G1 is often the default choice, but **do not rely on that implicitly** when studying a G1 feature. You can select it explicitly:

~~~bash
java -XX:+UseG1GC -version
~~~

This is also helpful in containers or differently configured machines. Check the `Using G1` log or JVM info when confirming which collector is actually selected.

## 3. What Does "Live Object" Mean?

A **live object** in the GC context is an object considered **still reachable** under the JVM's reachability and reference-processing rules, or needing to be kept per collector rules.

A common way to visualize this:

~~~text
GC roots
  |
  +--> A --> B --> C
  |          |
  |          +--> D
  |
  +--> E

X --> Y    (no path from GC roots)
~~~

- `A`, `B`, `C`, `D`, `E`: reachable from the GC roots set in the diagram; these objects must be kept.
- `X`, `Y`: not reachable from roots via **strong references** in the example; they are candidates for reclamation after GC evaluates the relevant rules.
- A **reference cycle** between objects, such as `X → Y → X`, **does not keep them alive on its own** if there is no valid path from roots.

Java GC does not merely use "reference counting." An object graph containing a cycle that is no longer reachable can still be collected.

### Where Do GC Roots Come From?

Depending on HotSpot and execution conditions, root types include or relate to:

- References in **stack frames / local variables** of Java threads while still considered live/in use.
- **Static references** belonging to active classes in class loaders.
- **JNI/global handles**, certain VM handles, and other root structures managed by the JVM.
- References that must be kept by threads or VM internals.

Do not assume **every local variable written in source code** is necessarily a root until the end of its lexical scope: the JIT can analyze **liveness** and recognize an object is no longer needed before the variable exits scope. When you need to guarantee an object remains strongly reachable up to a specific point in a program, Java provides `Reference.reachabilityFence(object)`.

### `static` and Reachability

~~~java
static final java.util.Map<String, Object> CACHE =
        new java.util.concurrent.ConcurrentHashMap<>();
~~~

If an application holds millions of objects through a static cache, those objects can remain reachable; Full GC **does not automatically delete them** just because "a Full GC ran."

**GC does not understand business value:** an object in a cache may be "expired" from the application's standpoint, but if still held by strong references, the JVM has no reason to infer it can be reclaimed. The application must manage eviction, TTL, or reference removal per cache policy.

## 4. Phase 1 — `Mark live objects`

**Marking** identifies objects still considered live by traversing **reference paths** starting from GC roots.

Conceptually:

1. Gather/organize the roots to scan during a Full GC phase.
2. Follow references from roots to objects.
3. Record encountered objects as reachable, avoiding infinite loops on cyclic graphs.
4. Continue traversing references inside marked objects.
5. Cooperate with `SoftReference`, `WeakReference`, `PhantomReference` processing and related VM structures per the appropriate rules.
6. Produce **liveness** information so later phases decide which objects must stay and can move.

**Do not think of "mark" as calling a Java `mark()` method on each business object.** This is internal collector work; Java programs cannot arrange or set physical memory locations for objects themselves.

### Why Can It Run in Parallel?

JEP 307 allows multiple GC workers to cooperate in scanning roots/object graphs and marking appropriate portions. Work can be divided by objects, regions, tasks, or HotSpot's internal load-distribution mechanisms.

The benefit is leveraging multiple CPUs to process a heap with many live objects faster than a single worker, depending on actual parallelism and load balancing.

**However, parallel does not mean all work splits perfectly evenly.** Synchronization stages, contention, memory bandwidth pressure, and sequential parts still affect total application pause time.

### Full GC's Mark Differs from Normal `concurrent marking`

| Aspect | G1 Concurrent Marking | Phase 1 of G1 Full GC |
| --- | --- | --- |
| Context | Normal collection cycle, preparing old-region candidates | Fallback Full GC path |
| Application threads | Periods where they keep running concurrently with GC | Stopped during Full GC STW |
| Scope | Tracking liveness for the G1 cycle, multi-step | Determining live set for Full GC |
| After marking | Remark/Cleanup, then typically young/mixed collections | Prepare compaction, adjust pointers, compact |
| Key property to remember | **Mostly concurrent** | **Parallel stop-the-world** |

**Do not conflate the two algorithms** just because both contain the word "marking." Full GC's marking phase follows a different sequence of operations than Concurrent Start → Concurrent Mark → Remark → Cleanup in G1's normal cycle.

## 5. Phase 2 — `Prepare compaction`

Once live objects are known, G1 prepares the **compaction plan**.

Suppose a heap region is represented simply:

~~~text
Before Full GC (illustrative model):

| live A | garbage X | live B | garbage Y | live C | free space |

After compaction (conceptual):

| live A | live B | live C |       larger free space         |
~~~

This is a **conceptual diagram**, not a byte-exact description or a claim that G1 must compact every region in a fixed order.

The preparation phase typically needs to:

- Identify which **regions and live objects** fall within the compaction scope.
- Determine **starting points and destination areas (*compaction points/destinations*)**.
- Compute **expected destination addresses** for objects eligible to move.
- Prepare **forwarding information** so pointer-adjustment phases know the new destinations.
- Distribute preparation work among GC workers as supported by the implementation.
- Handle special cases where needed to avoid running out of memory or ensure safe movement.

### Does Compaction Allocate a New Heap?

**Not necessarily.** Oracle documentation calls G1 Full GC **in-place full heap compaction**: the collector can compact within the existing heap structure according to its rules. This differs from the normal **evacuation** path where G1 copies live objects between selected regions.

Full GC does not "create more RAM" in the sense of unlimited allocation: it primarily **reclaims space occupied by dead objects and/or reduces fragmentation**, enabling subsequent allocations.

### Must Every Object Move?

No. An object may **already be in a suitable position**, a region might not be chosen for compaction under certain conditions, and constraints like **pinned objects/humongous objects** may require special handling. On newer HotSpot builds, optimizations can skip adjust/compact steps when there are no compaction targets.

Do not write "Full GC must move all live objects" as a Java rule.

## 6. Phase 3 — `Adjust pointers`

If objects are compacted to **new addresses**, references pointing to them must be updated to **preserve the program's object graph relationships**.

Example:

~~~text
Before:
root --> A @1000
          |
          +--> B @5000

Expected after compaction:
A @1000 or new location
B @2000

Reference A.next must update
to still point to the right B.
~~~

Here the numbers `1000`, `5000`, `2000` are **illustrative numbers only**, not addresses you can obtain directly in standard Java.

The `Adjust pointers` phase uses the computed new-location info to fix **reference fields**, roots, handles, and other reference structures required by the algorithm.

**Crucial point:** the application still sees the exact same **semantic object graph**, even when the collector moves physical data:

~~~java
Node tail = head.next.next;

System.gc();

System.out.println(head.next.next == tail); // true in the demo
~~~

The lines above illustrate a scenario with strongly reachable objects. Do not infer that `==` between two references in the same JVM means the objects **did not move**: the collector ensures logical Java references still point to the corresponding objects.

### Why Not Just Move Objects and Fix References Later?

If an object is moved without adjusting related references, a reference could point to the old location — which would be **invalid**. Target calculation/pointer adjustment coordinate with compaction via HotSpot mechanisms to maintain correctness.

**Do not write Java code to manually change reference addresses.** The JVM is responsible for updates at the GC level; programs only work through valid object references.

## 7. Phase 4 — `Compact heap`

After having live-object info and prepared pointers, G1 performs **compaction of eligible objects** to consolidate free memory regions.

~~~text
Initially (simplified):
[Live][Dead][Live][Dead][Live][Dead]

After compaction:
[Live][Live][Live][          Free          ]
~~~

Spaces occupied by dead objects can be reclaimed, while live objects preserve their **logical state**.

### What Does Compaction Help With?

- **Reduces internal/inter-region fragmentation** under memory pressure.
- **Reclaims space** occupied by unreachable objects.
- **Creates better contiguous free segments/regions** for future allocations.
- **Stabilizes allocation capability** if enough heap room remains afterward.

There is **no guarantee** Full GC always frees enough memory. If most of the heap still holds live objects or humongous-allocation constraints remain, Full GC can take a long time while reclaiming little. When allocation still fails despite GC attempts, the application can still hit `OutOfMemoryError`.

### Compaction Preserves Java Identity

Within a JVM, an object has its **identity**. GC can move physical bytes yet Java references retain the same semantics:

~~~java
int stableHash = System.identityHashCode(head);

// GC and object movement may occur.
System.gc();

boolean same = stableHash == System.identityHashCode(head);
~~~

**Very important point:** `System.identityHashCode` is **not a memory address**. Its staying unchanged **does not prove the object did not move**. It only checks an identity hash property maintained by the JVM for the live object.

If you want to observe physical movement, you must use appropriate VM diagnostic tools and understand their risks; do not use `identityHashCode` as a heap-address meter.

## 8. Internal Post-Compaction Phases in Newer HotSpot

JEP 307 docs and many foundational explanations describe **four main steps**:

1. Mark live objects.
2. Prepare for compaction.
3. Adjust pointers.
4. Compact heap.

However, **a tested JDK 24 log** also outputs:

~~~text
Phase 5: Reset Metadata
~~~

Current HotSpot code paths can conditionally run steps like adjust/compact when no regions need compacting, and perform additional metadata cleanup/reset. These are **implementation details subject to change**.

Therefore:

- Learn the **four core phases** to understand JEP 307's mechanism.
- In operations, **read the actual phases from the GC log** of the running JDK.
- Do not write a log parser that only accepts four phases and treats a fifth phase as an error.
- Do not unconditionally assign phase names from another GC algorithm, like Serial GC or Parallel GC, to G1 Full GC.

## 9. Is Parallel Full GC Concurrent with the Application?

**No.** This is the most important distinction in "parallel G1 Full GC."

~~~text
Time -->

Application threads: [RUN] [STW--------------------] [RUN]
GC workers       :          [MARK][PLAN][FIX][MOVE]
                                  working in parallel
~~~

During the **STW** part, Java application threads must pause, even though multiple GC workers operate simultaneously. Increasing GC workers can shorten parallel processing time when CPU and memory bandwidth allow, but **does not turn the pause into 0 ms**.

### `-XX:ParallelGCThreads`

The number of workers G1 uses for parallel GC work is **capped/controlled** by the option:

~~~bash
-XX:ParallelGCThreads=2
~~~

This option **does not only affect Full GC**; it can also affect other GC pauses. Actual workers used can be adjusted by HotSpot depending on heap size, CPU count, and situation.

**Current recommendation:** start with **default G1 ergonomics**. Only change `ParallelGCThreads` if measurements show a clear reason; setting workers too high can cause contention or slow down the application on CPU-constrained systems.

### How Does `-XX:ConcGCThreads` Differ?

- `ParallelGCThreads` relates to **parallel** GC phases, especially STW ones.
- `ConcGCThreads` relates to threads working **concurrently** with the application, such as the concurrent marking cycle.
- Tuning `ConcGCThreads` is not a direct mechanism to make **Phase 1 of Full GC** concurrent or "enable multithreaded Full GC."

Rely on GC logs and documentation for the collector in use, rather than guessing from a flag's name about an entirely different phase.

## 10. Complete Java Example: Surviving Graph and Real Full GC

The file **`G1FullGcMarkCompactDemo.java`** below deliberately creates **a reachable object graph** and **a set of temporary byte arrays**. After dropping the reference to the temporary set, the program **requests** GC to observe the logs. This is a **lab exercise**, not a code pattern for repeatedly calling `System.gc()` in production services.

~~~java
import java.lang.ref.Reference;
import java.util.ArrayList;
import java.util.List;

public final class G1FullGcMarkCompactDemo {

    static final class Node {
        final int value;
        Node next;
        final byte[] payload = new byte[1024];

        Node(int value) {
            this.value = value;
        }
    }

    private static int total(Node n) {
        int sum = 0;

        while (n != null) {
            sum += n.value;
            n = n.next;
        }
        return sum;
    }

    public static void main(String[] args) {
        // Graph held by strong references via head/tail.
        Node head = new Node(10);
        head.next = new Node(20);
        head.next.next = new Node(30);
        Node tail = head.next.next;

        int identityBefore = System.identityHashCode(head);

        // Create temporary data eligible for collection when no longer used.
        List<byte[]> temporary = new ArrayList<>();

        for (int i = 0; i < 12000; i++) {
            temporary.add(new byte[1024]);
        }

        System.out.println(
                "temporaryAllocated=" + temporary.size());

        // Drop the strong reference to the temporary set.
        temporary = null;

        System.out.println(
                "graphSumBefore=" + total(head));

        // Only a GC request: JVM options can affect behavior.
        System.gc();

        System.out.println(
                "graphSumAfter=" + total(head));

        System.out.println(
                "tailStillReachable=" + (head.next.next == tail));

        System.out.println(
                "identityPreserved="
                + (identityBefore == System.identityHashCode(head)));

        // Keep necessary references alive until the end of the test.
        Reference.reachabilityFence(head);
        Reference.reachabilityFence(tail);
    }
}
~~~

### Running on JDK 17+

Compile:

~~~bash
javac G1FullGcMarkCompactDemo.java
~~~

To request Full GC and print phases on HotSpot G1, run:

~~~bash
java -XX:+UseG1GC -XX:-ExplicitGCInvokesConcurrent \
  -Xms64m -Xmx64m -XX:ParallelGCThreads=2 \
  -Xlog:gc=info,gc+phases=info \
  G1FullGcMarkCompactDemo
~~~

The `\` at the end of lines is line continuation in **bash/zsh**. On **PowerShell**, put it on one line:

~~~text
java -XX:+UseG1GC -XX:-ExplicitGCInvokesConcurrent -Xms64m -Xmx64m -XX:ParallelGCThreads=2 -Xlog:gc=info,gc+phases=info G1FullGcMarkCompactDemo
~~~

**These options are for the test exercise only**:

- `-XX:+UseG1GC`: explicitly select G1.
- `-XX:-ExplicitGCInvokesConcurrent`: do not convert explicit GC requests into a concurrent collection.
- `-Xms64m -Xmx64m`: select a small fixed heap for the lab.
- `-XX:ParallelGCThreads=2`: cap parallelism for observation purposes.
- `-Xlog:gc=info,gc+phases=info`: print GC events and phase timings.

**Java SE does not mandate that `System.gc()` must execute a Full GC.** Settings like `-XX:+DisableExplicitGC` can cause the request to be ignored, or other collectors handle it differently. In the lab tested on **HotSpot JDK 24**, the command above actually produced a **G1 Full GC**.

### Program `stdout` (Excluding GC Logs)

~~~text
temporaryAllocated=12000
graphSumBefore=60
graphSumAfter=60
tailStillReachable=true
identityPreserved=true
~~~

**Directly verified on JDK 24**: the five lines from the program match the above. GC log lines interleave by time and are **not part of fixed stdout** to copy verbatim.

### Observed G1 Full GC Log Sample

~~~text
[info][gc] Using G1
GC(0) Phase 1: Mark live objects ...
GC(0) Phase 2: Prepare compaction ...
GC(0) Phase 3: Adjust pointers ...
GC(0) Phase 4: Compact heap ...
GC(0) Phase 5: Reset Metadata ...
GC(0) Pause Full (System.gc()) 14M->1M(64M) ...
~~~

The ellipses `...` replace **timestamps, log levels, individual phase timings, and total pause**, not verbatim stdout. In that specific test run, phases appeared in order and heap reported `14M->1M(64M)`. **MB numbers and timings can vary by JDK/GC ergonomics/run**, so do not put them in mandatory assertions.

### What Does This Test Prove?

- The `head → next → next` graph remained reachable: the sum of values is still `60`.
- `tailStillReachable=true`: Java references stayed consistent after GC.
- `identityPreserved=true`: the identity hash of `head` was preserved; **this does not claim physical address remained unchanged**.
- `temporary` was no longer strongly referenced by the application after assigning `null`, becoming eligible for collection per actual liveness.
- Logs prove **Full GC** and **marking/compaction phases** occurred in the test configuration.

**This test does not prove specific before/after addresses**, does not guarantee every temporary array is reclaimed instantaneously, and does not prove parallel speedup over serial. Evaluating parallel benefits requires controlled benchmarks.

## 11. "Marking" Is Not "Immediate Deletion"

An object becoming unreachable via strong references does not mean **right at the `null` assignment line** it is deleted instantaneously. The JVM can collect it **when GC actually runs** according to policy and memory conditions.

~~~java
Object temporary = new Object();
temporary = null;
~~~

The line `temporary = null` **does not directly invoke GC**, does not request heap compaction, and does not cause an object to move at that moment. It only changes a reference in the program.

### Weak/Soft/Phantom References

`WeakReference` and special reference types have their own collection/notification rules. Do not oversimplify as:

~~~text
Object has no strong reference => weak.get() is definitely null immediately
~~~

In reality it depends on whether GC has run, reference processing timing, and the guarantees of that reference type.

For a demo with `WeakReference`, printing `weak.get() == null` after a `System.gc()` call does not always yield **guaranteed stdout across all JDKs and configurations**. That is why this lesson's main program only prints stable properties of the reachable graph and leaves GC logs as proof of collection.

### Is Garbage "Objects No Longer Used by Business Logic"?

Not necessarily. GC only knows **reachability and reference rules**. If an object is expired from a business perspective yet remains held by a `static Map` or an unregistered listener, it can stay alive. This is a form of **application memory retention/leak** that Full GC cannot fix on its own.

## 12. Cyclic Graphs Are Still Collected

Consider:

~~~java
final class Node {
    Node next;
}

Node a = new Node();
Node b = new Node();

a.next = b;
b.next = a;

a = null;
b = null;
~~~

Once there is no path from GC roots to the pair of objects in the example, the entire cycle can be deemed unreachable. Reachability-based marking **is not reference counting**; it can determine neither belongs to the live set.

**Do not infer:** "two objects point to each other so GC cannot collect them." Modern tracing GCs are designed to handle reference cycles.

This is an **illustrative code snippet** meant inside a method, with no `main`; do not expect stdout if run standalone.

## 13. Do Not Confuse Compaction with Evacuation in Young/Mixed GC

G1 performs two styles of object movement that learners easily mix up.

### Young/Mixed Collection

- G1 picks a **collection set** of young regions and sometimes old regions.
- During **evacuation**, live objects are normally **copied to destination regions**.
- After succeeding, source regions are freed.
- Collections typically process **a portion of the heap**, aiming to spread work across multiple shorter pauses.

### Full GC

- **Whole-heap path**, operating when normal channels cannot reclaim enough or when Full GC is requested.
- Executes the **mark → prepare → adjust → compact** phases.
- Per Oracle's description, this is **in-place stop-the-world full heap compaction**.
- Even though parallel, it can run long and violate G1's pause-time target.

| Criterion | Young/Mixed GC | G1 Full GC |
| --- | --- | --- |
| Frequency | G1's normal path | Fallback, should be minimized |
| Scope | Collection set chosen from heap regions | Whole heap |
| Primary reclamation method | Evacuate live objects from source regions | Mark live objects and compaction |
| Pause goal | Spread work to stay near target | Can be a long pause |
| Parallel | Yes | Yes since Java 10 |
| Concurrent with application threads during collection pause? | No in the STW part | No during Full GC STW |

**Note:** G1 is a "mostly concurrent" collector, which does not mean **every operation always runs concurrently**. This is why you must use **phase names in logs** rather than guessing from the collector's name.

## 14. When Can Compaction Not Solve the Problem?

### Live Set Too Large

If a 1 GB heap holds over 950 MB of genuinely live data, Full GC cannot turn that live data into garbage. It can consume significant CPU/latency while reclaiming very little.

### Humongous Allocations and Fragmentation

G1 has special handling for very large objects, which can span multiple regions. A reachable humongous object can restrict region layout and create pressure finding contiguous space. This can lead to **Full GC or `OutOfMemoryError`** even when overall "free" bytes have not reached 0.

### Unintentionally Retained Objects

For example, unbounded caches, listener leaks, or un-drained queues keep objects reachable. Full GC does not know those entries are "no longer useful" to business logic.

### Heap Configured Too Small

When `-Xmx` is insufficient for the peak live set, GC must run too often. Adding parallelism can shave part of each Full GC pause, yet **cannot compensate for not having enough memory to hold live data**.

## 15. Reading GC Logs to Spot Full GC and Its Phases

On current HotSpot, the unified logging mechanism **`-Xlog`** is the right choice for observation.

### Basic Logs

~~~bash
java -XX:+UseG1GC -Xlog:gc=info -jar app.jar
~~~

If Full GC occurs, you may see a line like:

~~~text
GC(123) Pause Full (G1 Compaction Pause) ...
~~~

Or when triggered another way, the log may say:

~~~text
GC(0) Pause Full (System.gc()) ...
~~~

**The cause name depends on the actual event**. Do not write a parser that only scans for `G1 Compaction Pause` and misses Full GCs with other causes.

### Phase Logs

~~~bash
java -XX:+UseG1GC -Xlog:gc=info,gc+phases=info -jar app.jar
~~~

Or more detail to find bottlenecks:

~~~bash
java -XX:+UseG1GC '-Xlog:gc*=debug' -jar app.jar
~~~

Quotes in the second example prevent the shell from expanding `*` in some environments. If writing `-Xlog` to a file, use rotation so logs do not grow unboundedly.

**Lines worth looking for:**

- `Pause Full`: Full GC event.
- `Phase 1: Mark live objects`: marking work.
- `Phase 2: Prepare compaction` or close equivalent: computing compaction work.
- `Phase 3: Adjust pointers`: adjusting references.
- `Phase 4: Compact heap`: performing compaction.
- Additional VM phases, e.g., `Phase 5: Reset Metadata` on the tested JDK 24.
- `usedBefore->usedAfter(capacity)`: heap used before/after plus logged capacity, **not meaning OS RSS memory drops immediately**.

### Assessing GC Pressure

A log:

~~~text
Pause Full ... 510M->500M(512M) ...
~~~

illustrates a case of **very little reclaimed** despite a nearly full heap. Examine live set, caches, allocation rate, humongous regions, and heap configuration. **Do not** just increase `ParallelGCThreads` expecting all problems to vanish.

These are **simulated numbers** for practicing log format reading, not benchmark results or actual measurements of this lesson.

## 16. Performance Tuning: Prioritize Avoiding Full GC

According to **Oracle Java SE 26 G1 GC Tuning**, G1 defaults are already balanced for many applications. When encountering long or frequent Full GCs, investigate with evidence in a sensible order:

1. **Check Full GC frequency and cause** via GC logs.
2. **Observe heap occupancy and reclaimed memory** before/after each pause.
3. **Check allocation rate**, promotion to old generation, and count of humongous objects.
4. **Inspect application memory retention**: caches, unbounded collections, session leaks, queues...
5. **Check heap sizing**: is `-Xmx` large enough for the live set and allocation bursts?
6. **Check concurrent marking progress**: does it finish soon enough for G1 to select old regions to reclaim?
7. **Inspect evacuation failure causes** and ability to find destination regions.
8. **Measure in a representative environment**, before/after each change.

### Optimize to Match the Cause, Do Not Chase Flags

| Symptom | Investigation Direction |
| --- | --- |
| Full GC after evacuation failure | Heap headroom, allocation pressure, promotion, fragmentation |
| Full GC after slow concurrent marking | Marking progress, old occupancy, IHOP config and concurrent workers with metrics |
| Many humongous objects | Object size, G1 regions, allocation/object-lifetime mechanics |
| Full GC reclaims very little | Large live set, object retention, heap dump per diagnostic workflow |
| Full GC due to `System.gc()` | Find code/library/tool calling explicit GC; evaluate removing or configuring differently |
| Very long pauses but few Full GCs | Check phase timing, CPU quota, large heap, and actual workers used |

**Do not use `System.gc()` as "periodic memory optimization"** in production. It only requests GC; timing, strategy, and effectiveness still depend on JVM/config and can induce unnecessary STW pauses.

### Does `-XX:MaxGCPauseMillis` Bound Full GC?

Not as a hard deadline. G1 has a **pause-time goal** to tune normal operations, yet **is not a real-time collector** and **Full GC can exceed the goal by far**. A Full GC pressured by a large live set can still be very long even with a low pause goal.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Parallel Full GC means the application runs concurrently with GC." | **GC workers** run in parallel; the application is still **STW** during Full GC. |
| "Full GC is the normal concurrent marking cycle." | No. Full GC marking is a phase of the whole-heap collection path. |
| "Dead objects are deleted right when the reference is set to null." | Setting null only changes the reference; GC reclaims when it runs. |
| "GC uses reference counting so it cannot handle cycles." | Tracing GC determines reachability; unreachable cycles can be reclaimed. |
| "Full GC always moves all live objects." | Some objects/regions do not need to or cannot move under certain conditions. |
| "`identityHashCode` changes if an object is compacted." | Identity hash is preserved; it is not a physical address. |
| "Full GC speeds up Java because a cleaner heap is better." | Full GC is expensive STW; avoid it if unnecessary. |
| "Adding more GC workers shortens every pause linearly." | Sequential parts, CPU quota, contention, bandwidth, and heap size remain. |
| "`ParallelGCThreads` is the number of concurrent marking threads." | It controls parallel work; concurrent marking relates to `ConcGCThreads`. |
| "G1 only got Full GC in Java 10." | G1 had Full GC earlier; Java 10 **parallelized** the Full GC path. |
| "Modern JDKs always log exactly 4 phases." | Logs can include additional internal phases, such as Reset Metadata. |
| "Full GC always frees most of the heap." | If the live set is large, it may free very little and then hit OOME. |
| "RSS drops right when heap used drops." | Java heap used does not mean RSS/committed memory is immediately returned to the OS. |
| "A `Pause Full` log is only caused by memory leaks." | Can be caused by lack of headroom, humongous fragmentation, explicit GC, or other causes. |
| "Setting a small `-XX:MaxGCPauseMillis` blocks long Full GCs." | It is a goal, with no hard deadline for Full GC. |
| "Seeing a Full GC log confirms a specific object moved address." | Phase logs prove collector activity, not object addresses in standard Java. |

## 18. Self-Check Exercises

### Q1 — Distinguishing Collection Types

**Question:** G1 runs concurrent marking and then young/mixed GC. Is this automatically a Full GC?

**Answer:** No. That is part of G1's normal cycle. Full GC is the whole-heap fallback path with STW compaction.

### Q2 — Parallel vs. Concurrent

**Question:** Since Java 10, what does G1 Full GC being "parallel" mean?

**Answer:** Multiple GC worker threads can perform Full GC tasks in parallel to reduce worst-case pauses, but Java application threads remain paused during STW Full GC.

### Q3 — Marking

**Question:** Are two objects pointing to each other, yet unreachable from GC roots, considered live just because they form a cycle?

**Answer:** No. Tracing algorithms evaluate reachability, not merely reference counts.

### Q4 — Prepare Compaction

**Question:** What information does the preparation phase need after marking?

**Answer:** The set of live objects/relevant regions, destination locations, and forwarding/compaction info so pointer-adjustment and object-moving phases execute safely.

### Q5 — Adjust Pointers

**Question:** Why does the JVM need to fix references when objects move?

**Answer:** So roots and reference fields inside objects still point to the right logical object after it gets a new memory location.

### Q6 — Compact Heap

**Question:** Does compaction guarantee deleting every object the application no longer wants to use?

**Answer:** No. Objects still held via strong references are live by reachability, even if business logic no longer uses them; unintended retention must be removed.

### Q7 — `identityHashCode`

**Question:** After GC, does `identityHashCode` staying the same prove an object did not physically move?

**Answer:** No. `System.identityHashCode` is not a memory address; the JVM preserves identity even though objects may move.

### Q8 — GC Log

**Question:** How does `Pause Full (System.gc())` differ from `Pause Full (G1 Compaction Pause)`?

**Answer:** Both can belong to a G1 Full GC, but **different causes are recorded**. Investigation requires checking the log context rather than searching for a single cause string.

### Q9 — Phase Count

**Question:** If JDK 24 logs show `Phase 5: Reset Metadata`, does that invalidate the 4-phase mark–compact model?

**Answer:** No. The four phases are the core steps; modern runtimes can also log additional metadata cleanup work.

### Q10 — Low Reclamation

**Question:** What does heap `510M->500M(512M)` after Full GC tell you?

**Answer:** The heap is very full and reclaimed little; there may be a large live set or retention. Investigate allocation, roots, caches, and heap sizing; raising GC workers will not turn objects into garbage.

### Q11 — Demo Code

**Question:** In `G1FullGcMarkCompactDemo`, why is `graphSumAfter=60` even though Full GC can compact objects?

**Answer:** `head` and `tail` are kept reachable; GC can change physical locations while preserving references and logical data.

### Q12 — Production Tuning

**Question:** Should you call `System.gc()` every few seconds to keep a service "garbage-free"?

**Answer:** No. It can cause unnecessary STW pauses and degrade performance. Let GC run automatically, measure with logs, and address memory-pressure causes.

## 19. Checklist When Analyzing a Real G1 Full GC

1. **Confirm collector**: do logs show `Using G1` or `-XX:+UseG1GC` configured?
2. **Confirm event**: is there `Pause Full` or only Young/Mixed GC?
3. **Identify cause**: `System.gc()`, allocation pressure, evacuation failure, humongous allocation...
4. **Read Phase 1**: how long did marking live objects take?
5. **Read Phase 2**: how long did preparing compaction take?
6. **Read Phases 3 and 4**: how much did pointer adjustment and actual compaction take?
7. **Read additional internal phases**: do not ignore reset/cleanup on newer JDKs.
8. **Read before/after heap**: did Full GC reclaim significantly or very little?
9. **Check frequency**: are Full GCs repeating closely together?
10. **Find application causes**: caches, live set, allocation rate, allocation bursts, humongous objects.
11. **Compare against pause goal**: did total STW violate latency/SLOs?
12. **Evaluate solutions**: reduce retention, increase heap/headroom where sensible, reduce fragmentation, or tune GC with metrics.
13. **Re-measure** with the same workload and environment; avoid concluding from a single run.

## 20. Summary and Official References

- **JEP 307 (Java 10)** improved **G1 Full GC** by **parallelizing mark–sweep–compact**; the mechanism still applies in modern HotSpot.
- **Marking** identifies reachable/live objects from roots per GC rules, not checking whether they are "done in business logic."
- **Prepare compaction** determines plan/destination locations; **adjust pointers** preserves the object graph; **compact heap** reclaims free space and reduces fragmentation.
- **Full GC is still STW** even though GC workers operate in parallel. Do not confuse Full GC marking with G1 concurrent marking of the normal cycle.
- **Not every live object must move**; preserved identity/references do not prove physical addresses stayed unchanged.
- **Newer JDKs may log extra phases like `Reset Metadata`**, so follow actual GC logs instead of hardcoding four phases in parsers.
- **Prioritize avoiding frequent Full GCs** by inspecting allocation rate, live-set retention, humongous objects, heap sizing, and concurrent marking completion time.
- **Use `System.gc()` only in controlled lab exercises**; in production rely on GC ergonomics, logging, and measurements.

### Current Official Documentation

1. [OpenJDK — JEP 307: Parallel Full GC for G1](https://openjdk.org/jeps/307) — rationale and scope of Full GC parallelization since Java 10.
2. [Oracle Java SE 26 — Garbage-First Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html) — G1 generations/regions, marking, evacuation, Full GC, and STW traits.
3. [Oracle Java SE 26 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector-tuning.html) — `Pause Full` logs, Full GC causes, and practical diagnostic guidance.
4. [Oracle Java SE 26 — java launcher / `-Xlog` options](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — unified logging, GC tuning flags, and diagnostic command lines.
5. [OpenJDK — JEP 423: Region Pinning for G1](https://openjdk.org/jeps/423) — an example of special restrictions on moving objects/regions.
6. [Inside Java — Garbage Collection updates in JDK 26](https://inside.java/2026/02/28/jdk26-gc-changes/) — modern GC changes, avoiding reliance on deprecated options.
