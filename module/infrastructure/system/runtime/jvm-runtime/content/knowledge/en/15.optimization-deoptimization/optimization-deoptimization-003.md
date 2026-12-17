# Dead Code Elimination, Constant Folding, and Loop Optimization

## Lesson Objectives

A Java program can contain computations whose results are never used, branches that cannot execute, constant values computed repeatedly, or loops performing redundant operations. Compilers can eliminate or transform those code sections to reduce CPU instructions, memory accesses, and control-flow overhead.

These optimizations occur across multiple stages. `javac` can perform some constant folding and code elimination directly when generating bytecode. While the application runs, the JVM's JIT compiler gains additional information about data types, frequent branches, and runtime behavior to apply deeper optimizations. If a profile-based assumption no longer holds, the JVM can deoptimize and fall back to a less optimized execution form to preserve Java semantics.

This lesson focuses on three technique groups: **dead code elimination**, **constant folding/constant propagation**, and **loop optimization**. After this lesson, you will be able to:

- Distinguish Java compile-time optimizations from runtime JIT optimizations.
- Identify dead code, dead stores, and computations eligible for elimination.
- Explain constant folding, constant propagation, and strength reduction.
- Recognize loop invariant code motion, induction variables, loop unrolling, and loop unswitching.
- Understand range check elimination, bounds checks, and vectorization conceptually.
- Identify semantic constraints that prevent the compiler from arbitrarily transforming loops.
- Observe compilation activity and evaluate optimizations using JMH, JFR, and HotSpot tools.
- Explain deoptimization when optimization assumptions no longer hold.

## 1. At which stages does code optimization occur?

Java code passes through multiple stages before the CPU executes it:

```mermaid
flowchart TD
    A["Java source"] --> B["javac: check and compile"]
    B --> C["Bytecode in class file"]
    C --> D["JVM loading / verification"]
    D --> E["Interpreter and profiling"]
    E --> F["JIT compiler"]
    F --> G["Optimized machine code"]
    G --> H["CPU execution"]
    G --> I{"Optimization assumptions still valid?"}
    I -->|"Yes"| H
    I -->|"No"| J["Deoptimization / uncommon trap"]
    J --> E
```

### 1.1. Optimizations by javac

`javac` can precompute constant expressions, concatenate string literals, select suitable bytecodes, and omit certain unnecessary constructs. For example:

```java
static int answer() {
    return 20 + 22;
}
```

The compiler can write the constant `42` directly into bytecode instead of emitting instructions to load `20`, load `22`, and add them. However, `javac` does not perform all optimizations like an optimizing native C/C++ compiler. Many key optimizations are left to the JIT when runtime information is available.

### 1.2. Optimizations by the JIT

The JIT compiler observes the program as it runs. HotSpot may use an interpreter and C1/C2 compilation levels under tiered compilation. When a method or loop becomes sufficiently hot, the JIT can:

- Fold constants based on proven runtime values.
- Eliminate computations and stores that do not affect observable results.
- Inline method calls to broaden optimization scope.
- Hoist invariant computations out of loops.
- Eliminate induction variables or repeated multiplications.
- Unroll or unswitch loops when profitable.
- Eliminate certain bounds checks or vectorize eligible computations.

Not every method is JIT-compiled, and not every optimization is applied. Outcomes depend on JDK version, JVM implementation, CPU architecture, profiles, runtime flags, and code shape.

### 1.3. Why must Java semantics be preserved?

The compiler may transform a program only when observable behavior still conforms to Java rules. A computation whose result seems unused can still throw an exception; a field write that looks redundant may still be observed by another thread; a loop may involve overflow or out-of-bounds array access.

Thus, "code that looks unnecessary" is not necessarily dead code. Side effects, exceptions, evaluation order, `volatile`, synchronization, and possible aliasing must be analyzed before concluding.

## 2. What is dead code elimination?

**Dead code elimination (DCE)** is an optimization that removes instructions or execution paths that do not affect the observable outcome of the program. DCE can occur at the level of statements, assignments, branches, or entire code regions.

### 2.1. Unreachable code

A branch that cannot be executed can be removed:

```java
static int select() {
    if (false) {
        return expensiveCalculation();
    }
    return 7;
}
```

