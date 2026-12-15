# Load Barriers, Store Barriers, and Application Overhead

Generational ZGC performs most object marking and relocation work concurrently with application threads. For concurrent collection to remain safe, the JVM must handle object references when the application reads or writes them. The two directly involved mechanisms are the **load barrier** on the reference read path and the **store barrier** on the reference write path.

From the application developer's perspective, a barrier is support code inserted by the JVM/JIT at necessary reference access points. Barriers are not called directly in Java source code, are not considered Java SE APIs, and should not be assumed to follow a specific instruction sequence as a stable contract. Actual cost depends on the JDK build, CPU architecture, GC state, how the application uses objects, and the workload.

## 1. Status of Generational ZGC in JDK 27

ZGC has been a production garbage collector since Java 15. Generational ZGC was introduced in Java 21 via JEP 439 as an opt-in mode. Java 23 made generational mode the default per JEP 474. Starting in Java 24, JEP 490 removed the non-generational ZGC mode. Therefore, **JDK 27 only has Generational ZGC**; it is not a preview or incubator feature. When selecting ZGC, use `-XX:+UseZGC`.

```bash
java -XX:+UseZGC -Xmx8g -jar application.jar
```

Do not use the historical flags `-XX:+ZGenerational` or `-XX:-ZGenerational` to select modes on JDK 27. Non-generational mode was removed in JDK 24; examples comparing the two modes on JDK 21–23 are no longer reproducible configurations on current JDKs.

Generational ZGC divides the heap into the young generation and the old generation. The young generation is collected more frequently because most objects in many applications have short lifetimes. The old generation is processed less frequently. This split reduces the number of long-lived objects that must be examined on each young collection, but the collector needs to track references pointing from old to young. The store barrier is part of the mechanism that ensures this.

ZGC targets latency-sensitive workloads and may trade off some throughput to keep GC pauses short. This is an overall characteristic of the collector, not a conclusion that load barriers or store barriers alone always slow down an application by a fixed percentage.

## 2. What Is a Barrier in the Context of GC?

In this article, the term *barrier* refers to a piece of code supporting the garbage collector at points where the application reads or writes object references. This is a GC implementation concept. Do not confuse it with memory fences or memory barriers used to enforce memory access ordering in concurrent programming; the two concepts may appear together in an implementation, but they solve different problems.

| Mechanism | Conceptual Location | Primary Purpose |
| --- | --- | --- |
| Load barrier | When reading an object reference from the heap | Ensures the reference the application receives is consistent with ZGC's current marking/relocation state |
| Store barrier | When writing an object reference into the heap | Records necessary information about cross-generational reference edges so young collection is safe |

Barriers are designed so the common execution path has low cost. When a reference's state requires extra handling, the JVM can take a slower processing path. The names fast path/slow path describe a way of thinking about cost; the number of steps, check conditions, and metadata storage are implementation details that can change.

## 3. Load Barrier: Overhead on the Reference Read Path

ZGC can move objects while application threads are still running. If a field or array element still holds an old reference to an object that has already been relocated, the application must still receive a valid reference to that object. Load barriers help handle this situation when a reference is read from the heap.

Java example:

```java
final class Node {
    Node next;
    long value;
}

long traverse(Node start) {
    long sum = 0;
    for (Node current = start; current != null; current = current.next) {
        sum += current.value;
    }
    return sum;
}
```

Inside the loop, the expression `current.next` reads an object reference from the heap. With ZGC, that reference read path is a location where a load barrier can participate. Reading the primitive field `current.value` does not produce a new object reference, so no load barrier is needed for the `long` value itself.

On the common path, the reference state is already valid and the barrier can pass through quickly. If the reference needs to be checked or healed after a GC state change, the JVM can perform extra work before returning the reference to the application. Healing the reference gives subsequent reads an opportunity to take the fast path.

### Observable Effects

- Code that reads many object references, traverses deep object graphs, or accesses pointer-heavy structures may incur extra work on the read path.
- Code that primarily processes primitive arrays such as `int[]`, `long[]`, or `double[]` has fewer reference reads inside loops; however, reference reads still occur to obtain the array itself or the object containing the array.
- Read-path cost can vary by GC phase. A benchmark running only when the heap is idle may not represent moments when the collector is marking or relocating objects.
- You cannot infer the time of a field read merely by counting dot syntax occurrences in source code. The JIT can inline, eliminate, or transform operations; only a subset of accesses become actual heap reference loads.

