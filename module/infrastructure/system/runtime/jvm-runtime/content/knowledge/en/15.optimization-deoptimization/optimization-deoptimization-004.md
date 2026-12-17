# Bounds Check, Allocation, and Lock Elimination When Eligible

## 1. Why can the JIT eliminate work while keeping the program correct?

A Java program often performs protective operations to uphold semantics: checking indices before array accesses, allocating objects to represent intermediate values, or acquiring monitors upon entering `synchronized` blocks. These operations carry language-level meaning, yet they do not always need to produce separate machine work on every execution.

The Just-In-Time (JIT) compiler analyzes bytecode, runtime profiles, and data relationships to find operations that can be proven redundant within a specific execution scope. If it proves that removing an operation does not change the result, exceptions, side-effect order, visibility, or observable synchronization behavior, the compiler can eliminate it.

This lesson focuses on three optimization groups:

- **Bounds-check elimination:** omitting array index checks when the compiler proves indices are always within bounds.
- **Allocation elimination:** omitting physical allocation when an object does not escape and can be replaced with individual values; typically paired with escape analysis and scalar replacement.
- **Lock elimination:** omitting monitor operations when the compiler proves a lock object cannot be observed or contended by other threads.

These three optimizations frequently appear in HotSpot C2 and can work together with inlining, loop optimization, escape analysis, and speculative optimization. Actual decisions depend on JDK version, compiler tier, architecture, profile, configuration, and workload. There is no guarantee that a specific source pattern will always optimize identically across all JVMs.

Principle to remember: **the JIT optimizes based on proof and must preserve Java semantics.** Never manually delete checks or synchronization just because a single test run showed no failure.

```mermaid
flowchart TD
    A["Java source / bytecode"] --> B["Profile and data analysis"]
    B --> C["Prove safety conditions"]
    C --> D{"Can operation be eliminated?"}
    D -->|Yes| E["Emit optimized machine code"]
    D -->|No| F["Keep check / allocation / monitor"]
    E --> G["Guards or metadata if needed"]
    G --> H["Deoptimization when assumptions no longer hold"]
```

## 2. Array bounds-check elimination

### 2.1. What do bounds checks protect?

Java requires index checking on array accesses. For an array of length `a.length`, a valid index must satisfy:

```text
0 <= index && index < a.length
```

If the condition fails, the JVM must throw `ArrayIndexOutOfBoundsException`. If the array reference is `null`, the behavior must be `NullPointerException`. This is observable Java semantics, not an optional detail.

Example:

```java
static int read(int[] values, int index) {
    return values[index];
}
```

At the bytecode level, reading an `int` element is typically represented by an instruction such as `iaload`. The interpreter or corresponding machine code must ensure null and bounds checks before reading data.

If a loop performs millions of array accesses, bounds checking can become a notable cost. The JIT seeks to prove validity conditions from loop structure and relationships between indices and array lengths.

### 2.2. Standard loops help the compiler prove bounds

Example:

```java
static long sum(int[] values) {
    long total = 0;
    for (int i = 0; i < values.length; i++) {
        total += values[i];
    }
    return total;
}
```

In this loop:

- `i` starts at 0.
- Each iteration increments `i` by 1.
- The continuation condition is `i < values.length`.
- `values.length` is fixed for an already created array.
- No other index transformation occurs between the condition and the access.

The JIT can prove that on every execution of `values[i]`, index `i` stays within the valid range. Once proven, the compiler can eliminate repeated bounds checks or move necessary checks outside the loop.

Do not assert that every loop with this shape definitely has zero bounds checks remaining. The decision still depends on compiler, tier, code shape, profiles, branches, and how bytecode is optimized. Nevertheless, this loop shape is friendly to range-check elimination.

### 2.3. Using bytecode to understand the starting point

Compile and inspect bytecode:

```bash
javac ArraySum.java
javap -c -l ArraySum
```

Loop bytecode may contain instructions to load the index, compare against length, and access the array. Bytecode helps identify the source structure received by the compiler, but does not prove the final machine code keeps every one of those checks.

