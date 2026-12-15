# Reductions, Evaluation Order, and Floating-Point Differences in the Java Vector API

## 1. Objectives and current technology status

A **reduction** is an operation that **combines multiple values into a single value**: summing totals, multiplying products, finding min/max, or combining bits. In the **Vector API** chapter of module `JAVA_VERSION_JAVA24`, we focus on reductions **across the lanes** of a SIMD vector using methods such as `FloatVector.reduceLanes(...)` and `IntVector.reduceLanes(...)`. The core technical issue: to optimize performance, hardware and the JVM may **change the associativity order of operations**, whereas floating-point addition and multiplication are **not truly associative** due to rounding.

After this lesson, you will be able to:

- Distinguish *lane-wise operations* from *cross-lane reductions* and understand `VectorOperators.Associative`.
- Analyze why `(a + b) + c` can differ from `a + (b + c)` for `float`/`double`.
- Use `reduceLanes(ADD)`, `reduceLanes(MUL)`, `reduceLanes(MIN/MAX)`, and masked reductions with `VectorMask`.
- Handle remaining elements when the array length is not divisible by the lane count.
- Design numerical verification criteria, control rounding errors, benchmark, and choose an approach suited to business requirements.
- Identify the **exact incubator status of the Java Vector API** so an experimental API is not mistaken for a stabilized one.

### 1.1. Do not confuse incubator with preview or standard APIs

| JDK | JEP | Vector API Status |
| --- | --- | --- |
| **Java 24** | **JEP 489** | **Vector API — Ninth Incubator** |
| **Java 25** | **JEP 508** | Tenth Incubator |
| **Java 26** | **JEP 529** | Eleventh Incubator |
| **Java 27** | **JEP 537** | **Twelfth Incubator**, still in the `jdk.incubator.vector` module |

As of **November 2026**, the Vector API **is not yet a standard Java SE API**. It continues to be shipped for experimentation and feedback, while concepts such as `VectorSpecies`, `VectorMask`, and `reduceLanes` remain present in JDK 27. You should neither dismiss a working technology solely because it is incubating, nor **expect source/binary compatibility across future JDKs as if it were a standard API**.

To compile/run the Vector API on the JDKs above, pass **`--add-modules jdk.incubator.vector`**. This is an **incubator module**, not a *preview feature*: **`--enable-preview` is not the flag needed just to enable the Vector API**.

> **Adoption guidance:** Understand the semantics and measurement methodology first; benchmark on the target CPU and JDK. If a product strictly forbids depending on an incubator, prefer scalar loops or code that the JIT auto-vectorizes, switching to the Vector API only when technical requirements and deployment policies allow.

## 2. Lane-wise vs. cross-lane: two distinct operations

A `FloatVector` is an immutable sequence with a fixed number of lanes. For a 128-bit vector holding 32-bit `float` values, there are four lanes:

```text
VectorSpecies<Float> = 128 bits / 32 bits per float = 4 lanes

Vector A:       [ 1.0,  2.0,  3.0,  4.0 ]
Vector B:       [10.0, 20.0, 30.0, 40.0 ]

Lane-wise A+B:  [11.0, 22.0, 33.0, 44.0 ]   → still a vector
Reduction ADD:  1.0 + 2.0 + 3.0 + 4.0        → a single scalar value
```

In the API:

```java
// Illustrative expression; assumes a and b are FloatVectors of the same species.
FloatVector sums = a.add(b);                      // lane-wise
float total = a.reduceLanes(VectorOperators.ADD); // cross-lane
```

`add` combines **corresponding lanes** of two vectors, whereas `reduceLanes` combines **different lanes within a single vector**. A vector reduction does not mean execution across multiple Java threads; this is **SIMD inside CPU/JIT**, distinct from concurrency with virtual threads.

### 2.1. Commonly used operators

| Operator | Example | Common usage | Notes |
| --- | --- | --- | --- |
| `VectorOperators.ADD` | `v.reduceLanes(ADD)` | Sum | `float`/`double` may differ due to evaluation order |
| `VectorOperators.MUL` | `v.reduceLanes(MUL)` | Product | `float`/`double` may differ due to evaluation order |
| `VectorOperators.MIN` | `v.reduceLanes(MIN)` | Minimum | Must account for `NaN` and `-0.0` rules |
| `VectorOperators.MAX` | `v.reduceLanes(MAX)` | Maximum | Must account for `NaN` and `+0.0` rules |
| `VectorOperators.AND/OR/XOR` | `intVector.reduceLanes(AND)` | Bitwise combination | Only for appropriate integral types |
| `VectorOperators.FIRST_NONZERO` | `v.reduceLanes(FIRST_NONZERO)` | First lane with non-zero bit representation | **Preserves lane order**; do not substitute addition |