## 4. Store Barrier: Tracking References from Old to Young

Young collections need to find live young objects. A young object can still be kept alive by an object in the old generation. If the collector only scans the young generation without knowing which locations in old point into young, it could miss an object that is still reachable.

Example:

```java
final class CacheEntry {
    Payload current;
}

final class Payload {
    byte[] data = new byte[1024];
}

// Suppose cacheEntry has lived long enough and has been placed in the old generation.
cacheEntry.current = new Payload();
```

If `cacheEntry` is in old and `new Payload()` is still in young, the assignment creates an old-to-young edge. The store barrier helps ZGC record this cross-generational reference so young collections can find live young objects without scanning the entire old generation on every young collection.

Store barriers apply to writing object references; primitive writes such as `counter = 42` do not create a reference edge between two objects. Different reference writes also do not necessarily carry the same cost: the collector can identify cases that require no further recording and take the fast path. Exactly when the barrier must perform bookkeeping is an implementation detail.

### Why Is Store Barrier Overhead Worth Noting?

Applications with many mutable structures such as caches, graphs, object pools, linked lists, or index tables can update references frequently. These reference writes lie on the application execution path, so maintaining cross-generational information can increase instructions executed, metadata operations, or recording work that must be processed later.

In return, the collector can use the recorded information to locate old-to-young edges during young collection. This is a trade-off between a small cost on some application writes and reducing the work needed during young collections. The net benefit depends on reference update frequency, object age distribution, allocation rate, and CPU time spent on GC.

## 5. How Load Barriers and Store Barriers Work Together

The two barriers handle two different access directions within the same object graph:

```mermaid
flowchart TD
    A[Java code reads or writes an object reference] --> B{Operation type?}
    B -->|Read reference from heap| C[Load barrier]
    C --> D[Check reference state]
    D --> E[Return valid reference to application]
    B -->|Write reference to heap| F[Store barrier]
    F --> G[Track needed info about cross-generational edge]
    G --> H[Young collection can find references from old to young]
```

Load barriers support correctness when references are read while the collector concurrently marks and relocates objects. Store barriers support collecting the young generation independently by tracking references from the old generation to the young generation. They complement each other; you cannot drop the store barrier just because you have a load barrier, or vice versa.

Concepts such as colored pointers, forwarding information, remembered sets, and fast/slow paths help explain how a concurrent collector achieves these goals. However, do not treat the number of color bits, bit layout, pointer encoding, bitmap structures, buffers, or assembly sequences of a HotSpot build as an API contract. Those details may change in future JDK releases without altering the Java contract of applications.

## 6. Trade-offs on the Application: Throughput, Latency, and CPU

Barriers execute inline along the application's read/write paths, so their impact usually shows up in throughput or CPU time rather than a distinct GC pause. Separate three concepts when reading metrics:

| Metric | What It Can Reflect | What It Cannot Prove |
| --- | --- | --- |
| Application throughput | Total execution cost, including application work, barriers, and GC | Cannot isolate what percentage comes from load barriers versus store barriers |
| Process/GC CPU time | Amount of CPU consumed by the application and collector | Not a direct measurement of barrier instruction counts |
| Pause time and tail latency | Duration of GC synchronization points and impact on requests | Short pauses do not mean read/write operations have zero overhead |
| Allocation rate and heap occupancy | Allocation pressure, live set, and heap responsiveness | Does not directly measure the cost of each load/store barrier |

Certain workload patterns can be sensitive to each path:

- **Read-heavy, pointer-heavy:** traversing object graphs, reading many reference fields, looking up linked structures. Load barriers have more opportunities to appear on the hot path.
- **Write-heavy reference mutation:** continuously updating reference fields or object array elements, especially when the object holding the reference is long-lived and points to a new object. Store barriers may contribute more.
- **Primitive-heavy:** computing over numeric arrays or primitive data. There are usually fewer object reference accesses inside kernels, making this a useful control group.
- **Allocation-heavy:** creating many short-lived objects. Generational benefits can be substantial because young collections focus on areas with many new objects; barrier costs still need to be viewed alongside allocation and GC costs.