The condition is the constant `false`, so the first branch cannot run. The compiler can omit the call to `expensiveCalculation()` from generated code.

An example with a runtime-dependent condition:

```java
static int select(boolean enabled) {
    if (enabled) {
        return 10;
    }
    return 7;
}
```

Here both branches can occur depending on input. The JIT may optimize a common execution path based on profiles, but must keep handling for when the other path appears, such as via guards and deoptimization.

### 2.2. Dead assignments and dead stores

An assignment is a dead store if the written value is never read before being overwritten or before the variable/object ceases to be observable.

```java
static int calculate() {
    int value = 10;
    value = 20;
    return value;
}
```

The assignment `value = 10` does not affect the result because the value is overwritten before being read. The compiler can keep only the value `20`.

Another example:

```java
static int calculate(int input) {
    int temporary = input * 2;
    temporary = input + 5;
    return temporary;
}
```

The first multiplication is unnecessary if it has no side effects and its result is unused. The JIT can eliminate the multiplication.

### 2.3. Dead computation

If the result of a computation is unused and the computation itself has no side effects, the compiler can remove it:

```java
static int result(int input) {
    int unused = input * 100;
    return input + 1;
}
```

The multiplication can be eliminated. However, this rule cannot be applied blindly to every method call or operation. A call may write data, send a request, log, throw an exception, or interact with native code.

### 2.4. DCE is not allowed to remove side effects

```java
static int compute() {
    System.out.println("audit");
    return 42;
}
```

If the caller ignores the return value, the JVM must still preserve the console print behavior. Calling `println` has an observable side effect.

Operations that commonly have side effects or can be observed include:

- Writing to fields readable by other threads or other code.
- Writing to a `volatile` field.
- Calling I/O, network, database, or logging.
- Calling native/JNI or external APIs the compiler cannot prove are pure.
- Synchronization and monitor operations affecting happens-before relationships.
- Throwing exceptions that can be caught or observed by the program.
- Calling methods with side effects that the JIT cannot safely eliminate.

The compiler can inline and analyze a call to prove side effects cannot occur or cannot be observed. But you must never assume every call whose return value is ignored gets deleted.

## 3. Exceptions and evaluation order constrain DCE

Java has a well-defined expression evaluation order. An expression may have an unused result yet still throw an exception or produce observable behavior.

Example:

```java
static int divideAndIgnore(int value) {
    int ignored = value / 0;
    return 5;
}
```

Integer division by zero throws `ArithmeticException`. The compiler cannot simply remove the division and always return `5`, because doing so would lose the exception.

With array access:

```java
static int readAndIgnore(int[] values, int index) {
    int ignored = values[index];
    return 0;
}
```

If `values` is `null` or `index` is out of bounds, the program must throw an exception. The compiler may remove the read only if it can prove that removal does not change observable behavior along the relevant execution paths.

### 3.1. Null checks and bounds checks

The JIT can remove some null or array bounds checks when it proves them redundant. But if a check is the only way to ensure an exception occurs at the proper point, the compiler must maintain equivalent behavior.

Example:

```java
static int first(int[] values) {
    if (values == null) {
        return -1;
    }
    return values[0];
}
```

After the `values == null` branch, the JIT knows the reference is non-null on the continuation path. It can remove some repeated null checks, but must still keep the bounds check unless it proves the array has at least one element.

### 3.2. `finally` and cleanup

Cleanup code in `finally` is observable behavior and must be preserved whether the method returns or throws an exception:

```java
static int process() {
    try {
        return 10;
    } finally {
        auditClose();
    }
}
```

The JIT may transform the bytecode/machine code representation, but cannot delete `auditClose()` if the call has side effects required by program semantics.

## 4. Constant folding and constant propagation

These two techniques often work together, though they are not the same:

- **Constant folding:** precomputing expressions whose operands are already known to be constants.
- **Constant propagation:** propagating known constant values to their use sites, simplifying expressions and opening opportunities for DCE.

### 4.1. Constant folding

```java
static int calculate() {
    return (12 * 3) + (40 - 4);
}
```

The compiler can precompute the expression to `72`. The final bytecode or machine code may only need to load the resulting value.

Constant folding can apply to integers, floating-point numbers, booleans, comparisons, and certain string expressions according to language rules. The extent depends on the compiler stage and ability to prove values.

