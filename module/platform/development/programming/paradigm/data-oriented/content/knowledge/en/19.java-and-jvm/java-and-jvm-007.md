# Array Bounds Checking and JIT Loop Optimizations

In **Java**, accessing an array via `array[index]` carries an essential guarantee: the index must fall within `0` to `array.length - 1`. If the index is invalid, the program throws `ArrayIndexOutOfBoundsException` instead of reading or writing arbitrary out-of-bounds memory as happens in bugs with unchecked raw pointers. This guarantee supports Java's memory safety, while raising a performance question: when a loop processes millions of elements, **must the JVM perform a bounds check on every single iteration?**

The answer is **not necessarily**. The *Just-In-Time* (**JIT**) compiler can analyze a loop, prove that one or more accesses are always valid, and eliminate redundant machine-level checks while **preserving observable Java behavior**. This technique is commonly called **Range Check Elimination (RCE)** or **Bounds Check Elimination (BCE)**. It relates closely to hoisting checks outside loops, induction variable recognition, peeling early/late iterations, and other loop optimizations.

This lesson belongs to the **Java and JVM** chapter of the **Data Oriented Programming (DOP)** track. We begin with the array contract, analyze loop patterns the JIT can optimize, identify cases hard to prove safe, and connect these concepts to data layout, locality, batch processing, ECS, and SIMD. The goal is not "disabling safety checks," but **writing simple, contract-compliant data transformations that give the JVM optimization opportunities**, then measuring actual results.

> **Principle:** Bounds checking is part of Java semantics. The JIT may omit checks in machine code only when doing so preserves required exceptions and exact program behavior. Writing easily analyzable loops is far better than trying to replace checks with unsafe tricks or clever arithmetic.

## 1. Java's Array Indexing Contract

For an array `int[] values`, the validity condition for index `i` is:

```text
0 <= i && i < values.length

Example values.length = 4:
    i = 0, 1, 2, 3   -> valid
    i = -1, 4, 5     -> out of range
```

In Java, the length of **a specific array object** never changes after creation. Element contents can change, but no operation turns an `int[4]` object into that same object with length 5. Hence, `values.length` provides a natural bound for safe JIT reasoning. If the reference variable `values` is reassigned to another array, that is a separate object with its own length.

Cases to distinguish:

| Case | Java Behavior | Lesson |
|---|---|---|
| `values[0]`, array has at least one element | Reads first element. | Index is in bounds. |
| `values[values.length]` | Throws `ArrayIndexOutOfBoundsException`. | Upper bound is **exclusive**. |
| `values[-1]` | Throws `ArrayIndexOutOfBoundsException`. | Lower bound is 0. |
| `values[0]`, `values.length == 0` | Throws `ArrayIndexOutOfBoundsException`. | An empty array has no element 0. |
| `values.length` when `values == null` | Throws `NullPointerException`. | Null check is distinct from range check. |
| `values[i] = 7` when `i` is invalid | Throws exception; no out-of-bounds write occurs. | Rules apply to both reads and writes. |

When Java source is compiled to bytecode, array accesses become element-typed instructions such as `iaload` and `iastore` for `int[]`. JVM semantics for these instructions include null and range checks. However, **bytecode specifies operation semantics**, not a promise that JIT-compiled machine code will emit a separate check branch for every access.

## 2. Runnable Java Example: Full Scan, Slice Read, and Output Write

The following program uses **Java 17+** and only the standard library. It demonstrates three common loop patterns with explicit index contracts.

