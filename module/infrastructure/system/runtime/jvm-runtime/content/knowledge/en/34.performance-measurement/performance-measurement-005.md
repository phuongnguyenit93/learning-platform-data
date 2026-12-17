# Avoiding Dead-Code Elimination, Constant Folding, and Unused Results

A Java benchmark can report near-zero execution time even when the code you intended to measure appears to do substantial work. The cause is usually that the JVM proved part of the computation does not affect any observable result, and then eliminated or simplified that part. If a benchmark does not use its result, uses constant inputs, or only allocates objects that do not escape the method, JIT can turn the workload into a tiny snippet of code.

This is valid optimization behavior by the Java runtime. The JVM must preserve observable behavior according to language rules and the Java Memory Model, not every individual statement in the source code. Consequently, source code does not reveal the exact CPU instructions executed.

This lesson explains dead-code elimination, dead-store elimination, constant folding, constant propagation, loop optimizations, and escape analysis; it then guides you in designing benchmarks where the computation you actually want to measure retains observable meaning. The emphasis is on understanding semantics before adding `Blackhole`, `volatile`, or side effects.

After this lesson, you will be able to:

- Explain why the JVM can drop computations that produce no observable result.
- Distinguish dead-code elimination, dead-store elimination, and constant folding.
- Identify constant propagation, loop-invariant code motion, and loop optimizations.
- Explain escape analysis and scalar replacement when measuring allocation.
- Design benchmarks using return values or JMH `Blackhole` properly.
- Avoid constant inputs, artificial loops, and `volatile` sinks that distort the workload.
- Verify results using JMH, JIT compilation diagnostics, JFR, and profilers.

## 1. Why source code is not the executed workload

Java source is compiled into bytecode. When the program runs, the JVM may interpret bytecode, gather profiles, and compile hot methods into machine code. The JIT compiler analyzes control flow, data flow, and side effects to produce faster code.

Example:

~~~java
int result = 20 * 30;
return result;
~~~

The compiler can replace the entire calculation with the constant 600. Two source lines do not necessarily become a multiplication instruction at runtime.

Another example:

~~~java
int value = calculate(input);
return 42;
~~~

If `calculate(input)` has no observable side effects and its result is unused, the JVM can eliminate the call. The benchmark then no longer measures the computation you thought you were measuring.

### 1.1. The observable behavior principle

The compiler is allowed to transform execution as long as the program preserves observable behavior under Java rules. Observable behaviors include:

- Values returned from methods.
- Mutations to external state visible to callers.
- I/O and interactions with external systems.
- Synchronization behavior and happens-before relationships under the Java Memory Model.
- Exceptions that can occur and guaranteed ordering of side effects.

Conversely, a pure computation that only produces a local value and discards it usually creates no observable behavior. The JVM has no obligation to execute it.

### 1.2. Optimization is not a JVM bug

If a benchmark ignores its result, JIT eliminating the computation is correct. A benchmark measuring code that was optimized away cannot be used to conclude the performance of the original source.

The goal is to build a benchmark that reflects the real operation being measured, so that computation affects observable results without adding artificial overhead that alters the operation's nature.

## 2. Dead-code elimination (DCE)

Dead-code elimination removes computations or statements whose results cannot affect observable behavior.

Example:

~~~java
@Benchmark
public void badBenchmark() {
    int result = expensiveCalculation();
}
~~~

If `expensiveCalculation()` only computes a value and has no side effects, `result` is read nowhere. JIT can drop the call and all computation inside it.

A similar example in application code:

~~~java
void prepareReport(Input input) {
    Report report = buildReport(input);
    // report is never returned, stored, or sent.
}
~~~

If `buildReport` produces no other side effects, the entire report construction can become dead code after JIT inlining and analysis.

### 2.1. DCE can happen after inlining

Suppose:

~~~java
static int calculate(int x) {
    return x * 31 + 7;
}

