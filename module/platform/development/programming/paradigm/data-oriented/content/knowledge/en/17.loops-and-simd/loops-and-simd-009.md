# Floating-Point Precision and Reordering Operations

A simulation system updates positions of millions of entities, an analytics engine sums millions of metrics, or a machine learning pipeline computes dot products over large arrays. To speed things up, the programmer splits data into batches, reorders traversal, runs multiple workers, or leverages SIMD. Every input element stays unchanged, the mathematical formula looks identical, yet **floating-point results can change**.

This is not necessarily a CPU or JVM bug. In floating-point arithmetic, most operations are **rounded to a finite set of representable values**. Machine floating-point addition is therefore generally **non-associative**, unlike ideal real-number addition in mathematics. When changing summation order, splitting reductions into chunks, merging partial sums, or using **fused multiply-add (FMA)**, where and how often rounding happens can change.

This lesson belongs to the **Loops and SIMD** chapter in module **DATA_ORIENTED_PROGRAMMING**. Following **Data Oriented Programming (DOP)**, we will state explicit arithmetic contracts before optimizing memory layouts, batch processing, ECS, or SIMD: what error tolerance is acceptable, whether results must repeat bit-for-bit, which operations may reorder, and what must be tested. Examples focus on **Java 17**, though the principles apply broadly to CPUs, GPUs, and parallel systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why `float` and `double` have finite precision and many decimal numbers cannot be stored exactly.
2. Distinguish **representation error**, **rounding error**, **catastrophic cancellation**, overflow, and loss of precision.
3. Prove by example that `(a + b) + c` can differ from `a + (b + c)` in `double`.
4. Analyze why changing loop order, SIMD reductions, batch splitting, or multi-worker execution can change outputs.
5. Distinguish reordering arithmetic operations from changing AoS/SoA data layouts; never conflate the two.
6. Understand the effects of `Math.fma`, `float`/`double`, NaN, infinity, and signed zero.
7. Implement Java 17 comparisons of **sequential sum**, **multi-accumulator sum**, **pairwise sum**, **Neumaier compensated sum**, and **exact reference sum of stored doubles**.
8. Define result acceptance criteria using absolute/relative tolerances, bitwise reproducibility, or application invariants.
9. Design error-reduction and reproducibility strategies balancing throughput, latency, memory, and correctness.
10. Propose tests and benchmarks before applying SIMD, parallelism, or layout optimizations.

## 2. Ideal Mathematics vs. Machine Floating-Point Numbers

In ideal real arithmetic, addition is associative:

\[
(a+b)+c=a+(b+c)
\]

In `float`/`double` arithmetic, each step yields a result like:

\[
\operatorname{fl}(a+b)
\]

Here `fl` denotes **rounding the true real result of an operation to a representable value** in the chosen format. Because rounding occurs at different points, we can encounter:

\[
\operatorname{fl}(\operatorname{fl}(a+b)+c)
\ne
\operatorname{fl}(a+\operatorname{fl}(b+c))
\]

Thus two algebraically equivalent pieces of code are **not necessarily bitwise equivalent**.

### 2.1. Direct Example

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left  = (a + b) + c;
double right = a + (b + c);

System.out.println(left);  // 1.0
System.out.println(right); // 0.0
```

Explanation:

- `a + b` equals `0` exactly; adding `1` yields `1`.
- `b + c` is too close to `-1e16` relative to spacing between adjacent `double`s at that magnitude; `+1` is rounded away, so `b + c` evaluates to `-1e16`.
- Adding `a` then yields `0`.

With **the exact same three numbers**, merely shifting parentheses changed the answer from `1` to `0`.

### 2.2. A Particular Issue for Reductions

A reduction/sum typically chains many additions:

```java
double total = 0.0;
for (double value : values) {
    total += value;
}
```

Mathematically, this is \(\sum_i x_i\). Yet execution is a chain of rounded additions:

```text
t0 = 0
t1 = round(t0 + x0)
t2 = round(t1 + x1)
t3 = round(t2 + x2)
...
```

Splitting into multiple partial sums and merging alters the **addition tree**. That is the central mechanism behind this lesson.

## 3. binary32 and binary64 Formats

Java has two widely used primitive floating-point types:

| Type | Typical format | Significand precision | Approximate decimal significant digits |
| --- | --- | --- | --- |
| `float` | IEEE 754 binary32 | 24-bit significand | 6–9 |
| `double` | IEEE 754 binary64 | 53-bit significand | 15–17 |

Significand bits here include the **implicit leading bit** for normal values. Decimal digits estimate representable/round-trip precision, not a print-formatting limit.

Not every decimal value has a finite binary representation. For instance, decimal `0.1` is stored as the nearest binary value in `double`.

```java
double x = 0.1;
double y = 0.2;

System.out.println(x + y);          // 0.30000000000000004
System.out.println(x + y == 0.3);   // false
```

Do not rely on `==` to verify that two independent float computations produce the same mathematical answer unless the contract genuinely demands **identical bit representation**.

### 3.1. Spacing Between Representable Numbers

Spacing between adjacent `double` values **varies with magnitude**. As magnitude grows, absolute resolution becomes coarser.

In Java:

```java
System.out.println(Math.ulp(1.0));
// 2.220446049250313E-16

System.out.println(Math.ulp(1e16));
// 2.0
```

`ulp` stands for *unit in the last place* as defined by the API. Near `1e16`, a spacing of 2 means adding `1.0` cannot cross to a new representable value in this setting.

### 3.2. Example with `float`

```java
float big = 16_777_216.0f; // 2^24

System.out.println(big + 1.0f == big); // true
System.out.println(big + 2.0f);        // 1.6777218E7
```

Near \(2^{24}\), `float` can no longer distinguish **consecutive integers**. Adding a small correction to a huge quantity can drop the correction completely.

`double` provides more precision bits, yet does not eliminate the phenomenon; it only pushes the threshold higher.

## 4. Representation Error, Rounding Error, and Catastrophic Cancellation

Distinguish three phenomena:

**Representation error:** decimal inputs or real results lack an exact binary representation, e.g., `0.1` in `double`.

**Operation rounding error:** the exact mathematical result of `a+b` is not a representable `double`, so it rounds to the nearest value per operation rules.

**Catastrophic cancellation:** subtracting two nearly equal magnitudes cancels leading accurate digits, amplifying relative error sharply if inputs already carried error.

### 4.1. Cancellation Does Not Mean Every Subtraction Is Wrong

Consider the mathematical identity:

\[
(x+\delta)-x=\delta
\]

With `x=1e16` and `delta=1.0`:

```java
double x = 1e16;
double delta = 1.0;