There is no rule that write-heavy workloads are always slow with ZGC or that read-heavy workloads always suffer a heavy penalty. Fast paths are optimized, and total cost also depends on JIT, CPU, locality, caches, heap headroom, allocation rate, and GC cycles.

## 7. How to Measure Overhead Meaningfully

There is no public Java flag to turn off load barriers or store barriers individually in Generational ZGC. Therefore, you cannot measure impact directly by toggling one barrier on the same collector. Impact can be evaluated through controlled measurements and representative workloads.

### Step 1: Identify Application Behaviors to Measure

Before running benchmarks, use a profiler or application tracing to locate hot paths:

- Reference-read-heavy paths such as traversing trees, graphs, cache entries, or object relationships.
- Reference-write-heavy paths such as replacing nodes, updating caches, or linking objects.
- Primitive computation paths with minimal object reference accesses to serve as a control group.
- Object age distribution: which objects live long, which are created and discarded quickly, and which structures tend to retain young objects across multiple cycles.

Do not build a microbenchmark with only a few nanoseconds of reads/writes and interpret all measured time as barrier overhead. Benchmark harness overhead, timers, JIT, cache misses, and allocations can exceed the effect being observed.

### Step 2: Compare Collectors on the Same JDK and Hardware

JDK 27 only has Generational ZGC. You can compare the overall cost of ZGC against G1 on the same JDK build, same hardware, and same workload:

```bash
# Generational ZGC on JDK 27
java -XX:+UseZGC -Xms8g -Xmx8g \
     -Xlog:gc*,safepoint:file=zgc.log:time,uptime,level,tags \
     -XX:StartFlightRecording=filename=zgc.jfr,settings=default,dumponexit=true \
     -jar application.jar
```

```bash
# G1 on the same JDK and same heap configuration
java -XX:+UseG1GC -Xms8g -Xmx8g \
     -Xlog:gc*,safepoint:file=g1.log:time,uptime,level,tags \
     -XX:StartFlightRecording=filename=g1.jfr,settings=default,dumponexit=true \
     -jar application.jar
```

This compares the **total cost of the two collectors**, not a standalone measurement of barriers. G1 has its own barrier and remembered-set mechanisms; differences in results also stem from collection algorithms, allocation strategies, relocation, worker counts, and GC scheduling policies.

Keep JDK vendor/build, CPU, core count, CPU quota, OS, heap, application config, input data, traffic, and run duration identical. Run warmup before collecting metrics, repeat multiple times, and alternate test order to reduce background load or CPU thermal effects. Do not compare Generational ZGC with non-generational ZGC on JDK 27: the old mode was removed in JDK 24.

Because ZGC collects concurrently with the application, the heap needs enough room for the live set and allocations occurring while GC is running. The JDK 27 guide considers `-Xmx` the most important heap option; if the heap is too close to the live set, allocation stalls can skew the comparison. Choose sizes based on measured application data rather than mechanically copying `8g` from the illustrative commands.

### Step 3: Build Controlled Reference Read/Write Workloads

JMH can be used to create separate benchmarks for access patterns. Minimal source code illustrating the two operations to examine:

```java
final class Node {
    Node next;
    long value;
}

static long readPath(Node root, int steps) {
    long sum = 0;
    Node current = root;
    for (int i = 0; i < steps && current != null; i++) {
        sum += current.value;
        current = current.next; // Read an object reference from the heap
    }
    return sum;
}

static void replaceReference(Node longLivedOwner, Node newTarget) {
    longLivedOwner.next = newTarget; // Write an object reference to the heap
}
```

Place these operations in JMH state, prepare the graph in setup, use warmup/measurement/fork, return results or use `Blackhole` to prevent dead-code elimination. Separate read benchmarks, write benchmarks, and primitive benchmarks. Use multiple graph sizes and update rates to approximate the real application.