static void caller(int input) {
    int result = calculate(input);
}
~~~

JIT can inline `calculate` into `caller`, see that the result is unused, and eliminate the entire body. A standalone method call does not need to remain in machine code for DCE to take place.

### 2.2. How to keep results meaningful

If an operation returns a single value, the simplest approach in JMH is returning that value directly from the benchmark method:

~~~java
@Benchmark
public int calculate() {
    return expensiveCalculation();
}
~~~

The JMH harness consumes the return value via its internal mechanism, preventing the result from being treated as dead simply because the benchmark method does not use it.

If you need to retain multiple results in the same method, use JMH `Blackhole`:

~~~java
import org.openjdk.jmh.infra.Blackhole;

@Benchmark
public void calculateSeveral(Blackhole blackhole) {
    blackhole.consume(calculateA());
    blackhole.consume(calculateB());
}
~~~

Do not add `Blackhole` to every benchmark unnecessarily. Prefer return values when a single result suffices and matches semantics.

## 3. Dead-store elimination (DSE)

Dead-store elimination removes writes to a memory location when the written value is overwritten before it can be observed.

Example:

~~~java
int value;
value = 10;
value = 20;
return value;
~~~

The value 10 is never read before being replaced by 20. The compiler can drop the first write:

~~~java
int value = 20;
return value;
~~~

### 3.1. Writes into non-escaping objects

~~~java
@Benchmark
public int badObjectBenchmark() {
    Point point = new Point();
    point.x = 10;
    point.y = 20;
    return 0;
}
~~~

If the object is only used locally and its fields do not affect the return value, the JVM can eliminate both the object allocation and the field writes. This benchmark does not measure the cost of creating and initializing `Point` as intended.

### 3.2. Repeated overwrites

~~~java
int[] values = new int[1];
values[0] = 10;
values[0] = 20;
return values[0];
~~~

Depending on what the compiler can prove and whether the object escapes, the first write can be dropped. Do not assume every assignment in source corresponds to an actual memory write.

### 3.3. Do not confuse DSE across all write types

A write to a `volatile` field or an observable side effect follows different rules from ordinary local assignments. However, adding `volatile` merely to prevent DSE can make the benchmark measure `volatile` access cost instead of the original operation.

## 4. Constant folding

Constant folding is an optimization that precomputes expressions whose operands are constants.

Example:

~~~java
static final int WIDTH = 640;
static final int HEIGHT = 480;

static int pixelCount() {
    return WIDTH * HEIGHT;
}
~~~

These fields are constant variables under Java rules because they are `static final` primitives initialized with constant expressions. The compiler can embed the constant value in bytecode; JIT can also simplify the expression to 307200.

### 4.1. Constant expressions

Examples:

~~~java
int a = 100 + 200;
int b = 1 << 10;
String label = "runtime-" + "jvm";
~~~

Expressions determinable at compile time can be precomputed. This is beneficial for applications, but makes a benchmark meaningless if the goal is measuring addition, bit shifts, or string concatenation.

### 4.2. Runtime values and constant propagation

Constant propagation replaces a variable with a known value when the compiler proves that value stays constant along the execution path.

~~~java
int multiplier = 31;
int result = input * multiplier;
~~~

If the compiler knows `multiplier` is always 31 in that region of code, it can substitute the constant. This is valid optimization even when the source does not write a literal directly in the expression.

Using state fields or parameters prepared at runtime can make inputs less prone to constant folding:

~~~java
@State(Scope.Thread)
public class MultiplyState {
    @Param({"17", "31", "47"})
    public int multiplier;

    @Param({"101", "1009", "10007"})
    public int input;

    @Benchmark
    public int multiply() {
        return input * multiplier;
    }
}
~~~

JMH generates trials per parameter. Still, the compiler may optimize based on profiles and what it proves within each trial. Do not treat `@Param` as an absolute barrier against all constant propagation; design appropriate datasets and operations.

## 5. Loop optimizations and disappearing loops

