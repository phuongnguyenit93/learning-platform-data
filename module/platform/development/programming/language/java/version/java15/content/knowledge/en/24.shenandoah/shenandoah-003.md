# Read Barriers, Write Barriers, and Execution Overhead in Shenandoah GC (Java 15+)

## 1. Why does Shenandoah need barriers?

**Shenandoah** is a garbage collector aimed at **low application pause latency (low-pause GC)**. Its key distinction is performing substantial **marking, evacuation (object relocation), and reference updating** concurrently with running Java threads (*concurrent with mutators*). Shenandoah was promoted to a production feature in **Java 15** via **JEP 379**, and continues to evolve in modern JDKs.

Concurrent GC provides a benefit: avoiding placing all collection/relocation work inside a long **stop-the-world (STW)** pause. At the same time, it introduces a challenge:

- A Java thread **reads a reference** at the exact moment GC is moving that object.
- A Java thread **overwrites a reference** at the exact moment GC is marking live objects.
- In a **generational** collector, an old object may start **pointing to a young object** while GC tracks cross-generational memory regions.

Without coordination, GC could miss live objects or the application could access an incorrect version/reference while an object is being relocated.

Here, a **barrier** is an **additional piece of logic attached to reference-access operations**, used by the JVM/compiler/runtime to maintain collector invariants. It is **not** a `java.util.concurrent.CyclicBarrier` object, **not** a Java statement developers call manually, and **not synonymous** with a Java Memory Model memory fence.

Three types to remember:

| Mechanism | Usually attached to which operation? | Goal |
| --- | --- | --- |
| **Load-reference barrier (LRB)** — read/load barrier | **Reading an object reference** | Resolves a reference to an object that has been or is being moved during concurrent evacuation |
| **SATB pre-write barrier** | **Before overwriting an object reference** | Preserves information about the old reference so concurrent marking does not miss objects per the snapshot |
| **Card-marking post-write barrier** — in **generational Shenandoah** | **After writing a relevant object reference** | Tracks **old → young** links so young collections do not miss young objects |

Beyond these three, the actual implementation has specialized handling for `CAS`, bulk copy/arraycopy, clone, and Java reference objects. **Which barriers are active and how they are optimized depend on the GC mode, GC phase, JIT, CPU architecture, and JDK release**; do not read the table as “every read/write executes all three barriers.”

## 2. Context: mutators, marking, and evacuation

A **mutator** is an application thread that mutates the heap: allocating objects, reading fields, and assigning references. The **collector** reclaims unreachable objects and can relocate objects to avoid fragmentation.

Conceptual diagram:

~~~text
                   Heap
            ┌──────────────────┐
Java thread │ A ──next────► B  │
  (mutator) │              │   │
     │      │              ▼   │
     │      │ GC selects B to relocate
     │      │  B (from-space) ──► B' (to-space)
     │      └──────────────────┘
     │
     └─ reads A.next while B is being relocated
              │
              ▼
       Load-reference barrier
       ensures execution continues with the valid reference
~~~

Here, `B` and `B'` merely express the **old location and new location of the same logical object**, not two separate business objects. Details of forwarding, evacuation assistance, and concurrent reference updating can change across Shenandoah versions.

**The exact goal of LRB** is to ensure Java code receives a reference consistent with collector invariants when an object may have moved. **Do not interpret this as every read copying an object**: most cases take the **fast path** when the reference needs no fixing; the slow path only triggers under appropriate conditions.

At the same time, if a Java thread assigns:

~~~java
holder.next = new Node(42);
~~~

the GC may care about the **old value of `holder.next`** for SATB marking and, in generational mode, care about the **new link** between the field-owning object and the assigned target. These two goals explain why both **pre-write** and **post-write barriers** exist.

## 3. Load-reference barrier: what happens when reading an object reference?

### 3.1. LRB insertion points

When Java code writes:

~~~java
Node next = current.next;
~~~

that is a **reference load** from field `next` (assuming `Node.next` has type `Node`). In Shenandoah, the JIT/runtime can insert **load-reference barrier** logic to ensure the used reference value is valid while GC concurrently moves objects.

Conceptual pseudocode:

~~~text
rawRef = load(current.next)
next   = ShenandoahLoadReferenceBarrier(rawRef)
use(next)
~~~

**This is pseudocode**; there is no public Java API named `ShenandoahLoadReferenceBarrier` to call. The compiler can merge, eliminate, hoist, or specialize barriers; actual emitted instructions need not match these three steps literally.

Key distinctions:

- **Reference loads** such as `current.next` or `array[i]` of a `Node[]` are what matter.
- **Primitive loads** such as `int` field `current.id` do not automatically trigger an LRB just because they appear inside a loop.
- `String.length()`, `int` addition, and reading CPU registers are not equivalent to loading an object reference from the heap.
- A `Node` reference can remain cached in a register; the JIT optimizes entire loops so the number of machine operations/barriers **does not equal the number of Java lines**.