### 4.2. Constant propagation

```java
static int calculate() {
    final int base = 10;
    final int factor = 4;
    int result = base * factor;
    return result + 2;
}
```

The compiler can propagate `base = 10`, `factor = 4`, and fold the whole expression into `42`.

The `final` keyword does not automatically mean every value is a compile-time constant. For example:

```java
static final int LIMIT = readConfiguration();
```

`LIMIT` is final, yet its value is computed at runtime. The JIT may know the value after class initialization in some cases, but it should not be treated as a compile-time constant under language rules.

### 4.3. Combining propagation and DCE

```java
static int calculate(int input) {
    final int multiplier = 0;
    int temporary = input * multiplier;
    int result = temporary + 9;
    return result;
}
```

Constant propagation determines `multiplier` equals 0. Constant folding turns the multiplication into 0. Then DCE and simplification can remove `temporary` and return `9` directly.

```mermaid
flowchart TD
    A["input * 0"] --> B["Constant propagation: multiplier = 0"]
    B --> C["Constant folding: result = 0"]
    C --> D["Simplification: 0 + 9 = 9"]
    D --> E["Dead code elimination: remove temporary"]
    E --> F["return 9"]
```

### 4.4. Integer rules and overflow

Java integer arithmetic overflows according to type width; results are kept in two's-complement representation with 32 bits for `int` and 64 bits for `long`. The compiler must preserve this semantics.

Example:

```java
int maximum = Integer.MAX_VALUE;
int wrapped = maximum + 1;
System.out.println(wrapped); // Integer.MIN_VALUE
```

This addition must not be optimized as unbounded integer arithmetic yielding a value outside the `int` range. When transforming expressions, the compiler must preserve Java overflow.

### 4.5. Floating point, NaN, and signed zero

`float`/`double` operations follow IEEE 754 rules, including `NaN`, infinities, and `+0.0`/`-0.0`. The compiler must not apply real-number algebra arbitrarily if doing so alters bit results or comparison behavior.

Example:

```java
double value = Double.NaN;
System.out.println(value == value); // false
System.out.println(value != value); // true
```

For signed zero, `0.0 == -0.0` evaluates to true, yet operations like `1.0 / 0.0` and `1.0 / -0.0` yield infinities of opposite signs. The sign of zero cannot be ignored if it affects the outcome.

Since Java 17, floating-point evaluation is always strict under JEP 306; in older versions, `strictfp` and intermediate-value rules played a different role. Regardless of version, optimizations must obey the semantics of the target Java version.

### 4.6. String constant folding

String concatenation expressions made from constant expressions can be evaluated at compile time:

```java
static String label() {
    return "JVM" + " " + "runtime";
}
```

The compiler can fold this into the literal `"JVM runtime"`. If an operand depends on runtime data, concatenation happens at runtime; `javac` may emit `StringBuilder` or `invokedynamic` depending on the JDK version.

## 5. Loop optimization: why are loops a prime target?

Loops often sit on hot paths because the same code block executes repeatedly. A redundant operation in each iteration can incur major cost when multiplied by millions of iterations.

The JIT can optimize loops by:

- Hoisting invariant computations out of the loop.
- Simplifying induction variables and removing auxiliary variables.
- Replacing repeated multiplications with incremental additions.
- Combining or unrolling iterations.
- Moving infrequently changing conditions outside the loop.
- Removing repeated bounds checks when bounds are proven.
- Vectorizing multiple independent operations into SIMD instructions or suitable instruction groups.

These techniques depend on loop structure, aliasing, data types, profiles, and compiler/CPU capabilities.

## 6. Loop invariant code motion

**Loop invariant code motion (LICM)** moves expressions whose value remains constant across iterations outside the loop, avoiding repeated recalculation.

Example:

```java
static long sumScaled(int[] values, int scale) {
    long sum = 0;
    for (int i = 0; i < values.length; i++) {
        long factor = (long) scale * 1000;
        sum += values[i] * factor;
    }
    return sum;
}
```

`scale * 1000` does not change with `i`. The compiler can hoist this computation before the loop:

```java
static long sumScaledOptimized(int[] values, int scale) {
    long sum = 0;
    long factor = (long) scale * 1000;
    for (int i = 0; i < values.length; i++) {
        sum += values[i] * factor;
    }
    return sum;
}
```

The number of times `factor` is computed drops from once per iteration to once before the loop.

### 6.1. Conditions for hoisting an expression

The compiler must ensure the expression is truly invariant and moving it does not alter behavior:

- Operands do not change between iterations.
- No alias or other thread alters the value in a way that must be observed.
- Computing early does not cause an exception to appear at a different observable time.
- Side-effect order is not changed.
- `volatile` or synchronization rules are not violated.

For instance, if an expression reads a `volatile` field in every iteration, the compiler cannot arbitrarily read it once before the loop and reuse it, because another thread may update the volatile field between iterations.

## 7. Induction variables and strength reduction

An **induction variable** is a variable that changes by a regular pattern on each iteration, typically a loop counter. The compiler can use that pattern to simplify computations.

Example:

```java
static int sumEveryOther(int[] values) {
    int sum = 0;
    for (long i = 0; i < values.length; i++) {
        long offset = i * 2;
        if (offset < values.length) {
            sum += values[(int) offset];
        }
    }
    return sum;
}
```

If the loop is structured so `i` increments by 1 and `offset` always equals `2 * i`, the compiler can maintain `offset` by adding 2 rather than multiplying by 2 on every iteration. This is **strength reduction**: replacing a relatively expensive operation with a cheaper one when semantics permit.

An equivalent direct formulation under valid index conditions:

```java
static int sumEveryOtherOptimized(int[] values) {
    int sum = 0;
    for (long offset = 0; offset < values.length; offset += 2) {
        sum += values[(int) offset];
    }
    return sum;
}
```

The two versions are equivalent only if input logic and index ranges match expectations. In practice, check termination conditions, counter overflow, and empty/odd-length arrays before rewriting by hand.

### 7.1. Induction variable elimination

If a variable is just a copy derivable from the primary counter, the compiler can eliminate the auxiliary variable and compute the needed value from the remaining variable. This reduces live local values and updates inside the loop.

Example:

```java
for (int i = 0, j = 0; i < n; i++, j += 4) {
    use(j);
}
```

If `j` always equals `4 * i` and no other behavior depends on intermediate values, the compiler can re-express the loop using a single induction variable. Exact capability depends on the compiler and numeric type limits.

## 8. Loop unrolling

**Loop unrolling** expands the loop body to process multiple iterations per condition check. The goal is to reduce branch and counter-update overhead while creating opportunities for instruction-level parallelism or vectorization.

Original loop:

```java
static int sum(int[] values) {
    int total = 0;
    for (int i = 0; i < values.length; i++) {
        total += values[i];
    }
    return total;
}
```

An unrolled form with factor 4 might look like:

```java
static int sumUnrolled(int[] values) {
    int total = 0;
    int i = 0;
    int limit = values.length - values.length % 4;

    for (; i < limit; i += 4) {
        total += values[i];
        total += values[i + 1];
        total += values[i + 2];
        total += values[i + 3];
    }

    for (; i < values.length; i++) {
        total += values[i];
    }
    return total;
}
```

The first loop processes groups of four elements; the second loop handles the remainder. This is an illustrative example, not a claim that hand-unrolling is always faster. The JIT can unroll simple loops automatically and may optimize the original version better than a hand-written one.

### 8.1. Benefits and trade-offs

Possible benefits:

- Fewer condition checks and jumps.
- Fewer induction variable updates.
- More opportunities to execute independent operations in parallel.

Trade-offs:

- Code size grows, putting pressure on the instruction cache.
- Register pressure increases and may lead to spills.
- Remainder handling makes code more complex.
- Unrolling too aggressively can reduce performance.

The optimal unroll factor depends on the CPU, compiler, loop body size, data, and workload. Avoid hard-coding an unroll factor based solely on a small benchmark.

## 9. Loop unswitching and loop peeling

### 9.1. Loop unswitching

Loop unswitching moves an invariant condition inside a loop outside, creating two versions of the loop corresponding to the two values of the condition.

Example:

```java
static int transform(int[] values, boolean doubleValues) {
    int sum = 0;
    for (int value : values) {
        if (doubleValues) {
            sum += value * 2;
        } else {
            sum += value;
        }
    }
    return sum;
}
```