JIT can optimize loops in several ways:

- Loop-invariant code motion: hoisting invariant expressions outside the loop.
- Induction-variable optimization: simplifying loop counters and related arithmetic.
- Loop unrolling: expanding a loop into multiple copies of the loop body.
- Vectorization: processing multiple elements in a single vector instruction when applicable.
- Range-check elimination: removing bounds checks when provably safe.
- Dead loop elimination: dropping a loop if none of its work affects observable behavior.

Example of a loop that can be eliminated:

~~~java
@Benchmark
public void badLoop() {
    long sum = 0;
    for (int i = 0; i < 1_000_000; i++) {
        sum += i;
    }
}
~~~

The variable `sum` is unused. The compiler can drop the entire loop.

If the result is returned:

~~~java
@Benchmark
public long sumLoop() {
    long sum = 0;
    for (int i = 0; i < 1_000_000; i++) {
        sum += i;
    }
    return sum;
}
~~~

then the result is observable. However, because the loop bounds and arithmetic are trivial to analyze, the compiler can still heavily simplify or vectorize it. This is a benchmark of a constant summation, not a general way to measure an algorithm on real data.

### 5.1. Loop-invariant code motion

~~~java
for (int i = 0; i < values.length; i++) {
    int limit = values.length * 2;
    if (values[i] < limit) {
        count++;
    }
}
~~~

`values.length * 2` does not change inside the loop. The compiler can compute it once outside the loop. If a benchmark intends to measure the cost of computing that expression on every iteration, source code does not guarantee it happens per iteration.

### 5.2. Do not write manual loops just to amortize harness overhead

A large loop inside `@Benchmark` may measure batch processing, but does not necessarily measure single-invocation latency. JIT may optimize the whole loop as a unit.

If the production operation truly is a batch, benchmark the batch and report the score per batch. If you want to measure a single operation, let JMH drive invocations and use appropriate state/inputs.

## 6. Escape analysis and scalar replacement

Escape analysis is a compiler technique analyzing whether an object reference escapes the scope where the object is created. For non-escaping objects, the JVM can apply optimizations such as scalar replacement, where the object need not exist as a full heap object.

Example:

~~~java
final class Point {
    int x;
    int y;
}

static int distanceSquared(int x, int y) {
    Point point = new Point();
    point.x = x;
    point.y = y;
    return point.x * point.x + point.y * point.y;
}
~~~

If the object does not escape and the compiler proves the fields are only used locally, the JVM can replace the object with equivalent scalar values. Heap allocation may not occur as the source implies.

### 6.1. Escape levels

Conceptually, we can distinguish:

- **No escape:** the reference never leaves the analyzed method/thread context; the compiler has strong optimization opportunities.
- **Arg escape:** the reference is passed to another method; the compiler must analyze that method or stay conservative if it cannot prove safety.
- **Global escape:** the reference is stored in a static field, an external object, or shared widely.

This is a high-level description. Specific optimization decisions depend on the compiler, inlining, call graph, and JDK.

### 6.2. Scalar replacement

If an object only holds a few primitive fields and does not need to exist as a standalone object, JIT can keep the fields as scalar values in registers/stack or an equivalent representation.

Therefore, a benchmark like:

~~~java
@Benchmark
public int allocatePoint() {
    Point p = new Point();
    p.x = 10;
    p.y = 20;
    return p.x + p.y;
}
~~~

may not measure actual heap allocation. To measure observable object creation cost, make the object the benchmark's result or consume it with JMH `Blackhole`:

~~~java
@Benchmark
public Point createPoint() {
    Point p = new Point();
    p.x = 10;
    p.y = 20;
    return p;
}
~~~

or:

~~~java
@Benchmark
public void createAndConsume(Blackhole blackhole) {
    Point p = new Point();
    p.x = 10;
    p.y = 20;
    blackhole.consume(p);
}
~~~