Not every lane-wise operator is a reduction operator. For example, `SUB` and `DIV` are binary operators but are **not** `VectorOperators.Associative` for passing to `reduceLanes`. Passing an unsupported operator for a vector type can throw `UnsupportedOperationException`.

### 2.2. Integer reduction example

Create `IntegerReduction.java`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;

public class IntegerReduction {
    public static void main(String[] args) {
        int[] values = {1, 2, 3, 4};
        IntVector vector = IntVector.fromArray(
            IntVector.SPECIES_128, values, 0
        );

        System.out.println("ADD = " + vector.reduceLanes(VectorOperators.ADD));
        System.out.println("MIN = " + vector.reduceLanes(VectorOperators.MIN));
        System.out.println("MAX = " + vector.reduceLanes(VectorOperators.MAX));
    }
}
```

With **JDK 24 or later containing the incubator module**, compile and run:

```bash
javac --add-modules jdk.incubator.vector IntegerReduction.java
java --add-modules jdk.incubator.vector IntegerReduction
```

Output:

```text
ADD = 10
MIN = 1
MAX = 4
```

Note: `int` in Java has **32-bit overflow**; `int` addition only preserves results modulo \(2^{32}\), and does not turn into unbounded exact integer arithmetic. If you need to avoid overflow on large sums, accumulate in a wider type or check for overflow; do not treat reductions as a cure-all for numerical errors.

## 3. Why can floating-point reductions differ from sequential addition?

### 3.1. Mathematical associativity no longer strictly holds

Over exact real numbers, addition and multiplication are associative:

\[
(a+b)+c=a+(b+c).
\]

However, `float` and `double` use finite IEEE 754 precision. **Every operation can round**, so different parenthesizations can produce different results. Elements with vastly different magnitudes make loss of significant digits especially visible.

Consider four `float` values:

```text
[1.0e20f, 1.0f, -1.0e20f, 1.0f]
```

Three groupings:

```text
Left to right:
  (((1e20 + 1) + (-1e20)) + 1)  → 1.0f
           ^ 1 is lost when added to 1e20

Adjacent pairs:
  (1e20 + 1) + ((-1e20) + 1)    → 0.0f

Alternative pairs:
  (1e20 + (-1e20)) + (1 + 1)    → 2.0f
```

All three are associative groupings of adding the **exact same four numbers**, yet rounding produces different answers. Therefore, assuming "reordering addition does not change the result" is **unsafe** for floating-point numbers.

### 3.2. Contract of `reduceLanes(ADD/MUL)`

According to the Javadoc for `VectorOperators` and `FloatVector.reduceLanes`, when using **`ADD` or `MUL` for cross-lane reduction on `float`/`double`**:

1. The JVM is allowed to choose the lane combination order to use optimal hardware instructions.
2. **That order is left unspecified**; it is not required to proceed from lane 0 to the last lane.
3. Bit-exact results **may differ**, even for identical inputs, depending on the platform's implementation and optimizations.
4. A default left-to-right scalar loop and a SIMD reduction **have no contract to match bit-for-bit**.

This is **not a bug just because two results differ by a few ULPs**. It is a publicly documented design choice allowing the JVM to emit fast vector instructions.

**What also must NOT be inferred:** "The Vector API always produces a different result" or "The Vector API is always fast." On a given CPU/JVM, a specific reduction tree may happen to yield the exact same number as the scalar loop; on another platform or after JIT warmup, the internal order may change. Performance depends on SIMD support, data size, memory loads/bandwidth, and execution overhead.

## 4. Runnable example: observing addition-order differences

Create the file `FloatOrderDemo.java`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;

public class FloatOrderDemo {
    public static void main(String[] args) {
        float[] data = {1.0e20f, 1.0f, -1.0e20f, 1.0f};

        float sequential = 0.0f;
        for (float x : data) {
            sequential += x; // Left to right, rounded at each step
        }

        float adjacentPairs =
            (data[0] + data[1]) + (data[2] + data[3]);
        float otherPairs =
            (data[0] + data[2]) + (data[1] + data[3]);

        var species = FloatVector.SPECIES_128; // 4 float lanes
        var vector = FloatVector.fromArray(species, data, 0);
        float vectorReduced = vector.reduceLanes(VectorOperators.ADD);

        System.out.println("Sequential: " + sequential);
        System.out.println("Adjacent pairs: " + adjacentPairs);
        System.out.println("Other pairs: " + otherPairs);
        System.out.println("Vector: " + vectorReduced);
        System.out.println(
            "Vector raw bits: 0x" +
            Integer.toHexString(Float.floatToRawIntBits(vectorReduced))
        );
    }
}
```