```java
import java.util.Arrays;
import java.util.Objects;

public final class BoundsCheckLesson {
    private BoundsCheckLesson() {}

    // All indexes i lie within [0, values.length).
    static long sumAll(int[] values) {
        Objects.requireNonNull(values, "values");
        long total = 0;
        for (int i = 0; i < values.length; i++) {
            total += values[i];
        }
        return total;
    }

    // Reads only from 'from', covering 'size' elements.
    static long sumSlice(int[] values, int from, int size) {
        Objects.requireNonNull(values, "values");
        Objects.checkFromIndexSize(from, size, values.length);

        // Addition is safe after the range has been validated.
        int end = from + size;
        long total = 0;
        for (int i = from; i < end; i++) {
            total += values[i];
        }
        return total;
    }

    // source and target must have the exact same element count.
    static void addBias(int[] source, int[] target, int bias) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(target, "target");
        if (source.length != target.length) {
            throw new IllegalArgumentException("Array lengths differ");
        }
        for (int i = 0; i < source.length; i++) {
            target[i] = source[i] + bias;
        }
    }

    public static void main(String[] args) {
        int[] values = {3, 5, 7, 11};
        System.out.println(sumAll(values));       // 26
        System.out.println(sumSlice(values, 1, 2)); // 12

        int[] result = new int[values.length];
        addBias(values, result, 2);
        System.out.println(Arrays.toString(result)); // [5, 7, 9, 13]

        try {
            sumSlice(values, 3, 2);
        } catch (IndexOutOfBoundsException expected) {
            System.out.println("Invalid slice rejected");
        }
    }
}
```

You can save this example separately as `BoundsCheckLesson.java` in a learning environment and run:

```text
javac BoundsCheckLesson.java
java BoundsCheckLesson
```

In `sumAll`, the `i < values.length` bound paired with `i++` forms an easily analyzable pattern. In `sumSlice`, `Objects.checkFromIndexSize(from, size, values.length)` (available since Java 9) validates the slice before the loop. In `addBias`, checking destination length before iterating ensures both arrays share the same index domain.

**Two notes:** `target` can actually be `source`; `addBias` remains correct because each iteration reads and updates only the same index `i`. The `int` addition follows Java integer overflow semantics; if business contracts forbid overflow, check value ranges, widen types, or use `Math.addExact()` as required.

## 3. From Source Code to JIT: When Does Optimization Occur?

Typically, Java source is compiled to bytecode first. At runtime, the JVM may initially **interpret** a method, gather profiling information, and then JIT-compile sufficiently "hot" code. On many HotSpot configurations, **tiered compilation** uses multiple compilation tiers (e.g., C1 and C2); exact names and policies depend on the JVM, version, and flags.

```mermaid
flowchart TD
    A[Java source code] --> B[JVM Bytecode]
    B --> C[Execute and collect profile]
    C --> D{Code hot enough?}
    D -->|Not yet| E[Continue executing in current tier]
    D -->|Yes| F[JIT analyzes types, loops, ranges]
    F --> G[Check bounds-check elimination feasibility]
    G --> H[Optimized machine code + fallback/deopt guards when needed]
```

The JIT can apply optimizations such as **inlining**, **loop unrolling**, **loop peeling**, **loop unswitching**, **range-check elimination**, **loop predication**, and, where suitable, **auto-vectorization**. These are compiler capabilities, **not guarantees that every HotSpot version will apply every optimization to every loop**.

A test program executing a loop once may never reach highly optimized machine code. The JVM may also use **On-Stack Replacement (OSR)** to transition a long-running loop into compiled code. When optimization assumptions no longer hold, the JVM can **deoptimize** back to a safer execution tier to preserve Java semantics.

Key implication when reading benchmarks: **cold startup time and steady-state post-warmup throughput are two separate questions**. Never compare two designs from a single `System.nanoTime()` call inside `main`.

## 4. Why Are Loops Bounded by `array.length` Easy to Optimize?

Consider the familiar loop:

```java
long total = 0;
for (int i = 0; i < values.length; i++) {
    total += values[i];
}
```

We can reason about the index as follows:

1. **Initialization:** `i = 0`, so `i` is non-negative.
2. **Condition:** the loop body executes only while `i < values.length`.
3. **Step:** `i++` produces a monotonically increasing sequence of indexes.
4. **Stable length:** `values.length` never changes for the same array object.