double result = (x + delta) - x;
System.out.println(result); // 0.0
```

The error occurred because **the first addition lost `delta`**; the final subtraction merely subtracted two already-rounded `double`s.

Do not conclude that every subtraction of close values automatically introduces rounding error. Over certain ranges, subtracting two close floating-point values can even be exact in format; what matters is the **accuracy of operands and intermediate results**.

### 4.2. Problem Conditioning Dictates Sensitivity

When summing mixed-sign numbers that largely cancel out, the mathematical sum can be tiny compared to individual terms. A small absolute error relative to individual terms becomes a **massive relative error against the sum**.

Example:

```text
Large positive:   +10^16
Large negative:   -10^16
Small correction:     +1

Mathematical sum:      1
```

An unfortunate summation order drops the small correction, yielding `0.0`—an absolute error of 1 yet a **100% relative error** against the desired result.

## 5. A Useful Error Model for Summation

Under standard floating-point round-to-nearest arithmetic and appropriate conditions (no overflow, no NaN/infinity, no invalidating exceptions), we commonly use binary64's **unit roundoff**:

\[
u=2^{-53}\approx 1.11\times10^{-16}
\]

For sequential summation of \(n\) stored `double` values, a standard absolute error bound is:

\[
\left|\operatorname{flsum}(x_1,\ldots,x_n)
-\sum_{i=1}^n x_i\right|
\le
\gamma_{n-1}\sum_{i=1}^n|x_i|
\]

where:

\[
\gamma_k=\frac{ku}{1-ku},\qquad ku<1
\]

This is a **theoretical worst-case bound under a specific model**, not the typical observed error. In practice the bound can be conservative; also account for **input representation error**, not just rounding while summing stored values.

### 5.1. Condition Number of Summation

When the sum is non-zero, define a sensitivity index:

\[
\kappa_{\mathrm{sum}}
=
\frac{\sum_i |x_i|}{|\sum_i x_i|}
\]

If terms share the same sign, the ratio stays near 1. If positives and negatives cancel, the denominator shrinks and \(\kappa\) can be huge. Do not demand "tiny relative error" and assume any summation algorithm meets it.

If the mathematical sum is 0, relative error \(|a-b|/|b|\) is **undefined**. Tests must use absolute error or a domain-appropriate scaling metric.

### 5.2. Pairwise Summation Changes Addition Depth

A sequential sum folds each value into one accumulator with dependency depth \(n\). A balanced tree reduction pairs neighbors:

```text
x0   x1   x2   x3   x4   x5   x6   x7
 \   /     \   /     \   /     \   /
  s01       s23       s45       s67
    \       /           \       /
      s0123               s4567
            \             /
                 total
```

Under suitable data and assumptions, pairwise summation achieves an **error bound growing with log n** rather than `n` as in basic sequential sums. However, **never claim pairwise is always more accurate for every vector**; actual data and grouping determine the outcome.

## 6. Reordering Inside a Loop

A common optimization uses multiple accumulators to break the sequential dependency chain between additions:

```java
double a0 = 0.0;
double a1 = 0.0;
double a2 = 0.0;
double a3 = 0.0;

for (int i = 0; i + 3 < values.length; i += 4) {
    a0 += values[i];
    a1 += values[i + 1];
    a2 += values[i + 2];
    a3 += values[i + 3];
}

double total = (a0 + a1) + (a2 + a3);
```

Each accumulator sums a **different subsequence**. Its addition tree differs from:

```java
double total = 0.0;
for (double value : values) {
    total += value;
}
```

A production implementation must also handle remainder elements when length is not divisible by 4; the full Java example below does so.

### 6.1. Multiple Accumulators Do Not Equal SIMD

Splitting into four accumulators can improve **instruction-level parallelism**, letting the CPU execute independent additions. However:

- The JVM may still emit scalar code.
- Auto-vectorization is constrained by JIT semantics and capabilities.
- Reductions must merge lanes at the end; the merge tree affects results.
- Changing lane count or merge strategy can produce different numbers.

Therefore **do not equate unrolling, multiple accumulators, and SIMD**. They are related techniques, not identical.

## 7. SIMD Reductions: Which Lane Adds to Which?

SIMD (*Single Instruction, Multiple Data*) processes multiple elements in lanes. For element-wise addition:

```text
out[i] = left[i] + right[i]
```

each output uses only operands at the same index. Provided operations follow identical semantics, switching from a scalar loop to per-lane vector ops **need not** alter results.

Yet for a **reduction**:

```text
total = x0 + x1 + x2 + ... + xN
```

SIMD typically accumulates per-lane totals and performs a **horizontal reduction** to merge them. This addition order can differ from left-to-right scalar summation.

### 7.1. Illustrative Summation Orders

```text
Data: [a, b, c, d, e, f, g, h]

Scalar:
(((((((a+b)+c)+d)+e)+f)+g)+h)

Four accumulators:
lane0 = a + e
lane1 = b + f
lane2 = c + g
lane3 = d + h

