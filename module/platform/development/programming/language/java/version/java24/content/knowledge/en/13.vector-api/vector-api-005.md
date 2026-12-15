# Masks, Tail Loops, and Handling Non-Divisible Lengths

## 1. Why are masks needed in the Vector API?

When processing numeric data element by element, a scalar loop can access each exact position in an array:

```java
for (int i = 0; i < a.length; i++) {
    result[i] = a[i] + b[i];
}
```

Java's **Vector API** lets you express addition across groups of elements using SIMD (*Single Instruction, Multiple Data*). A `FloatVector` contains multiple `float` **lanes**, such as 4, 8, or 16 lanes depending on `VectorSpecies` and CPU/JVM capabilities. However, array lengths are often **not divisible by the lane count**: a 10-element array with 4-lane vectors has 2 full vectors and **2 remainder elements**.

If you try to load all 4 lanes at the final position `i = 8` without restriction, the code will read past the end of the array. **`VectorMask<Float>`** represents the lanes **permitted to participate** in an operation. It lets you load/store the exact remaining slice without using out-of-range indices.

The **Vector API** topic in the **`JAVA_VERSION_JAVA24`** module focuses on three ways to handle the *tail*:

1. Use a **mask on every iteration** with `VectorSpecies.indexInRange(...)`.
2. Use `VectorSpecies.loopBound(...)` to process full vectors, followed by a **scalar loop** for the remainder.
3. Use `loopBound(...)` for the main body and **one masked vector** for the remainder.

Once you understand these three patterns, you can choose the right approach and measure performance on real CPUs without assuming a fixed vector length.

### Current feature status: incubator, not preview

As of **November 2026**, the Vector API **is still an incubating API** and has not yet become a standard API:

| JDK | Proposal | Status |
| --- | --- | --- |
| **Java 24** | JEP 489 | **Ninth Incubator** |
| **Java 25** | JEP 508 | **Tenth Incubator** |
| **Java 26** | JEP 529 | **Eleventh Incubator** |
| **Java 27** | JEP 537 | **Twelfth Incubator** |

The module name is **`jdk.incubator.vector`**, and its classes live in the **`jdk.incubator.vector`** package. To compile and run, you must add **`--add-modules jdk.incubator.vector`**. **Do not use `--enable-preview` merely to access the Vector API**: preview features and incubator modules are two different implementation mechanisms.

> The examples in this lesson are based on **JDK 24**, and the `FloatVector`/`VectorSpecies`/`VectorMask` APIs still exist in Java 25–27. Because an incubator may change or disappear in a future JDK release, do not treat a program depending on this API as a Java SE stability-guaranteed interface. Java 24 is an older non-LTS release; in new applications needing long-term maintenance, choose a supported JDK and test incubator compatibility separately. Other standard Java 24 APIs such as Stream Gatherers or the Class-File API have a different status.

## 2. Core concepts to master

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;
int lanes = SPECIES.length();
```

The snippet above illustrates declaring `SPECIES` as a **class field**. The components:

| Component | Role |
| --- | --- |
| `FloatVector` | A vector holding multiple `float` elements; provides `add`, `sub`, `mul`, `compare`, `reduceLanes`, and array load/store operations. |
| `VectorSpecies<Float>` | Describes element type and shape; `length()` returns the **lane count**, not bytes. |
| `FloatVector.SPECIES_PREFERRED` | Selects a shape suited to the current platform's capabilities; **does not guarantee the same lane count across all machines**. |
| `VectorMask<Float>` | A sequence of boolean flags corresponding to each lane; `true` is selected, `false` is excluded. |
| `SPECIES.indexInRange(i, n)` | Creates a mask that is true for indices `i + laneIndex` within `[0, n)`. |
| `SPECIES.loopBound(n)` | Returns the **largest multiple of `lanes` not exceeding `n`**, used as the end bound of the full-vector loop body. |

For example, if a machine has `lanes = 4` and `n = 10`:

```text
Array index:        0  1  2  3  4  5  6  7  8  9
Vector pass:       [0  1  2  3] [4  5  6  7] [8  9  ?  ?]
offset (i):         0             4             8
indexInRange:      T  T  T  T     T  T  T  T     T  T  F  F