### 3.2. Fast path and slow path

The **fast path** typically checks sufficient conditions proving the reference needs no complex handling. When the collector is not in a relevant phase, the object is not among those being relocated, or the reference is already valid, execution proceeds quickly.

The **slow path** is entered only when a reference involving a relocating object needs handling, such as consulting forwarding state or participating in collector work as implemented. It can incur noticeable CPU and cache costs on certain accesses.

~~~text
load reference
      │
      ▼
check GC state/conditions
      │
      ├── fast path ──────────► use reference
      │
      └── slow path ──────────► resolve/handle moved object
                                      │
                                      ▼
                               use appropriate reference
~~~

**Do not treat LRB as “every dereference costs exactly X ns.”** Fast/slow path frequencies, cache locality, CPU branch prediction, and JIT optimizations cause the cost to vary by workload and GC phase.

### 3.3. Why not just update all references in STW?

A traditional collector might pause the entire application to relocate objects and update references before resuming. Shenandoah chooses many **concurrent** operations, so it must coordinate with mutators while the application continues reading references. LRB is part of the cost traded for **shorter STW pauses**.

It is a trade-off, not “free”: reducing pauses can impact application **throughput**, IPC, or memory bandwidth. Measure both request tail latency and throughput/CPU under equivalent load.

## 4. SATB-style write barrier: preserving the concurrent marking invariant

### 4.1. Snapshot-at-the-beginning

SATB stands for **Snapshot-At-The-Beginning**. During concurrent marking, the collector preserves logical object tracing according to **a conceptual snapshot at the start of the cycle**.

Suppose:

~~~text
Before write:
holder.ref ──► OldObject

Java thread:
holder.ref = NewObject

After write:
holder.ref ──► NewObject
~~~

If the collector has not yet inspected `OldObject` when the application removes the old reference, GC could lose information needed to preserve the snapshot. The **SATB pre-write barrier** can record/enqueue the **old reference value** into an appropriate tracking structure **before the overwrite occurs**.

Pseudocode:

~~~text
oldRef = load(holder.ref)
SATB_pre_write(oldRef)   // track old ref if marking needs it
store(holder.ref, newRef)
~~~

This is strictly an **explanatory model**. There is no public Java method named `SATB_pre_write`; the implementation uses conditional checks, buffers/thread-local queues, and optimized paths. **Not every write of `null`, write of a new object, or write into a newly allocated object has to enqueue a reference**; the JIT/collector can omit unnecessary cases.

### 4.2. SATB cares about the old reference, not only the new reference

This is an important difference between:

- **SATB pre-write:** supports **concurrent marking**, caring about the **overwritten old value**.
- **Card-marking post-write in a generational collector:** supports **young collections**, caring about **post-write reference relationships**, specifically old → young.

In both cases, `holder.ref = newRef` remains **a single assignment statement in the program**. Barriers are obligations the GC/JIT must fulfill so the collector preserves correctness.

### 4.3. Why does a pre-write barrier have overhead?

Sources of cost may include:

1. Loading the old reference value before the store.
2. Checking whether the marking phase requires the barrier.
3. Filtering values such as `null` or already-handled cases.
4. Enqueuing the retained reference into a GC buffer/queue.
5. When the buffer fills, taking a slow path or triggering background queue processing.
6. Adding branches, loads/stores, and memory/cache pressure.

**Not all of these costs occur on every write.** Outside concurrent marking, parts can take a short fast path; the compiler can also optimize initializing stores or sufficiently simple code.

**Do not confuse SATB with Java `volatile`.** `volatile` provides visibility/happens-before guarantees under the Java Memory Model; SATB preserves **GC reachability invariants**. Both may touch the same field access, yet they solve **two different problems**.

## 5. Generational Shenandoah: adding a card barrier for old → young

### 5.1. Why track cross-generation references?

A generational collector separates objects into **young** and **old** based on age/lifetime policies. When collecting the young generation, the collector cannot simply treat all old objects as irrelevant. Old objects can hold references to live young objects.

~~~text
Old generation              Young generation
┌───────────────┐           ┌───────────────┐
│ Parent (old)  │──child──►│ Child (young) │
└───────────────┘           └───────────────┘
            ▲
       Old → young reference must be recorded
       so young GC does not miss Child
~~~

A **card table / remembered information** lets the collector know which old regions require inspection without rescanning the entire old heap during every young collection.

A **post-write barrier** can mark (*dirty*) a card when a written reference field creates a relevant old → young link. Details of old/young filtering, marking timing, and card size are **implementation details**, not a Java SE contract.

Pseudocode:

~~~text
store(oldHolder.ref, youngTarget)
if (generationalShenandoah
    && holderIsOld
    && targetIsYoung
    && writeRequiresCardMark) {
    markDirtyCard(addressOf(oldHolder.ref))
}
~~~

The condition above is descriptive only. Never check “is an object old or young” from Java code to write GC barriers manually; the JVM handles this.

### 5.2. Updates from Java 15 to current JDKs

| Stage | Notable status | Understanding that still applies |
| --- | --- | --- |
| **JDK 15** — JEP 379 | Shenandoah became a **production** collector with concurrent marking/evacuation | LRB and SATB form the foundation of SATB/non-generational mode |
| **JDK 24** — JEP 404 | **Generational Shenandoah** first integrated as **experimental** | Introduces cross-generational reference tracking |
| **JDK 25** — JEP 521 | Generational Shenandoah promoted from experimental to a **product feature** | When generational mode is used, adds **card-marking post-write** mechanisms |
| **Current JDKs** | Multiple modes/flags exist by version and vendor | Must verify the selected mode; do not assume all Shenandoah is non-generational or all builds share the same default |

In modern OpenJDK `java` command documentation, `-XX:ShenandoahGCMode=satb` is described as SATB single-generation mode, and `-XX:ShenandoahGCMode=generational` as generational mode. **Do not assume generational is the default in every JDK**; check the documentation of the running JDK. Modes/options may evolve across releases.

Illustrative option on a supporting build:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -jar app.jar
~~~

This is **not** a standalone runnable command without `app.jar`, and applies to **JDK 25+ builds implementing generational mode**. On another JDK, the option may be unrecognized; do not add experimental/diagnostic flags without documentation for that exact version.

**Core takeaway of this lesson:** when comparing modern Shenandoah's barrier cost against G1 or older Shenandoah versions, you must specify the **JDK build, GC mode, and GC phase**. Generational mode carries store-barrier obligations different from SATB single-generation mode; ignoring this difference can skew overhead comparisons.

## 6. Special access paths: CAS, arraycopy, clone, reference objects

Not every reference write comes from a simple `obj.field = value` assignment. Applications also use:

- **Atomic compare-and-set / compare-and-exchange** on object fields or array elements, e.g. via `VarHandle`.
- **`System.arraycopy`** when copying reference arrays.
- **`Object.clone()`** and applicable bulk reference-copy operations.
- **`java.lang.ref.Reference`**: weak, soft, and phantom references with their own keep-alive/reachability rules.

For these cases, Shenandoah's implementation includes specialized barriers/handling paths so heap effects are not missed. For instance, CAS may need to handle the old reference, new reference, and operation atomicity properly, while clone/arraycopy may operate over a **range** rather than an individual field.

**Do not extrapolate** that a Java `compareAndSet` equals one separate pre-barrier plus one post-barrier per call. The JVM can optimize, inline, and implement atomic accesses differently depending on CPU and collector phase.

The proper rule is that **valid Java code keeps Java semantics**, while the garbage collector/JIT inserts necessary barriers. “Disabling barriers” via diagnostic/experimental flags to boost performance can **break GC invariants** and is not a production tuning measure.

## 7. Where does barrier execution overhead come from?

An object reference load/store can entail **fast-path checks** and occasionally **slow-path work**. Cost drivers include:

| Factor | Potential impact | What to measure? |
| --- | --- | --- |
| Frequency of reference loads | Heavy pointer-chasing and graph traversal may hit many LRBs | Throughput, CPU cycles, JIT hot paths |
| Frequency of reference overwrites | Frequent reference updates may generate SATB buffer work | Allocation/reference write rate, CPU |
| Generational old → young stores | Can dirty cards and increase remembered tracking | Card/young GC activity, throughput |
| Current GC phase | The same code can take different fast/slow paths | GC timeline/logs, CPU |
| Is the object being relocated? | Slow-path reference resolution may occur more often | Evacuation activity, latency |
| Object dispersion in heap | Pointer-chasing causes cache misses/NUMA pressure | Hardware perf counters if available, latency |
| JIT optimization | Escape analysis, inlining, elimination/hoisting, barrier specialization | Warm-up, compiler tier, JFR/JIT tooling |
| Heap headroom and allocation | GC runs more frequently or stalls | GC CPU, allocation stalls, heap occupancy |
| System near saturation | Even small CPU cost can sharply amplify queueing/tail | Offered RPS, queue depth, p99 |
| CPU quota or contention | Collector and mutators compete for CPU | cgroup throttling, CPU utilization |

A mental model (not a benchmark or JDK formula):

~~~text
application CPU cost ≈
    business logic cost
  + cost of reference/barrier fast paths that remain after JIT optimization
  + occasional barrier slow paths
  + costs of allocation/memory/cache/scheduling

