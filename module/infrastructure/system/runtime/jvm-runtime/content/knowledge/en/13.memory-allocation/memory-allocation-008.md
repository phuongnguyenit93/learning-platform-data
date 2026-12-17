# Distinguishing Object Elimination from the Assumption That All Objects Move to the Stack

## 1. Understanding Where Objects Are Actually Stored in Java

A common misconception about Java is: if an object is only used inside one method or only referenced by a local variable, the JVM automatically moves that object onto the stack. That explanation is inaccurate.

In the standard Java execution model:

- Objects and arrays are allocated on the **heap**.
- Each thread has its own JVM stack containing method call frames.
- A frame has conceptual areas such as local variables and an operand stack. A local variable can hold a primitive value or a reference to an object.
- In JIT-compiled code, local variables may reside in CPU registers, be spilled to the machine stack, or be optimized away completely.

A reference living in a local variable does not mean the object it points to lives on the stack.

```text
Thread T's JVM stack                   Java heap
┌──────────────────────────┐           ┌─────────────────────┐
│ Frame: calculate()       │           │ Point object        │
│  local variable p ───────┼──────────>│  x = 10             │
│  operand stack           │           │  y = 20             │
└──────────────────────────┘           └─────────────────────┘
```

This is the intuitive model when the object still exists. When the JIT optimizes, the object may no longer be physically allocated; in that case, no complete object was moved from the heap to the stack either.

## 2. Normal Object Allocation: Heap and TLAB

In HotSpot, a new object is normally allocated on the Java heap. The common fast allocation path uses a **Thread-Local Allocation Buffer (TLAB)**: each thread has a small allocation region inside the heap. When creating an object, the JVM can advance the allocation pointer inside the TLAB if enough space remains and the object satisfies eligibility rules.

TLAB helps multiple threads allocate objects with less contention. However:

- A TLAB is a sub-region of the Java heap, not the JVM stack.
- Objects allocated in a TLAB are still heap objects and remain managed by the garbage collector.
- If the TLAB lacks space or is unsuitable, the JVM may allocate along another heap path.
- An object can outlive the method that created it if a reference still retains it.

Therefore, do not infer that "thread-local fast allocation" means "stack allocation."

## 3. Escape Analysis: Does the JVM Analyze Whether an Object Escapes Its Usage Scope?

**Escape analysis** is a compiler analysis technique used to determine whether an object can be observed outside an execution scope. It tells the JVM whether the object must exist as a full heap object or whether certain operations can be optimized away.

Example:

```java
class Point {
    int x;
    int y;
}

static int sumCoordinates(int x, int y) {
    Point point = new Point();
    point.x = x;
    point.y = y;
    return point.x + point.y;
}
```

`point` is only used within the computation. It is not returned, stored in a static field, assigned to a long-lived object, or shared with another thread. If the method becomes hot code and is JIT-optimized, the compiler can prove the object does not escape the observable scope.

In HotSpot, escape analysis may classify an object's escape level into internal categories such as:

- **NoEscape:** the object does not escape the analyzed scope.
- **ArgEscape:** the object may be passed via a method call or escape within argument scope, though not necessarily published globally.
- **GlobalEscape:** the object can be observed outside the analyzed scope, such as being stored in shared state.

This is a conceptual description and HotSpot's internal compiler classification, not a Java API an application can query directly. Exact analysis details depend on the JDK version and compiler.

Escape analysis by itself does not mean the JVM moved the object onto the stack. It supplies information so the compiler can decide whether to eliminate the allocation, replace the object with individual values, or apply other optimizations.

## 4. Scalar Replacement: Eliminating the Object Instead of Moving It to the Stack

When the compiler proves an object does not need to exist as an observable entity, it can apply **scalar replacement**. Instead of creating an object containing multiple fields, the compiler keeps the field values as separate scalars.

With the `Point` example above, the compiler can transform the execution concept into an equivalent form:

```java
static int sumCoordinatesOptimized(int x, int y) {
    int pointX = x;
    int pointY = y;
    return pointX + pointY;
}
```

This is an illustrative post-optimization form, not necessarily Java code emitted by the compiler. The main point is that the `Point` object may never be allocated; the `x` and `y` values are used directly in the computation.

Scalar values can reside in CPU registers, in temporary frame storage slots, or be folded into expressions. There is no requirement that they live inside an object on the stack.

```mermaid
flowchart TD
    A[Bytecode: new Point] --> B[Escape analysis]
    B --> C{Can the object escape?}
    C -->|No| D[Compiler may scalar-replace]
    D --> E[Eliminate unnecessary allocation and object operations]
    E --> F[Field values handled individually]
    C -->|Yes| G[Must preserve object semantics]
    G --> H[Typically still allocates object on heap]
```

