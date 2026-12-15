# Distinguishing JVM Optimizations from Java Language Guarantees in Tiered JIT

**Topic:** Tiered Compilation  
**Lesson:** Distinguishing JVM optimizations from language guarantees  
**Environment:** Java 17+; focus on the HotSpot JVM and Java rules currently in effect.

The same Java program can be executed by a bytecode interpreter, by machine code compiled across multiple JIT tiers, or by a re-optimized machine-code version after the JVM gathers more data. **Execution strategy may change, while the behaviors Java guarantees to the program must remain intact.**

For example, HotSpot may inline a method call, elide non-escaping object allocations, eliminate array bounds checks it proves always hold, or replace machine code when an assumption ceases to be valid. Those actions **are never allowed** to violate integer overflow rules, observable order of side effects, mandatory exceptions, object identity, or Java Memory Model (JMM) happens-before relationships.

## 1. Two Layers to Distinguish

| Layer | What Does It Govern? | Examples |
|---|---|---|
| **Java Language Specification (JLS)** | Semantics of expressions, operators, evaluation, exceptions, threads, and JMM that Java programs may rely upon | Two's-complement `int` overflow; left-to-right operand evaluation order; `volatile` and `synchronized` rules |
| **Java Virtual Machine Specification (JVMS)** | Class file format, bytecode, valid execution semantics, verification, and JVM responsibilities | Bytecode must have effects equivalent to specified semantics |
| **Java SE API contracts** | Behavior promised by public APIs | `Math.addExact` throws `ArithmeticException` on overflow; `AtomicInteger.incrementAndGet` increments atomically |
| **HotSpot implementation** | Interpreter/JIT choices, tiers, inlining, escape analysis, compiled-code cache, heuristics, deoptimization | A method may be compiled by C1/C2 or remain uncompiled; no guarantee on invocation count before optimization |
| **Observed performance** | Depends on JDK, CPU, load, warm-up, config, and runtime profiles | Latency, throughput, allocation rate, compiler time; **not** an outcome fixed by the JLS |

**Key boundary:** valid outcomes are defined by Java contracts; the execution path producing those outcomes is the JVM's choice. JLS/JVMS do not require a program to run on HotSpot, C1, or C2; a compliant Java runtime may execute differently.

Do not repeat “the JIT is allowed to rewrite code however it likes” without the crucial qualifier: it may only perform transformations **compatible with every observable behavior permitted by the specification**, including multithreaded synchronization cases.

## 2. Role of Tiered Compilation in HotSpot

**Tiered compilation** combines initial execution with runtime profiling and compilation of frequently executed methods:

1. **Interpreter:** begins bytecode execution and can collect information on branches, calls, and execution frequency.
2. **Fast compilation levels (typically C1):** produces machine code relatively quickly and can keep profiling instrumentation attached to guide subsequent decisions.
3. **More deeply optimizing compilation (typically C2):** uses profiles to apply more expensive optimizations to paths considered worthwhile.
4. **Dynamic adaptation:** when profiles shift, new classes load, assumptions fail, or the compiler needs to swap code, the JVM can recompile, **deoptimize** to less optimized code, and continue executing correctly.

In common HotSpot C1/C2 configurations, diagnostic levels appear as **0 = interpreter**, **1–3 = C1/profiling modes**, and **4 = C2**. These are **implementation details for observation**, not a language API or a guarantee that every method passes through 0 → 1 → 2 → 3 → 4. A method may skip levels, be replaced, not get hot enough to compile, or follow a different path depending on JVM/JDK/flags.

**On-Stack Replacement (OSR)** lets a long-running loop switch to a compiled version without waiting for the method to return and be called again. `-XX:+PrintCompilation` may show a `%` marker on OSR entries; whether OSR happens is an implementation detail.

**Deoptimization** is essential to speculative optimization: for instance, a profile might have seen only one object type at a call site; the JIT can build a fast path with a guard, but when another type appears, it must return to the valid path or recompile. “Previously saw only type A” must never turn into “type B is permanently forbidden.”

### Conceptual Illustration

```text
Java Bytecode
     |
     v
Interpreter + profiling
     |
     +--> early compiled code / more profiling (typically C1)
     |                  |
     |                  v
     +------------> deeply optimized code (typically C2)
                            |
              assumption broken / profile changed
                            |
                            v
                    guard, deoptimization,
                    run valid path / recompile
```

The goal is shortening startup time while achieving strong long-running throughput. **There is no guarantee speed increases for every method**; compilation itself consumes CPU and memory, and behavior depends on workload.

## 3. Optimizations the JVM May Perform Without Promising To