Provided the array is non-null and the condition holds before every iteration, every access `values[i]` stays within bounds. The JIT can recognize `i` as an **induction variable** and prove the bounds check on `values[i]` redundant on the optimized path.

```text
Array values with length = 4

 i     i < 4?    Accesses values[i]?
 0      true             values[0]
 1      true             values[1]
 2      true             values[2]
 3      true             values[3]
 4      false            no access
```

Because the loop condition already **tightly bounds** the access range, adding an extra `if (i >= 0 && i < values.length)` inside the body adds no safety. It only introduces redundant checks in source for the compiler to analyze and clutters the code. Still, never assume the JIT definitely removes every check: that depends on index expressions, aliasing, the compiler, and optimization goals.

### Eliminating Checks, Not Eliminating Protection

Saying "the JIT deletes checks" can be misleading. More accurately, **it proves a check cannot fail along a given execution path**, so emitting a runtime check instruction is unnecessary. If another path could access an invalid index, the JIT must retain appropriate checks, split paths, or use a valid guard mechanism to still throw exceptions per Java semantics.

## 5. Caller-Provided Bounds: Validate Before Iterating

The following loop has no guarantee that `end <= values.length`:

```java
static long sumPrefixUnchecked(int[] values, int end) {
    long total = 0;
    for (int i = 0; i < end; i++) {
        total += values[i];
    }
    return total;
}
```

If `end` exceeds array length, some iteration will throw `ArrayIndexOutOfBoundsException`. If `end < 0`, the loop silently returns `0` without error even if the input contract forbids negative limits. The JVM **cannot arbitrarily assume caller parameter `end` is valid**.

A well-contracted API validates arguments at the boundary:

```java
static long sumPrefix(int[] values, int end) {
    Objects.requireNonNull(values, "values");
    Objects.checkFromToIndex(0, end, values.length);

    long total = 0;
    for (int i = 0; i < end; i++) {
        total += values[i];
    }
    return total;
}
```

`Objects.checkFromToIndex(0, end, values.length)` guarantees `0 <= end <= values.length`, ensuring the loop body accesses only valid slots. The compiler **may** leverage this precondition to generate a cleaner optimized path. Still, input validation's primary role is **defining and enforcing the contract**, not guaranteeing fewer machine instructions.

**Timing and exception type are also observable behavior.** Rejecting an invalid `end` upfront differs from running part of the loop and then throwing `ArrayIndexOutOfBoundsException`: the exception occurs earlier and may be the more general `IndexOutOfBoundsException` class. If the loop body performs I/O, callbacks, or side effects, this behavioral difference matters. Use early validation when it matches the API contract you intend to publish.

## 6. The `from + size` Trap: Integer Overflow and Slices

A common bug in batch processing uses an unguarded sum of offset and size:

```java
// Do not treat this expression as a complete safety check:
if (from >= 0 && size >= 0 && from + size <= values.length) {
    // ...
}
```

In Java, standard `int` addition can **overflow and wrap around**. Two very large non-negative numbers can make `from + size` negative, falsely satisfying `<= values.length`. Using that overflowed sum as a loop bound can cause incorrect processing or skipped data.

To validate slice `[from, from + size)` safely, use:

```java
Objects.requireNonNull(values, "values");
Objects.checkFromIndexSize(from, size, values.length);
int end = from + size; // Safe addition because range is now validated.
```

Or, to write an explicit overflow-free check:

```java
if (from < 0 || size < 0 || from > values.length ||
    size > values.length - from) {
    throw new IndexOutOfBoundsException("Invalid slice");
}
int end = from + size;
```

This pattern is especially important in **batch processing**: a bad `offset`, `length`, or `limit` can corrupt a whole loop or break pagination. Checking with `values.length - from` is safe only because `from` has already been verified non-negative and no greater than array length.

### Boundary Cases to Test

