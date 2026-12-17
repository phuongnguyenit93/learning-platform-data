# Measuring Actual Allocations Before Optimizing Data Structures

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish allocation rate, bytes per operation, heap occupancy, live set, and retained size.
- Explain why the count of `new` statements in source code does not fully reflect actual objects allocated after JIT compilation.
- Use Java Flight Recorder (JFR) to find classes and call paths creating many objects in a running application.
- Use JMH with the GC profiler to measure bytes allocated per benchmark operation.
- Measure per-thread allocations when isolating a specific code segment.
- Use Java Object Layout (JOL), heap dumps, and GC logs for their intended purposes.
- Compare data structures under identical workloads and semantics before changing implementations.
- Evaluate results using allocation, throughput, latency, and GC cost rather than relying on a single number.

## 1. Why Measure Before Optimizing?

A data structure that looks memory-heavy is not necessarily a major allocation source in the real application. Conversely, a short snippet of code can generate millions of small objects per request via boxing, string conversions, iterators, wrappers, or collection copies.

Optimizing without knowing actual allocations often leads to three issues:

- Fixing a place that contributes little to GC pressure.
- Making code more complex while allocation volume or latency barely changes.
- Reducing object counts while inadvertently increasing CPU time, contention, or long-lived retained memory.

The goal of measurement is answering concrete questions:

1. How many bytes per second and bytes per operation does the workload allocate?
2. Which classes and call paths produce the most allocations?
3. Are objects created and short-lived, or do they become part of a long-term live set?
4. Which data structure allocates less while performing the exact same work?
5. Does the allocation reduction improve throughput, latency, or GC cost enough to justify changing the code?

In the JVM runtime module, measuring allocation is part of explaining GC behavior and runtime optimization. Start from a workload representative of the application before picking tools and changing data structures.

## 2. Distinguishing Memory Metrics

The following metrics answer different questions and cannot be used interchangeably.

| Metric | Meaning | Question answered |
|---|---|---|
| Allocation volume | Total bytes allocated over a measurement window | How much new memory was created? |
| Allocation rate | Bytes allocated per unit of time, typically MB/s | How fast is the application creating objects? |
| Bytes per operation (B/op) | Average bytes allocated per completed operation | How many bytes does one request or operation allocate? |
| Object count | Number of objects allocated over a window or via profiler | How many objects were created? |
| Heap occupancy | Heap capacity in use at a point in time | How much data does the heap currently hold? |
| Live set | Objects still alive after GC completes at an observation point | How much data still needs to be retained? |
| Retained size | Space that could only be freed if an object or group of objects were no longer referenced | Which objects are retaining large amounts of memory? |
| GC frequency/pause | Frequency and duration of GC activities | How do allocations and lifetimes affect runtime? |

### 2.1. Allocation Rate Differs from Heap Occupancy

Suppose a service allocates 500 MB of temporary objects per second, yet most live only a few milliseconds. Heap usage can repeatedly climb and drop across GC cycles while the post-GC live set stays around 200 MB.

Another service may allocate only 20 MB/s yet keep many objects in a cache, pushing the live set to several GB. Both situations have different memory profiles:

- High allocation rate with short-lived objects pressures GC even with a modest live set.
- Low allocation rate with long-lived objects can result in high heap occupancy and retained size.

Therefore, a point-in-time heap dump does not show all allocations that occurred earlier. Objects created and reclaimed before the dump will not appear in the heap dump.

### 2.2. Bytes per Operation and Allocation Rate

When the workload is steady, two metrics relate as:

\[
\text{Allocation rate} \approx \text{B/op} \times \text{Operations per second}
\]

For example, a request allocates an average of 40 KB and the service handles 2,000 requests per second:

\[
40\ \text{KB/op} \times 2.000\ \text{op/s} \approx 80\ \text{MB/s}
\]

This is an estimate based on workload and KB/MB unit conventions. If requests vary widely in size or execution path, classify the workload rather than relying on a single average.