| Common Optimization | Idea | What Must Not Be Concluded |
|---|---|---|
| **Method inlining** | Fold callee logic into caller to cut call overhead and unlock inter-method optimizations | “Small methods are guaranteed to be inlined.” |
| **Constant folding / propagation** | Precompute values provably invariant | “The JIT can alter overflow results or side effects.” |
| **Dead-code elimination** | Drop computations with no observable effect | “Unused code still makes a benchmark measure real work.” |
| **Escape analysis / scalar replacement** | Analyze non-escaping objects, potentially holding fields as scalars and skipping heap allocation | “Every `new` guarantees a heap allocation”; or conversely “the JIT guarantees removing `new`.” |
| **Bounds/null-check elimination** | Omit checks when proven a path cannot fail | “Mandatory exceptions can be skipped on an actually failing path.” |
| **Loop optimization** | Unroll, hoist invariant computations, fuse valid steps | “Side-effect order can be changed arbitrarily.” |
| **Devirtualization / speculative inlining** | Pick a fast path for observed receiver types, guarded as needed | “Unseen types will be mishandled.” |
| **Lock elimination / coarsening** | Remove or merge locks when proven not to change observable synchronization | “Removing locks is safe on any shared object.” |
| **Intrinsics / SIMD when suitable** | Replace an API operation/loop with an equivalent optimized instruction sequence | “Every system will use the exact same CPU instruction.” |

**Optimization gains are optional; semantic guarantees are mandatory.** Even when an object never physically materializes on the heap due to escape analysis, observable Java outcomes must remain consistent with the specified program.

## 4. Language Guarantees the JIT Must Respect

### 4.1. Integer Overflow Has Defined Semantics

`int` is 32-bit signed, `long` is 64-bit signed. Primitive addition, subtraction, and multiplication wrap according to Java integer rules rather than throwing automatically. For example:

```java
int wrapped = Integer.MAX_VALUE + 1;  // Integer.MIN_VALUE
int exact = Math.addExact(40, 2);       // 42
// Math.addExact(Integer.MAX_VALUE, 1) -> ArithmeticException
```

This is an **illustrative snippet**, not a standalone program. The compiler may **constant-fold** the first addition; the result must still be `-2147483648`. Do not assume, as in some other languages, that signed integer overflow lets the compiler choose arbitrary behavior. If business logic forbids overflow, use `Math.addExact`, range checks, or an appropriate numeric type.

### 4.2. Evaluation Order and Observable Side Effects

Operands of Java operators are evaluated **left to right**, subject to specific rules for short-circuit and conditional expressions regarding whether an operand is evaluated. The JIT may reorder internal computations **only if the result and observable side effects still match the specification**.

```java
// Illustrated inside a method:
// left(events) appends 'L', returns 2; right(events) appends 'R', returns 3.
int result = left(events) + right(events);
// events must be "LR", result must be 5.
```

It cannot produce an observable `"RL"` just to utilize the CPU pipeline better. For pure operations with no side effects, however, the compiler has wide room for valid transformations.

### 4.3. Exceptions and Safety Checks

When a program genuinely accesses an array out of bounds, dereferences `null`, divides an integer by zero, or calls an API contractually required to throw under given conditions, the runtime must exhibit the corresponding failure behavior. The JIT may **eliminate redundant checks** if it proves a path cannot violate the condition; it may never silently return a normal value where an exception is required.

For example, a loop whose index `i` stays within `0..array.length-1` may avoid per-element bounds checks, yet `array[array.length]` must still fail if actually executed.

### 4.4. Floating-Point Has Rules; Real Algebra Does Not Apply Arbitrarily

Since Java 17, floating-point expressions are evaluated under Java's **consistent strict semantics**. IEEE 754 execution involves rounding, infinity, NaN, and signed zero; many identities true over real numbers are **not equivalent** for `double`/`float`.

```java
double x = 8.0e307;
double a = 4.0 * x * 0.5; // Infinity
double b = 2.0 * x;       // 1.6E308 (finite)
```

The compiler cannot rewrite `4.0 * x * 0.5` into `2.0 * x` here because the results differ. Likewise, `NaN == NaN` is `false`, and comparisons/transformations must preserve Java rules. Avoid relying on the JIT to “speed up” math by bending floating-point rules; if a problem needs tolerance-based comparison, design explicit epsilon comparisons.

### 4.5. Object Identity and Initialization Order

The JIT may merge or elide allocations proved to produce no observable difference, yet it cannot make two references that must point to the same object appear as distinct objects, or corrupt properly published `final` field values. `a == b`, constructors/methods with side effects, class initialization order, and observable exceptions remain bound by Java semantics.