| `from` | `size` | Expected Slice Contract Result |
|---:|---:|---|
| `0` | `0` | Valid, empty slice. |
| `0` | `values.length` | Valid, entire array. |
| `values.length` | `0` | Valid, empty slice at the end. |
| `values.length` | `1` | Invalid. |
| `-1` | `1` | Invalid. |
| `1` | `-1` | Invalid. |
| `Integer.MAX_VALUE` | `Integer.MAX_VALUE` | Invalid for normal arrays; overflow must not bypass the check. |

## 7. Off-by-One, Strides, and Complex Index Expressions

**Off-by-one** is a very common error:

```java
// Wrong: when i == values.length, access exceeds upper bound.
for (int i = 0; i <= values.length; i++) {
    consume(values[i]);
}

// Correct for full-array traversal.
for (int i = 0; i < values.length; i++) {
    consume(values[i]);
}
```

Not every loop bounded by `< values.length` is safe for *every* inner index expression:

```java
// Loop index i is valid, but values[i + 1] fails on the last element.
for (int i = 0; i < values.length; i++) {
    consume(values[i + 1]);
}

// Proper index range for i + 1.
for (int i = 0; i + 1 < values.length; i++) {
    consume(values[i + 1]);
}
```

The second pattern uses `i + 1` in the condition; starting from 0 and bounded by a real array's length, this expression stays within safe `int` range. When strides are large, indexes are multiplied by factors, or computed from multiple variables, evaluate overflow risk and true data bounds separately.

For instance, in `for (int i = start; i < end; i += step)`, if `step` comes from the caller, validate `step > 0` and guard against increment overflow. If `i += step` exceeds `Integer.MAX_VALUE` and wraps negative, `i < end` remains true and runs unwanted iterations. For complex indexing, use wider intermediate counters, overflow-safe termination conditions, or pre-validated slices so reasoning stays simple.

**Key point:** simple induction variables and array-linked bounds are easier for the JIT to analyze than multi-operation, branchy, unconstrained index expressions. Treat that as a hint about **optimizability**, never as an excuse to alter business requirements just for a pretty `for` loop.

## 8. Indirect Access: Bounds Checks Are Often Still Needed

Consider a **gather** loop: the target slot is read from another index array.

```java
static long gatherSum(int[] values, int[] positions) {
    Objects.requireNonNull(values, "values");
    Objects.requireNonNull(positions, "positions");

    long total = 0;
    for (int i = 0; i < positions.length; i++) {
        total += values[positions[i]];
    }
    return total;
}
```

Here, the JIT can prove `i` is within `positions`'s bounds, yet **cannot deduce from `i`'s bounds alone that `positions[i]` lies within `[0, values.length)`**. The index array could contain `-1`, oversized numbers, or change between calls. Therefore, `values[positions[i]]` may require runtime bounds checking.

Adding a pre-validation pass:

```java
for (int p : positions) {
    if (p < 0 || p >= values.length) {
        throw new IndexOutOfBoundsException("Invalid source index");
    }
}
```

**validates the index set contract at check time**, yet does not guarantee the JIT will omit bounds checks in the subsequent pass. It also adds another full traversal. If another thread can concurrently mutate `positions` without synchronization, pre-checking does not guarantee values remain unchanged; proper **ownership, immutable snapshots, or synchronization** are required. Java's runtime still prevents out-of-bounds memory access, but memory safety does not guarantee business-level data consistency.

With randomly scattered indexes, even if all indexes are valid, **poor memory locality** often dominates a few bounds-check branches. When the workload permits, sorting/grouping accesses by key or changing data layout yields larger gains than chasing bounds-check elimination.

## 9. Java 2D Arrays Are Arrays of Arrays

In Java, `int[][] matrix` is **an array of references to separate `int[]` arrays**. Each row can have its own length, or even be `null` if permitted. Unlike a contiguous rectangular block, this representation involves multiple references, multiple array objects, and corresponding checks.