### 2.3. Object Count and Byte Count Are Not the Same

One million small objects create different pressure than a few thousand large arrays. Object count affects GC object-graph traversal work; total bytes affect capacity needed for allocation and reclamation. Inspect object counts, sizes, and call paths together when profilers provide them.

## 3. Why Does Source Code Not Show Exact Allocations?

A `new` line in source code signals a potential object, yet the JIT can optimize allocations away if objects do not escape their usage scope or do not need to exist as real objects.

### 3.1. Escape Analysis and Scalar Replacement

HotSpot can analyze whether an object escapes a method or thread. Where applicable, the JIT can eliminate the allocation via scalar replacement: the object's fields are represented directly as values in registers or stack state instead of creating a full heap object.

Example:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceSquared(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
```

If `Point` does not escape and the JIT can optimize this method, the allocation may be eliminated. Hence, counting `new Point` in source code does not necessarily equal the number of heap-allocated objects in a warmed-up workload.

### 3.2. TLAB Makes Small Object Allocation Fast

HotSpot typically uses a Thread-Local Allocation Buffer (TLAB) for many small allocations. Each thread has its own allocation region; normal allocation may simply advance a pointer in that region. When a TLAB fills up, the thread must refill or follow another allocation path.

This has two implications:

- Heavy allocation does not mean every `new` contends on a global lock.
- Some profiler events record TLAB refills or out-of-TLAB allocations rather than every single small object allocated.

Large objects or allocations unsuitable for a TLAB can take an out-of-TLAB allocation path. Thresholds and behavior depend on the JVM, collector, and configuration.

### 3.3. Optimizations Depend on Runtime State

The JIT needs warmup time and execution profiles to decide optimizations. A benchmark measured from the very first call may observe the interpreter or unoptimized code, whereas production typically runs warmed up.

Do not disable JIT or escape analysis just to force every `new` to show up in measurements unless you are specifically studying that optimization. Measure production-configured behavior first; if compiler behavior needs study, build a separate benchmark with an explicit hypothesis.

## 4. Repeatable Allocation Measurement Workflow

Reliable measurement requires controlling the workload, environment, and measurement window.

### Step 1: Select a Representative Operation

Define a concrete operation, for example:

- Parsing a JSON request.
- Building a response DTO from an entity.
- Looking up in a cache or map.
- Building a batch of $N$ elements.
- Processing a message in a consumer.

Record input sizes, hit/miss ratios, element counts, concurrency, and business execution paths. Never benchmark a 100-element collection and extrapolate directly to a 100,000-element production workload.

### Step 2: Capture a Baseline

Before modifying code, record:

- JDK vendor/version, OS, CPU architecture, and collector.
- `-Xms`, `-Xmx`, `-Xss`, and relevant JVM flags.
- Throughput, p50/p95/p99 latency.
- Allocation rate and B/op if available.
- GC count, pause times, and post-GC heap occupancy.
- Thread count, concurrency, and input data.

The baseline needs the exact same configuration and workload for later comparison.

### Step 3: Pick the Tool Matching the Question

| Question | Appropriate tool |
|---|---|
| Which classes/call paths create many objects in a service? | JFR allocation events and Java Mission Control |
| How many bytes does one operation allocate in a microbenchmark? | JMH with `-prof gc` |
| How many bytes does one thread allocate over a measured segment? | `com.sun.management.ThreadMXBean` if supported by the JVM |
| How many shallow bytes does one object or structure occupy? | JOL `ClassLayout` |
| Roughly what footprint does an object graph have? | JOL `GraphLayout` |
| Which objects are retaining live heap? | Heap dump and Eclipse MAT |
| Is GC frequently having to reclaim objects? | GC logs and JFR GC events |

No single tool answers all questions. JFR/JMH measure allocations; heap dumps describe live objects at dump time; JOL reveals layout; GC logs show collector behavior.

### Step 4: Run Sufficient Warm-Up and Measurement

For long-running applications, wait for the service to pass startup and warm-up. For benchmarks, use multiple warm-up iterations, measurement iterations, and independent forks. Keep inputs and concurrency identical between baseline and candidate.

### Step 5: Change One Variable at a Time

For instance, only switch `ArrayList` to `LinkedList` or only pre-size a `HashMap`. If you change collection type, algorithm, batching, and GC flags simultaneously, you cannot tell which change produced the result.

### Step 6: Re-Measure and Explain Trade-Offs

Compare B/op, allocation rate, throughput, latency, and GC. A change that cuts B/op while worsening p99 latency or enlarging the live set may not be a good choice.

## 5. Using Java Flight Recorder to Locate Allocations in an Application

JFR is a JVM event-recording mechanism with typically low overhead under proper settings. It can report threads, classes, stack traces, GC, compilation, monitors, and allocations.

### 5.1. Capturing a Recording While the Application Runs

On JDKs supporting JFR, attach to a running process with `jcmd`:

```bash
jcmd <pid> JFR.start name=allocation settings=profile duration=60s filename=allocation.jfr
```

This requests recording for roughly 60 seconds using profile settings and saves the recording to `allocation.jfr`. Choose a window with representative workload; recording an idle service will not reflect peak allocation behavior.

You can also start recording at application startup:

```bash
java -XX:StartFlightRecording=filename=allocation.jfr,settings=profile,dumponexit=true -jar application.jar
```

Event names, granularity, and defaults can vary across JDKs. Verify enabled events in the recording before concluding there are no allocation events.

### 5.2. Viewing Summary and Allocation Events

```bash
jfr summary allocation.jfr
```

Print allocation sample events if present in the recording:

```bash
jfr print --events jdk.ObjectAllocationSample allocation.jfr
```

In Java Mission Control (JMC), open the `.jfr` file, navigate to the Memory/Allocation view, and group by class, thread, or stack trace. Exact tab names and presentation depend on the JMC version.

### 5.3. Understanding Allocation Sampling

In many modern JDKs, `jdk.ObjectAllocationSample` provides allocation samples. Events may contain the allocated class, thread, stack trace, and a `weight` field representing estimated allocation volume associated with the sample. Because this is sampling, event counts are not exact object counts and summed weights are sampling estimates.

Events such as `jdk.ObjectAllocationInNewTLAB` and `jdk.ObjectAllocationOutsideTLAB` may appear depending on JDK and settings. They describe situations tied to TLAB/refills or out-of-TLAB allocations; do not interpret each event as one small object allocated.

Therefore:

- Use JFR to pinpoint allocation hot spots and call paths worth investigating.
- Do not treat sampled event counts as absolute object counts.
- Do not mechanically add different event types together, as semantics and measurement bases differ.
- Use controlled benchmarks or supplemental instrumentation when exact B/op is needed for an operation.

### 5.4. Reading an Allocation Profile

When a class shows up heavily in an allocation profile, inspect:

1. **Class:** what objects are being created heavily?
2. **Allocation stack trace:** which method creates them?
3. **Thread:** do allocations come from request threads, schedulers, workers, or background tasks?
4. **Weight/estimated bytes:** is the estimated byte volume significant relative to total?
5. **Workload context:** do events happen during parsing, serialization, logging, cache misses, or a background job?

For example, if `byte[]` dominates, the cause may be buffer copies, serialization, or file reads. If `String`/`byte[]`/`char[]` stand out, inspect encoding conversions, log formatting, and string concatenation. If internal collection nodes appear heavily, inspect how collections are constructed and resized.

### 5.5. JFR Does Not Replace Heap Dumps

JFR allocation profiles tell you where objects were allocated during the recording window. Heap dumps tell you which objects remain alive and what holds references to them at dump time.

If allocation churn is suspected, start with JFR. If a memory leak or large retained heap is suspected, use a heap dump and MAT to inspect dominator trees, GC roots, and retained size. Both techniques complement each other.

## 6. Using JMH to Measure Bytes per Operation

JMH (Java Microbenchmark Harness) is a framework for JVM microbenchmarks. It addresses issues that commonly skew hand-written benchmarks, such as warm-up, forks, dead-code elimination, and measurement repetition.

### 6.1. Example Comparing Allocations When Building Collections

The following example builds the same list of `Entry` objects using `ArrayList` and `LinkedList`:

```java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

record Entry(int id) {}

@State(Scope.Thread)
public class CollectionAllocationBenchmark {
    @Param({"100", "10000"})
    int size;

    @Benchmark
    public List<Entry> buildArrayList() {
        List<Entry> result = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            result.add(new Entry(i));
        }
        return result;
    }

    @Benchmark
    public List<Entry> buildLinkedList() {
        List<Entry> result = new LinkedList<>();
        for (int i = 0; i < size; i++) {
            result.add(new Entry(i));
        }
        return result;
    }
}
```

Both benchmarks allocate the same number of `Entry` instances and return the collection so the harness consumes the result. The allocation difference stems mainly from `ArrayList`'s backing array versus `LinkedList`'s linked nodes, plus overhead of the collection itself. Exact layout and byte counts also depend on the JDK/VM.

Run the benchmark with the GC profiler:

```bash
java -jar benchmarks.jar CollectionAllocationBenchmark -prof gc
```

Inspect the `gc.alloc.rate.norm` metric, typically reported in `B/op`. This is the average bytes allocated per benchmark execution per the profiler. Compare both options at identical `size`, JDK, settings, and measurement parameters.

### 6.2. Reading Benchmark Results

An illustrative output may contain columns:

| Benchmark | Mode | Score | Units | `gc.alloc.rate.norm` |
|---|---|---:|---|---:|
| `buildArrayList` | thrpt | ... | ops/s | ... B/op |
| `buildLinkedList` | thrpt | ... | ops/s | ... B/op |

Do not fill in illustrative numbers as conclusions. Run the benchmark on the target environment to obtain real data. Beyond B/op, inspect throughput and measurement error/variance.

### 6.3. Separating Construction from Steady-State Operations

The example above measures creating a new collection and elements. If production constructs a collection once and then runs millions of lookups, the benchmark must simulate lookups against a collection prepared in `@Setup(Level.Trial)`.

Do not lump construction, population, lookup, and cleanup into one benchmark when you want to know which exact phase allocates. Write separate benchmarks per operation.

### 6.4. Why Not Use `System.nanoTime()` in a Simple Loop?

A hand-written loop typically fails to handle:

- JIT warm-up and compilation tiers.
- Dead-code elimination or constant folding.
- Independent forks and JVM state.
- GC occurring mid-measurement.
- Variance from scheduler, CPU frequency, and background activity.

JMH does not eliminate all noise, but it provides a far more reliable measurement harness. You still must pick workloads and parameters matching the question.

## 7. Measuring Per-Thread Allocation

HotSpot provides the `com.sun.management.ThreadMXBean` extension with an API to measure bytes allocated by a thread. This API is not part of the standard `java.lang.management.ThreadMXBean` interface across every JVM; check support before using it.

Example:

```java
import java.lang.management.ManagementFactory;
import com.sun.management.ThreadMXBean;