The JIT optimizes after the class is loaded and the method qualifies for compilation. Thus, to see whether checks remain in hot machine code, observe compiled code with appropriate tools rather than reading `javap` output alone.

### 2.4. Loop range check elimination and loop predication

HotSpot can analyze loops to determine the value range of induction variables. For steadily incrementing loops, the compiler can deduce the interval an index spans across the loop.

Related optimizations:

- **Range check elimination:** removing repeated checks once the index range is proven within bounds.
- **Loop predication:** hoisting checks before the loop as guards; if the guard succeeds, the inner loop path can omit the corresponding checks.
- **Loop optimization:** transforming loops so the compiler sees relationships between induction variables, exit conditions, and array accesses more clearly.

If an outer guard fails, the JVM must take a semantics-preserving path, such as using a more general code path or deoptimizing depending on the optimization form. Do not assume all bounds checks are removed by a single guard; implementation varies by case and HotSpot version.

### 2.5. Multiple arrays require separate proofs

Example:

```java
static void add(int[] left, int[] right, int[] output) {
    for (int i = 0; i < left.length; i++) {
        output[i] = left[i] + right[i];
    }
}
```

The condition `i < left.length` proves only that `left[i]` is valid. It does not prove `right[i]` or `output[i]` is valid, unless the compiler has enough information to prove their length relationships.

If an API requires all three arrays to have the same length, validate that contract:

```java
static void addChecked(int[] left, int[] right, int[] output) {
    if (left == null || right == null || output == null) {
        throw new NullPointerException();
    }
    if (left.length != right.length || left.length != output.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    for (int i = 0; i < left.length; i++) {
        output[i] = left[i] + right[i];
    }
}
```

Validating inputs once clarifies the API contract. Afterward, the JIT can leverage proven length relationships if the implementation and optimizer recognize them. Never delete length checks merely because current workloads pass equal-sized arrays.

If the API is intended to process the common intersection of arrays, use the minimum bound:

```java
static void addCommonPrefix(int[] left, int[] right, int[] output) {
    int length = Math.min(left.length, Math.min(right.length, output.length));
    for (int i = 0; i < length; i++) {
        output[i] = left[i] + right[i];
    }
}
```

This clearly expresses that only the common prefix is processed. The JIT can optimize bounds checks based on that bound, though optimization results should be measured on the actual runtime.

### 2.6. Transformed indices and overflow risk

Example:

```java
static int sumEveryOther(int[] values) {
    int total = 0;
    for (int i = 0; i < values.length; i += 2) {
        total += values[i];
    }
    return total;
}
```

This remains an analyzable induction variable. Yet with complex transformations like `values[i * 2 + offset]`, the compiler must prove lower bounds, upper bounds, and integer arithmetic overflow possibilities.

Never drop checks manually or rewrite index calculations into another expression without checking overflow. Java integer arithmetic wraps according to type rules; multiplying an index can produce negative or wrapped values if the domain is unconstrained.

### 2.7. When are bounds checks typically still needed?

The compiler may keep checks when:

- Indices come from arbitrary data without guards or range proofs.
- The loop contains multiple branches making the value domain hard to prove.
- Indices are modified by method calls or complex computations.
- The loop has non-standard steps or exit conditions.
- Multiple arrays have independent lengths with no proven relationship.
- Overflow or aliasing complicates analysis.
- The method is not hot enough for optimizing compilation.
- The compiler cannot apply the transformation in the current code shape.

Keeping bounds checks is not a bug. It is how the JVM ensures exceptions occur accurately under Java semantics.

## 3. Object allocation elimination

### 3.1. Escape analysis evaluates how far an object escapes

An object created with `new` can be referenced within a method, passed to another method, stored in a field, or returned to a caller. The JIT analyzes reference paths to determine whether the object escapes the scope controlled by the compiler.

Broad classifications:

- **No escape:** the reference is used only within the method/compiled scope and is never published outside.
- **Arg escape:** the reference is passed to another method; optimization depends on whether the compiler can inline or analyze the receiving method.
- **Global escape:** the reference is stored in a shared field, static field, global structure, returned outside, or published to another thread.