If `doubleValues` does not change while the loop runs, a conceptual transformation is:

```java
static int transformUnswitch(int[] values, boolean doubleValues) {
    int sum = 0;
    if (doubleValues) {
        for (int value : values) {
            sum += value * 2;
        }
    } else {
        for (int value : values) {
            sum += value;
        }
    }
    return sum;
}
```

The latter version checks the condition once before the loop instead of on every iteration. The JIT can perform a similar transformation if it proves the condition invariant and code size budget allows.

### 9.2. Loop peeling

Loop peeling splits one or a few initial/final iterations out of the main loop. This technique can help handle alignment, boundary checks, or produce a simpler loop body for subsequent optimizations.

Conceptual example: handling the first element separately so the main loop can use a simpler condition afterward. When writing loop peeling manually, you must handle empty arrays and ensure no out-of-bounds element access.

## 10. Bounds check elimination and range check elimination

Java checks bounds on array accesses. This ensures invalid-index access throws `ArrayIndexOutOfBoundsException` rather than reading arbitrary memory. However, if the compiler proves the index is always valid, it can remove some repeated checks.

Example:

```java
static int sum(int[] values) {
    int sum = 0;
    for (int i = 0; i < values.length; i++) {
        sum += values[i];
    }
    return sum;
}
```

For this standard loop shape, the JIT often has an opportunity to prove `0 <= i < values.length` inside the loop body and reduce bounds checks. Depending on the compiler, the technique may be called range check elimination or bounds check elimination.

A harder-to-optimize example:

```java
static int sumAt(int[] values, int[] indexes) {
    int sum = 0;
    for (int i = 0; i < indexes.length; i++) {
        sum += values[indexes[i]];
    }
    return sum;
}
```

Here, indices come from the `indexes` array data. The compiler cannot deduce that all elements lie within `values`'s range; bounds checks remain necessary unless additional information proves it.

### 10.1. Loop predication

Some compilers can use an upfront check or guard to prove a group of array accesses safe, then reduce checks inside the loop body. On HotSpot, techniques like loop predication and range check elimination depend on loop shape, compiler version, and profiles. This is an implementation detail, not a promise that every standard loop will have exactly one bounds check.

Do not remove bounds checks by manually performing unsafe memory access. Bounds checks are part of Java's safety semantics; optimization is valid only when the compiler proves accesses remain valid.

## 11. Vectorization and SIMD

Vectorization converts multiple independent element-wise operations into vector operations capable of processing multiple values in a single SIMD instruction or suitable instruction group.

Example:

```java
static void add(float[] left, float[] right, float[] output) {
    for (int i = 0; i < left.length; i++) {
        output[i] = left[i] + right[i];
    }
}
```

Each iteration is independent if the arrays occupy suitable memory regions without aliasing that creates data dependencies. The JIT can vectorize some such loops on CPUs supporting SIMD.

### 11.1. Favorable conditions

- The loop has a simple structure, typically a steadily incrementing counted loop.
- Iterations are independent, not relying on results of prior iterations.
- Memory accesses are contiguous or use a compiler-supported stride.
- Data types and operations have vector support on the current architecture.
- No complex side effects or branches obstruct vectorization.

### 11.2. Hindering conditions

- Each iteration depends on the previous iteration's result, such as a prefix sum.
- Indirect array accesses or unanalyzable aliasing.
- Complex branches inside the loop body.
- Operations lack a suitable vector form or require strict evaluation order.
- The loop is too small or not hot enough for the JIT to invest optimization effort.

Do not assert a loop has been vectorized merely because it uses `float[]` or `int[]`. Inspect compiler output/assembly or measure on a controlled workload. Vectorization is a JIT- and CPU-dependent capability; Java source carries no portable guarantee that a specific loop will be vectorized.

## 12. Semantic constraints on loop optimization

### 12.1. Operation order and overflow

The compiler must preserve results according to Java types. Example:

```java
int sum = 0;
for (int i = 0; i < values.length; i++) {
    sum += values[i];
}
```

`int` overflows modulo (2^{32}) at the bit level. Transforming to wider addition and narrowing at the end could alter results if type conversion rules are not handled properly.