Scalar replacement can eliminate the object header, the allocation, and part of the object-related overhead. This is a different mechanism from creating a complete object in stack memory.

## 5. Contrasting Examples: Non-Escaping and Escaping Objects

### 5.1. Internally Used Object Only

```java
class Pair {
    int left;
    int right;
}

static int calculate(int a, int b) {
    Pair pair = new Pair();
    pair.left = a;
    pair.right = b;
    return pair.left * 31 + pair.right;
}
```

The `pair` object is not returned or stored externally. If the code becomes hot enough and the JIT proves operations are replaceable, the allocation may be eliminated.

### 5.2. Object Returned to Caller

```java
static Pair createPair(int a, int b) {
    Pair pair = new Pair();
    pair.left = a;
    pair.right = b;
    return pair;
}
```

Returning an object from a method makes it escape that method's local scope. However, this does not prove the object must physically exist on every run. If the caller is inlined into the same optimization region and the object is only used internally afterward, the compiler can analyze across the call boundary and still eliminate the allocation.

If the caller stores the object in a long-lived field or passes it further outside, the object must be retained under observable semantics and typically must exist on the heap.

### 5.3. Object Published to Shared State

```java
class Registry {
    static volatile Pair lastCreated;

    static void publish(int a, int b) {
        Pair pair = new Pair();
        pair.left = a;
        pair.right = b;
        lastCreated = pair;
    }
}
```

The object is assigned to a `volatile` static field. Another thread can read `lastCreated`, so the object has been published beyond local scope. The compiler must preserve object identity and shared behavior observable by the program; it cannot simply replace the object with two local variables and omit the object.

## 6. What Causes an Object to Escape Its Scope?

The following situations commonly prevent an object from being an easy elimination candidate:

- Returning the reference to a caller or across an API outside optimization scope.
- Storing the reference in an instance field of a long-lived object, a static field, or a shared structure.
- Placing the reference into a collection/cache retained after the method ends.
- Publishing the reference to another thread via fields, queues, callbacks, or synchronization mechanisms.
- Passing the object to a method the compiler cannot analyze thoroughly enough to prove non-escape.
- Passing the reference across JNI or a native API that might retain it.

Not every method call causes an object to escape. The JIT can inline the method, analyze its implementation, and prove the object is not retained. Conversely, calls through interfaces, reflection, native code, or unoptimized dependencies can limit analysis.

### 6.1. Sharing Across Threads

If an object is published to another thread, it must obey Java's sharing and synchronization semantics. The compiler cannot eliminate an object if doing so changes results observable by another thread.

However, "used by multiple threads" is not always identical to escape by a simple syntactic rule. The compiler analyzes reference paths and actual observability. In application programming, treat objects published through shared state as objects that must exist, and never rely on an escape analysis optimization for correctness.

## 7. Object Identity and Operations Affecting Scalar Replacement

Java objects have identity. Two distinct objects can hold identical field values and still not be the same object. Certain operations make identity observable:

- Reference comparison with `==`.
- Calling `System.identityHashCode(object)`.
- Synchronizing on the object with `synchronized (object)`.
- Returning the object or storing its reference in another structure.
- Using reflection, JNI, or other APIs that can observe identity/monitors.

The compiler must preserve the results of these operations. In some cases, it can prove identity cannot be observed and still optimize; in other cases, the object must be materialized as a real object.

### 7.1. Lock Elimination

If a synchronized object cannot escape and no other thread can see its monitor, the compiler can eliminate unnecessary lock/unlock operations. This is **lock elimination**, an optimization tied to escape analysis information.

Example:

```java
static int updateLocalValue(int input) {
    StringBuilder builder = new StringBuilder();
    synchronized (builder) {
        builder.append(input);
        return builder.length();
    }
}
```

If `builder` does not escape and cannot be accessed by another thread, the lock may be observably unnecessary. The JIT can eliminate synchronization along with the allocation if optimization conditions are met. This is a compiler decision, not a Java language guarantee.

### 7.2. Identity Hash Code

`System.identityHashCode()` requires a hash value tied to object identity. If an object has not been materialized and identity becomes observable, the runtime must preserve the correct result. Depending on the compiler and situation, this operation may limit scalar replacement or trigger object materialization when needed.

Do not use `identityHashCode()` to infer an object's memory address. The hash value is not the object's address.

## 8. Deoptimization and Materialization: Objects Can Be Reconstructed When Needed

The JIT can eliminate the physical object in optimized code while keeping metadata to reconstruct Java state. A scalar-replaced object is sometimes called a **virtual object** in compiler terminology: the program can be interpreted as if the object existed, even though no corresponding allocation occurred on the current machine execution path.