Run with JDK 24–27:

```bash
java --version
javac --add-modules jdk.incubator.vector FloatOrderDemo.java
java --add-modules jdk.incubator.vector FloatOrderDemo
```

**The three scalar lines have deterministic results** for this input:

```text
Sequential: 1.0
Adjacent pairs: 0.0
Other pairs: 2.0
```

**Do not prescribe the `Vector: ...` line in advance**: the value returned by `reduceLanes(ADD)` is computed by the JVM in an allowed associativity order and does not necessarily match whichever illustrative parenthesization you predicted. The `Vector raw bits` line helps compare representations when investigating discrepancies; do not treat the hex value from a single run as a fixed constant across all CPUs/JDKs.

> **Note when experimenting:** `FloatVector.SPECIES_128` uses a 128-bit shape to make four lanes easy to visualize; on a CPU that does not efficiently support this shape, the JVM may use a fallback. That does not change the reduction ordering rules. When optimizing real applications, `SPECIES_PREFERRED` lets the JDK pick the platform-appropriate vector size.

## 5. Combining multiple vectors and the effect of lane size

For arrays of thousands of elements, a reduction typically has **two levels of combination**:

1. **Within each vector:** `reduceLanes(ADD)` reduces lanes into a scalar, with unspecified internal order for `float`/`double`.
2. **Across blocks:** the program adds the resulting scalars into a running total. Changing the block size also changes which groups of numbers get rounded together.

```text
Array: x0 x1 x2 x3 | x4 x5 x6 x7 | x8 x9 ...
       └─ vector A ─┘ └─ vector B ─┘
             ↓               ↓
          reduce A        reduce B
             └──── accumulate results ────→ total
```

If one machine has 128-bit vectors, each `float` block may have 4 lanes; with `SPECIES_PREFERRED` on another machine, vectors may have 8 or 16 lanes. **The same input sequence can be grouped differently**, so floating-point results can vary when changing CPUs, JVMs, configurations, or versions.

### 5.1. Summing with `SPECIES_PREFERRED` and masked tail handling

Create `FloatArrayReduction.java`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;
import jdk.incubator.vector.VectorMask;

public class FloatArrayReduction {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    static float scalarSum(float[] values) {
        float result = 0.0f;
        for (float value : values) {
            result += value;
        }
        return result;
    }

    static float vectorSum(float[] values) {
        int lanes = SPECIES.length();
        int upperBound = SPECIES.loopBound(values.length);
        float result = 0.0f;

        // Full blocks; no mask needed.
        for (int i = 0; i < upperBound; i += lanes) {
            var v = FloatVector.fromArray(SPECIES, values, i);
            result += v.reduceLanes(VectorOperators.ADD);
        }

        // Tail: mask to avoid reading past the end of the array.
        if (upperBound < values.length) {
            VectorMask<Float> tail =
                SPECIES.indexInRange(upperBound, values.length);
            var v = FloatVector.fromArray(
                SPECIES, values, upperBound, tail
            );
            result += v.reduceLanes(VectorOperators.ADD, tail);
        }
        return result;
    }