total = (lane0 + lane1) + (lane2 + lane3)
```

Both equal each other in ideal real math, yet not necessarily in `double`.

### 7.2. You Cannot Claim Reordering Simply by Reading Java Code

Java 17 enforces **strict floating-point semantics** per the language specification. Compilers/JITs are forbidden from arbitrarily substituting an expression with different observable results solely via algebraic reassociation. Other languages/compilers may offer flags permitting arithmetic reassociation.

A safe distinction:

- **Code explicitly rewrites the reduction algorithm** into lanes/trees: results may change due to the new code.
- **Compiler optimizes while preserving program semantics**: not allowed to alter results outside contract rules automatically.
- **Parallel libraries or vector APIs**: merge order may be part of a separate contract or unspecified.

To see what the JVM actually vectorized, inspect tools matching your runtime version; never infer it from lane counts written in source.

## 8. Parallel Reductions and Batch Processing

When splitting a sum across batches:

```text
Batch 0: x0 ... x999
Batch 1: x1000 ... x1999
Batch 2: x2000 ... x2999
...
```

each worker computes a partial sum, then the system merges them.

Mathematically:

\[
S = \sum_{b=1}^{m}\left(\sum_{i\in B_b}x_i\right)
\]

For machine floats, ask:

1. In what order are values summed **within a batch**?
2. In what order are **partial sums** combined?
3. Do worker counts, batch sizes, or scheduling alter the reduction tree?
4. Do partial sums use `float` or `double`?
5. Is FMA or another transform applied?

### 8.1. Finishing First Should Not Mean Merging First

An implementation adding partial sums as soon as workers finish:

```text
Worker B finishes first -> add partial B
Worker A finishes next  -> add partial A
Worker C finishes last  -> add partial C
```

Merge order changes across runs due to scheduling and execution speed, making outputs **non-bit-reproducible** even on identical inputs.

**Solution when reproducibility is required:** assign stable batch IDs, store partial sums by slot, and reduce in a **fixed tree and order**. This eliminates concurrency non-determinism while still requiring consistent formats, formulas, and execution environments.

### 8.2. Changing Batch Size Can Change Results

A system tuning batch sizes 128, 256, 1024 for cache fit alters partial-sum groupings. On numerically sensitive inputs, outputs shift slightly even when **every item is processed once**.

This is not a reason to forbid batching; it is why **tolerance and reproducibility** belong in the data contract.

## 9. Complete Java 17 Example: Five Ways to View a Sum

The example below includes:

- Left-to-right sequential sum.
- Four-accumulator sum.
- Pairwise tree sum.
- **Neumaier** compensated sum.
- Exact mathematical reference sum of **the actual stored `double`s**, computed with `BigDecimal`.

It also demonstrates `(a+b)+c` vs. `a+(b+c)`, `Math.ulp`, `Math.fma`, and finiteness checks.

Save as **`NumericalOrderingDemo.java`**, compile and run on Java 17+:

```java
import java.math.BigDecimal;
import java.util.Arrays;

public final class NumericalOrderingDemo {
    private NumericalOrderingDemo() {}

    public static double sequentialSum(double[] values) {
        double sum = 0.0;
        for (double x : values) {
            sum += x;
        }
        return sum;
    }

    // Four independent accumulators with remainder handling.
    public static double fourLaneSum(double[] values) {
        double s0 = 0.0;
        double s1 = 0.0;
        double s2 = 0.0;
        double s3 = 0.0;

        int i = 0;
        for (; i <= values.length - 4; i += 4) {
            s0 += values[i];
            s1 += values[i + 1];
            s2 += values[i + 2];
            s3 += values[i + 3];
        }

        for (; i < values.length; i++) {
            s0 += values[i];
        }

        return (s0 + s1) + (s2 + s3);
    }

    public static double pairwiseSum(double[] values) {
        return pairwise(values, 0, values.length);
    }

    private static double pairwise(
            double[] values, int from, int to
    ) {
        int count = to - from;

        if (count == 0) return 0.0;
        if (count == 1) return values[from];

        int mid = from + count / 2;
        return pairwise(values, from, mid)
                + pairwise(values, mid, to);
    }

    // Neumaier compensation: retains small errors
    // that large-magnitude additions can round away.
    public static double neumaierSum(double[] values) {
        double sum = 0.0;
        double correction = 0.0;

        for (double x : values) {
            double next = sum + x;

            if (Math.abs(sum) >= Math.abs(x)) {
                correction += (sum - next) + x;
            } else {
                correction += (x - next) + sum;
            }

            sum = next;
        }
        return sum + correction;
    }

    // Mathematical reference for exact stored doubles:
    // new BigDecimal(double) converts the exact finite binary
    // value to decimal.
    public static BigDecimal exactStoredDoubleSum(
            double[] values
    ) {
        BigDecimal total = BigDecimal.ZERO;

        for (double x : values) {
            if (!Double.isFinite(x)) {
                throw new IllegalArgumentException(
                        "NaN/Infinity not permitted"
                );
            }
            total = total.add(new BigDecimal(x));
        }
        return total;
    }

    private static void printResult(
            String name, double result
    ) {
        System.out.printf(
                "%-14s = %-20s hex=%s%n",
                name,
                Double.toString(result),
                Double.toHexString(result)
        );
    }