Exact naming and classification granularity vary by compiler. The core idea is that the compiler needs to know where and for how long the object can be observed.

### 3.2. Scalar replacement

If an object does not escape and operations on it can be replaced by direct operations on its fields, the JIT can apply **scalar replacement**. Instead of creating an object with a header and fields on the heap, the compiler keeps each field as a separate value in registers or stack slots when needed.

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

static int squaredDistance(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
```

If the `Point` object is only created, has its fields read, and never escapes the method, the compiler can replace object creation with two numeric values. Final machine code may compute directly from `x` and `y`.

This does not mean the JVM allocates objects on the stack as a language rule. Scalar replacement can make physical allocation disappear completely. The term "stack allocation" is often used in simplified explanations but should not be treated as an accurate description of all HotSpot implementations.

### 3.3. Inlining expands analysis scope

Consider:

```java
static int calculate(int value) {
    return helper(new Point(value, value + 1));
}

static int helper(Point point) {
    return point.x + point.y;
}
```

If the compiler inlines `helper` into `calculate`, it sees the entire usage path of `Point`. Escape analysis then has enough information to prove the object does not escape and can be scalar-replaced.

If `helper` is not inlined or is a method the compiler cannot analyze, the object may be considered escaping through that call and the allocation may be retained.

This is one reason inlining can indirectly reduce allocations. The benefit does not come solely from skipping method call overhead; it also enlarges the code region the compiler can analyze together.

### 3.4. Non-escaping objects that still are not scalar-replaced

Not every non-escaping object is guaranteed to be eliminated. The compiler may skip optimization when:

- The object has complex structure or size.
- Array or field accesses cannot be effectively scalarized by the optimizer.
- Object identity needs to be observed.
- The object is used in a way unsupported by current analysis.
- Code is not yet compiled with optimization or compiler budget is insufficient.
- A method is not inlined and the reference crosses an opaque boundary.

Thus, escape analysis is a prerequisite, not a promise that every local allocation disappears.

### 3.5. Allocation elimination and object identity

Java objects have identity. Operations like reference comparison with `==`, calling `System.identityHashCode`, or using the object as a monitor can make identity observable.

The JIT can eliminate allocation only if valid observations remain preserved. An object can be represented virtually in compiled code and materialized into a real object only when needed, provided Java behavior stays correct.

Do not rely on assuming two objects with identical field values are interchangeable. `equals` and object identity are two distinct concepts.

## 4. Lock elimination and monitor optimization

### 4.1. Why does synchronized have a cost?

A `synchronized` block uses an intrinsic monitor attached to an object. The JVM must ensure mutual exclusion and memory visibility under the Java Memory Model (JMM).

Example:

```java
synchronized (lock) {
    updateState();
}
```

Depending on situation and implementation, monitor operations may check lock state, update headers or lock records, perform atomic operations, enter a runtime slow path on contention, and coordinate with the scheduler when threads must wait.

Not every `synchronized` entry results in a syscall or context switch. HotSpot has optimized paths for uncontended locking; actual cost depends on monitor state, JDK version, architecture, and contention level.

### 4.2. Lock elimination when the lock object does not escape

If the JIT proves an object used as a monitor exists strictly within one thread's scope and no other thread can obtain a reference to it, the lock may be unnecessary for protecting mutual exclusion.

Example:

```java
static int compute(int value) {
    Object lock = new Object();

    synchronized (lock) {
        return value * 2;
    }
}
```

The newly created `lock` object is used only inside the method and never published. If the compiler proves no other thread can access the same monitor, locking provides no observable protection. The JIT can eliminate the allocation of `lock` as well as the corresponding monitor operations.

This is a conceptual example. Profiling and machine code inspection are required to know whether a specific JDK performs the optimization.

### 4.3. Escape analysis relates to lock elimination

Escape analysis does not serve only scalar replacement. It also tells the compiler whether a monitor object can be observed by other threads.

If the object does not escape, the compiler can deduce:

- No other thread holds the same reference to contend on the monitor.
- No synchronization communication happens through that monitor.
- Lock/unlock operations may be unnecessary for observable program behavior.

If the object is stored in a static field, shared field, shared collection, or passed to another thread, the compiler cannot rely on that simple thread-confined assumption.

### 4.4. Lock coarsening

Another optimization is **lock coarsening**: merging adjacent synchronized regions on the same monitor to reduce monitor entry/exit frequency.

Source example:

```java
synchronized (lock) {
    updateA();
}

synchronized (lock) {
    updateB();
}
```

If no observable action requires releasing the monitor between the two regions and the compiler proves order can be preserved, the JIT can merge them into a larger synchronized region:

```java
synchronized (lock) {
    updateA();
    updateB();
}
```

This illustrates the concept, not a source refactoring that is always equivalent in every case. In a Java program, another thread might interleave between the original two synchronized blocks. If that behavior is observable or required, the compiler must not merge the regions in a way that alters outcomes.

Lock coarsening is a runtime compiler decision; do not rewrite source code manually based on simplified examples.

### 4.5. Lock elimination differs from lock coarsening

| Optimization | What the compiler does | General condition |
|---|---|---|
| Lock elimination | Removes monitor enter/exit completely | Monitor cannot be observed/contended by other threads and removal does not change behavior |
| Lock coarsening | Merges multiple lock regions into a larger region | Lock region can be extended without altering observable synchronization behavior |
| Fast/lightweight locking | Reduces cost of still-needed lock operations | Depends on the JVM version's locking mechanism; does not mean lock elimination |

Locking names and mechanisms change across HotSpot versions. Do not assume all modern JDKs use the same mechanism as biased locking in older JDK releases.

### 4.6. Do not remove synchronized manually when the lock has meaning

A monitor can provide two critical properties:

- **Mutual exclusion:** only one thread at a time enters regions guarded by the same monitor.
- **Happens-before:** unlocking a monitor happens-before the next lock on the same monitor.

If multiple threads truly share state, removing `synchronized` can introduce data races, visibility bugs, or corruption. The JIT removes a monitor only when it has proven those synchronization effects cannot be observed or are unnecessary within the compiled scope.

Do not replace `synchronized` with an ordinary boolean variable or assume "only one thread runs in practice" when the program contract does not guarantee it.

## 5. How can the three optimizations work together?

A snippet of code may contain bounds checks, allocations, and synchronization together:

```java
static int process(int[] input, int index) {
    Result result = new Result();

    synchronized (result) {
        if (index >= 0 && index < input.length) {
            result.value = input[index];
        }
    }

    return result.value;
}
```

If `result` does not escape the method, the JIT may have opportunities to:

- Scalar-replace `Result` if it has only primitive fields and identity need not be observed.
- Eliminate the monitor on the thread-confined object.
- Optimize the bounds check given the condition already proving the index valid.

However, these optimizations are not completely independent. If the object is eliminated via scalar replacement, the monitor on that object may also be eliminated. If the method is inlined, the compiler sees the index condition and object usage path. One optimization decision can unlock opportunities for another.

You cannot conclude from the source above that all three operations will definitely disappear. Actual outcomes depend on real code, JIT tier, profiles, and compiler.

## 6. Speculative optimization, guards, and deoptimization

### 6.1. Optimizations based on controlled assumptions

The JIT can use profiles to make assumptions about data types, branches, class hierarchies, or execution-path frequencies. For some optimizations, the compiler emits guards to check the assumption at runtime.

If the guard holds, the program takes the fast code path. If the guard fails, the JVM must transition to a general path or deoptimize the compiled activation to continue in a valid Java state.

For example, a call site that initially receives only one implementation can be inlined based on its type profile. When a new implementation appears, the guard may fail and the runtime handles a different dispatch path.

For bounds checks, the compiler may also use guards or loop predication in certain transformations. Yet not all bounds-check elimination is speculative optimization; many cases are proven purely from loop structure and range analysis.

### 6.2. Deoptimization restores program state

When compiled code no longer fits its assumptions, the JVM can:

1. Identify the deoptimization point or uncommon trap.
2. Read the compiled code's metadata.
3. Restore the logical method and bytecode index.
4. Reconstruct local variables, operand stack, monitors, and required objects.
5. Continue in the interpreter or another compiled path.

Deoptimization does not restart the method from the beginning. The runtime must resume from the corresponding state so side effects are not repeated.

### 6.3. Scalar-replaced objects can be materialized

If the JIT eliminated an object's allocation, yet later needs to restore Java state at a deoptimization point, the runtime may need to materialize the object. Compiled code metadata describes fields and values to rebuild the virtual object.

Therefore, not seeing an object on the heap at one moment does not mean the object does not exist under program semantics. It may be represented as scalar values in compiled code and physically created only when observation or deoptimization requires it.

### 6.4. Deoptimization is not by itself a sign of an error

Deoptimization is a normal runtime mechanism. Some deoptimizations are natural consequences of speculative optimization. Only when deoptimization happens too frequently and significantly affects performance is further investigation warranted.

Distinguish between:

- A single deoptimization after a profile change.
- Repeated deoptimization due to continuously shifting workloads.
- The compiler failing to stabilize optimization because profiles are unstable.
- Application logic bugs or real exceptions.

Do not disable the JIT or tweak flags merely because you see a deoptimization notice in logs.

## 7. Conditions preventing the compiler from eliminating operations

### 7.1. Bounds checks

The compiler needs to prove valid indices across all optimized execution paths. If indices depend on unconstrained inputs, differing array lengths, or computations that can overflow, checks must be kept or replaced by semantics-preserving guards.

### 7.2. Allocations

Allocations usually must be kept when the object escapes, identity is observable, or the compiler cannot scalar-replace. Common cases include:

- Returning the object from the method.
- Storing the reference in a shared field or static field.
- Placing the object into a collection/queue accessed by other threads.
- Passing the object to native code or an API the compiler cannot analyze.
- Using object identity in a way requiring a physical object.
- An object graph or array too complex for scalar replacement.

### 7.3. Locks

Monitors usually must be kept when the lock object can be accessed by multiple threads or when synchronization provides required visibility.

Signs that make lock elimination difficult for the compiler:

- The monitor reference is shared.
- The lock protects mutable fields accessed by multiple threads.
- The synchronized block contains `wait`/`notify` or observable monitor interactions.
- Lock ordering and release order affect behavior.
- Object identity/monitor state is observed elsewhere.

Specific conditions depend on implementation and applied optimizations. Do not use this list as a substitute for JMM analysis.

## 8. Measuring and observing JIT optimizations

### 8.1. Start with proper benchmarking

Do not compare two snippets by calling each once and measuring `System.currentTimeMillis()`. The JIT needs warmup, stable profiles, and representative workloads.

Use JMH for microbenchmarks:

- Put the workload inside benchmark methods.
- Allow warmup and multiple measurement iterations.
- Avoid dead-code elimination by consuming results properly.
- Use forks to isolate JVM state across cases.
- Measure repeatedly and report variance.
- Keep input distributions similar to real workloads.

Do not use benchmarks to prove correctness. First confirm both implementations produce identical results and exception behavior.

### 8.2. Inspecting compilation and inlining on HotSpot

Diagnostic output can be enabled:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
```

- `PrintCompilation` displays compiled methods.
- `PrintInlining` displays inlining decisions at call sites.
- `UnlockDiagnosticVMOptions` unlocks the diagnostic flag group.

These flags are HotSpot options; output can be large and affect timing. They do not directly list every eliminated bounds check, allocation, or monitor.

### 8.3. Compiler logs for deeper analysis

HotSpot can write compiler logs with options:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=jit.xml -jar app.jar
```

JITWatch or compatible tools can parse XML compilation logs to inspect compiled methods, inlining, and some optimization details. Log details change across JDKs and compilers; do not write scripts relying on an unguaranteed schema.

To confirm assembly, a profiler supporting disassembly like JMH `perfasm` can be used in suitable environments. Reading assembly requires knowing CPU architecture, compiler, and mapping from native code back to source/bytecode.

### 8.4. JFR and profilers

JFR can provide context on allocations, lock contention, execution samples, and GC. Depending on JDK and configuration, you can inspect events such as:

- `jdk.ObjectAllocationSample`.
- `jdk.JavaMonitorEnter`.
- `jdk.ExecutionSample`.
- Runtime-supported GC and compilation events.

Start a recording:

```bash
jcmd <pid> JFR.start name=optimization settings=profile duration=60s filename=optimization.jfr
```

View summary:

```bash
jfr summary optimization.jfr
```

JFR allocation samples are sampled data, not an exact count of every allocation. Monitor-enter events mainly help find contention; if a lock was eliminated, the corresponding event may not appear because no physical monitor operation remains. JFR does not provide a portable event recording every eliminated bounds check.

### 8.5. Viewing bytecode and machine code are two different observation levels

`javap -c` shows bytecode before JIT. Compiler logs show compilation activity and some optimization decisions. Assembly/profilers show actual machine code executed at a point in time.

These forms of evidence answer different questions:

| Tool | Observation | Limitation |
|---|---|---|
| `javap -c` | Bytecode emitted by the Java compiler | Does not show runtime JIT optimizations |
| Compilation log | Compiled methods, tiers, inlining, and logged compiler decisions | Does not always explain every optimization |
| JFR/profiler | Allocations, lock contention, samples, and runtime behavior | Sampling does not record every instruction |
| Assembly/perfasm | Native instructions of compiled code | Requires mapping and architecture knowledge |
| Benchmark | Performance on measured workload | Does not prove code paths or correctness |

## 9. Hands-on synthesis examples

### 9.1. Array access loop

Create a benchmark with a standard loop:

```java
public final class ArrayKernel {
    public static long sum(int[] values) {
        long total = 0;
        for (int i = 0; i < values.length; i++) {
            total += values[i];
        }
        return total;
    }
}
```

Inspect:

1. Use `javap -c -l` to understand bytecode.
2. Use JMH for warmup and multiple measurement iterations.
3. Use compiler diagnostics or `perfasm` if bounds checks in compiled code need inspection.
4. Test workloads with varying array sizes and data distributions.
5. Compare outputs with an explicitly checked implementation to verify semantics.

Do not delete check conditions in source just to make benchmarks faster. The JIT can eliminate checks automatically if provable.

### 9.2. Temporary object eligible for scalar replacement

Example:

```java
final class Pair {
    final int first;
    final int second;

    Pair(int first, int second) {
        this.first = first;
        this.second = second;
    }
}

public final class PairKernel {
    public static int combine(int value) {
        Pair pair = new Pair(value, value + 1);
        return pair.first * 31 + pair.second;
    }
}
```

The `Pair` object is not returned, stored in a field, or passed to another thread. If the method is hot enough and the compiler can optimize it, the allocation may be scalar-replaced.

To verify:

- Measure allocations with JFR or an allocation profiler.
- Run the same workload on a warmed-up JVM.
- Check compilation logs if you need to confirm the method was compiled.
- Compare with a variant that actually causes the object to escape, such as storing it into an externally held collection.

Results may change if logging, debug hooks, or method calls are added causing the object to escape.

### 9.3. Monitor on a local object

Example:

```java
public final class LocalLockKernel {
    public static int calculate(int value) {
        Object lock = new Object();
        int result;

        synchronized (lock) {
            result = value * 2;
        }

        return result;
    }
}
```

If the lock object does not escape, the JIT can eliminate the allocation and monitor. For comparison, create a variant sharing the same lock via a field across multiple threads. When the monitor is genuinely shared, the compiler cannot assume zero contention.

Do not use the local-lock variant as a pattern for dropping synchronization in code protecting shared state.

### 9.4. Distinguishing optimization from workload changes

When benchmarking, keep constant:

- Input size and distribution.
- Thread count and concurrency level.
- Cache hit/miss ratio if applicable.
- Invocation count and warmup duration.
- JDK, flags, collector, and hardware.

A faster variant may unintentionally have an easier workload, a different code path, or uneven JIT warmup. Repeat runs and check profiles before concluding.

## 10. Manual optimization mistakes to avoid

### 10.1. Deleting bounds checks or API validation

If an API must throw an exception on invalid indices or mismatched array lengths, removing validation alters its contract. Write proper checks and let the JIT optimize redundant checks when possible.

### 10.2. Unnecessary object pooling

Object pools can keep objects alive longer, increase live set, add synchronization, and reduce generational GC efficiency. For small objects, TLAB allocation can be cheaper than retrieving an object from a pool.

Use a pool only when specific allocations are measured as a bottleneck, objects have high initialization cost or special resource requirements, and gains outweigh lifecycle management cost.

### 10.3. Dropping synchronized because single-threaded benchmarks are faster

Single-threaded benchmarks do not measure mutual exclusion and visibility needed in multithreaded environments. Removing locks protecting shared state can cause bugs that appear only under load or on other architectures.

Identify invariants, thread ownership, and happens-before relationships before changing synchronization.

### 10.4. Rewriting source to mimic assembly

Readable source code expressing clear invariants usually helps the compiler optimize better. Hand-written bitwise tricks, index arithmetic, or auxiliary variables without evidence can make code harder to read and hinder the optimizer.

Keep micro-optimizations only when representative workload benchmarks prove stable benefits and correctness is verified.

### 10.5. Using -Xint to draw conclusions about JIT optimization

`-Xint` runs bytecode in the interpreter and alters timing, observed allocation behavior, scheduling, and profiles. It is a reference mode, not a production-equivalent model minus the JIT.

When comparing JIT and interpreter, keep inputs and logic identical while understanding that performance and concurrency behavior can change.

## 11. Procedure for deciding whether to optimize

1. **Identify the bottleneck:** high CPU, high allocation rate, frequent GC, or lock contention? Use JFR, profilers, and relevant metrics.
2. **Locate hot code paths:** identify the involved methods, call sites, loops, objects, or monitors.
3. **Read semantics:** verify exceptions, null behavior, array bounds, object identity, side effects, and happens-before.
4. **Establish a baseline:** use representative workloads, proper warmup, multiple measurements, and save JDK/flags/hardware details.
5. **Inspect JIT opportunities:** view bytecode, compilation logs, allocation profiles, monitor events, or assembly if needed.
6. **Edit source only when needed:** clarify invariants, reduce intermediate objects, or adjust loop structure without changing the contract.
7. **Re-measure:** compare throughput, latency, CPU, allocation, GC, and contention.
8. **Verify multithreaded correctness:** especially when changing synchronization or object sharing.
9. **Document limits:** optimizations depend on JDK/compiler and workload; re-verify after runtime upgrades.

## 12. Summary table of the three optimization groups

| Group | Evidence JIT needs | Achievable impact | What must remain correct |
|---|---|---|---|
| Bounds-check elimination | Proof of valid index range or guard enforcing condition | Fewer checks in hot loops | Exception and array access semantics |
| Allocation elimination | Object does not escape and can be scalar-replaced | Reduced heap allocation, GC pressure, and object header traffic | Object identity, field values, and side effects |
| Lock elimination | Monitor object cannot be observed/contended by other threads | Removal of monitor enter/exit and possibly lock object allocation | Mutual exclusion and happens-before |
| Lock coarsening | Lock regions can be merged without changing observable behavior | Fewer monitor entries/exits | Release ordering and interleaving opportunities for other threads |

## 13. Key takeaways

The JIT can eliminate bounds checks when it proves array indices are always valid, eliminate allocations when objects do not escape and can be scalar-replaced, or eliminate monitors when lock objects cannot be observed by other threads. Inlining, range analysis, escape analysis, and loop optimization often create additional opportunities for these decisions.

These optimizations are not a license to delete validation or synchronization from source code. Java requires preserving exception behavior, object identity, side effects, and happens-before relationships. When the compiler cannot prove conditions, it must retain the operation or use appropriate guards/general paths.

To verify benefits, measure on the real JDK and workload. `javap` helps understand bytecode; compiler logs show compilation and inlining; JFR/profilers reveal allocations and contention; assembly helps confirm native code. Optimization conclusions must rest on correctness alongside throughput, latency, allocation, GC, and CPU numbers.