lanes = 4, n = 10
loopBound(10) = 8
tail length = n - loopBound(n) = 2
```

The interval `[0, n)` has an **exclusive upper bound**: only positions 0 through `n - 1` are valid. On the final pass, lanes `8` and `9` are enabled; the two lanes past the array end are disabled.

### Tail control formulas

Let `n >= 0` be the element count and `L = SPECIES.length() >= 1`:

- `bound = SPECIES.loopBound(n)`.
- `bound = floor(n / L) * L`.
- Number of **full** vectors is `floor(n / L)`.
- Number of **tail** elements is `r = n - bound`, with `0 <= r < L`.
- If `r = 0`, there is **no tail**, including when `n = 0`.
- If `0 < n < L`, the full-vector body does not execute; only the tail is processed.

**Do not hardcode `L = 4` or `L = 8`** just because your machine uses 128/256-bit SIMD. For 32-bit `float`, a 128-bit species has 4 lanes, but `SPECIES_PREFERRED` can choose another shape depending on the CPU and VM.

## 3. How does `VectorMask` work?

A `VectorMask<Float>` has the same lane count and compatible species as the `FloatVector` using it:

```java
VectorMask<Float> mask = SPECIES.indexInRange(offset, limit);
```

For each lane `j`, the mask is enabled if and only if `0 <= offset + j < limit`. For instance, given `lanes = 4`, `offset = 8`, and `limit = 10`, the logical mask is **`[true, true, false, false]`**.

You can inspect it with:

```java
int validLanes = mask.trueCount();
boolean someValid = mask.anyTrue();
boolean allValid = mask.allTrue();
```

**Semantics to distinguish:**

- **Masked load**: `FloatVector.fromArray(SPECIES, array, i, mask)` reads only positions where the lane is `true`; `false` lanes are loaded with the default value **`+0.0f`**. Array bounds checks apply only to enabled lanes.
- **Masked store**: `vector.intoArray(array, i, mask)` writes only `true` lanes; `false` lanes **do not modify** destination elements and do not require out-of-bounds positions to exist.
- **Masked arithmetic**: e.g., `a.add(b, mask)` adds only on `true` lanes, while `false` lanes **keep the value from vector `a`**, rather than automatically becoming 0.
- **Masked reduction**: `vector.reduceLanes(VectorOperators.MIN, mask)` considers only selected lanes; this matters because default 0 values from a masked load could corrupt `MIN`/`MAX`.

**Do not confuse a mask with a plain `boolean[]`:** a mask is a specialized object for SIMD operations with species constraints. Do not use a `VectorMask<Integer>` to load a `FloatVector` when the species are incompatible.

### Why is a mask needed on both reads and writes?

Suppose `n = 10, L = 4, i = 8`:

```java
var mask = SPECIES.indexInRange(i, n);

var va = FloatVector.fromArray(SPECIES, a, i, mask);
var vb = FloatVector.fromArray(SPECIES, b, i, mask);
var vc = va.add(vb);