    public static void main(String[] args) {
        double a = 1e16;
        double b = -1e16;
        double c = 1.0;

        printResult("left", (a + b) + c);
        printResult("right", a + (b + c));

        double[] values = {
                1e16, 1.0, -1e16, 1.0,
                1.0, 1.0, 1.0, 1.0
        };

        // Mathematical sum of stored values is 6.
        printResult(
                "sequential",
                sequentialSum(values)
        );
        printResult(
                "four lanes",
                fourLaneSum(values)
        );
        printResult(
                "pairwise",
                pairwiseSum(values)
        );
        printResult(
                "Neumaier",
                neumaierSum(values)
        );

        System.out.println(
                "Exact stored = "
                        + exactStoredDoubleSum(values)
        );

        double mulA = Math.nextUp(1.0);
        double mulB = Math.nextDown(1.0);
        double addC = -1.0;

        printResult(
                "multiply+add",
                mulA * mulB + addC
        );
        printResult(
                "Math.fma",
                Math.fma(mulA, mulB, addC)
        );

        System.out.println(
                "ULP near 1e16 = " + Math.ulp(1e16)
        );

        // Same data, reordering input can change results.
        double[] reordered = values.clone();
        Arrays.sort(reordered);

        printResult(
                "sorted asc",
                sequentialSum(reordered)
        );

        if (sequentialSum(values) != 5.0
                || pairwiseSum(values) != 4.0
                || neumaierSum(values) != 6.0
                || exactStoredDoubleSum(values)
                        .compareTo(
                                BigDecimal.valueOf(6)
                        ) != 0) {
            throw new AssertionError(
                    "Illustrative results did not match expectations"
            );
        }
    }
}
```

### 9.1. Key Takeaways from Results

For the vector:

```text
[1e16, 1, -1e16, 1, 1, 1, 1, 1]
```

we expect from the example functions:

| Method | Obtained sum | Brief explanation |
| --- | ---: | --- |
| Sequential | `5.0` | The first `1` is lost before `1e16` cancels |
| Four accumulators | `4.0` | Grouping alters where rounding occurs |
| Pairwise | `4.0` | Balanced tree still drops two small terms in sub-branches |
| Neumaier | `6.0` | Preserves compensation term in this specific case |
| `BigDecimal` from stored `double`s | `6` | Exact sum of the binary input values present |

With `1e16`, `-1e16`, and `1`, all are integers exactly representable in `double`, so the exact reference sum is `6`. For arbitrary decimal datasets, `double` inputs **may already differ from original decimals before summing starts**.

**Never conclude Neumaier is always exact or pairwise is always worse.** The table reflects **one dataset**, illustrating reordering effects clearly.

### 9.2. Why Use `new BigDecimal(x)` Here?

Different constructors serve distinct purposes:

```java
new BigDecimal(0.1)
BigDecimal.valueOf(0.1)
new BigDecimal("0.1")
```

- `new BigDecimal(0.1)` reflects the **exact stored binary64 value** of literal `0.1`; its decimal expansion is very long.
- `BigDecimal.valueOf(0.1)` uses the canonical decimal string from `Double.toString(0.1)`, giving decimal `0.1`.
- `new BigDecimal("0.1")` represents the exact **decimal string** `0.1`.

Here we want the **exact mathematical sum of stored `double` inputs**, so we use `new BigDecimal(x)` on finite values. If a domain starts with **money or business decimals**, encode inputs via string/decimal per contract rather than routing through `double`.

### 9.3. This Program Is Not a SIMD Benchmark

`fourLaneSum` is scalar multi-accumulator code, calling no SIMD API. It illustrates **different addition trees**. To determine which is faster, benchmark on target JDK/CPU with appropriate data and sizes.

### 9.4. Why Handle Remainders When Splitting by Lanes?

A 10-element input is not divisible by four. Dropping the final two elements causes **semantic corruption** by losing data, not just rounding drift. `for (; i < values.length; i++)` processes the remainder; folding them into `s0` also affects summation order.

In real SIMD, tails run scalar or masked depending on API/hardware. Broken masks can read/write out of bounds or let extra lanes pollute values.

## 10. Fused Multiply-Add (FMA)

For the expression:

\[
a\times b+c
\]

there are at least two arithmetic evaluations:

**Two separate ops:**

\[
r_{\text{separate}}
=
\operatorname{fl}(\operatorname{fl}(a b)+c)
\]

**Fused multiply-add:**

\[
r_{\text{fma}}
=
\operatorname{fl}(a b+c)
\]

FMA computes product and sum with one final rounding per semantics. Hence **results can differ**, and FMA often removes one intermediate rounding error.

### 10.1. Java 17 Uses `Math.fma`

```java
double a = Math.nextUp(1.0);
double b = Math.nextDown(1.0);
double c = -1.0;

double separate = a * b + c;
double fused = Math.fma(a, b, c);

System.out.println(separate); // 0.0
System.out.println(fused);    // tiny positive value
```

Here the exact product of `a` and `b` is slightly above `1`, yet separate multiplication rounds down to `1.0`, after which subtracting `1` yields `0`. With `Math.fma`, the tiny residual survives through the single rounding.

**Key point:** FMA can improve accuracy of `a*b+c` relative to separate ops, yet **changes bit-level results compared to legacy algorithms**. Systems requiring bitwise reproducibility must specify whether FMA is allowed.

### 10.2. Java 17 and `strictfp`

Since Java 17, the language enforces strict floating-point semantics consistently; `strictfp` is no longer needed to request those semantics. That **does not mean algorithm rewrites** (multiple accumulators, pairwise, vector APIs, parallel reductions) yield identical answers.

Keep these distinctions clear:

- **Changing expression/evaluation trees** can alter results.
- **Calling `Math.fma`** uses FMA's single-rounding semantics.
- **Different APIs and runtimes** may apply different arithmetic policies; verify contracts before comparing results.

Never rely on sweeping claims like "compilers always emit FMA" or "SIMD always changes answers." Both are overbroad.

## 11. Pairwise Summation: Split in Half, Sum by Tree

Pairwise summation splits slices recursively and sums sub-results:

```text
sum[0..7]
   |
   +--> sum[0..3]
   |        +--> sum[0..1]
   |        +--> sum[2..3]
   |
   +--> sum[4..7]
            +--> sum[4..5]
            +--> sum[6..7]
```

Pros:

- Balanced tree depth of \(\log_2 n\).
- Fits chunked processing and parallel reductions naturally.
- Fixed partitioning/trees make deterministic reproducibility much easier than completion-order merging.

Cons:

- Must define tree shape and ordering.
- Does not guarantee exact answers for every problem.
- Per-element recursion adds overhead compared to JIT-optimized loops.
- Parallelization/merging changes addition order relative to sequential baselines.

In production, apply pairwise over **blocks**: sum small segments sequentially, then reduce blocks using a fixed tree. Block size also affects both precision and performance.

## 12. Compensated Summation: Kahan and Neumaier

A technique to improve sum accuracy tracks a **compensation term** for small quantities lost to rounding.

### 12.1. Kahan Summation

Kahan pattern:

```java
static double kahan(double[] values) {
    double sum = 0.0;
    double compensation = 0.0;

    for (double x : values) {
        double y = x - compensation;
        double t = sum + y;
        compensation = (t - sum) - y;
        sum = t;
    }
    return sum;
}
```

It reduces error across many summation chains, yet is **not arbitrary-precision exact addition**. With extreme opposing-sign magnitudes, basic Kahan can still lose information across intermediate sums/differences.

### 12.2. Neumaier Summation

Neumaier adds a branch choosing compensation relative to the larger-magnitude operand:

```java
static double neumaier(double[] values) {
    double sum = 0.0;
    double c = 0.0;

    for (double x : values) {
        double t = sum + x;
        if (Math.abs(sum) >= Math.abs(x)) {
            c += (sum - t) + x;
        } else {
            c += (x - t) + sum;
        }
        sum = t;
    }
    return sum + c;
}
```

On vectors with `1e16`, `1.0`, and `-1e16`, it recovers the small terms dropped by sequential addition. However, **compensation itself is a `double`**, still subject to rounding/overflow limits—never assume it is always exact.

### 12.3. Why Can Higher-Precision Techniques Be Slower?

Compensated summation adds extra additions/subtractions and conditional branches. This can:

- Increase instruction count.
- Introduce sequential dependencies limiting throughput.
- Make auto-vectorization harder.
- Complicate multi-worker reductions.

Choose based on **required error bounds** and benchmarks. If naive summation error already sits comfortably inside application tolerances, adding compensation offers little benefit.

## 13. Does Sorting Data Before Summing Help?

A frequently suggested strategy sums smaller magnitudes first:

```text
[1e16, 1, 1, 1, -1e16]
         |
         v