    public static void main(String[] args) {
        float[] values = {
            1.0e20f, 1.0f, -1.0e20f, 1.0f,
            1.5f, 2.5f, 3.5f
        };
        System.out.println("Lane count: " + SPECIES.length());
        System.out.println("Scalar sum: " + scalarSum(values));
        System.out.println("Vector sum: " + vectorSum(values));
    }
}
```

Compile and run:

```bash
javac --add-modules jdk.incubator.vector FloatArrayReduction.java
java --add-modules jdk.incubator.vector FloatArrayReduction
```

**Do not hardcode the vector result** for this array with large magnitude differences. The lane count and rounding depend on the platform, so the example intentionally prints both sums for comparison. On an empty array, both methods return `0.0f`; on an array shorter than one vector, the tail branch remains valid.

### 5.2. What role does the mask play?

- `SPECIES.loopBound(length)` returns the starting index of the remainder after full blocks.
- `SPECIES.indexInRange(offset, length)` gives the valid lanes in the final block.
- `FloatVector.fromArray(..., mask)` loads only elements whose lane is enabled; disabled lanes are filled with the default value.
- `reduceLanes(ADD, mask)` **reduces only the enabled lanes**. Do not rely on incidental values in disabled lanes.

If you forget the mask when the array length is not divisible by `SPECIES.length()`, a full-vector `fromArray` at the end of the array can throw `IndexOutOfBoundsException`. If you instead pad the array with "junk" data without a mask, the sum will also be wrong even if no exception is thrown.

**Not every reduction has identity 0.** `ADD` uses +0 and `MUL` uses 1; for `MIN/MAX` you must use the appropriate identity, or negative/positive results can easily be corrupted.

## 6. Masked reductions and identity values

The Javadoc for `FloatVector.reduceLanes(op, mask)` specifies that if **no lanes are selected**, the reduction returns the **identity value of the operator**:

| `float` Operator | Value when no lanes are selected |
| --- | --- |
| `ADD` | `+0.0f` |
| `MUL` | `1.0f` |
| `MAX` | `Float.NEGATIVE_INFINITY` |
| `MIN` | `Float.POSITIVE_INFINITY` |
| `FIRST_NONZERO` | `+0.0f` |

Why doesn't `MAX` use 0? Given the array `[-8, -4, -2]`, an identity of `0` would make the max 0 even though **0 is not in the array**. The identity `-∞` never overrides any finite value. Similarly, `MIN` uses `+∞` so it never overrides positive numbers.

Verification example:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorMask;

public class MaskedReduction {
    public static void main(String[] args) {
        var species = FloatVector.SPECIES_128;
        var data = new float[] {-8.0f, -4.0f, -2.0f, 99.0f};
        var v = FloatVector.fromArray(species, data, 0);

        // Select the first three lanes, excluding the lane with 99.
        VectorMask<Float> firstThree = species.indexInRange(0, 3);
        System.out.println(v.reduceLanes(VectorOperators.MAX, firstThree));
        System.out.println(v.reduceLanes(VectorOperators.ADD, firstThree));

        VectorMask<Float> none = species.indexInRange(4, 4);
        System.out.println(v.reduceLanes(VectorOperators.ADD, none));
        System.out.println(v.reduceLanes(VectorOperators.MUL, none));
        System.out.println(v.reduceLanes(VectorOperators.MIN, none));
    }
}
```

Output:

```text
-2.0
-14.0
0.0
1.0
Infinity
```

Key point: the **load mask** and the **reduction mask** are two separate operations. Even though a masked load puts `0` into invalid lanes, when computing `MUL` or `MIN/MAX` you still must use a **masked reduction** to exclude dummy lanes from the reduction.

### 6.1. Signed zero, NaN, and infinity

With floating-point numbers, special values complicate things further:

- `+0.0f` and `-0.0f` compare equal under `==`, yet **differ in raw bits** and can affect division or `MIN/MAX`.
- `Float.NaN` does not equal itself under `==`; test with `Float.isNaN`.
- `Float.POSITIVE_INFINITY` and `NEGATIVE_INFINITY` follow specific algebraic rules; `+∞ + (-∞)` yields NaN.
- `MIN`/`MAX` follow Java's corresponding floating-point operator semantics, including `NaN` and zero-sign handling; do not assume they are equivalent to `<` or `>` comparisons that ignore `NaN`.
- `FIRST_NONZERO` prioritizes the **lowest-indexed lane whose bit representation is non-zero**. Thus `-0.0f` may be treated as distinct from `+0.0f` in this reduction.

If your business domain can produce NaN, infinity, or signed zero, write dedicated tests for them. Do not use only a small set of integers to conclude a reduction formula works for all data.

## 7. Handling result differences according to business requirements

### 7.1. Do not always use `==` for `float` results

If the goal is an **approximate sum** within an acceptable error margin, test against tolerances defined by the business domain. For example:

```java
static boolean closeEnough(float expected, float actual) {
    if (Float.isNaN(expected) || Float.isNaN(actual)) {
        return Float.isNaN(expected) && Float.isNaN(actual);
    }
    if (!Float.isFinite(expected) || !Float.isFinite(actual)) {
        return expected == actual;
    }
    float absoluteError = Math.abs(expected - actual);
    float scale = Math.max(Math.abs(expected), Math.abs(actual));
    float absoluteTolerance = 1.0e-4f;
    float relativeTolerance = 1.0e-5f;
    return absoluteError <=
        absoluteTolerance + relativeTolerance * scale;
}
```

**This is only a policy sample**, not a default threshold right for every system. On inputs prone to **catastrophic cancellation**, errors can be large; comparing against a single sequential `float` loop also does not guarantee the mathematically "true" value. Define acceptable precision from requirements and compare against an appropriate reference computation.

In some systems, you should also test:

- Absolute error: `|actual − reference|`, useful near zero.
- Relative error: ratio relative to reference magnitude, avoiding division when reference is near zero.
- ULP distance: comparing representation distance when deep numerical precision is required.
- `NaN`/infinity: requires a clear accept/reject policy.
- `+0.0`/`-0.0`: check raw bits if the sign of zero is a significant business property.

### 7.2. Need bit-for-bit reproducible results?

If you need the **exact same bits** as a left-to-right scalar loop on every run, **do not use `reduceLanes(ADD/MUL)` assuming it will follow that order**. Options:

1. **Keep a deterministic-order scalar loop** if that is the contract.
2. If still processing data with vectors, vectorize only lane-wise operations with suitable semantics and then **accumulate scalar in the required order**; the cost of extracting lanes/preserving order may diminish SIMD gains.
3. For high-precision computation, consider **accumulating in `double`**, error-compensation algorithms like **Kahan/Neumaier**, or domain-appropriate exact arithmetic. These reduce rounding error but **do not automatically make every vector reduction bit-for-bit identical**.
4. Standardize conversion and rounding at the **end point** of the calculation rather than arbitrarily summing many `float` values of widely varying magnitudes.

Example reference sum using a `double` accumulator:

```java
static double sumInDouble(float[] values) {
    double sum = 0.0;
    for (float x : values) {
        sum += x;
    }
    return sum;
}
```

This technique can **preserve more significant digits** than accumulating in `float`, though `double` still has finite precision and its addition remains non-associative. If each block has already been rounded by `FloatVector.reduceLanes(ADD)`, summing block results in `double` **cannot recover information already lost within a block**. For monetary ledgers, the right choice may be **`BigDecimal` or integer minor units** rather than `float`.

### 7.3. Does `strictfp` fix the ordering?

No. Since Java 17, the Java language already enforces strict floating-point semantics, so `strictfp` is not a switch to "lock vector reduction order." **The Vector API Javadoc still permits `ADD`/`MUL` reductions to have unspecified associativity order**, regardless of whether you add `strictfp` to a class or method. If bitwise reproducibility is required, choose an algorithm with an appropriate contract rather than relying on this modifier.

## 8. Proper benchmarking: speed goes hand in hand with accuracy

Being faster does not automatically mean being a valid business replacement. When benchmarking:

1. **Align semantics**: do scalar and vector use the same types, NaN handling, overflow, tail masking, and reduction rules?
2. **Use diverse datasets**: small numbers, very large numbers, opposing signs, NaN, ±∞, ±0.0, empty arrays, and lengths not divisible by `SPECIES.length()`.
3. **Measure on target hardware**: `SPECIES_PREFERRED` varies by CPU, OS, JDK, and VM configuration.
4. **Avoid cold single-run timing**: the JVM uses JIT and tiered optimizations. Use **JMH** or an equivalent benchmark with warmup, forks, realistic inputs, and dead-code elimination safeguards.
5. **Record both accuracy and performance**: throughput, latency, variance, maximum error, RMS, or application-level metrics.
6. **Verify hardware acceleration**: using a Vector API operation does not guarantee emission of optimal SIMD instructions; sometimes the compiler falls back to scalar.

**Common testing trap:** calling `assertEquals(scalarSum, vectorSum)` for every array and treating any float difference as a bug. The contract of `reduceLanes(ADD)` explicitly allows changing combination order. Conversely, do not use "rounding differences are normal" to ignore real logic bugs: dropped elements, wrong masks, lost NaNs, or double-counted blocks are still bugs.

## 9. Choices when implementing real projects