vc.intoArray(result, i, mask);
```

The masked load prevents reading `a[10]`/`a[11]`, and the masked store prevents writing `result[10]`/`result[11]`. Omitting the mask on **either side** at the tail can throw `IndexOutOfBoundsException`. For pure addition, inactive lanes in `vc` hold values irrelevant to the result and should not be observed as business data.

## 4. Approach A – Using a mask on **every** vector pass

This approach is concise and easy to prove correct. For equal-length arrays:

```java
static float[] addAllMasked(float[] a, float[] b) {
    requireSameLength(a, b);
    int n = a.length;
    float[] result = new float[n];

    for (int i = 0; i < n; i += SPECIES.length()) {
        VectorMask<Float> mask = SPECIES.indexInRange(i, n);
        FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
        va.add(vb).intoArray(result, i, mask);
    }
    return result;
}
```

In each iteration, `indexInRange` builds the mask for position `i`. On all full passes, the mask has `allTrue() == true`; the final pass (if partial) has some false lanes. Result:

```text
a      = [1, 2, 3, 4, 5]
b      = [9, 8, 7, 6, 5]
result = [10, 10, 10, 10, 10]
```

**Pros:** few branches; handles empty, short, and long arrays with one uniform structure. **Trade-off:** creates/applies a mask on every iteration, including full-vector passes; performance depends on JIT and CPU. Do not assume this overhead is always large, since the JIT may optimize it.

## 5. Approach B – `loopBound` and a **scalar** tail loop

This approach favors **unmasked** vector loads and stores for most of the data, then handles the remainder with a scalar loop:

```java
static float[] addScalarTail(float[] a, float[] b) {
    requireSameLength(a, b);
    int n = a.length;
    float[] result = new float[n];
    int i = 0;
    int bound = SPECIES.loopBound(n);

    for (; i < bound; i += SPECIES.length()) {
        FloatVector va = FloatVector.fromArray(SPECIES, a, i);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
        va.add(vb).intoArray(result, i);
    }

    // Runs at most SPECIES.length() - 1 times.
    for (; i < n; i++) {
        result[i] = a[i] + b[i];
    }
    return result;
}
```

With `n = 10, L = 4`, `bound = 8`:

```text
Vector 1: i=0 → processes 0..3
Vector 2: i=4 → processes 4..7
Scalar:   i=8,9 → processes 8..9
```

**Why does it never go out of bounds?** Inside the vector loop, `i < bound`, so the entire range `i .. i+L-1` has valid indices. Afterward `i` equals `bound`, and the scalar loop naturally stops at `i == n`.

Special cases:

- `n = 0` → neither loop runs, returns an empty array.
- `n < L` → the vector part does not run; all `n` elements are handled scalar.
- `n` divisible by `L` → the scalar loop does not run.

This pattern is easy to benchmark on long data. **Do not** compute the bound yourself with `n & ~(L - 1)`: that bitwise operation is only equivalent when `L` is a power of two, whereas the Vector API permits species shapes where that assumption fails. Use **`SPECIES.loopBound(n)`** per the API contract.

## 6. Approach C – `loopBound` and one masked tail vector

If you want to keep the remainder in the vector model instead of falling back to scalar, process full vectors first and then **add only a single masked tail step**:

```java
static float[] addMaskedTail(float[] a, float[] b) {
    requireSameLength(a, b);
    int n = a.length;
    float[] result = new float[n];
    int i = 0;
    int bound = SPECIES.loopBound(n);

    for (; i < bound; i += SPECIES.length()) {
        FloatVector va = FloatVector.fromArray(SPECIES, a, i);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
        va.add(vb).intoArray(result, i);
    }

    if (i < n) { // tail exists only when n is not divisible by L
        VectorMask<Float> mask = SPECIES.indexInRange(i, n);
        FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
        va.add(vb).intoArray(result, i, mask);
    }
    return result;
}
```

Do not use `if (i <= n)`: when `i == n`, no data remains, and loading an empty tail vector is unnecessary. When `i < n`, the mask has at least one true lane; the number of true lanes equals `n - i`.

**Comparing the 3 approaches:**

| Criterion | Mask all iterations | Vector + scalar tail | Vector + masked tail |
| --- | --- | --- | --- |
| Full-loop body | Masked | Unmasked | Unmasked |
| Tail handling | Mask on final pass | Element-by-element scalar | One masked vector |
| Empty array | Does not run | Does not run | Does not run |
| Array shorter than `L` | One masked vector pass | All scalar | One masked vector pass |
| Code readability | Very concise | Very clear structure | Balanced vector/tail body |
| Fastest? | **Machine/JIT dependent** | **Machine/JIT dependent** | **Machine/JIT dependent** |

Do not guess that "one tail vector is always faster than a few scalar additions": mask creation cost, JIT optimization, and the nature of the operation decide the outcome.

## 7. Complete Java 24 program: comparing all three approaches with scalar

Create the file **`VectorTailDemo.java`**:

```java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class VectorTailDemo {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    private static void requireSameLength(float[] a, float[] b) {
        if (a == null || b == null || a.length != b.length) {
            throw new IllegalArgumentException(
                    "Both arrays must be non-null and have the same length");
        }
    }

    private static float[] addScalar(float[] a, float[] b) {
        requireSameLength(a, b);
        float[] result = new float[a.length];
        for (int i = 0; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
        return result;
    }

    private static float[] addAllMasked(float[] a, float[] b) {
        requireSameLength(a, b);
        int n = a.length;
        float[] result = new float[n];
        for (int i = 0; i < n; i += SPECIES.length()) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, n);
            FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
            va.add(vb).intoArray(result, i, mask);
        }
        return result;
    }

    private static float[] addScalarTail(float[] a, float[] b) {
        requireSameLength(a, b);
        int n = a.length;
        float[] result = new float[n];
        int bound = SPECIES.loopBound(n);
        int i = 0;

        for (; i < bound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.add(vb).intoArray(result, i);
        }
        for (; i < n; i++) {
            result[i] = a[i] + b[i];
        }
        return result;
    }

    private static float[] addMaskedTail(float[] a, float[] b) {
        requireSameLength(a, b);
        int n = a.length;
        float[] result = new float[n];
        int bound = SPECIES.loopBound(n);
        int i = 0;

        for (; i < bound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.add(vb).intoArray(result, i);
        }
        if (i < n) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, n);
            FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
            va.add(vb).intoArray(result, i, mask);
        }
        return result;
    }

    private static void checkLength(int n) {
        float[] a = new float[n];
        float[] b = new float[n];
        for (int i = 0; i < n; i++) {
            a[i] = i + 0.25f;
            b[i] = 2.0f * i - 0.5f;
        }

        float[] expected = addScalar(a, b);
        float[] masked = addAllMasked(a, b);
        float[] scalarTail = addScalarTail(a, b);
        float[] maskedTail = addMaskedTail(a, b);

        if (!Arrays.equals(expected, masked)
                || !Arrays.equals(expected, scalarTail)
                || !Arrays.equals(expected, maskedTail)) {
            throw new AssertionError("Result mismatch at n=" + n);
        }
        System.out.printf("n=%-4d tail=%-3d OK%n",
                n, n - SPECIES.loopBound(n));
    }

    public static void main(String[] args) {
        int lanes = SPECIES.length();
        System.out.println("JDK=" + Runtime.version());
        System.out.println("Species=" + SPECIES);
        System.out.println("Lanes=" + lanes);

        int[] lengths = {
                0, 1, Math.max(0, lanes - 1),
                lanes, lanes + 1, 2 * lanes + 3
        };
        for (int n : lengths) {
            checkLength(n);
        }
    }
}
```

### Compile and run with JDK 24

```bash
java -version
javac -version
javac --add-modules jdk.incubator.vector VectorTailDemo.java
java --add-modules jdk.incubator.vector VectorTailDemo
```

**You must select JDK 24 for both compiler and runtime** if studying Java 24. These commands may print `warning: using incubating module(s): jdk.incubator.vector`: this is a **valid warning**, not a compile error or a sign that preview needs to be enabled.

The output looks like:

```text
JDK=24...
Species=Species[float, ...]
Lanes=<machine-dependent lane count>
n=0    tail=0   OK
n=1    tail=... OK
...
```

The lane count and corresponding `tail` values depend on hardware/JVM, so the test **does not hardcode an expected lane count**. The pass condition is that **every line prints `OK`**, meaning all three vector versions produce the same results as scalar.

**Why use `Arrays.equals(...)` here?** The test values are finite numbers, addition occurs in the same element-wise order, and there is no reordering of reductions or division; direct comparison is appropriate. For sum reductions, `fma`, or algorithms with different precision characteristics, consider **floating-point error, `NaN`, `-0.0f`, and operation order**; do not assume every vector computation must produce identical result bits.

### Running with Java 25/26/27

On JDKs that include the Vector API module, use the same module option:

```bash
javac --add-modules jdk.incubator.vector VectorTailDemo.java
java --add-modules jdk.incubator.vector VectorTailDemo
```

The key point is to **recompile and test on each target JDK**. An incubator has no API or binary compatibility commitment like an official Java SE API. When running Java 24 `.class` files on another JDK, do not assume the newer Java always accepts every incubator detail; pin versions/toolchains in builds and CI.

## 8. Extension: combining a bounds mask with a business condition

Masks are not only for preventing out-of-bounds array access. For example, write **only positive elements** into an output array initialized to `-1.0f`:

```java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