[1, 1, 1, 1, 1e16, -1e16]
```

On some datasets, sorting by magnitude prevents dropping small adjustments. However:

1. **No single sort order is universally optimal** across all signs and distributions.
2. Sorting costs time and memory, especially for one-shot sums.
3. With multi-column SoA, sorting one column alone **breaks row links**.
4. If order carries business meaning, reordering may be forbidden.
5. Streaming pipelines cannot always buffer all items to sort.

Distinguish:

- **Reordering values solely to compute a semantically commutative sum**, when business contracts allow it.
- **Physically reordering records**, requiring **one shared permutation** across all columns and updating ID-to-index maps.

Simple mathematical summation of independent data is unordered, yet pipelines often impose constraints beyond addition.

## 14. Dot Products and Vector Math

In DOP, systems frequently compute dot products:

\[
a\cdot b = \sum_i a_i b_i
\]

Example:

```java
double dot = 0.0;

for (int i = 0; i < size; i++) {
    dot += xs[i] * ys[i];
}
```

There are at least two rounding points:

1. Product `xs[i] * ys[i]` rounds.
2. Running sum rounds at each step.

Using:

```java
dot = Math.fma(xs[i], ys[i], dot);
```

replaces **two potential roundings** with **one FMA rounding** per element. That can produce a different, sometimes mathematically closer result while remaining sequential in written order.

### 14.1. Multi-Lane Vector Reductions

A SIMD or multi-accumulator version produces partial dot products and merges them. Both **product evaluation and partial-sum merge order** deserve inspection.

Testing questions:

- Is tolerance absolute, relative, ULP-based, or on a derived quantity?
- Are there extreme large or small magnitudes?
- Do vectors contain cancelling positive/negative products?
- Can near-zero results flip downstream business branches?
- Is bitwise reproducibility required between CPU and GPU?

**Never test a dot product only on small positive numbers** and conclude it is numerically stable.

## 15. Matrices, Nested Loops, and Loop Reordering

Matrix multiplication is a classic case because locality and SIMD favor **loop reordering**.

Formula:

\[
C_{ij}=\sum_k A_{ik}B_{kj}
\]

Two loop nests can compute the same formula while summing products in different orders:

```java
// Each C[i][j] completes sequentially across k.
for (int i = 0; i < rows; i++) {
    for (int j = 0; j < cols; j++) {
        double sum = 0.0;
        for (int k = 0; k < shared; k++) {
            sum += a[i][k] * b[k][j];
        }
        c[i][j] = sum;
    }
}
```

An implementation **blocking along `k`**, or updating `c[i][j]` across differently ordered tiles, changes the addition tree:

```text
C[i][j] =
    partial(k 0..63)
  + partial(k 64..127)
  + partial(k 128..191)
  + ...
```

Tiling can dramatically boost locality, yet arithmetic semantics must be evaluated against untiled baselines.

### 15.1. Not Every Loop Interchange Alters Results

Reordering traversal of **independent `(i,j)` pairs** while keeping `k` order intact within each output element preserves per-output arithmetic order. Here scheduling changes need not change numeric outputs.

The key test is **whether multiply/add order within one output value changed**, not merely seeing two `for` loops swapped in source code.

### 15.2. Overlapping References and Data Races

If multiple workers update the same `C[i][j]` without synchronization, results break due to **data races** or lost updates, not rounding. Never mistake concurrency bugs for benign reduction-order drift.

## 16. AoS/SoA and ECS Do Not Automatically Force Arithmetic Changes

An **Array of Structures (AoS)** design:

```text
Particle(x, y, vx, vy)
Particle(x, y, vx, vy)
...
```

can convert to **Structure of Arrays (SoA)**:

```text
xs[]  ys[]  vxs[]  vys[]
```

Updating each entity via:

```java
xs[i] = xs[i] + vxs[i] * dt;
```

while keeping per-entity operations identical means **layout changes alone** need not alter numbers. Yet if you simultaneously switch to:

```java
xs[i] = Math.fma(vxs[i], dt, xs[i]);
```

or regroup cross-entity interactions in a different order, results can change.

### 16.1. ECS and System Order

In **Entity–Component–System (ECS)**, you might run:

```text
MovementSystem -> CollisionSystem -> DamageSystem
```

Swapping system order alters state via **logic and data dependencies**, not just floating-point rounding. Even inside one system, if entities feed a shared accumulator:

```java
totalImpulse += impulseForEntity(i);
```

reordering entities after swap-remove, archetype sorting, or batch splitting alters summation order.

Thus two kinds of tests are required:

- **Semantic tests:** were the right entities processed with valid relationships and business order?
- **Numeric tests:** do sums, positions, velocities, and energies stay within chosen tolerances?

### 16.2. Syncing ID-to-Index During Sorts

If entities are sorted by archetype or spatial cell for locality, apply **the same permutation** to every SoA column and update `idToIndex`. Pairing `xs[i]` with another entity's velocity is an **alignment bug**, never normal floating-point error.

## 17. NaN, Infinity, and Signed Zero

IEEE 754 defines special values that make reordering or comparisons subtle.

### 17.1. NaN

```java
double x = Double.NaN;