```java
int[][] matrix = {
    {1, 2, 3},
    {4, 5},
    {6, 7, 8, 9}
};

long total = 0;
for (int row = 0; row < matrix.length; row++) {
    int[] valuesInRow = matrix[row];
    for (int col = 0; col < valuesInRow.length; col++) {
        total += valuesInRow[col];
    }
}
System.out.println(total); // 45
```

This loop handles rows of varying lengths. Extracting the row into local variable `valuesInRow` clarifies scope and can help the compiler analyze the active row's length. Still, do not claim it is always faster than writing `matrix[row][col]`: the JIT may optimize repeated loads automatically depending on version.

For a **rectangular grid** with millions of numeric elements scanned frequently, consider a flat `int[]` indexed by `row * width + col`:

```java
static long sumFlatGrid(int[] cells, int width, int height) {
    Objects.requireNonNull(cells, "cells");
    if (width <= 0 || height < 0 ||
        (long) width * height != cells.length) {
        throw new IllegalArgumentException("Invalid grid dimensions");
    }

    long total = 0;
    for (int row = 0; row < height; row++) {
        int base = row * width;
        for (int col = 0; col < width; col++) {
            total += cells[base + col];
        }
    }
    return total;
}
```

The size check uses `(long) width * height` to **prevent `int` overflow during validation**. Once verified against `cells.length`, `row * width` and `base + col` for valid iterations stay within `int` range and inside the array. Even though a human can prove this, the JIT does not necessarily prove and eliminate every bounds check in this nested-loop form.

If the task simply **sums all elements** and does not need row/column coordinates, `for (int i = 0; i < cells.length; i++)` is simpler both in code and for compiler optimization. Choose representation and traversal according to the **actual access path**, rather than flattening data for its own sake.

## 10. Relationship to AoS, SoA, AoSoA, and Locality

A simulation with many entities having coordinates and velocities can store data in three ways:

| Layout | JVM Representation Idea | Impact on Loop Path |
|---|---|---|
| **AoS (Array of Structures)** | `Particle[]`, each slot pointing to an object with `x`, `y`, `vx`, `vy`. | Convenient for reading one full entity; many objects/references can scatter accesses and add GC pressure. |
| **SoA (Structure of Arrays)** | Primitive arrays `float[] x`, `float[] y`, `float[] vx`, `float[] vy`. | Easy contiguous numeric scans; must keep equal lengths and index alignment per entity. |
| **AoSoA (Array of Structures of Arrays)** | Partition entities into blocks; inside each block store short per-field arrays. | Enables tiled cache/SIMD processing under suitable conditions; must handle unused lanes. |

With **SoA**, an update kernel can look like:

```java
static void integrateX(float[] x, float[] vx, float dt) {
    Objects.requireNonNull(x, "x");
    Objects.requireNonNull(vx, "vx");
    if (x.length != vx.length) {
        throw new IllegalArgumentException("Column lengths differ");
    }
    for (int i = 0; i < x.length; i++) {
        x[i] += vx[i] * dt;
    }
}
```

`x.length == vx.length` guarantees both columns share the same index range. However, **equal lengths are not enough to guarantee correct data**: you must preserve the invariant that `x[i]` and `vx[i]` belong to the same entity. Also, passing `x == vx` changes update semantics compared to two distinct columns; APIs should define whether aliasing a single array across both parameters is allowed.

The JIT may eliminate bounds checks and may vectorize valid calculations, yet these two optimizations are **distinct**. It can eliminate bounds checks without vectorizing due to dependencies, aliasing, or branches; conversely, it can emit vector code paired with guard/fallback paths. **Memory locality** is another axis: contiguous primitive arrays generally favor sequential scans over object graphs with heavy pointer indirection, though real gains still require measurement.

In **ECS**, a Movement System can process `Position` and `Velocity` components in batches. Storing data as SoA/AoSoA clarifies math and index bounds. Even so, touching only relevant components does not automatically guarantee vectorization; cross-system synchronization, entity insertions/deletions, and chunk layout still drive performance.

## 11. Loop-Carried Dependencies, Aliasing, and Vectorization Potential