public class ThreadAllocationProbe {
    public static void main(String[] args) {
        var baseBean = ManagementFactory.getThreadMXBean();
        if (!(baseBean instanceof ThreadMXBean bean)
                || !bean.isThreadAllocatedMemorySupported()) {
            throw new UnsupportedOperationException(
                "Thread allocated-memory measurement is unavailable"
            );
        }

        if (!bean.isThreadAllocatedMemoryEnabled()) {
            bean.setThreadAllocatedMemoryEnabled(true);
        }

        long threadId = Thread.currentThread().getId();
        long before = bean.getThreadAllocatedBytes(threadId);

        runMeasuredOperation();

        long after = bean.getThreadAllocatedBytes(threadId);
        System.out.println("Allocated bytes: " + (after - before));
    }

    static void runMeasuredOperation() {
        // Place single-thread workload to measure here.
    }
}
```

### 7.1. Limitations of Thread Allocation Counters

- The counter reflects allocations of the queried thread during the measurement window, without automatically summing child threads or other workers.
- It does not measure native memory allocated by `malloc()` or C/C++ libraries.
- Warm-up, setup, and logging of the measurement harness itself must be excluded to isolate the operation.
- Support and measurement overhead depend on the JVM; verify on the production JDK.
- In concurrent workloads, measuring one thread does not represent total service allocation.

This is a useful tool for checking a single-threaded synchronous segment or a specific worker. For multithreaded services, JFR is usually better suited for viewing application-wide allocations and call paths.

## 8. Measuring Object Size with JOL

Java Object Layout (JOL) is a tool for analyzing actual object layouts on the running JVM. It reveals object headers, field layouts, padding, and array sizes under the current configuration.

Example using the JOL API:

```java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;