| Need | Technical recommendation |
| --- | --- |
| Signal processing, graphics, numeric math with bounded error tolerance | Consider Vector API; benchmark and verify within tolerance |
| Accounting/financial totals requiring exact decimal accuracy | `BigDecimal` or integer minor units; do not default to `float` SIMD |
| Float results must match sequential addition bit-for-bit | Preserve the specified addition order, typically via scalar reduction |
| Large sums needing lower error without strict bitwise identity | Consider wider accumulators, Kahan/Neumaier, or a specified pairwise tree |
| API stability required / incubator unacceptable | Standard Java loops, letting the JIT auto-vectorize where possible |
| Experimenting with optimization on JDK 24–27 | Use `jdk.incubator.vector` with `--add-modules`; pin JDK configuration for testing |

**Do not confuse `Vector API` with virtual threads.** The Vector API targets SIMD computation *inside CPU cores*, not managing I/O tasks, and does not provide concurrency limits like `Gatherers.mapConcurrent`. Each tool solves a different bottleneck.

## 10. Practice questions

1. For `float[] a = {1.0e20f, 1f, -1.0e20f, 1f}`, manually compute the left-to-right sum and the two pairwise groupings in section 3. Explain each loss of precision.
2. Run `FloatOrderDemo` with `SPECIES_128` on two different JDKs/CPUs. Can you require every machine to print the exact same `vectorReduced`? Why or why not?
3. In `FloatArrayReduction`, replace `SPECIES_PREFERRED` with `SPECIES_128`; measure lane length and inspect the result. Why can the same input yield a different sum?
4. With a mask enabling lanes `0,1,2` of `[-8,-4,-2,99]`, predict `MAX` and `ADD`; with an all-false mask, predict the identities for `ADD`, `MUL`, and `MIN`.
5. Identify the bug if you compute `MIN` over an array of positive numbers by filling disabled lanes with `0` and running an unmasked reduction.
6. Choose appropriate test criteria for: (a) summing pixel values with allowed error tolerance; (b) computing bank balances; (c) a numerical problem requiring results identical to a scalar loop.
7. Is the Vector API in Java 27 a standardized API? When compiling, is `--enable-preview` required? What is the right flag?
8. Why does promoting the accumulator from `float` to `double` **after** a float reduction fail to recover rounding error already lost?

**Suggested answers:** (1) respectively yields `1`, `0`, `2` under the given groupings; (4) `MAX=-2`, `ADD=-14`, empty mask yields `+0`, `1`, `+∞` respectively; (5) `0` can become a spurious minimum; (7) JDK 27 is the **twelfth incubator (JEP 537)**, requiring `--add-modules jdk.incubator.vector`, and does not need preview solely for the Vector API.

## 11. Official documentation and version verification

- [OpenJDK — JEP 489: Vector API (Ninth Incubator)](https://openjdk.org/jeps/489): Vector API status in JDK 24.
- [OpenJDK — JEP 508](https://openjdk.org/jeps/508), [JEP 529](https://openjdk.org/jeps/529), [JEP 537](https://openjdk.org/jeps/537): subsequent incubator rounds in JDK 25, 26, and 27.
- [Oracle JDK 24 — `VectorOperators`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html): section **Operations on floating point vectors** explicitly states `ADD/MUL` reduction order is unspecified.
- [Oracle JDK 24 — `FloatVector.reduceLanes`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html#reduceLanes(jdk.incubator.vector.VectorOperators.Associative)): reduction, ordering, and semantics.
- [Oracle JDK 24 — `FloatVector.reduceLanes(op, mask)`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html#reduceLanes(jdk.incubator.vector.VectorOperators.Associative,jdk.incubator.vector.VectorMask)): identity for empty mask and lane selection.
- [Oracle JDK 27 — `VectorOperators`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html): same unspecified-order rule for `ADD/MUL` reductions in the newer JDK.
- [Oracle JDK 27 — `FloatVector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html): reference for `SPECIES_PREFERRED`, `fromArray`, and `reduceLanes`.
- [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): Vector API remains at **Twelfth Incubator**.

**Takeaway:** `reduceLanes` is a **cross-lane reduction**, not a fixed-order scalar loop. For `ADD/MUL` on `float`/`double`, the Javadoc **allows unspecified associativity order**, so results can differ at the bit level. **Masks** select participating lanes; **identities** depend on the operator; **tolerances and algorithms** must fit the business domain. Through Java 27, the Vector API remains an **incubator**, enabled via `--add-modules jdk.incubator.vector`.