If the JVM needs to fall back to interpreter-compatible execution or provide state for a special runtime event, it can **deoptimize**. During that process, the JVM uses metadata and current scalar values to materialize the object if required.

Conceptual example:

1. The JIT eliminates the `new Point()` allocation and keeps `x`, `y` as scalar values.
2. An optimization assumption no longer holds, or the runtime needs an interpreter-compatible state.
3. The JVM deoptimizes the affected code region.
4. The JVM reconstructs the Java frame and can create the actual object from scalar values to preserve observable state.

Deoptimization does not mean every eliminated object is always reconstructed. It happens only when the runtime needs that state and metadata supports reconstruction.

## 9. When Does Allocation Optimization Actually Happen?

Merely writing `new` inside a method does not guarantee the allocation will be eliminated. Several conditions typically influence this:

- The method or execution path must be hot enough to be JIT-compiled with optimizations.
- The compiler must have enough information to analyze reference flow.
- The object must not be used in ways that make its identity or state observable outside the optimization scope.
- Relevant calls may need to be inlined so the compiler sees the full object path.
- Object size and structure must fall within the compiler's optimization capabilities.
- JDK version, tiered compilation, compiler choice, and runtime flags can affect the decision.

A short run may rely primarily on the interpreter or lower compilation tiers. Thus, results from the first few iterations are insufficient to conclude whether escape analysis is or is not working.

## 10. Measurement: Did Allocation Decrease, or Is the Object Just on the Stack?

There is no standard Java API to ask directly, "Was this object moved to the stack?" Verification must rely on multiple forms of evidence:

| Tool/Method | What it can show | What it cannot prove |
|---|---|---|
| JMH benchmark | Allocation rate, throughput, and latency under controlled workloads | That a specific object resides on the stack |
| JFR allocation events | Class types and allocation sites recorded per configuration | All allocations that were eliminated or never existed |
| Allocation profiler | Call sites generating observable allocations | Exact physical location of every object at every instant |
| Heap dump | Objects alive and retained at dump time | Temporary objects already allocated and collected or scalar-replaced |
| `PrintInlining`/compilation log | Methods compiled and inlining decisions on HotSpot | By itself, that a specific allocation was eliminated |
| JOL | Object layout of an actual object created on that JVM | Whether the compiler will scalar-replace objects in another workload |

### 10.1. Using JMH to Measure Allocation Rate

JMH is a Java benchmarking framework that controls warm-up, forks, measurement, and dead-code elimination. An illustrative benchmark:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Fork;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(3)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class EscapeAnalysisBenchmark {
    static class Pair {
        int left;
        int right;
    }

    @Benchmark
    public int localPair() {
        Pair pair = new Pair();
        pair.left = 10;
        pair.right = 20;
        return pair.left + pair.right;
    }

    @Benchmark
    public Pair returnedPair() {
        Pair pair = new Pair();
        pair.left = 10;
        pair.right = 20;
        return pair;
    }
}
```

This is a starting example for testing, not a complete benchmark for every application. `localPair()` has a high chance of being scalar-replaced because the object does not escape the method. `returnedPair()` returns the object to the harness, so the allocation generally remains observable. JMH uses return values to prevent dead-code elimination, yet you should inspect allocation profiler output rather than looking only at time.

Run JMH with the GC profiler (after configuring the appropriate JMH dependencies/plugins):

```bash
java -jar target/benchmarks.jar EscapeAnalysisBenchmark -prof gc
```

Metrics such as `gc.alloc.rate` and `gc.alloc.rate.norm` help observe allocation volume in the benchmark. Results depend on JDK, compiler, forks, workload, and environment; compare across multiple runs with identical configuration.

### 10.2. Using JFR to View Remaining Allocations

On HotSpot supporting JFR, you can record:

```bash
jcmd 24680 JFR.start name=allocation-check settings=profile duration=60s filename=allocation-check.jfr
```

Open the `.jfr` file in Java Mission Control and inspect allocation events, such as `ObjectAllocationSample`; some versions/configurations also include events for allocations inside and outside TLABs. Sampling events do not record every allocation and may omit allocations eliminated by the compiler before creating a real object.

JFR reveals actual allocations observed at runtime under the recording configuration. It does not display a scalar-replaced object as an object living on the stack, because that object has no physical allocation to record.

### 10.3. JIT Logs on HotSpot

You can view compilation and inlining with:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
```

Logs help verify whether a method was compiled and whether calls were inlined. However, `PrintInlining` is not a complete report of every allocation elimination. Output varies across HotSpot versions and can be very verbose.