Consider an in-place recurrence:

```java
for (int i = 1; i < values.length; i++) {
    values[i] = values[i - 1] + 1;
}
```

Bounds checks for `values[i]` and `values[i-1]` are easily proven safe, yet **iteration `i` depends on the output of iteration `i-1`**. This is a **loop-carried dependence**; eliminating bounds checks does not remove the dependence. The JVM must preserve sequential ordering or apply a provably equivalent transformation.

Switching to a *snapshot* input array and a separate output array:

```java
for (int i = 1; i < previous.length; i++) {
    next[i] = previous[i - 1] + 1;
}
```

with `next.length >= previous.length` makes iterations data-independent. However, **the algorithm changed**: each `next[i]` reads the prior state rather than the newly computed element from iteration `i-1`. Use this only if business logic permits. If `next` and `previous` refer to **the exact same array object**, the in-place dependence remains; contracts must restrict aliasing.

Unlike raw pointer slices in C/C++, two Java `int[]` parameters are either **the exact same array** or **two completely disjoint array objects**; they cannot partially overlap at shifted byte offsets via pointer arithmetic as in C. However, `ByteBuffer` views/slices or off-heap memory regions can share backing storage in subtler ways governed by their own API rules.

Similarly, a **reduction** like `sum += values[i]` has a dependence on the accumulator variable, yet the compiler may restructure it into multiple accumulators when arithmetic semantics permit. For floating-point numbers, changing addition order alters rounding results; `Math.fma`, hardware FMA, vectorization, and arithmetic rules must align with reproducibility requirements. Never assume every vector optimization preserves bit-for-bit results when reordering floating-point math.

## 12. Other Loop Optimizations: Hoist, Unroll, Peel, and Unswitch

Bounds-check elimination often works alongside other loop transformations. Knowing the terminology helps interpret compiler logs without confusing mechanisms:

| Optimization | General Idea | Conditions / Trade-offs |
|---|---|---|
| **Loop invariant code motion / hoisting** | Move calculations constant across iterations outside the loop. | Must not alter observable exception order or side effects. |
| **Range-check elimination** | Omit bounds checks the JIT proves cannot fail. | Valid only on proven paths and conditions. |
| **Loop predication** | Express certain checks as a pre-loop guard for an optimized path. | Must fall back/deoptimize when the guard fails, preserving semantics. |
| **Loop peeling** | Split out the first or last few iterations so the main body has a simpler domain. | Increases code size and control flow; benefit depends on workload. |
| **Loop unrolling** | Replicate loop body operations per counter increment. | Cuts loop overhead, but can increase code size and register pressure. |
| **Loop unswitching** | Split loop into separate versions based on a loop-invariant branch condition. | Duplicates loop bodies, increasing generated machine code size. |
| **Auto-vectorization** | Apply one instruction across multiple elements. | Requires compatible dependencies, types, aliasing, access patterns, and cost model. |

For instance, a loop-invariant `if (applyBias)` branch can be hoisted out or unswitched into two separate loops by the JIT. Conversely, non-inlined method calls, indirect data lookups, or per-element branches can block desired compiler optimizations.

**Never "help the JIT" by removing business input validation or substituting an algorithm with different results.** Instead, write clean kernels, pass pre-validated ranges, limit global state dependencies, and keep unrelated work out of hot loops whenever it improves both clarity and measured performance.

## 13. Not Every Index Access Is Primitive Array Access

In Java, `list.get(i)` on `List<Integer>` carries list API bounds checking, yet is not identical to `int[]`:

- `ArrayList` wraps a backing array and a `size` field; calls can involve method invocation, list contract checks, and boxing/unboxing depending on context. The JIT **may inline** operations when concrete types are known, depending on execution profiles.
- `LinkedList` indexed access walks linked nodes and does not share array random-access cost.
- `IntStream` or the Stream API carries pipeline semantics; the JVM may optimize or inline parts of it, but does not guarantee identical machine code to a direct `for` loop.
- `ByteBuffer.get(index)` follows buffer bounds rules (`limit` and API semantics), distinct from `array.length` checks.
- `System.arraycopy`, `Arrays.fill`, and standard library routines may be JIT intrinsics; do not write complex manual loops assuming they automatically beat standard intrinsics.