This keeps the object reference meaningful to the harness. Remember that letting an object escape through `Blackhole` can cause code to optimize differently from a strictly local object; that itself is part of the measured operation. There is no way to measure "source-level allocation" independently of program semantics.

## 7. Observable effects and side effects

A computation can be preserved because it affects state observable by other code. Examples:

- Returning a result to the caller.
- Writing into a retained collection that is later read.
- Sending data over a socket or writing to a file.
- Updating volatile/atomic state read by another thread.
- Performing synchronization operations with guaranteed semantics.

However, adding side effects to a benchmark just to "trick JIT" can alter what is being measured.

### 7.1. Returning the result

For operations returning a single value, prefer:

~~~java
@Benchmark
public long parseAndCalculate() {
    return parseAndCalculate(input);
}
~~~

This is usually the cleanest way to represent an operation's output.

### 7.2. Blackhole

When a benchmark has multiple outputs or the operation lacks a suitable return value:

~~~java
@Benchmark
public void processRecords(Blackhole blackhole) {
    blackhole.consume(process(recordA));
    blackhole.consume(process(recordB));
}
~~~

`Blackhole` is JMH's mechanism to make results observable to the harness and prevent certain unwanted forms of DCE. It does not guarantee every source instruction is preserved; JIT is still free to optimize parts that do not affect the output.

### 7.3. Real application side effects

If the real operation is writing to a database or sending an HTTP request, that side effect is part of the workload. However, microbenchmarks for networks/databases require careful design: a stable server, reset data, managed connections, accurate latency measurement, and load not capped by an out-of-scope dependency.

Do not replace a real side effect with a fake write to a global variable and claim you measured equivalent cost.

## 8. Why a `volatile` sink is usually a bad solution

An old trick is assigning the result to a `volatile` variable:

~~~java
static volatile long sink;

@Benchmark
public void benchmark() {
    sink = expensiveCalculation();
}
~~~

A `volatile` write creates an observable synchronization effect and can prevent some DCE. Yet the benchmark now also measures:

- The cost of a `volatile` write.
- Memory ordering and visibility semantics.
- Cache-line contention if multiple benchmark threads write the same field.
- Serialization because all threads share the same sink.

If the original operation was pure computation, the `volatile` sink can become a bigger bottleneck than the computation itself.

In JMH, return values or `Blackhole` are usually better choices. Use `volatile` only when `volatile` access is genuinely part of the behavior being measured.

## 9. Inputs must be representative and not turned into constants

A benchmark can accidentally measure constants if:

- Data is declared as compile-time constants.
- The method always receives the same literal and gets inlined.
- State never changes and the compiler proves values stay fixed.
- The dataset is tiny enough that the compiler infers its entire contents.
- Warm-up and measurement use different inputs, producing the wrong profile.

### 9.1. Using `@Param`

~~~java
@State(Scope.Thread)
public class HashBenchmark {
    @Param({"64", "1024", "16384"})
    public int size;

    private byte[] data;

    @Setup(Level.Trial)
    public void setup() {
        data = new byte[size];
        new java.util.Random(12345).nextBytes(data);
    }

    @Benchmark
    public int hash() {
        return java.util.Arrays.hashCode(data);
    }
}
~~~

Each parameter creates a trial with a different input size. The dataset is generated outside the benchmark method to measure hash computation rather than data initialization.

### 9.2. Input distribution

If the production operation receives varied inputs, the benchmark should use a suitable distribution:

- ASCII and Unicode strings.
- Small/large values.
- Hits/misses in maps.
- Compressible and incompressible data.
- Payloads of varying sizes.

Do not benchmark only the easiest input and extrapolate to real workloads.

### 9.3. Randomness in the hot path

Calling `new Random()` or generating random data on every invocation can cause the benchmark to measure the random generator and allocation. If randomization is part of the real operation, measure it; otherwise, pre-generate the dataset and iterate in a controlled manner.

## 10. Avoid confusing harness and operation