end-to-end request latency =
    result of the entire processing path + queueing,
    NOT merely the sum of barrier instructions
~~~

**There is no fixed constant** saying “one Shenandoah read barrier costs 2 ns” across all CPUs/JDKs/workloads. Depending on release, code shape, relocation rate, and concurrent GC activity, overhead varies widely. Online microbenchmark tables that omit full workload details and JDK mode **are insufficient** to conclude how much slower a real application will be.

### 7.1. Why can read-heavy and write-heavy differ?

In code **continuously traversing an object graph**, reference loads/branches/cache can be part of the hot path. In code **frequently reassigning object references**, pre-write barriers and card-marking can matter more. However, do not label code purely from operator names:

- A loop summing integers in an `int[]` is not a loop full of object-reference loads.
- A loop operating on objects scalar-replaced by escape analysis may no longer perform the heap loads/stores you expect.
- `Node next = node.next` can cause cache misses far costlier than the barrier itself.
- A thread whose objects do not live long enough in the heap may generate little old → young work, even if the source contains many `new` expressions.

**Reference accesses written in source ≠ barrier machine instructions executed after JIT ≠ runtime cost.** Only measurement/profiling on a real workload resolves these three layers.

## 8. How does the JIT optimize barriers?

The JVM uses C1/C2 (and other compilers depending on runtime) to compile bytecode into machine code. Optimizations may:

1. Eliminate unnecessary reference accesses via **escape analysis/scalar replacement**.
2. **Inline** accesses and simplify barrier check branches.
3. Reduce cost when a reference is proven outside regions needing handling.
4. Coalesce or defer card-marking operations where safe.
5. Select fast/slow paths suited to collector state and runtime.
6. Apply special handling for object initialization, arraycopy, and CAS.

**Exact details vary by HotSpot version, CPU architecture, and GC mode.** Not every program is optimized similarly, not every barrier is eliminated, and you should not inspect readable Java source to predict the exact C2 instruction sequence.

To observe real costs, combine **JMH** (to prevent JIT dead-code elimination), CPU profiling (JFR or an appropriate profiler), GC logs, and SLO metrics. Manually timing `(end - start) / operations` in a short loop is heavily skewed by warm-up, dead-code elimination, and OS scheduling.

## 9. Java 15+ example illustrating reference loads and reference stores

The exercise uses two distinct workload patterns:

1. **Read (read-heavy):** build a closed linked ring of 1,024 `Node` instances; traverse the ring 32 rounds, following `Node.next` at each step and summing `Node.id`.
2. **Write (write-heavy):** create 128 `holder` objects, each with a `next` field; perform 5 rounds of assigning new references, reading the old reference prior to assignment, and accumulating a checksum of replaced objects.
3. Print **deterministic** output proving program semantics remain unchanged under G1 or Shenandoah.

**Never treat `referenceLoads`/`referenceStores` as counters of internal JVM barriers.** They only count **logical operations in Java code**. GC/JIT can add, remove, or merge corresponding barriers; this execution is also too small to guarantee a GC cycle occurs.

~~~text
Read path, one step:
current ──next──► anotherNode
       └── Node.next is a reference load

Write path, one step:
holder.next: oldRef ──► newRef
             ▲          ▲
         old value    new reference store
         (SATB may need old value)
                    (generational card barrier may need new link)
~~~

### Complete code

Save the file with exact name **`ShenandoahBarriersDemo.java`** in UTF-8:

~~~java
public class ShenandoahBarriersDemo {
    static final class Node {
        final int id;
        Node next;
        Node(int id) { this.id = id; }
    }

    public static void main(String[] args) {
        final int ringSize = 1024;
        final int readRounds = 32;
        Node[] ring = new Node[ringSize];
        for (int i = 0; i < ringSize; i++) {
            ring[i] = new Node(i);
        }
        for (int i = 0; i < ringSize; i++) {
            ring[i].next = ring[(i + 1) % ringSize];
        }

        long readChecksum = 0;
        int referenceLoads = 0;
        boolean ringIsClosed = true;
        for (int round = 0; round < readRounds; round++) {
            Node current = ring[0];
            for (int i = 0; i < ringSize; i++) {
                readChecksum += current.id;
                current = current.next;
                referenceLoads++;
            }
            ringIsClosed &= current == ring[0];
        }

        final int holderCount = 128;
        final int writeRounds = 5;
        Node[] holders = new Node[holderCount];
        for (int i = 0; i < holderCount; i++) {
            holders[i] = new Node(i);
        }

        int referenceStores = 0;
        int overwrittenReferences = 0;
        long replacedSum = 0;
        for (int round = 0; round < writeRounds; round++) {
            for (int i = 0; i < holderCount; i++) {
                Node old = holders[i].next;
                if (old != null) {
                    overwrittenReferences++;
                    replacedSum += old.id;
                }
                holders[i].next = new Node(round * holderCount + i);
                referenceStores++;
            }
        }

        long finalTargetSum = 0;
        for (Node holder : holders) {
            finalTargetSum += holder.next.id;
        }

        System.out.println("ringSize=" + ringSize);
        System.out.println("referenceLoads=" + referenceLoads);
        System.out.println("readChecksum=" + readChecksum);
        System.out.println("ringIsClosed=" + ringIsClosed);
        System.out.println("referenceStores=" + referenceStores);
        System.out.println("overwrittenReferences=" + overwrittenReferences);
        System.out.println("replacedSum=" + replacedSum);
        System.out.println("finalTargetSum=" + finalTargetSum);
        System.out.println("checks=" +
                (ringIsClosed && referenceLoads == 32768
                 && readChecksum == 16760832L
                 && referenceStores == 640
                 && overwrittenReferences == 512
                 && replacedSum == 130816L
                 && finalTargetSum == 73664L));
    }
}
~~~