static float[] keepPositive(float[] source) {
    VectorSpecies<Float> species = FloatVector.SPECIES_PREFERRED;
    float[] target = new float[source.length];
    Arrays.fill(target, -1.0f);

    for (int i = 0; i < source.length; i += species.length()) {
        VectorMask<Float> inRange =
                species.indexInRange(i, source.length);
        FloatVector values =
                FloatVector.fromArray(species, source, i, inRange);

        VectorMask<Float> positive =
                values.compare(VectorOperators.GT, 0.0f);
        VectorMask<Float> selected = inRange.and(positive);

        values.intoArray(target, i, selected);
    }
    return target;
}
```

This is an **illustrative method snippet**, placed inside a class with the corresponding imports. With `source = [1f, -2f, 3f, 0f, 5f]`, the output is:

```text
[1.0, -1.0, 3.0, -1.0, 5.0]
```

**How it works:**

1. `inRange` selects the lanes actually belonging to the array.
2. `positive` selects the lanes whose value is greater than 0.
3. `inRange.and(positive)` selects only lanes that are **both in bounds and satisfy the business condition**.
4. `intoArray(..., selected)` **skips** false lanes, so target elements at unselected positions **retain their initial value** of `-1.0f`.

If you apply only `positive` and skip `inRange` control, tail behavior depends on what values masked loads fill into disabled lanes and which condition selects them. It is best always to **combine the business condition with the bounds mask** to avoid subtle bugs when changing `GT` to `GE` or changing default values.

### Note on using masked reductions

If finding the minimum value, do **not** masked-load the tail and call `reduceLanes(MIN)` across **all** lanes: invalid lanes from a masked load hold `+0.0f`, which can corrupt the minimum of an all-positive sequence.

```java
VectorMask<Float> mask = SPECIES.indexInRange(i, n);
FloatVector chunk = FloatVector.fromArray(SPECIES, source, i, mask);
float minOfValidLanes =
        chunk.reduceLanes(VectorOperators.MIN, mask);