A benchmark must pinpoint the exact unit of work:

| Goal | Prepare beforehand | Measure inside method |
|---|---|---|
| Lookup in a built map | Create/populate map | Lookup and result handling |
| Object creation | Do not pre-create objects | Object allocation and initialization |
| Payload parsing | Prepare byte/string payloads | Parsing payload |
| Hashing an array | Create array beforehand | Compute hash |
| Batch transform | Prepare input batch | Whole batch transform |
| Class loading/startup | Create separate process/experiment | Startup and class loading |

### 10.1. Logging and timers

Do not place `System.out.println`, loggers, or `System.nanoTime()` around individual invocations when measuring tiny operations. Logging, formatting, logger locks, and timer costs can exceed the operation itself.

The JMH harness already handles timing according to mode. If you need to log state, do it in setup/teardown or outside the measured region.

### 10.2. Setup must not change the operation

If you want to measure object creation cost, do not create the object in `@Setup` and measure only a getter. If you want to measure a getter on an existing object, create the object in setup and explicitly state the operation is only the getter.

A result is meaningful only when readers know exactly which costs are included in the score.

## 11. Complete JMH example: DCE and Blackhole

The following example compares a flawed benchmark with two valid ways to keep outputs observable. Never include the flawed benchmark in performance reports; it exists solely to illustrate why outputs can be untrustworthy.

~~~java
package com.example;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
@State(Scope.Thread)
public class DeadCodeBenchmark {
    @Param({"256", "4096", "65536"})
    public int size;

    private int[] values;

    @Setup(Level.Trial)
    public void setup() {
        values = new int[size];
        for (int i = 0; i < size; i++) {
            values[i] = (i * 17) ^ (i >>> 3);
        }
    }

    private long calculate() {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }

    // Wrong for the goal: result is unused.
    @Benchmark
    public void discardedResult() {
        calculate();
    }

    // Valid: result is returned to the JMH harness.
    @Benchmark
    public long returnedResult() {
        return calculate();
    }

    // Valid when the benchmark method must return void or multiple results.
    @Benchmark
    public void consumedResult(Blackhole blackhole) {
        blackhole.consume(calculate());
    }
}
~~~

Run:

~~~bash
mvn clean package
java -jar target/benchmarks.jar '.*DeadCodeBenchmark.*'
~~~

Do not use the `discardedResult` score to judge the performance of `calculate()`. JIT can eliminate the computation, and this method only demonstrates the benchmark mistake. The other two methods represent observable outputs.

Note: within the same class, JMH runs each benchmark method in its own trial/fork. For serious comparisons, use identical configurations and inspect raw results; do not expect the flawed benchmark's score to always equal 0, since compiler/harness details depend on the JDK.

## 12. Verifying what JIT actually did

Do not just read a score and guess how the compiler optimized it. Combine tools to gather evidence.

### 12.1. PrintCompilation and PrintInlining

On HotSpot, these diagnostic options help inspect compiled methods and inlining:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar target/benchmarks.jar '.*HashBenchmark.*'
~~~

Output can be huge and varies by JDK. Use this for observation; never use the same run as a performance baseline because compiler logging/diagnostics add overhead.

### 12.2. Unified logging

Some HotSpot JDKs support unified logging for the compiler:

~~~bash
java -Xlog:help
~~~

From the runtime's tag list, select appropriate compiler tags, for example:

~~~bash
java -Xlog:jit+compilation=debug -jar target/benchmarks.jar '.*HashBenchmark.*'
~~~

Exact tags and log levels depend on the JDK build. Check `-Xlog:help` before using them.

### 12.3. JFR compilation events

Java Flight Recorder can record compilation, execution samples, allocation, and GC events. Use recordings to correlate when methods were compiled against warm-up/measurement.

JFR shows runtime activity over time; it does not prove by itself that a computation was eliminated by DCE. Combine stack traces, compiler diagnostics, or assembly when you need to verify generated code.