System.out.println(x == x);          // false
System.out.println(Double.isNaN(x));  // true
```

A NaN entering a reduction typically turns the result into NaN, yet filters, min/max, or missing-value policies can define other semantics. **Never silently treat NaN as 0** unless the data contract allows it.

### 17.2. Infinity

```java
double x = Double.POSITIVE_INFINITY;
double y = Double.NEGATIVE_INFINITY;

System.out.println(x + y); // NaN
```

Finite inputs can also **overflow** to infinity:

```java
double huge = Double.MAX_VALUE;
System.out.println(huge + huge); // Infinity
```

If an algorithm requires finite outputs, validate `Double.isFinite`, scale values, or use suitable representations; never hope reordering additions prevents overflow reliably.

### 17.3. `+0.0` and `-0.0`

```java
double positiveZero = 0.0;
double negativeZero = -0.0;

System.out.println(positiveZero == negativeZero); // true
System.out.println(1.0 / positiveZero);           // Infinity
System.out.println(1.0 / negativeZero);           // -Infinity
```

Both compare equal under `==` yet **differ in bits and can yield opposite results in operations**. Specify whether "equal" means **arithmetically equal**, **within tolerance**, or **bit-identical**.

### 17.4. Subnormals and Underflow

Near zero, very small results use **subnormal** representations with reduced relative precision. Values smaller still underflow to zero or subnormals.

Hardware and runtimes may treat subnormals differently; Java 17 enforces specific floating-point contracts. When comparing CPU/GPU/native libraries, never assume identical subnormal policies without checking.

## 18. Reproducibility: What Guarantee Is Needed?

Requirements fall into tiers.

### 18.1. Bitwise Reproducibility

Same input and configuration yield **identical output bits**.

Fits:

- Snapshot checksums.
- Replays requiring exact state comparison.
- Regression tests verifying bit-identical outputs.
- Multi-node consensus verification protocols.

Costs can include:

- Fixing algorithm and reduction tree.
- Fixing partitioning, input order, and FMA policy.
- Pinning library/JVM/hardware versions where necessary.
- Eliminating concurrency non-determinism.
- Special rules for NaN payloads and signed zeros.

**A fixed reduction tree helps, yet is not a complete guarantee** if upstream pipeline stages differ.

### 18.2. Numerical Reproducibility Within Tolerance

Two results must stay within a valid error margin:

\[
|a-b|\le \epsilon_{\text{abs}}
+\epsilon_{\text{rel}}\max(|a|,|b|)
\]

This fits many scientific/engineering computations, provided **thresholds derive from domain sensitivity analysis**, not arbitrary guesses.

### 18.3. Domain Invariants or Behavior

Final digits may differ bit-wise while preserving:

- Non-negative energy within model tolerances.
- Progress bounded in `[0,1]`.
- Probability sums valid within tolerance.
- Classification outcomes unaffected near decision margins.
- Entity IDs and relationships preserved.
- No disallowed NaNs/infinities.

A tiny rounding difference **right at a decision boundary** can flip downstream branches. In nonlinear/chaotic simulations, tiny initial differences diverge into totally different trajectories. Test **statistical aggregates or long-run invariants**, not just one final coordinate.

## 19. Comparing Floating-Point Numbers in Tests

### 19.1. When to Use `==`?

`==` works when contracts guarantee exact representation equality—comparing an unmodified stored value, exact small integers, or tests enforcing identical operations and order.

Never replace all `==` blindly with tolerances. Some tests **specifically need** to catch bitwise drift.

### 19.2. Absolute and Relative Tolerance

Illustrative helper:

```java
static boolean nearlyEqual(
        double expected,
        double actual,
        double absTolerance,
        double relTolerance
) {
    if (absTolerance < 0 || relTolerance < 0
            || !Double.isFinite(absTolerance)
            || !Double.isFinite(relTolerance)) {
        throw new IllegalArgumentException("Invalid tolerance");
    }

    if (!Double.isFinite(expected)
            || !Double.isFinite(actual)) {
        return false;
    }

    double difference = Math.abs(expected - actual);
    double scale = Math.max(
            Math.abs(expected),
            Math.abs(actual)
    );

    return difference <= absTolerance
            + relTolerance * scale;
}
```

This handles **controlled finite magnitudes** well. Near extreme values, `expected - actual` or tolerance scaling can overflow; near subnormals or ULP checks, write a more careful helper. When `expected=actual=0`, absolute tolerance governs.

**Never use one global epsilon for every quantity.** Meter coordinates, revenue sums, probabilities, and dot products operate on different scales.

### 19.3. Bitwise Comparison

```java
boolean sameBits =
        Double.doubleToRawLongBits(expected)
                == Double.doubleToRawLongBits(actual);
```

`doubleToRawLongBits` preserves exact bit patterns including NaN payloads. `Double.doubleToLongBits` canonicalizes NaNs; know which you intend. Bitwise comparison distinguishes `-0.0` from `+0.0`.

For many arithmetic tasks, bitwise checks are overly strict. For bitwise replay protocols, tolerance checks are dangerously loose.

## 20. Integers, Fixed-Point, and `BigDecimal`

For **discrete/exact** quantities—completed counts, smallest-unit currency, item quantities, or inventory—never default to `double`.

### 20.1. Use Integers for Counts

```java
long totalItems = 0L;
totalItems = Math.addExact(totalItems, batchCount);
```

Without overflow, integer addition is mathematically associative. `Math.addExact` catches overflow instead of wrapping silently. Reordering mixed-sign sums can alter **where overflow triggers** if intermediate sums exceed bounds even when the final sum fits; size types generously.

### 20.2. Fixed-Point for Monetary Data

Money in smallest units/cents fits integers:

```text
priceCents = 1299
quantity   = 3
```

Guard overflow, rounding rules on fractional rates/taxes, and range limits. Not all financial math fits one fixed-point scale without explicit rounding.

### 20.3. `BigDecimal` and Decimal Rules

In Java:

```java
BigDecimal amount =
        new BigDecimal("0.10")
                .add(new BigDecimal("0.20"));

