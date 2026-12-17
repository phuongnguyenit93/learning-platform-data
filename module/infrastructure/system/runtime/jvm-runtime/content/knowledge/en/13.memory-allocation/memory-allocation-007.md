# Escape Analysis, Scalar Replacement, and Conditions for Allocation Elimination

## Lesson Objectives

In Java, a `new` expression is commonly understood as creating an object on the heap. However, at runtime, the JIT compiler can analyze how an object is used and prove that it does not escape the observable scope. The compiler can then eliminate the allocation by replacing the object with individual values in registers or stack slots. This technique is called **scalar replacement**, typically enabled by **escape analysis**.

This optimization can reduce allocation rate, garbage collection pressure, and synchronization cost. Yet it depends on JIT-compiled code, runtime profiles, inlining capability, and how the object is used. Seeing `new` in source code or bytecode is not enough to conclude an object is physically allocated on every call.

After this lesson, you will be able to:

- Explain escape analysis and object escape levels.
- Distinguish non-escaping objects, call-escaping objects, and globally/thread-escaping objects.
- Describe scalar replacement and why it differs from stack allocation.
- Identify conditions that allow the JIT to eliminate allocations.
- Understand the roles of inlining, deoptimization, and materialization.
- Analyze cases that prevent an object from being scalar-replaced.
- Measure impact using JMH, JFR, GC/allocation metrics, and HotSpot tools.

## 1. What Problem Does Escape Analysis Solve?

Escape analysis is a static analysis technique performed during compilation to determine where an object can be accessed from and whether it escapes the scope under analysis. In HotSpot, the JIT compiler uses this information to decide which allocations or synchronization operations can be eliminated without altering program semantics.