Entry entry = new Entry(42);
System.out.println(ClassLayout.parseInstance(entry).toPrintable());

List<Entry> entries = List.of(new Entry(1), new Entry(2));
System.out.println(GraphLayout.parseInstance(entries).toFootprint());
```

- `ClassLayout` describes the layout and shallow size of a single instance.
- `GraphLayout` traverses the object graph reachable from the root and estimates the graph's footprint.

Graph footprint is not identical to retained size. Objects may be shared from other roots; JOL does not replace dominator/GC-root analysis in a heap dump when determining which objects retain heap space.

Object size depends on:

- Object headers and alignment.
- Compressed ordinary object pointers (compressed oops) and compressed class pointers.
- Field types and field ordering.
- Array length.
- JVM architecture and configuration.

Do not hardcode assumptions like "every object has an X-byte header" or "references are always Y bytes." Run JOL on the exact JDK, flags, and architecture your application uses.

## 9. Using Heap Dumps and GC Logs for Their Intended Purposes

### 9.1. Heap Dumps for Live Objects

Capture a heap dump from a running process:

```bash
jcmd <pid> GC.heap_dump heap.hprof
```

Open the file in Eclipse Memory Analyzer (MAT) to inspect:

- Per-class histogram.
- Dominator tree.
- Retained size and object graph.
- GC roots keeping objects alive.
- Collections or caches retaining many elements.

A heap dump describes heap objects at dump time. It does not store all objects created and reclaimed earlier, so it is not the primary tool for locating allocation churn.

### 9.2. GC Logs for Reclamation Pressure

On JDK 9 and later, enable unified GC logging:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar application.jar
```