For instance, `new Pair(...)` in a practical program may be optimized away via escape analysis and inlining, yet Java **never promises** allocation will definitely be eliminated. Do not use constructor call counts as a direct measure of physical heap allocations when the compiler is free to optimize.

## 5. Java Memory Model: Valid Optimizations in Multithreaded Programs

This is the most commonly confused area when comparing JIT behavior and language rules. The **JMM** (`JLS 17`) defines possible outcomes of reading/writing shared variables and **happens-before** relationships. Both the JIT and CPU are permitted to reorder internal operations **within the bounds of that model**.

- **Program order** creates happens-before edges between actions within the same thread per JMM rules.
- **`volatile`:** a write to a volatile variable synchronizes-with a subsequent read of that volatile variable in synchronization order; data written before publishing can be seen when another thread properly reads the flag.
- **`synchronized`:** unlocking a monitor synchronizes-with a subsequent lock on the **same** monitor, while also providing mutual exclusion while holding the lock.
- **`Thread.start()` and `Thread.join()`:** establish specified happens-before relationships.
- **`AtomicInteger`:** provides atomic updates per its API contract along with corresponding memory effects.

Illustrating publication via a volatile flag (the two blocks represent **code in two different threads**, not a standalone program):

```java
// Shared fields:
static int data;
static volatile boolean ready;

// Writer thread:
data = 42;
ready = true;

// Reader thread:
if (ready) {
    // Once true is observed from the corresponding publish,
    // data == 42 must be observed, assuming no competing writes.
    assert data == 42;
}
```

**Important limitation:** `volatile` guarantees visibility and proper ordering, yet `volatileCount++` is **read + add + write**, not an atomic increment. Under concurrent threads, use `AtomicInteger.incrementAndGet()`, `LongAdder` (when aggregated counters fit the trade-off), or proper locking. Nor does `volatile` automatically make an algorithm containing data races safe.

If code **lacks synchronization** between conflicting accesses, never rely on “it always prints the right value on my machine,” “it works with `-Xint`,” or “it passes in debug mode.” Lucky outcomes in programs with data races **are not Java guarantees**, and JIT optimizations can expose latent bugs. That does not mean the compiler violated the JMM: the bug is the missing happens-before relationship in the program.

## 6. Java 17+ Program Comparing Semantics Under Interpreter and JIT

The file **`JitContractDemo.java`** below actively verifies multiple Java contracts in a single program. The `calculate(...)` loop creates an opportunity for runtime optimization over many iterations, and `Pair` is a candidate for inlining/escape analysis. **Do not make whether optimization happened a PASS condition.**

`seed` and `observed` are `volatile`. The loop reads `seed` repeatedly, and the result is published through `observed` so the computation has an explicit consumer. Still, `volatile` **is not** a general-purpose benchmarking technique, and execution speed is not tested here.

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class JitContractDemo {
    private static volatile int seed = 7;
    private static volatile long observed;

    private record Pair(int left, int right) {}

    static int calculate(int n) {
        Pair pair = new Pair(n * 31, n ^ 0x5a);
        return pair.left() + pair.right();
    }

    static int left(StringBuilder events) {
        events.append('L');
        return 2;
    }

    static int right(StringBuilder events) {
        events.append('R');
        return 3;
    }

    public static void main(String[] args) throws InterruptedException {
        long sum = 0;
        for (int i = 0; i < 500_000; i++) {
            sum += calculate((i + seed) & 31);
        }
        observed = sum;
        if (sum != 280_000_000L) {
            throw new AssertionError("Wrong checksum: " + sum);
        }

        int overflow = Integer.MAX_VALUE + 1;
        if (overflow != Integer.MIN_VALUE) {
            throw new AssertionError("Broken int overflow");
        }
        boolean exactThrows = false;
        try {
            Math.addExact(Integer.MAX_VALUE, 1);
        } catch (ArithmeticException e) {
            exactThrows = true;
        }
        if (!exactThrows) throw new AssertionError("Expected ArithmeticException");

        StringBuilder events = new StringBuilder();
        int value = left(events) + right(events);
        if (!events.toString().equals("LR") || value != 5) {
            throw new AssertionError("Evaluation order changed");
        }

        double x = 8.0e307;
        boolean floatingPoint = Double.isInfinite(4.0 * x * 0.5)
                && Double.isFinite(2.0 * x);
        if (!floatingPoint) throw new AssertionError("Floating point changed");

        AtomicInteger count = new AtomicInteger();
        Runnable increment = () -> {
            for (int i = 0; i < 10_000; i++) count.incrementAndGet();
        };
        Thread first = new Thread(increment);
        Thread second = new Thread(increment);
        first.start();
        second.start();
        first.join();
        second.join();
        if (count.get() != 20_000) {
            throw new AssertionError("Lost atomic updates");
        }

        System.out.println("SUM=" + observed);
        System.out.println("INT_OVERFLOW=" + overflow);
        System.out.println("ADD_EXACT_THROWS=" + exactThrows);
        System.out.println("ORDER=" + events + "/" + value);
        System.out.println("FLOAT_RULES=" + floatingPoint);
        System.out.println("ATOMIC_COUNT=" + count.get());
    }
}
```

**Compile and run** from the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 JitContractDemo.java

# Run with HotSpot's default mechanism (usually tiered JIT enabled):
java JitContractDemo

# Run with the interpreter, without JIT:
java -Xint JitContractDemo

# Also view diagnostic lines for JIT-compiled methods:
java -XX:+PrintCompilation JitContractDemo
```