```

With `MIN`, a masked reduction considers only selected lanes; when no lane is selected, the API returns the corresponding **identity value** (`Float.POSITIVE_INFINITY` for `MIN`). For empty arrays, the application needs its own policy (throwing an exception or representing an absent result), rather than treating this identity value as a valid business value.

## 9. Common tail mistakes

| Symptom | Why it happens | Fix |
| --- | --- | --- |
| `IndexOutOfBoundsException` on the final pass | Loading/storing a full vector when `n - i < SPECIES.length()` | Use `indexInRange` for both masked load and store, or handle tail in scalar. |
| Last few elements are wrong without throwing | Loop stops at `loopBound` and forgets the tail | Add a scalar `i < n` loop or a single masked tail pass. |
| Works on this machine, fails on another | Hardcoded `SPECIES_PREFERRED.length()` assumption | Query `lanes` and `loopBound` at runtime; test multiple sizes. |
| Empty result overlooked | Did not test `n = 0` | Add an empty-array test; never call vector load at offset 0 when zero lanes are valid. |
| Wrong `MIN`/`MAX` on the final pass | Masked load fills 0s into lanes, then unmasked reduction includes them | Call `reduceLanes(op, mask)` for the operation. |
| Target values overwritten outside selection | Unmasked store or mismatched masks between load and store | Use the exact valid mask, combined with business masks via `and`. |
| `ClassNotFoundException`/`package jdk.incubator.vector not visible` | Incubator module not added, wrong toolchain | Pass `--add-modules jdk.incubator.vector` at both compile **and** run time; configure IDE/build accordingly. |
| Warning about incubator | Standard warning from the module system | Note compatibility risk; **do not** enable `--enable-preview` to "fix" the warning. |
| Loop condition `i <= n` with unmasked load | Executes an extra pass at the end / reads out of bounds | Use `i < n`; for masked tail, execute only when `i < n`. |
| CPU execution is not faster than scalar | Short arrays, narrow vector width, overhead, JIT auto-vectorized scalar, memory bandwidth | Benchmark properly; SIMD is never guaranteed to be faster. |

**Special analysis pitfall:** If two inputs have different lengths and you reuse `a.length`'s mask for both, the code can still read past `b`. The examples above proactively verify **`a.length == b.length`** before allocating arrays and computing.

## 10. Testing, performance, and reliability

### 10.1. Minimum test matrix

Do not test only `n = L` or `n = 2L`, because neither **has a tail**. Test at least:

| Length | What does it verify? |
| --- | --- |
| `0` | Zero vector/tail passes; returns an empty array. |
| `1` | Single element, typically shorter than vector length. |
| `L - 1` | Tail nearly filling a vector; when `L = 1`, this is an empty array. |
| `L` | Exactly one full vector, no tail. |
| `L + 1` | One full vector and **one** tail lane. |
| `2L + 3` | Multiple vector passes plus a tail when `L > 3`; if `L <= 3`, it may be an exact multiple, so add flexible tests too. |
| `2L - 1` | One full vector pass and nearly a full tail vector. |
| `1000L + 1` | Long data, testing loop iteration rather than only small-array cases. |

For operations more complex than addition, add inputs with `NaN`, `+∞`, `-∞`, negative numbers, `-0.0f`, very large/small values, and business domain boundaries. Compare bit-exactly only when the operation and algorithm guarantee it; floating-point reductions can reorder additions relative to scalar.

### 10.2. Proper performance measurement

Use **JMH** or a dedicated benchmark harness instead of timing a single pass with `System.nanoTime()` and drawing conclusions:

- Warm up sufficiently for the JIT to compile hot methods.
- Measure across sufficient array sizes: very small, around `L`, several thousand, and millions of elements.
- Run on at least two different hardware/vector widths if the product must be cross-platform.
- Do not allow the compiler/JIT to eliminate computations whose results go unused; JMH provides `Blackhole` and optimization controls.
- Compare the **scalar baseline** against all three vector strategies across multiple runs, inspecting GC, CPU usage, and memory bandwidth.
- Verify semantics and correctness before measuring; fast wrong code is worthless.

**Do not use `SPECIES_512` on every machine expecting it to always be optimal.** `SPECIES_PREFERRED` helps code adapt to the platform; that does not assert every CPU uses the exact vector instruction you imagine. The JIT may auto-vectorize the scalar loop, or the workload may be memory-access bound.

### 10.3. Production usage policy

Because `jdk.incubator.vector` **remains an incubator in Java 27**, business-critical code should not bind to this module without risk evaluation. You should:

1. Isolate the Vector API inside an implementation class/method behind an **application-owned interface** so it can be swapped out.
2. Maintain a tested **scalar implementation** as a reference or fallback.
3. Pin the JDK version and module options in CI/CD; do not assume classes will run across JDK upgrades.
4. Test on the target CPU, JVM, datasets, and operating system.
5. Maintain complex vector code only when benchmarks demonstrate practical gains and correctness is verified.

## 11. Self-check exercises

1. **Draw the mask:** If `L = 8` and `n = 19`, write the three masks for `i = 0, 8, 16`. Answer: `TTTTTTTT`, `TTTTTTTT`, `TTTFFFFF`; `loopBound(19) = 16`.
2. **Empty tail:** When `n = 3L`, does `addMaskedTail` execute the `if (i < n)` block? **No**, because `i == n` after the full-vector loop.
3. **Scalar only:** When `0 < n < L`, how many vector passes does `addScalarTail` run? **Zero passes**; the remainder is handled scalar.
4. **Store bug:** If you use a masked load but call unmasked `intoArray(result, i)` on the final pass, what happens? It can throw **`IndexOutOfBoundsException`** because the store requires all `L` positions.
5. **Masked MIN:** Why can `reduceLanes(MIN)` on a masked-loaded vector be wrong? Because inactive lanes are filled with `+0.0f`. You need `reduceLanes(MIN, mask)`.
6. **Two inputs with different lengths:** Why can't `indexInRange(i, a.length)` ensure safe reads from `b` if `b.length < a.length`? Because the mask only describes `a`'s bounds. You must validate lengths or design an explicit handling policy.
7. **Version:** Which flag does Java 24 need to use the Vector API? **`--add-modules jdk.incubator.vector`**; it is an incubator module and **does not need `--enable-preview`**.

## Official and currently applicable documentation

- [OpenJDK — JEP 489: Vector API (Ninth Incubator)](https://openjdk.org/jeps/489): Vector API status in Java 24.
- [Oracle Java SE 24 — `jdk.incubator.vector` package](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): official examples with `indexInRange` and `loopBound`, both masked loops and scalar tails.
- [Oracle Java SE 24 — `VectorSpecies`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): `length()`, `loopBound(...)`, `indexInRange(...)`, and shape rules.
- [Oracle Java SE 24 — `VectorMask`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html): `trueCount`, `anyTrue`, `allTrue`, `and`, and lane-selection rules.
- [Oracle Java SE 24 — `FloatVector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html): masked load/store, arithmetic, and lane reductions.
- [Oracle Java 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): confirms Ninth Incubator.
- [Oracle Java 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html), [Oracle Java 26 — Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html), [Oracle Java 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): JEP 508/529/537, Vector API remains in incubator status through Java 27.