GC logs help observe collection timing, collection types, before/after heap sizes, and pause times at the enabled log level. They can indicate allocation pressure or a rising live set, yet generally do not reveal the exact classes and call paths creating objects.

Combine them:

- JFR to find allocation sources.
- GC logs to observe GC rhythm and pause impact.
- Heap dumps to locate live objects and retained size.
- JOL to understand shallow size/layout of specific object types.

## 10. Comparing Data Structures by Measurement

There is no single best data structure for every workload. Compare allocation cost, access cost, update cost, and retained memory together.

### 10.1. `ArrayList` and `LinkedList`

`ArrayList` uses a backing array holding element references. When capacity is exceeded, it allocates a larger array and copies references. Resizes can be reduced by passing an expected capacity if size is known.

`LinkedList` uses linked nodes; each element is wrapped in a node storing the item and previous/next links. Adding an element allocates a new node, increasing object count and pointer chasing.

For sequential iteration or index-based access, `ArrayList` generally offers better locality and fewer management objects. `LinkedList` may fit certain head/tail operations when a node position is already held, yet should not be chosen solely because middle insertion/removal is theoretically $O(1)$: finding that position still requires traversal.

Measure actual list sizes, insertion/deletion frequencies, access patterns, and concurrency before deciding.

### 10.2. `HashMap` and Capacity