A key DOP decision is whether **physical representation matches the operation**. If a kernel processes millions of `int`s, `int[]` or primitive columns can cut boxing and indirection compared to object lists. If an application handles only a handful of elements and needs flexible APIs, rewriting the entire model just to save a few bounds checks is rarely worthwhile.

## 14. Reading JIT Diagnostics and Benchmarking Properly

A valid loop **may** be optimized differently by HotSpot depending on JDK version, CPU architecture, data characteristics, method hotness, and JVM flags. You cannot verify RCE simply by noting the absence of `if` statements in Java source.

Common observation approaches:

1. **Compilation info:** HotSpot typically supports flags like `-XX:+PrintCompilation` to see which methods compile. This **is not a detailed per-bounds-check report**.
2. **Optimization/diagnostic logs:** flags, tools, and output formats vary across JVMs and builds; consult documentation for your exact runtime version to inspect compiler decisions.
3. **Assembly/IR:** confirming whether a bounds check was truly eliminated or a loop was vectorized often requires inspecting generated assembly or compiler IR with appropriate tooling. Not seeing a single branch does not prove every check vanished; understand guards, deoptimization, and fallback paths.
4. **Benchmarking with JMH:** Java Microbenchmark Harness handles warm-up, multiple measurements, forks, and guards against common microbenchmark traps. It is an external library/tool, not part of the standard JDK.

A sensible measurement checklist:

| Measurement Question | What to Control |
|---|---|
| Which loop has meaningful bounds-check cost? | Measure a baseline; never guess by counting `[]` in source. |
| Do small and large arrays behave differently? | Test sizes inside and beyond CPU caches, with realistic value distributions. |
| Has the JIT optimized the code? | Warm-up, forks, JDK build, VM, and compilation flags. |
| Was the computation optimized away entirely? | Ensure outputs are properly consumed by the benchmark harness. |
| Are candidates performing identical work? | Match inputs, access counts, contract checks, and exception semantics. |
| Did a layout change truly help? | Include AoS→SoA conversion, allocations, GC, and output serialization costs. |
| Which paths are RAM/cache bound? | Measure throughput, allocations, memory bandwidth/cache misses when tooling permits. |

**Common measurement pitfalls:** comparing a warmed-up method against a cold first call; allocating arrays inside the timed loop for one variant but not the other; discarding outputs so the JIT eliminates computation; or testing all-zero datasets that skew branch predictors and caches. These mistakes routinely outweigh the impact of a bounds check.

### Never Make "0 Bounds Checks" the Sole Goal

A loop with bounds checks can still outperform an unchecked one if its data layout has better locality, fewer operations, or fewer allocations. Conversely, eliminating redundant checks matters little if the application spends most of its time waiting on SQL queries, JSON parsing, or network I/O. In large data pipelines, **end-to-end timing and profiling** matter far more than chasing a single machine instruction.

## 15. Testing Correctness and Safety While Optimizing

Before refactoring a loop to be "JIT-friendly," test edge cases that commonly break bounds conditions:

| Input / Scenario | Expected Outcome |
|---|---|
| Empty array | `sumAll` returns 0; never accesses element 0. |
| Single element | Reads that element accurately without exceeding upper bound. |
| Slice `(0, 0)` or `(length, 0)` | Returns sum 0. |
| Final slice `(length - 1, 1)` on non-empty array | Reads the last element accurately. |
| Slice `(length, 1)` | Rejected. |
| Negative `from` or `size` | Rejected per contract. |
| Very large `from` and `size` | Does not overflow to bypass range checks. |
| Two SoA columns with differing lengths | Rejected before starting updates. |
| Gather index array with out-of-range value | Throws appropriate exception; never skips invalid indexes. |
| Concurrent threads mutating data while reading | Needs proper snapshot/synchronization; bounds checks alone do not preserve business consistency. |