Consider this example:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceLikeValue(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
```

The `point` object is only created, its two fields are read, and then it is never used again. It is not returned, stored in a long-lived field, placed in a collection, or shared with another thread. If the JIT has enough information to prove this, it can replace the two fields with two numeric values and compute the expression directly.

Conceptually, the optimized code may correspond to:

```java
static int distanceLikeValueOptimized(int x, int y) {
    int pointX = x;
    int pointY = y;
    return pointX * pointX + pointY * pointY;
}
```

This only illustrates the optimization result. The JIT does not literally emit a new Java method like this; it can keep values in registers and eliminate the object header, allocation, and field accesses.

### 1.1. What Does "Escape" Mean?

An object is considered to escape the analyzed scope if a reference to it can be used outside that scope. Common examples:

- Returning the object to a caller.
- Storing the object into a static field or a longer-lived object.
- Storing the object into a field of another object that may escape.
- Inserting the object into a collection or registry held outside the current scope.
- Passing the object to a call where the compiler cannot determine how the parameter is used.
- Sharing the object with another thread.

Not every method call makes an object escape. If the JIT can inline the callee and further analyze how the callee uses the parameter, the object can still be proven not to escape the overall compiled code region being optimized.

### 1.2. Analysis Scope Does Not Necessarily Match One Source Method

Escape analysis operates on the code graph analyzed by the compiler. Inlining can expand the analysis scope across method boundaries. Thus, an object returned from a helper method can still be scalar-replaced if the call site is inlined and the object is only used locally within the merged code.

Conversely, an object not returned in source code can still escape if it is stored in a static field, passed to an API that retains references, or captured by a longer-lived task.

## 2. Escape Levels

In HotSpot, escape analysis classifies objects by escape level. Internal names and representations can vary across versions, but the conceptual model is commonly described with three levels:

| Level | General meaning | Example |
|---|---|---|
| `NoEscape` | Object does not escape the method or compilation scope under analysis | Create object, read fields, and return a primitive value |
| `ArgEscape` | Object is passed as an argument to a method call; escape depends on whether the compiler understands the callee and reference flow | Pass object to a helper method or analyzed/inlined API |
| `GlobalEscape` | Object may escape the current scope/thread or be stored in a long-lived location | Store in a static field, return outside the analyzed region, share with another thread |

This is a conceptual model of HotSpot behavior, not a Java API that applications can query on individual objects. Exact boundaries depend on the call graph and optimizations performed by the compiler.

### 2.1. Non-Escaping Object

```java
static int sum(Point point) {
    return point.x + point.y;
}

static int calculate(int x, int y) {
    Point point = new Point(x, y);
    return sum(point);
}
```

If `sum()` is inlined into `calculate()`, the compiler can see that `point` is only used to read two fields. The object does not need to exist as a separate heap object in the optimized machine code.

### 2.2. Object Escaping via Return Value

```java
static Point createPoint(int x, int y) {
    return new Point(x, y);
}
```

If an object is returned across an execution boundary and the caller keeps it for later use, the object must have an appropriate observable representation. In the general case, the allocation is preserved.

However, if the call to `createPoint()` is inlined into a caller that only reads fields and discards the object, the JIT can eliminate the allocation. Therefore, "returned from a method" does not always mean the object escapes the entire optimized code region.

### 2.3. Object Escaping via a Static Field

```java
final class PointRegistry {
    static Point latest;
}

static void publish(int x, int y) {
    PointRegistry.latest = new Point(x, y);
}
```

Static fields can be accessed from other parts of the program and live as long as the class. An object published there is no longer a method-local temporary. This is a clear escape; the JIT cannot simply eliminate the object if observable behavior requires that field to hold the reference.

### 2.4. Object Escaping Across Threads

```java
import java.util.concurrent.Executor;

static void processAsync(Executor executor, int x, int y) {
    Point point = new Point(x, y);
    executor.execute(() -> consume(point));
}

static void consume(Point point) {
    System.out.println(point.x + point.y);
}
```

The task may run after `processAsync()` returns and on another thread. The closure captures `point`, so the object outlives the method. If the executor or task can observe the object, the allocation cannot be eliminated via ordinary scalar replacement.

## 3. What Is Scalar Replacement?

Scalar replacement is an optimization where the compiler replaces a non-escaping object with individual values representing its fields. Instead of allocating an object with a header and fields on the heap, the JIT can hold each value in CPU registers or stack slots in machine code.

Example:

```java
final class Rectangle {
    final int width;
    final int height;

    Rectangle(int width, int height) {
        this.width = width;
        this.height = height;
    }

    int area() {
        return width * height;
    }
}

static int areaOf(int width, int height) {
    Rectangle rectangle = new Rectangle(width, height);
    return rectangle.area();
}
```

If the constructor and `area()` are inlined, the JIT can replace the fields with the already available `width` and `height` values and perform the multiplication directly. In that optimized code path, the `Rectangle` allocation may disappear completely.

### 3.1. Splitting an Object into Scalars

Suppose an object has three fields:

```java
final class Measurement {
    final int count;
    final long total;
    final boolean valid;

    Measurement(int count, long total, boolean valid) {
        this.count = count;
        this.total = total;
        this.valid = valid;
    }
}
```

If the object does not escape and all operations can be analyzed, the compiler can represent its state using separate `count`, `total`, and `valid` values. The object header, pointer to the object, and field reads through the reference can vanish.

This does not mean the JVM creates an object and places it on the Java stack. In HotSpot, the common optimization is **eliminating the object allocation entirely and keeping the fields as scalars**. If the object genuinely needs to exist and be observed as an object, the JVM still needs a valid object representation.

### 3.2. Scalar Replacement Differs from Stack Allocation

Two ideas are frequently confused:

| Technique | What happens |
|---|---|
| Stack allocation | The object still exists as a complete object, but its memory lives on the stack |
| Scalar replacement | The object no longer needs to exist as a complete object; fields are replaced by individual values |

HotSpot is typically described as using escape analysis to enable scalar replacement and allocation elimination, rather than simply relocating heap objects onto the Java thread stack. Do not explain every non-escaping object as "allocated on the stack."

### 3.3. Arrays Can Also Be Optimized in Some Cases

Some compilers can scalar-replace small arrays when size and access patterns are statically known, though this capability depends on implementation and code shape. Do not assume every local array is eliminated. Large arrays, dynamic sizes, or arrays passed to unanalyzable calls are typically difficult to optimize this way.

## 4. Conditions That Help the JIT Eliminate Allocations

Escape analysis only supplies information. To eliminate an allocation, the compiler must also prove that operations on the object can be replaced with scalars without altering Java behavior.

Typically favorable conditions:

1. The object does not escape the code region being analyzed by the compiler.
2. Constructors and methods using the object can be inlined or analyzed deeply enough.
3. Fields are read/written in ways the compiler can track.
4. No identity operation forces the object to exist as an observable entity on that execution path.
5. Control-flow branches and object states can be represented accurately.
6. The method reaches a JIT compilation tier that performs the optimization.

These conditions are practical descriptions, not guarantees from the Java specification. The final decision depends on the compiler, JDK version, CPU architecture, profile, and runtime configuration.

### 4.1. Inlining Is Often the Decisive Factor

Example:

```java
static int calculate(int value) {
    Point point = new Point(value, value + 1);
    return helper(point);
}

static int helper(Point point) {
    return point.x + point.y;
}
```

If `helper()` is inlined, the compiler sees the complete usage of `point`. If the call is not inlined and the compiler lacks strong knowledge about the callee, the object may be treated as escaping via argument and the allocation is kept.

Inlining has limits on method size, call frequency, complexity, and compiler budgets. A helper that is too large, overly polymorphic, or unstable may fail to inline. In that case scalar replacement may not occur even if the source code looks simple.

### 4.2. Constructors Can Be Inlined

A Java constructor is also a special method call. If a constructor is small and can be inlined, the compiler sees which values initialize the fields. This helps scalar replacement track object state accurately.

A constructor with observable side effects—such as storing `this` into a static registry, registering a listener, or calling an external API that retains the reference—can cause the object to escape. Complex or uninlinable constructors can also reduce optimization opportunities.

### 4.3. Object Identity Can Prevent Scalar Replacement

Scalar replacement substitutes field values for the object. If the program observes the object's identity, the compiler must preserve that behavior.

Example:

```java
static boolean sameIdentity(int x) {
    Point first = new Point(x, x);
    Point second = new Point(x, x);
    return first == second;
}
```

The result must be `false` because two `new` operations create two distinct objects. The compiler can fold the expression to constant `false` if proven, but it cannot arbitrarily merge two objects into one if doing so alters observable identity.

Operations like `System.identityHashCode(object)`, storing references in observable structures, `==` comparisons, or passing the object into identity-retaining APIs can hinder scalar replacement or require the compiler to retain/materialize the object. Exact results depend on the code path and optimizations.

## 5. Lock Elimination and Related Optimizations

Escape analysis can help eliminate more than just allocations. It also provides information to remove unnecessary synchronization operations.

Example:

```java
static int readValue(int x) {
    StringBuilder builder = new StringBuilder();
    synchronized (builder) {
        builder.append(x);
        return builder.length();
    }
}
```

If `builder` does not escape and no other thread can obtain a reference to it, the monitor lock cannot provide meaningful synchronization across threads. The JIT can eliminate the lock/unlock operations in the optimized code path. This is **lock elimination**.

Lock elimination is a related optimization, not synonymous with scalar replacement. The compiler can eliminate locks while still allocating the object; conversely, a scalar-replaced object usually needs no physical monitor for eliminated operations.

**Lock coarsening** is a different technique: multiple adjacent lock regions may be merged into a single larger lock region to reduce lock/unlock overhead. Do not confuse lock coarsening with escape analysis or scalar replacement.

## 6. Cases That Commonly Prevent Scalar Replacement

Not every local object is eliminated. Several code patterns make it hard for the compiler to prove non-escape or require preserving identity:

| Usage pattern | Why it can prevent optimization |
|---|---|
| Returning the object from the analyzed code region | Caller may retain or share the reference |
| Storing into a static field or a long-lived object's field | Object may be accessed after the method returns |
| Inserting into a collection/cache/registry | Container may retain the object longer |
| Passing to native/JNI or unanalyzable APIs | Compiler lacks full visibility into how the reference is retained/used |
| Passing through uninlined or hard-to-analyze polymorphic calls | Full callee usage of the object is invisible |
| Capturing in an async lambda/task | Task may keep the object alive after the creating method finishes |
| Sharing with another thread | Object must have observable identity and state across threads |
| Using identity hash or identity-sensitive operations | Compiler may need a stable object header/identity |
| Exposing via reflection or dynamic APIs | Difficult to prove object is accessed only through known fields |
| Overly complex control flow | Analysis may fail to prove properties across all paths |

These patterns are not absolute prohibitions. The JIT can still optimize some cases if inlining and analysis are strong enough. Conversely, even a short snippet may fail to optimize if it hits one unanalyzable call or an unfavorable profile.

## 7. Deoptimization and Materialization

A natural question is: if the JIT eliminated an object, what happens when the JVM must fall back to the interpreter or reconstruct a Java stack frame?

HotSpot retains debug/scope metadata to reconstruct Java state at deoptimization points. If an object was scalar-replaced yet later needs to appear as a real object to continue execution per Java semantics, the JVM can **materialize** the object from the held scalar values.

For example, optimized code might hold:

```text
point.x = 10
point.y = 20
```

instead of a `point` reference. When deoptimization must restore the Java frame, the runtime can allocate the corresponding object, populate its fields, and resume execution in the interpreter or another code version.

This lets the JIT optimize aggressively while preserving deoptimization capability and observable program semantics. It also explains why an object might never be allocated on the normal optimized path yet still be created during a deoptimization event.

Deoptimization does not necessarily occur on every exception or GC. It usually relates to an optimization assumption no longer holding, such as an unexpected receiver type, invalidated dependency, or failed guard condition.

## 8. Escape Analysis Is a JIT Optimization, Not a Java Language Rule

The Java specification does not require a JVM to perform escape analysis or scalar replacement. Two programs with identical Java semantics can exhibit different allocation behavior depending on the JVM, compiler, JDK version, compilation tier, and workload.

This has several consequences:

- Bytecode can still contain `new`, `dup`, and `invokespecial` even if the JIT later eliminates the allocation.
- `javap -c` shows the bytecode emitted by the Java compiler, not whether an object is allocated in JIT machine code.
- A short-lived program may finish before a method gets hot enough to be optimized.
- The interpreter and lower compilation tiers may not apply the same optimizations as C2.
- On HotSpot, escape analysis and scalar replacement are typically tied to the C2 optimizing compiler; capabilities of C1, Graal, or other JVMs depend on implementation and version.

Therefore, when analyzing performance, measure on the target JDK and a production-like workload. Do not rely on a bytecode listing or a single-run example to conclude allocations have vanished.

## 9. Observing Escape Analysis and Allocation on HotSpot

### 9.1. Checking JVM Flags

On HotSpot, escape analysis is typically enabled by default in modern server compiler configurations. You can check runtime flags:

```bash
jcmd <pid> VM.flags -all
```

Look for flags such as:

- `DoEscapeAnalysis`: enables/disables escape analysis.
- `EliminateAllocations`: controls allocation elimination optimization on supporting builds.
- `EliminateLocks`: controls lock elimination on supporting builds.
- `TieredCompilation`: enables/disables tiered compilation.

Names, mutability, and defaults depend on the JDK/HotSpot build. You can inspect flags before running with:

```bash
java -XX:+PrintFlagsFinal -version
```

Not every JVM implementation has these flags. Do not apply HotSpot flags to OpenJ9, GraalVM Native Image, or other runtimes without checking their documentation.

### 9.2. Comparing With and Without Escape Analysis

In a HotSpot test environment, you can run the same workload with default settings and with escape analysis disabled:

```bash
java -XX:+DoEscapeAnalysis -jar benchmark.jar
java -XX:-DoEscapeAnalysis -jar benchmark.jar
```

This is a diagnostic comparison, not a recommendation to disable EA in production. Results must be interpreted carefully because disabling EA can affect related optimizations, compilation decisions, and lock elimination. Keep JDK, heap, CPU, workload, warmup, and measurement identical across runs.

If a flag is unsupported or immutable in that environment, verify with `PrintFlagsFinal`/`VM.flags -all` and use tools suitable for that JDK.

### 9.3. Diagnostic Flags Are Not Always Available in Production JDKs

Some debug or fastdebug HotSpot builds support internal flags like `PrintEscapeAnalysis` or `PrintEliminateAllocations`. These flags are typically absent in common product builds and may be rejected by standard JDK distributions.

If you want to try diagnostic flags, check first:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintFlagsFinal -version
```

Do not assume `-XX:+PrintEscapeAnalysis` or `-XX:+PrintEliminateAllocations` works on every JDK. Never make internal debug flags an operational dependency of an application.

### 9.4. Compilation Logs and Inlining

On HotSpot you can enable:

```bash
java -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
```

These logs help determine whether a method was compiled and whether helpers/constructors were inlined. Output varies by version and can be very large. Seeing a method compiled does not prove a specific allocation was eliminated; combine with allocation measurements and/or deeper compiler tools.

## 10. Measuring Allocation with JFR and GC Metrics

### 10.1. Java Flight Recorder

JFR can record allocation events such as in-TLAB or out-of-TLAB object allocations, along with stack traces and class information when appropriate events are configured. Event names and recording granularity depend on the JDK, recording profile, and sampling settings.

Start a recording on a running process:

```bash
jcmd <pid> JFR.start name=allocation-study settings=profile duration=120s filename=allocation-study.jfr
```

Inspect summary and metadata:

```bash
jfr summary allocation-study.jfr
jfr metadata allocation-study.jfr
```

If the recording contains relevant allocation events, you can view them:

```bash
jfr print --events jdk.ObjectAllocationInNewTLAB,jdk.ObjectAllocationOutsideTLAB allocation-study.jfr
```

Some JDK versions have different allocation events or sampling mechanisms. Check the recording's metadata. Allocation events may be sampled or thresholded, so not every object appears in the `.jfr` file. The absence of an allocation event is not sufficient proof that an object was scalar-replaced.

### 10.2. Allocation Rate and GC

Escape analysis can reduce the number of physically allocated objects, thereby lowering allocation rate and GC frequency. Monitor:

- Allocated bytes per second or bytes per operation.
- Object counts and allocation sizes by stack trace.
- Young GC frequency and post-GC live data.
- CPU time spent in compiler and GC.
- Workload throughput and latency.

If allocation rate drops without improving throughput, the bottleneck may lie in CPU, I/O, another lock, or JIT cost. If GC drops while latency rises, inspect compilation/deoptimization and other workload changes.

### 10.3. JFR Does Not Directly Display Every Scalar Replacement Decision

JFR primarily shows allocations that were actually recorded and related runtime events. It generally does not emit a line saying "object X was scalar-replaced" for each object. To evaluate, compare workload allocation profiles, check inlining/compilation, and use compiler diagnostics if supported by your JDK build.

## 11. Writing Proper Benchmarks to Test Scalar Replacement

Microbenchmarks can easily mislead if the compiler optimizes away the entire computation, or if the benchmark accidentally lets the object escape.

Example with JMH:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;

@State(Scope.Thread)
public class EscapeAnalysisBenchmark {
    static final class Pair {
        final int left;
        final int right;

        Pair(int left, int right) {
            this.left = left;
            this.right = right;
        }
    }

    private int input = 17;

    @Benchmark
    public int localPair() {
        Pair pair = new Pair(input, input + 1);
        return pair.left + pair.right;
    }

    @Benchmark
    public Pair returnedPair() {
        return new Pair(input, input + 1);
    }
}
```

`localPair()` only returns a primitive computed from fields, giving the JIT an opportunity to scalar-replace `Pair` if the method is hot enough and the compiler optimizes it. `returnedPair()` returns the object to the JMH harness, so the object must exist for the harness to consume the result and generally cannot be eliminated in the same way.

This example only illustrates benchmark design; results must be measured with JMH, proper warmup, and measurement iterations. JMH consumes benchmark results to curb dead-code elimination, yet returning the object still changes escape behavior. Do not compare two benchmarks and attribute differences solely to scalar replacement if workloads and return shapes are not equivalent.

### 11.1. Common Benchmarking Mistakes

- **No warmup:** methods have not yet been JIT-compiled or reached steady optimization tiers.
- **Dead-code elimination:** unused results let the compiler remove the entire calculation.
- **Constant folding:** the compiler precomputes expressions if inputs never vary.
- **Accidental object escape:** storing objects in static fields, returning them, or passing them to consumers alters EA conditions.
- **Single-run measurement:** noise from OS, CPU frequency, GC, and JIT makes results unstable.
- **Disabling EA via flags and comparing across mismatched runs:** without matching environment and warmup, results are incomparable.

Use multiple forks, explicit warmup/measurement phases, proper allocation profilers, and multiple independent signals.

## 12. Combined Example: Local, Returned, and Published Objects

```java
public final class EscapeCases {
    static final class Pair {
        final int left;
        final int right;

        Pair(int left, int right) {
            this.left = left;
            this.right = right;
        }

        int sum() {
            return left + right;
        }
    }

    private static Pair published;

    // Object is only used locally.
    static int local(int x) {
        Pair pair = new Pair(x, x + 1);
        return pair.sum();
    }

    // Object is returned to caller.
    static Pair returned(int x) {
        return new Pair(x, x + 1);
    }

    // Object is stored into a static field.
    static void publish(int x) {
        published = new Pair(x, x + 1);
    }

    public static void main(String[] args) {
        System.out.println(local(10));
        Pair pair = returned(20);
        System.out.println(pair.sum());
        publish(30);
        System.out.println(published.sum());
    }
}
```

Analysis:

| Method | Escape level in source | Optimization opportunity |
|---|---|---|
| `local` | Does not escape if helper is analyzed in the same code region | Candidate for scalar replacement |
| `returned` | Returns reference to caller | Usually must keep the object if caller observes/retains it; can be optimized if call site is inlined and object is only used locally afterward |
| `publish` | Stores into static field | Object clearly escapes; allocation typically must be kept |

Run a benchmark or sustained workload instead of running `main` once. The JIT may not optimize a method if it has not become hot enough.

## 13. Workflow for Investigating Unexpected Allocations

When a small object is allocated heavily and you suspect EA is not working:

1. **Confirm actual allocations.** Use JFR or an allocation profiler to identify the class, stack trace, and bytes/op.
2. **Confirm the method is hot.** Check compilation logs to see if the method is JIT-compiled at an appropriate tier.
3. **Check inlining.** Verify whether constructors, helper methods, and accessors are inlined.
4. **Trace all escape paths.** Look for returns, static/instance fields, collections, callbacks, tasks, threads, native calls, and unanalyzable calls.
5. **Check identity.** Look for `==`, `identityHashCode`, monitors, or APIs preserving object identity.
6. **Check branches and profiles.** Polymorphic workloads or complex branching can prevent the compiler from optimizing as expected.
7. **Create an isolated benchmark.** Use JMH with consumed results, warmup, and multiple forks.
8. **Run controlled comparisons.** If supported by the runtime, compare default EA with EA disabled in a test environment.
9. **Re-measure on real workloads.** Verify allocation rate, GC, CPU, and latency change as expected.

Do not rewrite code solely to "force" scalar replacement without data. Small allocations in a TLAB are already low-cost; sometimes clear, maintainable design matters more than trying to eliminate an object outside the hot path.

## 14. Misconceptions to Avoid

- **"All local objects live on the stack."** HotSpot typically eliminates allocations via scalar replacement; it does not by default relocate complete objects onto the stack.
- **"Seeing `new` in `javap` means a heap allocation always happens."** The JIT can eliminate allocations after analyzing bytecode.
- **"Not returning an object means it does not escape."** Static fields, collections, callbacks, tasks, or other calls can still retain the object.
- **"Passing an object to a method always makes it escape."** Inlining and callee analysis can prove the object still does not escape.
- **"Escape analysis always eliminates allocations."** The compiler needs sufficient information and may skip optimization due to analysis or budget limits.
- **"Scalar replacement and lock elimination are the same."** They are distinct optimizations, even though both can rely on escape information.
- **"No allocation event in JFR means the object was scalar-replaced."** Events may be sampled or omitted by recording configuration.
- **"Disabling EA is a production fix when allocation is high."** It is only a diagnostic test; disabling EA can increase allocations and lock overhead.
- **"Deoptimization breaks the program if an object was eliminated."** The JVM can materialize the object from scalar state to restore Java semantics.

## Key Takeaways

Escape analysis determines whether an object can escape the code scope being analyzed by the JIT. When an object does not escape and its usage is trackable, the compiler can scalar-replace it: substituting individual field values for the object and eliminating the allocation. This does not mean the object was moved onto the Java stack. Inlining constructors/helpers often expands analysis scope; static fields, returns out of the optimized region, async tasks, other threads, native calls, and identity-sensitive operations can block optimization. Deoptimization can materialize objects when restoring a Java frame. Measure allocations with JFR/profilers and warmed-up JMH benchmarks; `javap` only shows bytecode, not final allocations in JIT machine code.