### 12.4. Assembly and perfasm

To inspect machine code:

- The JMH `perfasm` profiler can display assembly on supported environments.
- Requires Linux `perf` and appropriate access to performance counters.
- Some setups require `hsdis` to disassemble code.
- Output depends on CPU, JDK, compiler tier, and flags.

~~~bash
java -jar target/benchmarks.jar '.*HashBenchmark.*' -prof perfasm
~~~

If the profiler is unavailable, do not guess assembly from bytecode. `javap -c` displays bytecode, not JIT-generated machine code.

### 12.5. JITWatch

JITWatch can analyze HotSpot compilation logs and help inspect inlining/compilation decisions. Use it to understand why a method was inlined or why a code path was compiled. This tool complements analysis; it does not replace proper measurement.

## 13. Experiment: DCE, constant folding, and runtime inputs

Follow these steps in a JMH project:

### Step 1: Create a benchmark that discards its result

Write a method calling a pure computation and discarding the result. Run it and record the score. Do not treat that score as the computation's real time.

### Step 2: Return the result

Change the method to return the computed value. Re-run with the same warm-up, measurement, and fork settings.

### Step 3: Try constant inputs

Write a benchmark computing an expression solely from literals. Observe how the compiler can simplify the code. Do not use that result to evaluate the calculation on real inputs.

### Step 4: Use `@Param` and a dataset

Move size/inputs into state, build the dataset in Trial setup, and use the same distribution across warm-up/measurement. Return the result or consume it with `Blackhole`.

### Step 5: Compare profilers

Run a baseline without profilers, then separately run `-prof gc` or an appropriate CPU profiler. Compare allocation/GC and stacks against the score.

### Step 6: Inspect compiler diagnostics

Run a separate pass with `PrintCompilation`/`PrintInlining` or JFR. Never treat a run with diagnostics enabled as a baseline.

## 14. Analyzing experiment results

| Observation | Interpretation |
|---|---|
| Benchmark discarding result is unusually fast | Computation may have been eliminated by DCE or simplified |
| Returning a value yields a steadier score | The result became observable to the harness |
| Literal inputs yield a nearly constant score across sizes | Workload may not truly depend on size |
| Runtime dataset makes score scale with input size | Benchmark is likely measuring a more realistic operation |
| Allocation benchmark reports near-0 bytes/op | Allocation may have been scalar-replaced or object did not escape |
| `Blackhole` consume increases score | Harness/consume cost may be noticeable; compare with return value |
| `volatile` sink degrades score with multiple threads | `volatile` writes and cache-line contention may dominate |
| JFR shows compilation during measurement | Warm-up may be too short or workload shifted code paths |

No single symptom proves DCE by itself. Cross-check benchmark code, output semantics, JIT diagnostics, and profilers.

## 15. Be careful when benchmarking allocations

Measuring allocation is harder than counting `new` in source. JIT can:

- Inline constructors.
- Prove an object does not escape.
- Replace objects with scalar values.
- Drop unobserved field writes.
- Eliminate allocation if the object does not affect output.

If the goal is measuring actual allocation:

1. Check whether the object is returned or consumed.
2. Use JMH `Blackhole` or return values where appropriate.
3. Inspect `-prof gc` and bytes/op.
4. Ensure the benchmark does not retain all objects forever if the goal is short-lived allocation.
5. Compare against a real workload with equivalent object lifetimes.

Do not call `System.gc()` on every invocation. Explicit GC alters the workload and does not guarantee collection occurs at the right moment.

## 16. Be careful when benchmarking synchronization

Adding synchronization can make code observable, while also changing semantics and cost:

- `synchronized` involves monitor enter/exit.
- `volatile` enforces memory-ordering semantics.
- `AtomicLong` performs atomic read-modify-write.
- Shared locks can introduce contention.