If an operation permits **same-array input and output**, test that explicitly. With `addBias`, reading and writing the same index works; with `values[i] = values[i-1] + 1`, parallelizing breaks results. For external inputs, validate contracts at the ingress boundary and keep hot loops focused on pre-validated transformations.

Distinguish **boundary bugs** from **arithmetic differences**. `float[]` and `double[]` arrays can involve `NaN`, `Infinity`, and rounding differences if compilers or algorithms reorder operations. Tolerance-based assertions are valid only when permitted by contract; if bit-identical outputs are required, evaluate vector/reduction transformations carefully.

## 16. Workflow for Applying These Concepts in a JVM DOP Feature

A practical workflow when facing large loops:

1. **Lock down the data contract:** numeric types, domains, lengths, index semantics, array ownership, and exception policy.
2. **Simplify control flow:** separate parsing/I/O from transformations; identify batches, slices, and fields actually needed.
3. **Write clean loops:** favor simple induction variables bounded by array lengths or pre-validated slices; avoid overflow-prone nested index math.
4. **Guard external boundaries:** use `Objects.checkFromIndexSize`, overflow-safe bounds checks, or clean data APIs; distinguish input validation from machine optimization.
5. **Evaluate layout:** for bulk numeric scans, consider `int[]`, `float[]`, SoA/AoSoA; for keyed queries, indexes may help more than loop micro-tweaks.
6. **Analyze dependencies:** check for cross-iteration reads/writes, array aliasing, and contract-permitted vectorization.
7. **Benchmark and test:** verify identical outputs, proper exceptions, warm-up, and measure memory/CPU/end-to-end metrics under representative load.
8. **Keep the simpler design if targets are met:** never sacrifice maintainability merely on speculation that the JIT will emit fewer branches.

## 17. Applied Exercises

A learning platform stores millions of study-time values in `int[] secondsSpent` and uses `int[] lessonIndexes` to select lessons for aggregation. An API takes a slice `(from, size)` and computes total time, the count of lessons exceeding a threshold, and totals by lesson index.

1. Write a slice-summation function checking `from`/`size` so addition cannot overflow. Which empty slices should be valid?
2. For `for (int i=0; i<secondsSpent.length; i++)`, explain why the JIT can prove `secondsSpent[i]` is always in bounds. What changes if the condition is `i <= secondsSpent.length`?
3. For `secondsSpent[lessonIndexes[i]]`, why aren't `i`'s bounds sufficient to prove source-array indexes are valid? Does a pre-validation pass guarantee the JIT eliminates all bounds checks?
4. If using `int[][]` to store per-student scores, explain the difference between Java jagged arrays and flat `int[]`; what must be checked before computing `row * width + col`?
5. Two parameters `float[] x` and `float[] vx` might reference the exact same array. How does that impact an in-place update kernel? Contrast this with partially overlapping raw pointers in C.
6. A JMH benchmark shows a `for` loop outperforming `IntStream`. What evidence do you need before concluding the difference comes from bounds-check elimination rather than allocation, inlining, caching, or warm-up?
7. When an ECS migrates from `Particle[]` to SoA arrays, which index invariants must be preserved so fields never attach to the wrong entity? Describe how to benchmark the full pipeline rather than counting index-check instructions.

**Key takeaways:** Java **always preserves array index safety**, while the JIT can **eliminate machine checks it proves redundant**. Loops with simple induction variables, `array.length`-linked bounds, and explicitly validated slices optimize cleanly; indirect indexing, overflow-prone math, aliasing, and loop-carried dependencies add constraints. In DOP, put correctness and data contracts first, pick memory layouts matching operations, and rely on profiling and real JVM benchmarks to evaluate RCE, vectorization, and loop optimizations.