`HashMap` needs a table array and entry/node objects for mappings. When exceeding the load factor threshold, the table may resize and redistribute entries. When expected mapping count is known, choosing a suitable initial capacity can cut resizes and temporary allocations.

However, overly large capacity wastes memory and can make iteration costlier. Node structures and resize strategies are JDK implementation details; do not depend on internal layout as an API contract.

Benchmarks should separate:

- Building a map from scratch.
- Inserting mappings into an existing map.
- Hit and miss lookups.
- Resizing at growth thresholds.
- Iterating over the map.

### 10.3. Wrapper vs. Primitive Collections

`List<Integer>` or `Map<Integer, V>` stores references to wrapper objects. Autoboxing can allocate new wrappers when values fall outside caches or when code paths cannot reuse wrappers. If numeric data is large and dense, primitive arrays or specialized primitive collections can cut object counts and indirection.

Example:

```java
int[] counters = new int[1_000_000];
```

A primitive array stores values directly without an `Integer` object per element. In return, arrays have fixed size and lack `List<Integer>` semantics.

Third-party primitive collections can reduce allocations, yet require weighing dependencies, API ergonomics, boundary boxing, serialization, and maintainability. Measure the full processing path, not only the update loop.

### 10.4. `ArrayDeque` vs. `LinkedList` for Queues/Stacks

For in-memory queues or stacks, `ArrayDeque` typically avoids allocating one node object per element unlike `LinkedList`. It uses a circular array and resizes when needed. If a workload has an expected capacity, evaluate sizing and resizing behavior under the active API/JDK.

Do not swap collections if the application relies on specific semantics such as null handling, iterator behavior, or concurrent operations. For example, `ArrayDeque` forbids nulls; concurrent queues have entirely different semantics.

### 10.5. Buffers, Strings, and Intermediate Objects

Large allocations often stem from copying data rather than collection structure itself:

- Repeatedly concatenating strings in loops.
- Decoding `byte[]` into `String` and re-encoding back to `byte[]`.
- Creating multiple copies when slicing or converting data.
- Creating intermediate DTOs across multiple mapping layers.
- Creating wrappers or temporary objects inside pipelines.

Do not blindly replace every string concatenation with `StringBuilder`; the compiler can optimize certain concatenations, especially in single expressions. Profile actual call paths and benchmark the exact pattern.

## 11. Does Object Pooling Always Reduce Allocations?

Object pooling can be beneficial for expensive or strictly bounded resources, such as connections, large pool-managed buffers, or native handles. Yet pooling small Java objects is not automatically better than creating new ones.

Reasons:

- Creating small objects in a TLAB is usually very cheap.
- Pools require synchronization or concurrent structures, which can introduce contention.
- Retained objects raise the live set and force GC to traverse more objects.
- Improper state resets can introduce data bugs or leak information across requests.
- Pools can add queues, wrappers, bookkeeping, and auxiliary allocations.

Use pooling only when measured evidence shows creation cost or external resources are the bottleneck. Pools need size caps, reset policies, timeouts, and handling when resources are not returned.

## 12. Example A/B Workflow for Optimizing a Data Structure

Suppose JFR shows a request allocating many `LinkedList$Node` instances on a batch-building call path. The team suspects batch sizes are known upfront and only iterated sequentially.

A sound workflow:

1. Capture a baseline JFR recording under a workload with representative batch sizes.
2. Confirm `LinkedList$Node` accounts for a substantial share of allocations and the call path matches batch construction.
3. Write a JMH benchmark comparing `LinkedList` and `ArrayList` with identical element counts, element types, and access patterns.
4. Run `-prof gc` to obtain `gc.alloc.rate.norm`; measure throughput and latency of the operation.
5. Switch the implementation on a test branch, preserving semantics and functional tests.
6. Re-run JFR under an equivalent workload to confirm the allocation hotspot drops in the real application.
7. Compare GC pauses, throughput, p95/p99, and live set to catch trade-offs.