When studying old-to-young store barriers, understand that whether an object is placed in the old generation is decided by GC; source code cannot guarantee object age merely by allocating it some fixed time earlier. Use a long-lived graph and run sufficiently long warmup to give objects a chance to be promoted, without claiming every write in the benchmark is strictly old-to-young. Inspect results with logs/profiling and design the benchmark as a workload measurement, not an absolute isolation of barriers.

A JMH skeleton separates three access patterns to run under the same collector:

```java
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class ReferenceBarrierWorkload {
    static final class Node {
        Node next;
        long value;
    }

    @Param({"256", "4096"})
    int size;

    Node[] roots;
    long[] primitiveValues;
    int cursor;

    @Setup(Level.Trial)
    public void setup() {
        roots = new Node[size];
        primitiveValues = new long[size * 8];

        for (int i = 0; i < size; i++) {
            Node root = new Node();
            Node current = root;
            for (int depth = 0; depth < 7; depth++) {
                current.value = i + depth;
                current.next = new Node();
                current = current.next;
            }
            current.value = i + 7;
            roots[i] = root;
        }

        for (int i = 0; i < primitiveValues.length; i++) {
            primitiveValues[i] = i;
        }
    }

    @Benchmark
    public long readReferenceGraph() {
        long sum = 0;
        for (Node root : roots) {
            Node current = root;
            while (current != null) {
                sum += current.value;
                current = current.next;
            }
        }
        return sum;
    }

    @Benchmark
    public long replaceReference() {
        Node owner = roots[cursor++ % roots.length];
        Node child = new Node();
        child.value = cursor;
        owner.next = child;
        return child.value;
    }

    @Benchmark
    public long readPrimitiveArray() {
        long sum = 0;
        for (long value : primitiveValues) {
            sum += value;
        }
        return sum;
    }
}
```

`readReferenceGraph` generates many object reference reads; `replaceReference` measures an allocation followed by writing a reference into an object held by the `roots` array; `readPrimitiveArray` is a control pattern reading primitive data. The three benchmarks do not perform the same amount of work, so do not take ratios of their scores as a barrier overhead figure. Use them to observe profiles, collector sensitivity, and trends as graph size or update rate changes. `replaceReference` also includes the cost of allocating a new object; for deeper study, design an additional variant that reuses the target and clearly note that object age is not directly controlled by Java APIs.

Microbenchmarks only reflect one access pattern under test conditions. You must then run load tests or application-level benchmarks to confirm impact on request latency, throughput, and CPU under real load.

### Step 4: Collect GC Logs and JFR

JDK 27 Unified Logging can record GC and safepoint events:

```bash
java -XX:+UseZGC \
     -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
     -jar application.jar
```

Read logs to track young/old cycle types, phase frequencies and durations, heap before/after GC, GC CPU time, and signs of allocation stalls. Do not rely on a single log line to conclude barrier cost; GC logs describe collector activity and do not provide per-Java-line timers for load/store barriers.

JFR can help observe CPU usage, allocations, GC, and application behavior over the same time window:

```bash
java -XX:+UseZGC \
     -XX:StartFlightRecording=filename=profile.jfr,settings=profile,dumponexit=true \
     -jar application.jar
```

`settings=default` is suitable for continuous recording with lower data volume; `settings=profile` collects more data for targeted investigation and can incur higher overhead. Analyze with JDK Mission Control or an appropriate JFR tool. CPU sampling can pinpoint hot methods/paths, though it cannot always separate barrier instructions from surrounding application code.

### Step 5: Read Metrics Correctly

Record at least:

- Throughput (requests/s or operations/s) and p50, p95, p99, max latency.
- Process CPU, CPU time spent on GC if derivable from logs/profiling, and per-core CPU utilization.
- Allocation rate, live set, heap occupancy, heap headroom, and count/type of young and old cycles.
- Pause durations, concurrent phase durations, and signs of the application waiting on allocations.
- Thread count, concurrent requests, data size, and ratio of reference reads/writes.

If ZGC has very short pauses yet throughput drops, inspect CPU time and profile reference access paths. If throughput is good yet p99 is poor, check allocation stalls, CPU quota, background load, heap headroom, and GC timing. Do not attribute every fluctuation to barriers without ruling out other causes.

## 8. Factors That Skew Measurements