### Compiling and running

~~~bash
javac --release 17 -encoding UTF-8 ShenandoahBarriersDemo.java
java -XX:+UseG1GC ShenandoahBarriersDemo.java
~~~

**Corrected run commands once `.class` is compiled:** After `javac` above, the standard way to run is:

~~~bash
java -XX:+UseG1GC ShenandoahBarriersDemo
java -XX:+UseShenandoahGC ShenandoahBarriersDemo
~~~

This pair of commands requires a JDK build supporting both G1 and Shenandoah; if Shenandoah is not supported in the build, the JVM reports an unrecognized collector. **That is not a bug in the Java program.** The earlier `java ... Demo.java` command uses the JVM's source-file launch mode, though here you should **prefer running the compiled class** for consistency with `javac`.

The program was compiled successfully using **`javac --release 15` and `javac --release 17`**, and executed **on JDK 24** with both `-XX:+UseG1GC` and `-XX:+UseShenandoahGC`. Both runs produced the **exact same stdout**:

~~~text
ringSize=1024
referenceLoads=32768
readChecksum=16760832
ringIsClosed=true
referenceStores=640
overwrittenReferences=512
replacedSum=130816
finalTargetSum=73664
checks=true
~~~

### Understanding the output without over-interpreting

- `ringSize=1024`: graph of 1,024 nodes in a closed ring.
- `referenceLoads=32768`: 32 rounds × 1,024 evaluations of `current.next`; this is the logical count of **reference reads in Java**, **not** the number of slow-path LRBs.
- `readChecksum=16760832`: each round sums `0+...+1023=523776`; 32 rounds give 16,760,832.
- `ringIsClosed=true`: after exactly 1,024 edges, traversal returns to the starting node.
- `referenceStores=640`: 5 rounds × 128 holders assigned new references.
- `overwrittenReferences=512`: round 1 replaces `null`; the next four rounds replace 128 existing references → 4 × 128.
- `replacedSum=130816`: sum of `id`s of references replaced by application logic; **not** the number of entries in GC's SATB queue.
- `finalTargetSum=73664`: sum of IDs of the new objects held by holders after round five.
- `checks=true`: resulting graph structure/values match expectations.

**Understand properly:** identical stdout on G1 and Shenandoah verifies **Java behavioral correctness**, not that the two GCs have equal cost. The program prints no durations and does not run GC long enough to measure barrier overhead. That is intentional so stdout does not give the false impression of a “proper benchmark” under inadequate conditions.

### Source-level commands and runtime versions

In Java 15+, `-XX:+UseShenandoahGC` merely **selects the collector** if provided by the build. Not every vendor/JDK and platform provides identical support. Quick check:

~~~bash
java -version
java -XX:+UseShenandoahGC -version
~~~

When running with `-XX:+UseShenandoahGC`, remember the **collector may not trigger a collection** for a few thousand objects. Thus you cannot rely solely on `checks=true` to claim “LRB overhead has been measured.” It only proves the workload preserves semantics.

## 10. Collecting GC logs, JFR, and application metrics to see real cost

### 10.1. Unified Logging

On modern HotSpot, GC and safepoint logging can be enabled:

~~~bash
java -XX:+UseShenandoahGC -Xlog:gc*,safepoint:file=shenandoah-gc.log:time,uptime,level,tags -jar app.jar
~~~

This is an **illustrative command for an application having `app.jar`**, not a file bundled with this lesson. Adjust log retention/rotation for production volume.

GC logs report cycles, pauses, concurrent phases, heap/regions, and certain timings/causes **depending on collector/version/tags**. They generally **do not** directly state “each reference read cost exactly Y ns”:

1. Identify collector, version, mode, heap sizing, and JVM flags.
2. Separate **STW pauses** from concurrent GC phases.
3. Look for evacuation/update-refs phases, marking, degeneration, or full GCs if any.
4. Observe heap occupancy, allocation rate, GC cycle frequency, and thread CPU.
5. Correlate with application throughput/latency under the same workload and timeframe.

If you compare only `GC pause max`, you can miss **CPU overhead from fast-path barriers** or concurrent phase execution time. Conversely, having many events in a GC log **does not** mean every event adds up as cumulative STW time.

### 10.2. JFR

An example of using JFR while running an application:

~~~bash
java -XX:+UseShenandoahGC -XX:StartFlightRecording=filename=shenandoah.jfr,settings=profile,dumponexit=true -jar app.jar
~~~

In the recording, analyze CPU usage, allocations, thread scheduling/contention, GC phases, and application-recorded request spans. JFR enables timestamp correlation, though it **does not automatically provide an event named `jdk.ShenandoahBarrierCost`** or a direct nanosecond counter per load/write barrier.

**Actual cost** usually must be inferred from **controlled comparisons** and profiling, not from a public Java API barrier counter.

### 10.3. Do not disable barriers for a “quick measurement” on real systems

Some HotSpot builds have **internal diagnostic flags** for barrier testing. They are **not** durable tuning APIs; they can be renamed or removed, and disabling necessary barriers can corrupt collector correctness.

**Toggling `ShenandoahLoadRefBarrier`, `ShenandoahSATBBarrier`, or `ShenandoahCardBarrier` to optimize production is strongly discouraged.** To benchmark differences, choose supported collectors/modes and use JMH/JFR rather than flags that break GC correctness invariants.

## 11. Measuring overhead properly: controlled benchmarks

The issue is not simply running a program under two GCs and comparing wall-clock time. Barrier overhead benchmarks are easily skewed by:

- JIT warm-up and compilation happening at different times.
- GC not running during the measurement window, or running in only one configuration.
- Differing allocation rates and live sets across runs.
- Differing heap/memory headroom and CPU quotas.
- CPU frequency, cache, NUMA, page faults, OS scheduling, and container throttling.
- Objects eliminated from the heap via **escape analysis**, leaving far fewer real heap loads/writes than assumed.
- Microbenchmarks that are too short, fail to consume results, or suffer dead-code elimination or constant folding.
- Different compilers applying different barrier lowering/optimizations.

### 11.1. Designing experiments with JMH

Use **JMH (Java Microbenchmark Harness)** when you genuinely need to measure small hot paths; create at least two workloads:

1. **Reference traversal**: an object-graph traversal loop using data from JMH state, retaining checksums via `Blackhole`.
2. **Reference mutation**: updating `Node.next` or an object-reference array of controlled size and live set, rather than allocating temporary objects the JIT eliminates.
3. If needed, add a **mixed read/write** workload matching production distributions, separating young-heavy vs old-heavy cases.

**This is a suggested benchmark design**, not runnable JMH code without dependencies. JMH is not part of the Java standard library; it is a standalone OpenJDK tool requiring build dependencies and a runner.

Example comparison matrix:

| Variable to fix/record | Why |
| --- | --- |
| JDK version/build/vendor, architecture | Barrier lowering/JIT/collector vary by release |
| GC collector and **Shenandoah mode** | SATB single-gen differs from generational |
| `-Xms`/`-Xmx`, live set, allocation rate | Affects GC frequency and stalls |
| Thread count, workload size, object graph | Affects reference traffic and cache |
| Warmup, forks, iterations, CPU affinity | Reduces JIT/OS noise |
| Throughput and CPU cycles | Evaluates actual execution cost |
| GC STW pauses, allocation stalls, GC CPU | Evaluates latency gains vs background cost |
| Request latency p95/p99/p99.9 | Evaluates SLOs under application load |
| Error/timeout rate, offered/completed RPS | Prevents mistaking dropped throughput for an improved tail |

Select baseline G1 or another mode/collector **only under identical workloads and conditions**. In a multi-tenant/request-serving system, changing GC may improve pauses while reducing throughput; reduced capacity can worsen **queue wait** and request tails.

### 11.2. Do not draw conclusions from `nanoTime` in a single loop

Examples like:

~~~java
long t0 = System.nanoTime();
// Small loop reading/writing fields...
long nanos = System.nanoTime() - t0;
~~~

are **non-standalone illustrative snippets**. Without JMH or noise-resistant measurement against JIT/OS interference, the result is not the pure “cost of a read barrier.”

To measure request latency, use `System.nanoTime()` for **elapsed time within the same JVM**, placing timestamps at **real request boundaries** including queueing/downstream/response completion when required by SLOs. Never compare absolute `nanoTime()` values across different JVMs; use wall-clock timestamps and trace metadata.