System.out.println(amount); // 0.30
```

`BigDecimal` avoids **binary representation error of decimal inputs** when constructed properly, while division and rounding still need business-defined `MathContext` or `RoundingMode`. It also costs more CPU/memory than primitives.

**Never use `new BigDecimal(0.1)` when intending exact decimal `0.1` from an input contract.** That constructor captures the stored binary64 approximation instead.

## 21. SIMD, Vector APIs, and Performance Contracts

An element-wise loop:

```java
for (int i = 0; i < n; i++) {
    result[i] = left[i] + right[i];
}
```

has independent per-element operations; SoA enables contiguous access favorable to SIMD.

A reduction:

```java
double sum = 0.0;
for (int i = 0; i < n; i++) {
    sum += values[i];
}
```

carries an accumulator dependence across iterations. Restructuring into lanes or trees for parallelism can change computation order.

### 21.1. Java Vector API Is Not Available Everywhere by Default

JDKs ship specialized vector APIs at varying maturity stages across releases. **Never assume** ordinary Java 17 code has a stable Vector API without appropriate modules/configuration. This lesson uses standard Java 17 to illustrate arithmetic semantics, independent of the incubator Vector API.

When using any SIMD API, inspect docs for **your exact runtime version**, especially reduction, mask, NaN, signed zero, and FMA semantics.

### 21.2. Never Sacrifice Correctness for Wide Lanes

A faster kernel violating tolerances or invariants fails. Conversely, if contracts explicitly specify tolerances, reordering computations to boost throughput can be completely valid.

**Optimization must tie directly to output contracts.** That bridges data-oriented design and SIMD adoption.

## 22. Workflow for Designing a Stable, Measurable Reduction

Practical steps:

**Step 1 — State inputs.** Value ranges? Negatives, NaN, infinity, subnormals, extreme magnitudes? Can data mutate mid-computation?

**Step 2 — State outputs.** Approximate result, tolerance, bitwise reproducibility, or domain invariants?

**Step 3 — Choose a clear baseline.** E.g., sequential `double` sum in fixed order with explicit invalid-data policy.

**Step 4 — Build a reference oracle.** For finite `double`s, exact `BigDecimal` conversion works on small test sets; use high-precision algorithms at larger scales.

**Step 5 — Test variants.** Pairwise, compensated, four accumulators, fixed partitions, FMA, vector kernels where supported.

**Step 6 — Measure error.** Test realistic and adversarial distributions; check absolute/relative error, ULP where useful, and invariant violations.

**Step 7 — Measure performance.** Throughput, latency, allocations, cache behavior, peak memory, and batch-prep/reordering costs.

**Step 8 — Test reproducibility.** Repeat runs across thread counts, batch sizes, data orders, and hardware if required.

**Step 9 — Encode choices into contracts.** Document algorithm, tolerances, special-value handling, versions, and change conditions.

### 22.1. Avoid Benchmarking Only Small Arrays

Benchmarks skew when:

- Data fits completely in cache.
- JIT eliminates unused computations.
- All values are small positives where algorithms barely differ.
- Only hot kernels are timed, omitting sorting, copying, or batching.
- Synthetic numbers are far more predictable than production inputs.
- Using a single `System.nanoTime()` without warmup.

**JMH** suits Java microbenchmarks when configured properly. Measure multiple iterations, forks, input sizes, and distributions, consuming results to prevent dead-code elimination.

### 22.2. Report Both Error and Speed

| Approach | Items/s | P95 latency | Max absolute error | Invariant violations | Bitwise stable |
| --- | --- | --- | --- | --- | --- |
| Sequential baseline | Measure | Measure | Measure | Measure | Verify |
| Four accumulators | Measure | Measure | Measure | Measure | Verify |
| Pairwise | Measure | Measure | Measure | Measure | Verify |
| Neumaier | Measure | Measure | Measure | Measure | Verify |
| Parallel fixed tree | Measure | Measure | Measure | Measure | Verify |
| SIMD/vector-specific | Measure | Measure | Measure | Measure | Verify |

Never fill in "faster" or "more accurate" before measuring. The best choice may not be peak throughput, but the option **meeting every output constraint at reasonable cost**.

## 23. Common Mistakes

**1. Treating `double` addition as associative.** `(a+b)+c` and `a+(b+c)` can differ.

**2. Claiming the JVM arbitrarily reassociates every reduction.** Java 17 enforces strict semantics; determine whether changes came from source code, libraries, or other APIs.

**3. Equating SIMD with multiple accumulators.** Scalar unrolling/lanes might emit zero vector instructions.

**4. Assuming AoS-to-SoA always changes arithmetic.** If per-entity ops and order match, outputs stay identical.

**5. Assuming SoA never changes arithmetic.** If combined with sorting/reordering/parallelism or FMA, numbers can shift.

**6. Testing approximate floats with `==`.** Causes spurious failures when valid optimizations reorder ops.

**7. Using one global epsilon everywhere.** Tolerances depend on scale and domain semantics.

**8. Using only relative error near 0.** Ratios explode or turn undefined.

**9. Thinking pairwise or Kahan is always exact.** Both reduce error; neither has infinite precision.

**10. Thinking FMA is bitwise identical to separate multiply-add.** FMA uses a single rounding step.

**11. Constructing `BigDecimal` from `double` when wanting exact input decimals.** Distinguish binary stored values from decimal strings.

**12. Ignoring NaN/infinity/signed zero.** Breaks invariants and comparisons.

**13. Merging parallel batches in worker-completion order.** Scheduling creates non-deterministic reduction order.

**14. Reordering one SoA column without others.** Causes data misalignment, not floating-point error.

**15. Benchmarking speed without measuring error.** Fast contract-breaking code cannot ship.

**16. Testing only small positive numbers.** Misses cancellation and adversarial inputs.

**17. Using floats for exact counts or money.** Use integers, fixed-point, or decimal types.

**18. Assuming CPU/GPU/native share identical rounding and subnormals.** Verify every runtime contract.

## 24. Practice Exercises

### 24.1. Exercise 1 — Proving Non-Associativity

Given:

```text
a = 1e16
b = -1e16
c = 1.0
```

1. Compute `(a+b)+c` and `a+(b+c)` in `double`.
2. Pinpoint the exact step that loses the small value.
3. Explain using `Math.ulp(1e16)`.
4. If using `float`, around what magnitude does this happen?

**Hint:** `Math.ulp(1e16)` is `2.0`. For `float`, test near `2^24`.

### 24.2. Exercise 2 — Comparing Reductions

Run `NumericalOrderingDemo` on:

```text
[1e16, 1, -1e16, 1, 1, 1, 1, 1]
```

Record:

- Sequential.
- Four-lane.
- Pairwise.
- Neumaier.
- `exactStoredDoubleSum`.

Reverse the array, try `Arrays.sort`, and compare results. **Do not assume one algorithm always wins**; find at least two other vectors shifting relative accuracy.

**Hint:** reference sum is exact 6.

### 24.3. Exercise 3 — Changing Batch Size

Given 16 values combining cancelling huge positives/negatives and small adjustments:

```text
[1e16, 1, -1e16, 1,
 1e16, 1, -1e16, 1,
 1e16, 1, -1e16, 1,
 1e16, 1, -1e16, 1]