For `long`, the same 64-bit rule applies. For floating point, changing addition order can alter results due to rounding; the compiler must obey Java floating-point semantics and permitted optimization rules.

### 12.2. Volatile and concurrency

```java
static volatile boolean running = true;

static void work() {
    while (running) {
        doUnitOfWork();
    }
}
```

Each read of `running` is a volatile read. The compiler cannot simply hoist the read out of the loop and reuse an old value, because another thread may write `false` and `volatile` creates memory relationships that must be preserved.

For ordinary non-volatile fields, a program with a data race may not exhibit the semantics a programmer expects. Do not rely on DCE or loop optimization to fix synchronization bugs; use `volatile`, locks, atomics, or appropriate concurrency primitives.

### 12.3. Aliasing and data dependencies

If two references can point to the same array or object, a write can affect a subsequent read. The compiler must analyze aliasing before hoisting reads out of a loop or reordering operations.

Example:

```java
static void update(int[] source, int[] target) {
    for (int i = 0; i < source.length; i++) {
        target[i] = source[i] + 1;
    }
}
```

If `source` and `target` can be the same array, read/write ordering matters. A vector or unroll transformation must preserve equivalent results even in permitted aliasing cases.

### 12.4. Exceptions and side effects in loops

The compiler cannot move an operation that can throw an exception outside a loop if doing so causes the exception to occur on a different iteration or even when the loop does not execute at all. Similarly, it must not reorder I/O, volatile accesses, or side effects in an observable way.

## 13. Profile-guided optimization and deoptimization

The JIT can optimize using runtime data. For example, profiles show a branch is almost always true or a virtual call usually sees only one receiver type. The compiler can emit fast code for the common case while keeping guards for exceptional cases.

```mermaid
flowchart TD
    A["Interpreter collects profile"] --> B["JIT optimizes for common path"]
    B --> C["Guard / runtime assumption"]
    C --> D{"Assumption still valid?"}
    D -->|"Yes"| E["Continue optimized code"]
    D -->|"No"| F["Uncommon trap"]
    F --> G["Deoptimization"]
    G --> H["Reconstruct Java state"]
    H --> I["Interpreter or less optimized code"]
    I --> J["Updated profile"]
    J --> B
```

For instance, the JIT can optimize a loop when the profile shows a condition almost always holds the same value. If the condition changes, the guard may fail and the JVM deoptimizes to execute the semantically valid general path.

Deoptimization is not an application error. It is a runtime mechanism for restoring Java state when optimization assumptions no longer hold. The JVM can return to the interpreter, update the profile, and recompile with new information.

### 13.1. OSR for running loops

A long loop can become hot while the method is already mid-loop. On-Stack Replacement (OSR) lets the JVM transition a running frame into compiled machine code at the corresponding point inside the loop. Thus, a loop can be optimized without waiting for the next method invocation.

OSR, tiered compilation, and deoptimization can all occur during a single run. Timing and compilation levels depend on the runtime, compile thresholds, and workload.

## 14. Observing optimizations with HotSpot tools

No single tool reveals all optimization decisions. Combine bytecode, compilation logs, JFR, and performance measurements.

### 14.1. Inspecting bytecode with javap

```bash
javac LoopDemo.java
javap -c -p LoopDemo
```

`javap -c` shows the bytecode generated by the Java compiler. It is useful for identifying:

- Branch instructions and loop structure.
- Constants already folded by `javac`.
- `iinc`, array accesses, and method calls.
- String concatenation or operations represented in bytecode.

However, `javap` does not show the final JIT machine code. A loop intact in bytecode may still be unrolled, vectorized, or deeply transformed at runtime.

### 14.2. PrintCompilation and PrintInlining

On HotSpot, you can enable:

```bash
java -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
```

`PrintCompilation` shows which methods are compiled and their compilation levels. `PrintInlining` shows which calls are inlined or rejected, with reasons at a level of detail varying by version.

These two logs help determine whether a method is hot and whether helpers/loop bodies were inlined. They do not directly prove a specific arithmetic operation was eliminated.

### 14.3. LogCompilation and JITWatch

Some HotSpot builds support writing XML compilation logs:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation \
     -XX:LogFile=hotspot-compilation.xml -jar app.jar