Under both runs **without diagnostic logging enabled**, the **program's** exact stdout is:

```text
SUM=280000000
INT_OVERFLOW=-2147483648
ADD_EXACT_THROWS=true
ORDER=LR/5
FLOAT_RULES=true
ATOMIC_COUNT=20000
```

With `-XX:+PrintCompilation`, HotSpot prints additional compiler log lines; those lines are **not fixed** in order, count, or tier. For instance, markers like these might appear in a C1/C2 HotSpot environment (solely to illustrate how to read them):

```text
...  3  JitContractDemo::calculate (...)
...  4  JitContractDemo::calculate (...)
...     JitContractDemo::calculate (...) made not entrant
...  %  4  JitContractDemo::main @ ...
```

Numbers `3`/`4` in this output format typically indicate tiers; `%` marks OSR, and `made not entrant` can appear when a compiled version is no longer chosen for new calls. Do not use the exact appearance of any log line as a test assertion: these decisions depend on HotSpot version, profiles, and configuration.

**How to interpret each check in the demo:**

1. **`SUM`:** `calculate` operations must yield the same result whether or not the JVM inlines the method, eliminates `Pair` allocations, or partially vectorizes computation. `280000000` verifies Java-level correctness, not whether escape analysis occurred.
2. **`INT_OVERFLOW` / `ADD_EXACT_THROWS`:** regular `int` addition wraps, whereas `Math.addExact` actively detects overflow. The JIT must keep these two behaviors distinct.
3. **`ORDER`:** the two methods mutating `StringBuilder` must have observable order `LR`, regardless of underlying machine instruction scheduling.
4. **`FLOAT_RULES`:** floating-point overflow of `4.0*x*0.5` and finiteness of `2.0*x` cannot be collapsed into one expression yielding the wrong result.
5. **`ATOMIC_COUNT`:** two threads each increment `AtomicInteger` 10,000 times and join via `join()`; the total must be `20000`. This does not mean incrementing a `volatile int` would be equally safe.
6. **No timing check:** speed differences are not semantic failures. To measure performance, design a separate benchmark rather than treating a tiny program's runtime as a JVM optimization benchmark.

If you want to observe differences between tiered and non-tiered execution on **HotSpot**, `-XX:-TieredCompilation` disables **tiering**. It **does not mean** interpreter-only execution and is not Java language syntax. `-Xint` is the flag for interpreted execution in comparative experiments like above.

## 7. Analyzing a Speculative Optimization: Inlining and Deoptimization

Suppose a program contains:

```java
interface Calculator {
    int calculate(int x);
}

static int call(Calculator c, int x) {
    return c.calculate(x);
}
```

This is an **illustrative API snippet**, without `main` or full runnable classes. When runtime profiles observe only one `Calculator` implementation, HotSpot can optimize the call for that type, even inlining code with a guard. If a different implementation is passed later, the VM must take the proper fallback path or deoptimize/recompile.

Two conclusions must be kept separate:

- **The JVM chooses:** whether to devirtualize, how deeply to inline, what profiles to use, and when to deoptimize. These vary by load and JDK.
- **The language requires:** `call(c, x)` must apply proper dynamic dispatch to the actual runtime instance according to Java rules; it may never retain a wrong result just because of an old profile.

The same holds for **branch prediction**, **null-check hoisting**, and **escape analysis**: optimizations can rely on proven or guarded conditions, yet can never turn valid new inputs into wrong behavior.

## 8. Tests and Benchmarks: What Should You Measure?

### Testing Correctness

First verify **program obligations**. Test boundary values and cases with side effects:

| Test Category | What to Check |
|---|---|
| Operators | `int/long` overflow, division by zero, bit shifts, signed zero / NaN / Infinity |
| Order | Side effects from operands, short-circuiting, exception paths |
| Objects | Aliasing, `==`, references, and class initialization; never rely on physical addresses |
| Exceptions | Null, bounds, casts, APIs throwing `ArithmeticException` |
| Synchronization | `volatile` publication, shared locks, atomic operations, `start()/join()` |
| Hotness | Identical results cold vs. hot, interpreter vs. JIT |
| Polymorphism | Interface calls with multiple implementations, introducing new types after warm-up |

For multithreaded programs, design tests with valid synchronization rather than trying to “verify behavior” by waiting for a rare race to appear. A test passing many times does not prove code is data-race-free; review happens-before edges and use suitable concurrency testing tools.

### Measuring Performance

When checking whether inlining, escape analysis, or tiered JIT improves throughput, measure with a standard tool such as **JMH (Java Microbenchmark Harness)**, using **warm-up**, multiple measurement iterations, independent forks, and checks against unintended dead-code elimination or constant folding. Never run a single `System.nanoTime()` loop and claim Java/JIT provides a performance guarantee.

Variables to record: JDK/VM version, CPU, OS, JVM flags, heap, background load, forks, warm-up duration, and how results are consumed. Valid benchmarks must not assume identical JIT compile counts, tiers, or pause times across machines.

Do not treat `-XX:+PrintCompilation` as a detailed profiler showing “how much faster it actually ran.” It only signals compiler activity; profile with JFR or suitable measurement tools when investigating real performance.

## 9. Common Misconceptions

| Incorrect Claim | Accurate Understanding |
|---|---|
| “The JIT is allowed to remove array checks, so out-of-bounds accesses won't fail.” | Only provably redundant checks are removed; genuine out-of-bounds accesses must still throw. |
| “A method called 10,000 times definitely promotes to C2.” | There is no language-guaranteed fixed compilation threshold. |
| “`-XX:-TieredCompilation` disables the JIT completely.” | It only disables HotSpot's multi-tier policy; `-Xint` is interpreter-only. |
| “`new` always allocates a real object on the heap.” | A non-escaping object may be optimized via scalar replacement, though this is not guaranteed. |
| “Optimizations can rewrite `(4*x)*0.5` as `2*x` because they are algebraically equal.” | For floating-point, rounding/overflow can change outcomes; the JLS constrains transformations. |
| “If `volatile++` produces the right output in tests, it's atomic.” | `volatile` does not make read-modify-write atomic; use atomic operations or locks. |
| “HotSpot previously saw only class A, so it's allowed to return wrong results for class B.” | Optimizations use guards/deopt/fallbacks to preserve dynamic dispatch. |
| “`made not entrant` means the program crashed or errored.” | It can simply be a compiled-code lifecycle state, not a business-logic error. |
| “Interpreter passes and JIT fails is normal.” | Both paths must preserve valid Java behavior; discrepancies usually point to unsynchronized races, environment dependencies, or a bug to investigate. |
| “Timing a run tells you the JIT inlined a method.” | Timings are affected by many factors; rely on profiles, logs, and concrete evidence rather than a single number. |

## 10. Lesson Completion Checklist

- [ ] Distinguish **Java contracts (JLS/JVMS/API/JMM)** from **HotSpot optimization strategies**.
- [ ] Explain interpreter, C1, C2, tiering, OSR, and deoptimization without treating them as language constraints.
- [ ] List possible optimizations (inlining, constant folding, escape analysis, bounds-check elimination) and state their semantic-preservation conditions.
- [ ] Correctly test `int` overflow, mandatory exceptions, side-effect order, floating-point rules, and `AtomicInteger` synchronization.
- [ ] Run the demo with `java` and `java -Xint`, verifying **six identical stdout lines**.
- [ ] Read `-XX:+PrintCompilation` as diagnostic logs without asserting on tier or compilation timing.
- [ ] Separate correctness tests from throughput/latency benchmarks; use JMH when measuring optimizations.
- [ ] Recognize that `volatile` visibility differs from atomicity of `++`, and prevent data races via happens-before.

**Current reference documentation:** [JLS 25 — Chapter 15, Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html), [JLS 25 — Chapter 17, Threads and Locks / Java Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html), [Oracle Java SE 25 — HotSpot Performance Enhancements / Tiered Compilation](https://docs.oracle.com/en/java/javase/25/vm/java-hotspot-virtual-machine-performance-enhancements.html), [Java SE 25 — java command options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html), [OpenJDK JMH](https://github.com/openjdk/jmh). Content focuses on Java semantics and currently supported HotSpot/JIT mechanisms, without relying on deprecated flags or behavior.