```

1. Compute exact mathematical sum of stored values.
2. Split into batch sizes 2, 4, 8, 16.
3. Sum sequentially inside each batch, then sum partials left to right.
4. Compare results across batch sizes.
5. Design a fixed merge tree for reproducible outputs.

**Hint:** exact sum is 8; certain groupings drop the `1`s.

### 24.4. Exercise 4 — Dot Product and FMA

Write two functions:

```java
static double dotSeparate(double[] a, double[] b)
static double dotFma(double[] a, double[] b)
```

In `dotFma`, use `Math.fma(a[i], b[i], sum)`.

Test with:

- Two small positive vectors.
- Near-cancelling positive/negative products.
- One huge product plus a tiny adjustment.
- Inputs with NaN or Infinity per your chosen policy.

Compare against a high-precision oracle on short finite vectors. Note **when FMA changes outputs** and why differing outputs do not automatically indicate a bug.

### 24.5. Exercise 5 — Tolerance Comparison Helper

Write helper:

```text
nearlyEqual(expected, actual, absTol, relTol)
```

Define explicit behavior for:

- Near-zero results.
- Very large results.
- NaN.
- Positive/negative infinity.
- Positive/negative zero.

Explain why `Double.doubleToRawLongBits` serves a different goal than `nearlyEqual`.

### 24.6. Exercise 6 — ECS and Execution Order

A physics system has:

```text
entityId -> impulse
totalImpulse = sum(impulse)
```

After swap-remove and archetype sorting, entity traversal order changes.

1. Compute totals before/after with mixed-sign impulses.
2. Verify **every entity ID still maps to its exact impulse**.
3. Distinguish alignment bugs from rounding differences.
4. Pick a reduction policy if replays demand bitwise identity.
5. If a system depends on earlier entities, is reordering still valid?

### 24.7. Exercise 7 — Matrices and Tiling

Matrix multiplication executes `C[i][j] += A[i][k] * B[k][j]`.

1. Benchmark three tile sizes.
2. Distinguish reordering independent `(i,j)` pairs from changing `k` summation order per output.
3. Measure per-element error against a reference.
4. Test inputs with heavy cancellation.
5. Track throughput, memory traffic, and max error.

**Hint:** locality tiling can preserve `k` order or alter the addition tree when accumulating block partials.

### 24.8. Exercise 8 — Arithmetic Policy in an API

Design a contract for an API aggregating student scores from workers:

```json
{
  "courseId": 501,
  "metric": "averageScore",
  "value": 0.0,
  "asOf": "2026-01-01T00:00:00Z"
}
```

Specify:

1. Valid input score domain?
2. Are NaN/Infinity permitted?
3. Do sum/average use decimal, integer, or double?
4. Is bitwise reproducibility required across workers?
5. Display tolerance or rounding rules?
6. How are `count`, `sum`, and version stored for auditing?

**Hint:** use integers for `count`; specify division/rounding and data lineage for `average`.

## 25. Self-Check Questions

1. Why do many decimal numbers lack exact binary64 representations?
2. How many significand bits distinguish `float` and `double`?
3. What does `Math.ulp(1e16)` say about adding `1.0`?
4. Why can `(a+b)+c` differ from `a+(b+c)`?
5. How does representation error differ from rounding error?
6. Why is cancellation more dangerous when the true sum is near zero?
7. How does summation condition number capture sensitivity?
8. Why does changing accumulator count alter reduction outputs?
9. How do SIMD element-wise addition and horizontal reduction differ?
10. Why can you not claim the JVM always reorders additions arbitrarily?
11. Is pairwise summation always more accurate than sequential?
12. What core idea lets Kahan and Neumaier reduce error?
13. How does `Math.fma` differ from `a*b+c` in rounding count?
14. How do `new BigDecimal(0.1)` and `BigDecimal.valueOf(0.1)` differ in purpose?
15. Why does `Double.NaN == Double.NaN` return false?
16. What consequences can `+0.0` vs. `-0.0` create?
17. How does changing batch size alter the reduction tree?
18. How can you eliminate non-determinism when merging partial sums across workers?
19. When sorting SoA columns, what else must hold besides numeric tolerance?
20. When choose bitwise reproducibility over tolerance?
21. Why does absolute tolerance matter near zero?
22. Should `double` count discrete events or store exact monetary sums?
23. Why might CPU tile size differ from transport batch size?
24. Beyond speed, what metrics should a reduction benchmark report?

## 26. Summary

**Floating-point error and operation reordering** are key design considerations in loops, batching, and SIMD. `float`/`double` have finite precision, operations round, and addition is generally **non-associative**. Reparenthesizing, splitting into partial sums, adding accumulators, changing worker merge order, or using FMA can all change numeric outputs even for the exact same mathematical sum.

No single summation algorithm fits every dataset. **Sequential, pairwise, compensated summation, FMA, and decimal arithmetic** trade off error bounds, complexity, throughput, and reproducibility. Distinguish acceptable rounding differences from data bugs like swapped IDs, dropped elements, race conditions, or broken domain invariants.

In **Data Oriented Programming**, define **arithmetic contracts, data ownership, and processing boundaries** before optimizing layouts, ECS, locality, batching, or SIMD. Test normal and adversarial data, measure **error, reproducibility, and full-pipeline speed**, and keep only optimizations satisfying quality gates. **Faster results only count when output contracts hold.**