```

The log file can be analyzed using tools like JITWatch to view compilation tasks, inlining, and compiler details recorded in the log. Flags and formats depend on the HotSpot build; verify support on the exact JDK. Logs can be large, so enable them only for appropriate measurement windows.

### 14.4. Assembly and perfasm

To inspect machine code, `-XX:+PrintAssembly` can be used on a suitable HotSpot build when a disassembler library such as `hsdis` is installed. Some benchmark setups use JMH's `perfasm` profiler or OS profiling tools to view assembly and hotspots.

This is an advanced tool depending on CPU, JDK build, system permissions, and supporting libraries. Not every machine can print assembly. Without a disassembler, you can still gather valuable information from JFR, compilation logs, and allocation/CPU profiles.

## 15. Measuring performance with JMH

Do not measure loop optimizations with a simple `System.nanoTime()` snippet and jump to conclusions. JIT warmup, dead-code elimination, constant folding, CPU frequency, GC, and OS scheduling can skew results.

JMH benchmark example:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class LoopBenchmark {
    private final int[] values = new int[4096];

    public LoopBenchmark() {
        for (int i = 0; i < values.length; i++) {
            values[i] = i;
        }
    }

    @Benchmark
    public long ordinaryLoop() {
        long sum = 0;
        for (int i = 0; i < values.length; i++) {
            sum += values[i];
        }
        return sum;
    }

    @Benchmark
    public long enhancedForLoop() {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }
}
```

JMH consumes return values to prevent dead-code elimination. This example lets you compare two ways of writing a loop with the same purpose; the JIT may optimize them into equivalent code. Do not assume an enhanced `for` is always slower or faster than an indexed `for` loop.

### 15.1. Benchmarking principles

- Use warmup so the JIT has time to compile and profile.
- Run multiple measurement iterations and multiple forks.
- Keep JDK, heap, CPU, data, and configuration identical across versions.
- Ensure results are consumed; avoid benchmarks being eliminated by DCE.
- Use representative data, not just a single constant prone to constant folding.
- Measure allocation, GC, and CPU alongside latency/throughput when appropriate.
- Use JMH or JFR profilers to identify actual bottlenecks.
- Do not place a million-iteration loop inside a benchmark if doing so distorts the unit of measurement or interferes with JMH; benchmark single operations suited to your goal.

### 15.2. Why can two source versions achieve the same speed?

The JIT can transform both versions into the same machine code. For example, an indexed `for` loop and an enhanced `for` loop over an array can often be lowered to similar forms. If two ways of writing produce the same result and the same profile, syntax differences do not guarantee performance differences.

Conversely, two nearly identical source versions can yield different machine code if one exposes aliasing, side effects, virtual calls, or conditions that prevent the compiler from optimizing.

## 16. Comprehensive example: constant folding and eliminating loop computations

```java
public final class OptimizationDemo {
    static int calculate(int[] values, int multiplier) {
        int result = 0;
        final int factor = 10 * 4;

        for (int i = 0; i < values.length; i++) {
            int unused = values[i] * 100;
            int scaled = values[i] * factor;
            result += scaled * multiplier;
        }

        return result;
    }
}
```

Optimization opportunities:

1. Constant folding turns `10 * 4` into `40`.
2. Dead code elimination removes the `unused` computation if it has no side effects and cannot throw a distinct exception beyond the array read still required for `scaled`.
3. Loop optimization can keep necessary bounds checks or eliminate some checks after proving index `i` is valid.
4. The JIT can simplify multiplications, combine expressions, and use an induction variable for `i`.
5. If the loop is hot enough and appropriately structured, the compiler may unroll or partially vectorize it.

The compiler cannot delete reading `values[i]` if doing so changes exception behavior. In the example, the read serving `scaled` is still needed. The second read can be removed along with multiplying `unused` only if there is no observable difference.

## 17. Exercises

### Exercise 1: Dead code elimination

Create the methods:

```java
static int deadStore(int input) {
    int value = input * 100;
    value = input + 5;
    return value;
}

static int withSideEffect(int input) {
    audit(input);
    return input + 5;
}

static void audit(int input) {
    System.out.println("input=" + input);
}
```

Compile, inspect bytecode with `javap -c`, and explain why the first multiplication can be eliminated in machine code while the `audit` call must preserve its side effect.