## 12. Impact on p99 and throughput: a real-world trade-off

Shenandoah aims to reduce the time the application must **stay paused** for GC; in exchange, it can require extra work inside **running application threads** (barrier fast paths) and inside **concurrent GC threads**.

~~~text
Collector A:
  Shorter GC pauses
       ↓
  Some mutator operations incur extra barrier work
       ↓
  CPU/throughput may change
       ↓
  Near saturation, queueing may change
       ↓
  Request p99/p99.9 must be re-measured

Collector B:
  Throughput may be better on another workload
       ↓
  But GC pause tail may be longer
       ↓
  Request p99/p99.9 must also be re-measured
~~~

**There is no universal conclusion that “Shenandoah is always faster than G1” or “Shenandoah is always slower than G1.”** The optimal choice depends on the application, JDK version, heap, CPU, load, reference density, and importance of tail latency.

Distinguish three metric groups:

| Metric | Question |
| --- | --- |
| **STW GC pause** | How long is the application paused by the JVM at once? |
| **Throughput / CPU cost** | How much work completes per second, and at what CPU cost? |
| **Request tail latency** | How long do the slowest 1%/0.1% of requests take between defined boundaries? |

A 2 ms pause **does not guarantee** request p99 below 2 ms. Conversely, a high request p99 is insufficient proof that read/write barriers are at fault: it may be caused by DB, locks, network, scheduler, or queueing.

## 13. When should you investigate barrier overhead?

**Potentially related symptoms:**

- Lower throughput/IPC when enabling Shenandoah vs a control configuration, even as GC pauses drop.
- Increased CPU in pointer-chasing or reference-mutation workloads without a corresponding increase in business logic.
- Longer CPU processing time despite identical request counts, payloads, and downstreams.
- Concurrent GC threads consuming high CPU; mutator threads throttled or CPU-starved.
- Generational mode altering reference-write cost on workloads with heavy old → young stores.
- Loops with heavy allocation/reference access affected by heap headroom and GC cycles, not just pause durations.

**However, these signs are not conclusive proof.** Before blaming barriers:

1. Verify whether source/object graphs are genuinely read-heavy/write-heavy or simply other CPU-bound code.
2. Use a profiler/JFR to see where CPU is spent; measure allocation rate, queueing, GC CPU, and stalls.
3. Compare under identical JDK/mode/heap/C2 warm-up.
4. Check if load is near capacity; just a few extra percent of CPU can amplify into large tail latency.
5. Try business-level improvements: reduce object churn, avoid unnecessary allocations, improve locality, optimize data layout, limit contention—but **never** compromise data/synchronization semantics just to “dodge barriers.”

**Do not use `Unsafe`, JNI, off-heap, or manual pointer tricks to bypass GC barriers** as a general optimization tip. That alters the memory/safety model and can introduce severe bugs. Off-heap/FFM have their own trade-offs and are not a drop-in fix for a low-pause collector.

## 14. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| “A read barrier is `synchronized` or `CyclicBarrier`” | It is a **GC runtime barrier**, not Java thread synchronization |
| “Every `int` load needs an LRB” | LRB concerns **object reference loads**, not every primitive load |
| “Every Java `node.next` definitely triggers an LRB slow path” | JIT optimizes; many take the fast path, and machine barrier instructions depend on runtime |
| “LRB always copies the object” | Only handles relocation when needed; does not copy on every load |
| “SATB write barrier only looks at the new value” | SATB **pre-write** tracks the overwritten old reference during concurrent marking |
| “Card-marking is the same as SATB” | Generational card barriers are typically **post-write** tracking old → young |
| “Modern Shenandoah is always single-generation” | Generational Shenandoah became a product feature in JDK 25 |
| “JDK 15 Shenandoah already had production generational mode” | Java 15 made the Shenandoah collector production; generational came later (experimental JDK 24 / product JDK 25) |
| “Disabling a diagnostic barrier is definitely faster and safe” | Can break collector invariants; never do this in production |
| “Assignments in source = actual barriers executed” | JIT can remove/merge/hoist/specialize |
| “Short GC pauses mean zero mutator overhead” | Barriers + concurrent GC still use CPU/memory |
| “One `nanoTime` measurement gives the cost of a barrier” | Dominated by JIT, OS, cache, GC, and methodology |
| “Identical stdout under G1/Shenandoah proves equal performance” | Only proves **semantics**; includes no timing data |
| “Just switching GC fixes p99” | First identify queue/CPU/downstream/GC root cause |
| “Having a card table means every write dirties a card” | Conditions and optimizations apply per mode/collector; not every write dirties a card |

## 15. Operational and tuning checklist for Shenandoah

**Before measuring:**