Do not add these operations merely to keep computation alive if the target operation does not use them. If the goal is measuring synchronization, benchmark synchronization as a dedicated workload and configure state sharing properly.

Example intentionally measuring atomic increments:

~~~java
@State(Scope.Benchmark)
public class AtomicCounterBenchmark {
    private final java.util.concurrent.atomic.AtomicLong counter =
            new java.util.concurrent.atomic.AtomicLong();

    @Benchmark
    public long increment() {
        return counter.incrementAndGet();
    }
}
~~~

With multiple benchmark threads, all access the same counter. The score reflects atomic contention and cache coherence, not just addition cost.

## 17. Anti-optimization tricks not to overuse

| Technique | Problem |
|---|---|
| Writing results to a `volatile` static field | Adds `volatile` cost and can create contention |
| Calling `System.out.println` | Measures logging, formatting, and I/O |
| Calling `Thread.sleep` to lengthen benchmark | Measures scheduler/timer wait instead of operation |
| Generating random input on every invocation | Measures random generator and allocation too |
| Using reflection to block inlining | Alters call paths and overhead |
| Using `@CompilerControl(DONT_INLINE)` without reason | Forces compiler to skip optimizations that would happen in the app |
| Allocating a huge array solely to block constant folding | Turns workload into a memory bandwidth/cache benchmark |
| Using `-f 0` to keep state | Makes benchmark depend on current JVM state |
| Adding fake side effects | Measures fake side effects instead of target operation |

Tools like `@CompilerControl` can be useful in intentional compiler experiments, not as a default fix for broken benchmarks.

## 18. Process for designing optimization-safe benchmarks

1. Define the operation and output semantics.
2. Choose representative inputs/runtime state.
3. Generate data in setup if data creation sits outside the operation.
4. Have the benchmark method return results or use `Blackhole` for multiple outputs.
5. Check object lifetimes if measuring allocation.
6. Choose state scope and thread count matching target contention.
7. Configure warm-up, measurement, and forks.
8. Run baseline without profilers.
9. Check allocation/GC with `-prof gc` when relevant.
10. Use JFR/JIT diagnostics/assembly in a separate run to understand the compiler.
11. Archive JDK, flags, command lines, and raw output.
12. Verify findings with component benchmarks or load tests before concluding about the service.

## 19. Checklist before trusting a microbenchmark

- [ ] Is the computation result returned or consumed?
- [ ] Are any local variables written without being read?
- [ ] Are any objects created and discarded without escaping?
- [ ] Are there compile-time constants in the measured code path?
- [ ] Are inputs genuinely representative and affecting the result?
- [ ] Is a loop measuring a batch or a single operation?
- [ ] Are fake side effects altering semantics?
- [ ] Is a `volatile`/static sink creating contention?
- [ ] Are setup/teardown properly outside the target operation?
- [ ] Does warm-up use an input distribution equivalent to measurement?
- [ ] Are there multiple forks and appropriate iterations?
- [ ] Was bytes/op checked when measuring allocation?
- [ ] Are JMH scores distinguished from end-to-end latency?
- [ ] Were compiler diagnostics/profilers run separately from the baseline?
- [ ] Are conclusions scoped to the measured workload and environment?

## Key takeaways

JIT does not preserve individual source statements; it preserves observable behavior. Dead-code elimination drops computations that do not affect results; dead-store elimination drops writes overwritten before being observed; constant folding and constant propagation precompute expressions with known values. Loop optimizations can simplify or drop loops; escape analysis and scalar replacement can prevent source-level objects from becoming real heap allocations.

When benchmarking, keep outputs meaningful: return results or use JMH `Blackhole` for multiple outputs. Use representative runtime inputs/state, verify object lifetimes, and do not add `volatile` sinks, logging, or fake side effects unless they belong to the operation. Use JMH warm-up, measurement, and forks; inspect allocation with profilers and inspect JIT diagnostics in a separate run. A score is only valuable when the benchmark actually measures the operation you intended to measure.