### Exercise 2: Constant folding and propagation

```java
static int constantExpression(int input) {
    final int factor = 6 * 7;
    return input * factor + 0;
}
```

Inspect bytecode with `javap -c -v`. Identify which operations `javac` can fold and which still depend on `input`. Then run a sufficiently hot workload and inspect the compilation log.

### Exercise 3: Loop invariant code motion

Write two methods that sum elements multiplied by a factor, one computing the factor inside the loop and one before the loop. Compare with JMH. Check whether the compiler can hoist the expression out of the loop automatically in the first version.

### Exercise 4: Unrolling and bounds checks

Compare a normal loop with the factor-4 unrolled version in section 8. Test arrays whose lengths are divisible by 4, not divisible by 4, empty, and single-element. Ensure both methods always return the same result before benchmarking.

### Exercise 5: Deoptimization and profiles

Create a method with a branch that frequently receives one type or value, then alter the workload so the rare path executes. Capture `PrintCompilation` or JFR and observe compilation/deoptimization events if supported by the recording. Explain why the JVM needs guards and deoptimization to preserve semantics.

## 18. Procedure for investigating when optimizations do not match expectations

1. **Identify the hot path.** Use JFR or a CPU profiler to find methods/loops actually consuming time.
2. **Read source and bytecode.** Use `javap -c -v` to see what structures `javac` produced.
3. **Confirm JIT compilation.** Use `PrintCompilation` or JFR to verify the method was compiled.
4. **Check inlining.** Use `PrintInlining` or compilation logs to see whether helpers/constructors were inlined.
5. **Look for semantic limits.** Check side effects, exceptions, `volatile`, aliasing, overflow, and iteration dependencies.
6. **Measure with JMH.** Use warmup, multiple forks, and representative data; consume results.
7. **Check allocation/GC.** Use JFR and GC metrics if the optimization aims to reduce allocations or memory traffic.
8. **Inspect machine code when needed.** Use assembly/perfasm if the environment supports it and unrolling/vectorization needs verification.
9. **Compare on a real workload.** Verify latency, throughput, and CPU; do not rely solely on microbenchmarks.
10. **Keep source maintainable.** Only write manual unrolling, strength reduction, or complex structures when measurements show stable gains.

## 19. Misconceptions to avoid

- **"The compiler deletes every line of code whose result is unused."** Statements with side effects or that can throw exceptions must preserve behavior.
- **"`final` is always a compile-time constant."** Values computed at runtime are not automatically constant expressions.
- **"javap shows the final machine code."** `javap` shows bytecode; JIT machine code requires other tools.
- **"A `for` loop is always faster than an enhanced `for`."** The JIT can lower both array loop forms to equivalent code.
- **"Hand-unrolling is always faster."** Code size, register pressure, and instruction cache effects can slow it down.
- **"Every standard loop is vectorized."** Vectorization depends on data, aliasing, operation types, compiler, and CPU.
- **"Bounds checks can be skipped because Java checks at compile time."** Runtime checks remain needed if the compiler cannot prove valid indices.
- **"Hoisting computations out of a loop is always safe."** Exception timing, volatile reads, side effects, and evaluation order must be preserved.
- **"Deoptimization means the JIT has a bug."** It is a normal mechanism for returning to valid execution when optimization assumptions no longer hold.
- **"One `nanoTime` measurement suffices to prove an optimization."** Warmup, repeated measurements, and an appropriate benchmarking tool are required.

## Key Takeaways

Dead code elimination removes computations, assignments, or branches that do not affect observable behavior; side effects, exceptions, `volatile`, and synchronization restrict elimination. Constant folding precomputes constant expressions, while constant propagation spreads known values to open simplification and DCE opportunities. Loop optimizations include loop invariant code motion, induction variable elimination, strength reduction, unrolling, unswitching, peeling, bounds check elimination, and vectorization. All transformations must preserve Java's overflow, floating-point semantics, aliasing, exception, and concurrency behavior. `javap` shows only bytecode; combine compilation logs, JFR, JMH, and assembly when needed to evaluate actual JIT optimizations. When profile assumptions no longer hold, the JVM can deoptimize and continue with the interpreter or less optimized code.