| Skew Factor | Why It Is Dangerous | How to Handle |
| --- | --- | --- |
| Comparing JDK 21/23 with JDK 27 | Different JIT, GC, and ZGC modes; JDK 27 no longer has non-generational mode | Compare collectors on the same JDK 27 first |
| Comparing different heaps or live sets | Changes GC frequency and headroom | Fix `-Xms`, `-Xmx`, data, and live set |
| Measuring only a tiny loop | Timer/JIT/cache can dominate the work being measured | Use JMH and sufficiently long workloads, then confirm with load tests |
| No warmup | Measures code not yet optimized by JIT | Use warmup and multiple forks/iterations |
| Objects not yet promoted | Reference write benchmark may not create old-to-young edges | Build long-lived workloads, observe multiple cycles, and document limitations |
| Counting every field access as a barrier | Primitive fields and local variables are not equivalent to heap reference loads/stores | Classify reference operations properly |
| Looking only at pause time | Ignores CPU overhead on mutators and concurrent GC | Examine throughput, CPU, latency, and GC logs together |
| Enabling heavy profiling during main reporting runs | Profiler can alter overhead | Use profile settings for investigation, then rerun with standard measurement config |

Do not disable or alter diagnostic/internal flags to try to strip barriers in benchmarks. They are not guaranteed tuning interfaces, may change across builds, and can render the collector incorrect or unrepresentative of production.

## 9. Approaches to Reduce Impact at the Application Level

Applications cannot and should not manage load/store barriers manually. You can improve the workload to reduce heap access pressure and help the collector run more efficiently:

- Avoid allocating unnecessary temporary objects in hot loops; reduce allocation rate if doing so does not hurt clarity or correctness.
- Choose data structures suited to the access pattern. When computation only needs primitive data, consider layouts with fewer pointers when that improves locality and still meets design requirements.
- Limit excessive mutation of mutable object graphs; batch small updates into sensible operations when appropriate for application semantics.
- Avoid retaining long-lived objects unnecessarily in caches, listeners, maps, or collections; a large live set increases GC work regardless of barriers.
- Measure before and after each change on a representative workload; do not optimize on the assumption that every reference store is equally expensive.

Do not convert your entire object graph into primitive arrays solely to dodge barriers if that makes code complex, error-prone, or fails to improve measured results. The goal is optimizing overall application behavior, not minimizing invocations of an internal mechanism at all costs.

## 10. Conclusions Not to Draw

- Do not conclude that a load barrier is an extra memory access on every field access. It pertains to reading object references from the heap; fast paths and JIT optimizations matter greatly.
- Do not conclude that a store barrier performs the exact same amount of work for every assignment. Cross-generational reference edges and GC state determine the work required.
- Do not treat a barrier as a Java method call or an API that can be invoked manually.
- Do not equate GC barriers with `volatile`, `synchronized`, CPU memory fences, or Java Memory Model synchronization mechanisms.
- Do not treat short pause times as proof of zero application overhead.
- Do not treat G1-vs-ZGC figures as a direct measurement of load barriers/store barriers; that compares two collectors with many implementation differences.
- Do not use non-generational ZGC as a production configuration or baseline on JDK 27; that mode was removed in JDK 24.

## References

- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439): generational design, goals to reduce GC work, and changes needed for cross-generational references.
- [JEP 377: ZGC: A Scalable Low-Latency Garbage Collector](https://openjdk.org/jeps/377): made ZGC a production feature in Java 15.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474): Generational ZGC became the default mode starting in JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): removed non-generational mode starting in JDK 24.
- [The Z Garbage Collector — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html): current ZGC behavior and operational options, including heap sizing and uncommit.
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-XX:+UseZGC`, unified logging, and JVM configuration.
- [Diagnostic Tools — Java SE 27 Troubleshooting Guide](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): how to create and analyze JFR recordings.
- [Flight Recorder Configurations — Java SE 27](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html): `default.jfc` and `profile.jfc` configurations, data levels, and overhead.
- [Deep-dive into ZGC's Architecture — dev.java](https://dev.java/learn/jvm/tool/garbage-collection/zgc-deepdive/): explains concepts of colored pointers, load barriers, and concurrent relocation in ZGC architecture; illustrative details there belong to older versions and are not a layout specification for JDK 27.