If the benchmark shows lower allocation yet production does not improve, that call path may not dominate total cost or the real workload differs from the benchmark. Do not keep optimizing merely for a prettier microbenchmark number.

## 13. Common Measurement Mistakes

| Mistake | Consequence | Better practice |
|---|---|---|
| Measuring right at JVM startup | Skewed by interpreter, class loading, and warm-up | Use warm-up or wait for workload stabilization |
| Counting `new` in source code | Ignores JIT optimizations and indirect allocations | Measure at runtime with JFR/JMH |
| Using heap dumps to find dead objects | Object churn does not appear in dumps | Use allocation profiling |
| Treating each JFR sample as one object | Misjudges object counts and bytes | Understand sampling semantics and weights |
| Running a benchmark once | Results easily distorted by noise | Use JMH with forks, warm-up, and multiple measurements |
| Benchmark without consuming results | JIT may eliminate the code | Return results or use `Blackhole` properly |
| Comparing two structures on different workloads | Unclear where differences originate | Keep inputs, sizes, semantics, and configuration identical |
| Looking only at B/op | May miss latency, throughput, and live set regressions | Evaluate multiple metrics together |
| Increasing heap to hide allocation churn | Delays GC without reducing object creation work | Inspect call paths and object lifetimes |
| Pooling every small object | Increases retained heap and contention | Pool only when measurements prove benefit |
| Enabling heavy profilers unguarded at peak load | Adds overhead or creates huge recordings | Pick appropriate settings and recording windows |

## 14. Checklist for an Allocation Report

A reproducible report should include:

- Workload: request types, input sizes, concurrency, hit/miss ratio, and measurement duration.
- Environment: JDK, OS, CPU, collector, and flags.
- Tools: JFR/JMC, JMH profiler, `ThreadMXBean`, JOL, or heap dump.
- Baseline: allocation rate, B/op, top object classes/call paths, throughput, latency, and GC.
- Change: exactly one hypothesis and one primary change.
- Results: before/after numbers, error or variance, equivalent workload.
- Trade-offs: live set, retained size, CPU, latency, complexity, and correctness.
- Conclusion: whether to keep the change in production or run further measurements.

## 15. Post-Lesson Self-Check

1. Distinguish allocation rate, B/op, heap occupancy, live set, and retained size.
2. Why does the count of `new` statements in source code not necessarily equal actual objects allocated after JIT?
3. How do TLABs make small object allocation fast?
4. How does JFR `ObjectAllocationSample` differ from an exact per-object counter?
5. When do you use JMH `-prof gc` and how do you read `gc.alloc.rate.norm`?
6. What scope does the `ThreadMXBean` allocation counter measure, and what allocations does it miss?
7. Why are heap dumps unsuitable for finding objects that were allocated and already reclaimed?
8. What questions do JOL `ClassLayout` and `GraphLayout` answer? Why is `GraphLayout` footprint not retained size?
9. Which workload factors must remain identical when comparing `ArrayList` and `LinkedList`?
10. Why can object pooling increase live set and contention despite reducing new object creations?

## Key Takeaways

Measure allocations on a representative workload before changing data structures. Allocation rate and B/op show how fast new memory is created; heap occupancy, live set, and retained size show what data is being kept. Use JFR to find classes and call paths creating objects in the application, JMH with `-prof gc` to compare bytes/op, `ThreadMXBean` to measure a single thread, JOL to inspect layout, and heap dumps to analyze live objects. Sampling is not an exact count, heap dumps do not retain dead objects, and `new` counts in source can differ from actual allocations after JIT. Keep an optimization only when before/after measurements on identical workloads show clear benefits without degrading latency, throughput, live set, or system complexity.