Some HotSpot builds have internal diagnostic flags related to escape analysis or allocation elimination, but they are not available in all distributions, particularly product builds. Do not depend on those internal flags as a stable interface.

## 11. Disabling Escape Analysis as a Controlled Experiment

On some HotSpot builds, you can run the same benchmark with `-XX:-DoEscapeAnalysis` to observe the impact of escape analysis:

```bash
java -XX:-DoEscapeAnalysis -jar target/benchmarks.jar EscapeAnalysisBenchmark -prof gc
```

Compare against the default run while keeping the exact same JDK version, fork count, warm-up, heap, and environment. This flag affects a group of optimizations and can influence other execution paths, so differences are not always solely due to one specific allocation.

Never use disabling escape analysis as a production configuration just to force objects to "live on the heap." It is a diagnostic experiment, not a way to control object placement under Java's contract.

## 12. Why Does a Heap Dump Not Prove an Object Was Moved to the Stack?

A heap dump primarily describes objects existing and reachable on the heap at dump time. It may omit:

- Temporary objects already created and reclaimed before the dump.
- Allocations eliminated by the JIT via scalar replacement.
- Scalar values kept by the compiler in registers or temporary storage slots.
- Virtual object states not yet materialized in optimized code.

Conversely, an object appearing in a heap dump proves it existed on the heap at dump time, but does not mean every invocation of that method must allocate that object. The JIT can select different execution paths depending on profiles and compilation state.

When analyzing allocations, combine heap dumps (live objects), JFR/allocation profilers (allocations observed over time), and JMH (allocation rate under controlled workloads).

## 13. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Local variables hold objects, so objects live on the stack | Local variables typically hold references; objects are still allocated on the heap when physically allocated |
| Escape analysis moves every non-escaping object onto the stack | Escape analysis supplies information; HotSpot typically uses scalar replacement to eliminate object allocations |
| TLAB is part of the thread stack | TLAB is a thread-private allocation area located inside the Java heap |
| Objects created inside a method are always collected when the method returns | Objects live by reachability, not by lexical method scope |
| Returning an object from a method always prevents scalar replacement | Inlining can let the compiler analyze across the caller and still eliminate the allocation |
| Every non-escaping object is guaranteed to be eliminated | The JIT only optimizes when code is hot enough and compiler/heuristics support it |
| Scalar replacement means the complete object lives in registers or on the stack | Fields can become separate scalars; a physical object no longer necessarily exists |
| Absence of an object in a heap dump means it lived on the stack | The object may never have been allocated, was already collected, or was unreachable at dump time |
| JFR not recording an object means the object lives on the stack | This can be due to sampling, event configuration, or eliminated allocation; it does not identify physical placement |

## 14. Workflow for Analyzing Allocations in an Application

1. **Identify the workload:** locate code paths creating many objects and determine whether those objects genuinely cause GC pressure.
2. **Measure baseline:** use JFR, an allocation profiler, or JMH to record allocation rate and call sites.
3. **Check JIT:** verify whether methods are hot and compiled; inspect inlining decisions if needed.
4. **Trace reference flow:** check whether objects are returned, stored in fields, added to collections, shared across threads, or passed to external APIs.
5. **Look for scalar replacement opportunities:** check whether objects can be purely internal and their fields processed separately.
6. **Compare under control:** benchmark default settings and, if needed, test with escape analysis disabled on HotSpot to evaluate impact.
7. **Re-measure in realistic workloads:** confirm allocation rate, GC activity, CPU, and latency after changes.
8. **Keep code readable:** avoid adding object pooling or complex structures purely on the assumption that the JVM does not optimize allocations.

## 15. Self-Check Questions

1. Distinguish the JVM stack, Java heap, and TLAB.
2. Why does a reference in a local variable not prove the object is on the stack?
3. What does escape analysis tell the compiler?
4. How does scalar replacement differ from stack allocation?
5. Why can HotSpot eliminate an allocation even when the creating method returns the object to a caller?
6. Which operations make object identity observable?
7. How does lock elimination relate to escape analysis?
8. Under what circumstances can deoptimization materialize a virtual object?
9. Why can a heap dump not prove an object was moved onto the stack?
10. How do JMH, JFR, and JIT compilation logs complement each other when investigating allocations?

## 16. Key Takeaways

Java objects are normally allocated on the heap; their references may reside in frame local variables or in registers when JIT-optimized. Escape analysis helps the compiler determine whether an object escapes the observable scope. HotSpot can use scalar replacement to eliminate the object allocation and handle fields as separate values. This is not moving every non-escaping object onto the stack. To verify effectiveness, measure allocations with JMH/JFR, inspect JIT behavior, and validate against realistic workloads instead of inferring from local variable placement or a standalone heap dump.