- [ ] Check `java -version`, vendor, CPU architecture, and whether the runtime includes Shenandoah.
- [ ] Record exact collector and mode (`satb` or `generational`) for the actual JDK.
- [ ] Use `-Xlog:gc*` and JFR per logging policy; separate GC STW pauses from concurrent phases.
- [ ] Define request latency SLOs and collect p95/p99/p99.9 plus errors/timeouts.
- [ ] Record `-Xms/-Xmx`, live set, allocation rate, CPU quota, and container memory.
- [ ] Use benchmarks with warm-up, forks, `Blackhole`, and sufficient sample size when measuring hot paths.
- [ ] Ensure equivalent offered RPS/response sizes and backend latency when comparing collectors.
- [ ] Never enable diagnostic flags disabling barriers or run production with untested GC configurations.

**When slowdowns are detected:**

- [ ] Distinguish “mutators burning CPU” from “long STW pauses” and “high background GC CPU.”
- [ ] Inspect reference read/write ratios, memory locality, and JIT optimization opportunities.
- [ ] Observe allocation stalls, heap headroom, safepoints, and thread scheduling.
- [ ] Compare collectors/modes on the same workload; report both throughput and request tail.
- [ ] Check old → young write traffic if using generational mode.
- [ ] Optimize data structures / reduce allocations when backed by evidence, keeping semantics intact.
- [ ] Re-run regression tests to verify all business outcomes remain correct.

## 16. Self-check questions

**Question 1.** What primary problem does a load-reference barrier solve in Shenandoah?  
**Answer:** Keeps references valid while GC **concurrently relocates objects**; it has fast/slow paths and does not copy objects on every read.

**Question 2.** Does the SATB pre-write barrier typically track the **old** or **new** reference?  
**Answer:** The **old reference** being overwritten, when concurrent marking needs to preserve the snapshot.

**Question 3.** Why does generational Shenandoah add post-write card-marking?  
**Answer:** To track **old → young** links so young collections do not miss young objects referenced by old objects.

**Question 4.** Can a tight loop reading `int` values infer the LRB count?  
**Answer:** **No.** LRB targets object-reference loads, and JIT can optimize or eliminate other heap accesses.

**Question 5.** If the program prints `referenceStores=640`, does GC execute exactly 640 SATB barriers?  
**Answer:** **No.** That counts logical Java-level stores; GC only does necessary work depending on phase, mode, and runtime optimizations.

**Question 6.** In which JDK did generational Shenandoah first become a product feature?  
**Answer:** **JDK 25, JEP 521**. JDK 24 had an experimental version under JEP 404; Java 15 promoted the **Shenandoah collector** to production under JEP 379.

**Question 7.** Why can a 3 ms max GC pause still accompany a 100 ms request p99?  
**Answer:** Requests are also affected by queueing, CPU, downstream calls, and concurrent/barrier overhead; GC pause is not the sole bound on request latency.

**Question 8.** How do you quantify barrier overhead without misleading conclusions?  
**Answer:** Use **controlled benchmarks** (proper JMH, JIT warm-up, identical workload/JDK/heap/CPU), profile CPU/GC, and compare request SLOs; never use a single `nanoTime` measurement as “the price of one barrier.”

## 17. Official documentation and current sources

- **OpenJDK JEP 379 — Shenandoah: A Low-Pause-Time Garbage Collector (Production)**, Java 15: https://openjdk.org/jeps/379
- **OpenJDK JEP 404 — Generational Shenandoah (Experimental)**, JDK 24: https://openjdk.org/jeps/404
- **OpenJDK JEP 521 — Generational Shenandoah**, product feature since JDK 25: https://openjdk.org/jeps/521
- **OpenJDK Shenandoah Wiki — Main**, collector architecture and barriers/modes: https://wiki.openjdk.org/display/shenandoah/Main
- **OpenJDK HotSpot source — ShenandoahBarrierSet.inline.hpp**, SATB/load-reference/card barrier paths: https://github.com/openjdk/jdk/blob/master/src/hotspot/share/gc/shenandoah/shenandoahBarrierSet.inline.hpp
- **OpenJDK HotSpot `java` launcher documentation**, describing `satb` and `generational` modes: https://github.com/openjdk/jdk/blob/master/src/java.base/share/man/java.md
- **Oracle Java SE 25 — The java Command**, GC configuration and `-Xlog`: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- **OpenJDK JMH — Java Microbenchmark Harness**, microbenchmarking tool with warm-up/forks: https://github.com/openjdk/jmh
- **Red Hat Developer — Shenandoah GC in JDK 13: Load Reference Barriers**, historical explanation of the LRB mechanism (do not use to infer newer JDK default modes): https://developers.redhat.com/blog/2019/06/27/shenandoah-gc-in-jdk-13-part-1-load-reference-barriers