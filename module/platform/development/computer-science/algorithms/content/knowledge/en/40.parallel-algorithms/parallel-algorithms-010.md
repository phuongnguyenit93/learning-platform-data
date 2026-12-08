# Determinism and the Impact of Floating-Point Operation Order

## 1. Why Can a Parallel Algorithm Yield Two Different Results?

In pure mathematics, the sum of a sequence of real numbers does not change when you permute terms or regroup parentheses. On a computer, the `double` type represents only a finite set of values. After each addition, the result is typically **rounded**, and some low-order bits may be lost. Consequently, **changing the order of additions can change the result**, even when there are zero concurrency bugs.

During parallel execution, a program typically:

1. Partitions data into blocks or groups.
2. Assigns blocks to workers.
3. Computes a local subtotal on each worker.
4. Merges the local subtotals into a final result.

If block boundaries or merge order shift with the scheduler, worker count, backend, or optimization level, a `double` result can differ by a few bits—or much more on inputs with heavy cancellation. This matters for statistical sums, dot products, simulations, machine learning, distributed data pipelines, and reproducible verification.

This lesson separates three distinct requirements:

- **Determinism / reproducibility:** given identical input and computation contract, does it produce **the exact same bits** across runs?
- **Numerical accuracy:** how far does the result drift from the exact mathematical sum?
- **Concurrency correctness / race freedom:** are all contributions included with no lost updates and no data races?

A completely **race-free** program can still yield different bits if addition order varies. A **reproducible** program can consistently reproduce an inaccurate answer. Satisfying one of these three properties never proves the other two.

## 2. IEEE 754 binary64 and Rounding

In Java, `double` uses IEEE 754 binary64 representation: 1 sign bit, 11 exponent bits, and 52 fraction bits, giving 53 significant bits for normal numbers—roughly 15–17 decimal digits of precision. Special values include +0, -0, +Infinity, -Infinity, NaN, and subnormal numbers near 0.

Adding two `double` operands rounds to a representable binary64 value. The default rounding mode is **round-to-nearest, ties-to-even**. We write:

**fl(a+b) = the binary64 rounding of mathematical a+b**,

with dedicated rules for special values, overflow, and underflow.

Let **u=2^(-53)≈1.11×10^(-16)** be the unit roundoff in binary64 relative-error analysis under standard assumptions. Do not confuse `u` with `Double.MIN_VALUE`: that constant is the smallest positive subnormal number, not machine epsilon/unit roundoff.

### 2.1. Why Does `0.1 + 0.2` Differ from `0.3`?

Many decimal fractions have infinite binary expansions. Java rounds literals `0.1`, `0.2`, and `0.3` to distinct `double` values. Adding those rounded values need not match the bits of literal `0.3`:

```java
System.out.println(0.1 + 0.2 == 0.3); // false
```

No threads are involved here; discrepancy arises directly in sequential arithmetic.

### 2.2. Machine Addition Is Not Associative

Over mathematical reals:

**(a+b)+c = a+(b+c)**.

In floating-point arithmetic, however:

**fl(fl(a+b)+c)** and **fl(a+fl(b+c))**

can differ.

Take **a=10¹⁶, b=−10¹⁶, c=1**. Both `±10¹⁶` and `1` are exactly representable in binary64, yet `−10¹⁶+1` rounds back to `−10¹⁶`. Hence:

```text
(a+b)+c = (10^16−10^16)+1 = 1
a+(b+c) = 10^16 + (−10^16+1)
        = 10^16 + (−10^16) = 0
```

Both outputs obey `double` semantics, yet have **different bits**. This is a property of floating-point arithmetic, not a compiler bug.

## 3. A Hand-Checkable Example

Consider the fixed input sequence:

**[10¹⁶, 1, −10¹⁶, 1]**.

The exact mathematical sum is **2**. In `double`, results depend on summation rule:

| Rule | Expression | Result |
|---|---|---:|
| Forward | Left-to-right sum, accumulator initialized to 0 | 1 |
| Reverse | Right-to-left sum, accumulator initialized to 0 | 0 |
| Fixed pairwise | `(x₀+x₁)+(x₂+x₃)` | 0 |
| Standard Kahan | Sequential compensated sum | 1 |
| Neumaier | Sequential compensated sum handling magnitude reversals | 2 |
| Exact reference | Exact sum of the binary64 operands | 2 |

**Forward:** `10¹⁶+1` rounds to `10¹⁶`; adding `−10¹⁶` gives `0`; adding `1` gives **1**.

**Reverse:** `1+(−10¹⁶)` rounds to `−10¹⁶`; adding `1` remains `−10¹⁶`; adding `10¹⁶` gives **0**.

**Pairwise:** `(10¹⁶+1)` and `(−10¹⁶+1)` round to `±10¹⁶`, summing to **0**.

**Neumaier:** tracks lost low-magnitude contributions in `correction`, yielding **2** on this example. Do not generalize from one example to claim Neumaier is always exact.

### 3.1. A Reproducible Result Can Still Be Inaccurate

Fixing the pairwise tree on this sequence deterministically produces `0`; yet `0` differs from the ideal sum `2`. Conversely, a compensated algorithm returning `2` here is more accurate on **this input**, yet you must still verify reproducibility if parallel reduction structure changes.

Every numerical evaluation should report separately: tree/reduction structure, exact reference sum, absolute error, relative error (when exact sum ≠ 0), and bitwise repeatability across runs.

## 4. Why Does Operation Order Change Under Parallelism?

A parallel reduction splits inputs into parts, computes worker subtotals, and merges them:

```text
Input: x0 x1 x2 x3 x4 x5 x6 x7

Worker 0: (x0+x1) => s0
Worker 1: (x2+x3) => s1
Worker 2: (x4+x5) => s2
Worker 3: (x6+x7) => s3

Tree A: (s0+s1)+(s2+s3)
Tree B: ((s0+s2)+s1)+s3
Tree C: s0+(s1+(s2+s3))
```

Over real numbers, every tree yields the same sum. Over binary64, each tree rounds at different steps.

Practical sources of variation include:

- **Partitioning:** splitting across 2, 4, or 8 workers changes block boundaries and local sums.
- **Work stealing:** tasks migrate or finish in altered order.
- **Completion order:** adding partials as tasks finish instead of by input index.
- **Tree shape:** MapReduce, SQL engines, parallel streams, or GPUs vary reduction trees.
- **SIMD and fused operations:** vectorized dot products or FMA change rounding points.
- **Backend differences:** CPU, GPU, native BLAS, and different libraries use distinct kernels.
- **Input ordering:** iteration over hash maps or distributed sources may lack deterministic order unless explicitly sorted by key.

When debugging, do not assume bitwise differences prove a data race; every operand may be counted once while summation order differed.

### 4.1. Race Freedom Differs from Reproducibility

Protecting a shared sum variable with `synchronized` prevents lost updates, yet **lock acquisition order** still varies across runs, breaking bitwise reproducibility.

Giving each worker a private subtotal and awaiting all `Future`s prevents lost updates. Still, collecting `Future`s in **completion order** and adding them into an accumulator leaves addition order dependent on scheduling.

A stronger guarantee places block `j`'s result into `partials[j]` regardless of which worker ran it, and merges `partials` using a fixed tree structure.

## 5. Java Stream API and the Associativity Requirement

A common parallel stream expression:

```java
double sum = java.util.Arrays.stream(values)
    .parallel()
    .reduce(0.0, Double::sum);
```

The general contract for parallel `reduce` requires an **associative** operator and valid identity. Binary64 addition is **not associative across all inputs**. Thus this floating-point reduction carries no guarantee of matching the bits of a sequential loop or a different partition plan.

`DoubleStream.sum()` often uses **compensated summation** internally to improve accuracy, yet even that **does not** enforce a fixed bitwise reduction order across all execution modes. Stream encounter order does not mean identical floating-point execution order.

When only bounded error is required, use accurate summation APIs and test within tolerance; when identical bits across worker counts are required, specify and control the exact **arithmetic evaluation order**.

## 6. Designing Fixed-Block Reproducible Reduction

Core idea: **fix block partitions by input indices**, independent of worker count, and **fix the merge order**:

1. Choose block size `b≥1` as an explicit parameter of the numerical algorithm.
2. Form blocks `[0,b), [b,2b), …`, with the last block possibly shorter.
3. Each task sums elements of **its assigned block sequentially in ascending index order**.
4. Tasks never write to a shared global accumulator.
5. Keep `Future`s in submission order, placing block `j`'s subtotal at `partials[j]` after completion.
6. Merge `partials` with a deterministic **midpoint-splitting binary tree**.

```text
block size = 2:
partials[0] = fl(x0+x1)
partials[1] = fl(x2+x3)
partials[2] = fl(x4+x5)
partials[3] = fl(x6+x7)

result = fl(fl(partials[0]+partials[1])
            +fl(partials[2]+partials[3]))

Tasks may finish in order 2, 0, 3, 1.
partials[] are still merged strictly by block index 0, 1, 2, 3.
```

### 6.1. Proof of Independence from Worker Count

**Assumptions:** bit-identical input array, no mutation during reads, fixed block size and code version, and identical `double` rounding and special-value rules.

- Block boundaries depend solely on `n` and `b`, never on worker count.
- Within each block, addition runs in ascending index order, so each block subtotal is deterministic.
- `Future`s sit in a list ordered by block index; subtotals land in fixed positions regardless of completion order.
- The midpoint pairwise tree has fixed structure determined solely by block count; by induction, bit-identical leaves produce bit-identical internal nodes and root.

Hence varying workers `1→2→4` while holding `b` fixed **preserves the exact arithmetic graph**, guaranteeing bitwise reproducibility under those assumptions.

**Important caveat:** changing `b` from 2 to 4 alters the partial sums. For `[10¹⁶,1,−10¹⁶,1]`, `b=2` produces two subtotals `±10¹⁶` summing to `0`; `b=4` sums all four sequentially, yielding `1`. Even on one worker, changing `b` changes the result.

### 6.2. Never Merge by Completion Time

Given three subtotals `[10¹⁶, −10¹⁶, 1]`: merging `0→1→2` gives `1`, while merging `0→2→1` gives `0`. Both include all three terms and can be cleanly synchronized, yet produce different results. **Race-freedom does not guarantee numerical determinism.**

### 6.3. Complexity

With `n` elements, block size `b`, and `q=ceil(n/b)`:

- Total block-summing work: O(n).
- Tree merging work: O(q).
- Space for `partials`: O(q) plus task/`Future` overhead; pairwise recursion stack O(log q).
- With enough workers and ignoring overhead, ideal depth is roughly O(b+log q); on `p` workers, runtime remains lower-bounded by Ω(n/p).
- `b` too small: high scheduling overhead; `b` too large: too few tasks to parallelize effectively.

The Java code merges the final tree **sequentially** for clarity. That merge tree can also be parallelized, provided parent–child structure and left/right operand order stay fixed if reproducibility is required.

## 7. Pairwise Summation and Error Bounds

Pairwise summation splits a range in half, sums each half, and adds the two subtotals:

```text
pairwise(A,lo,hi):
    if hi == lo: return +0.0
    if hi == lo+1: return A[lo]
    mid = lo + (hi-lo)/2
    return pairwise(A,lo,mid) + pairwise(A,mid,hi)
```

For a balanced tree: height O(log n), work O(n), stack O(log n). When input length is not a power of two, midpoint splitting stays deterministic.

A standard absolute error bound for sequential summation under IEEE rounding (absent overflow/underflow anomalies, with \(ku<1\)) is:

**|computedSum−exactSum| ≤ γ_(n−1)·sum(|x_i|)**,

where **γ_k=ku/(1−ku)** and `u` is unit roundoff. In pairwise summation, the number of rounding steps affecting any single term is O(log n), yielding analogous bounds governed by γ at tree depth under matching hypotheses.

**Never** assume pairwise beats sequential on every single input. On the four-number sequence in Section 3, pairwise gives `0` while forward gives `1` and Neumaier gives `2`.

### 7.1. Relative Error and Condition Number

If S is the exact sum of the operands, absolute error is `|computed−S|`, and relative error is `|computed−S|/|S|` when S≠0. When S=0, relative error is **undefined**.

A sensitivity measure for summation is the condition number \(κ=\sum|x_i|/|\sum x_i|\) when the denominator is non-zero. When large opposite-signed values cancel out, κ blows up and relative error can grow dramatically. Sequences like `[10¹⁶,1,−10¹⁶,1]` exhibit severe cancellation.

Never apply a single fixed absolute epsilon across all scales; combine absolute error, relative error, ULP distance, or domain policies. Comparing numerical closeness is distinct from comparing **raw bits**.

## 8. Kahan Compensated Summation

Kahan summation keeps a compensation variable `c` to track lost low-order rounding bits:

```text
sum = 0
c = 0
for x in order:
    y = x - c
    t = sum + y
    c = (t - sum) - y
    sum = t
return sum
```

Intuition: when a small addend fails to alter a large `sum`, `c` captures the lost portion and feeds it into the next step. Kahan usually improves stability, yet **is not exact in every case**.

On `[10¹⁶,1,−10¹⁶,1]` in that order, standard Kahan returns **1**, not the exact sum `2`. So never claim Kahan always solves cancellation. Kahan state updates also depend on **evaluation order**, and combining separate Kahan states in parallel requires a justified merge rule.

## 9. Neumaier Compensated Summation

Neumaier improves handling when magnitudes reverse between accumulator and incoming addend:

```text
sum = 0
correction = 0
for x:
    t = sum + x
    if abs(sum) >= abs(x):
        correction += (sum - t) + x
    else:
        correction += (x - t) + sum
    sum = t
return sum + correction
```

On the same four-number sequence, `correction` preserves both `1`s and yields **2**.

**Never assume Neumaier is always exact:** `correction` itself is a `double` subject to rounding, overflow, and underflow. Test against an exact oracle on other datasets. Nor does Neumaier make results order-independent if inputs are shuffled or worker merge strategies change.

You can run compensated summation inside fixed blocks and merge via a fixed tree; that gives reproducibility for **that specific algorithm**, though preserving compensation accuracy across block merges requires combining `(sum, correction)` pairs properly rather than adding raw scalar sums alone.

## 10. `BigDecimal` as an Exact Oracle

To measure error against the **exact sum of the received binary64 values**, use:

```java
java.math.BigDecimal sum = java.math.BigDecimal.ZERO;
for (double x : values) {
    if (!Double.isFinite(x)) {
        throw new IllegalArgumentException("non-finite");
    }
    sum = sum.add(new java.math.BigDecimal(x));
}
```

`new BigDecimal(double)` converts the exact finite binary rational represented by `x` into decimal. `BigDecimal.add` **without a `MathContext`** performs exact decimal addition, so its result is mathematically order-independent (within memory/time limits).

**Three distinct conversions:**

- `new BigDecimal(doubleValue)`: exact representation of the binary64 value; may reveal extra decimal digits absent from a short source literal.
- `BigDecimal.valueOf(doubleValue)`: converts via the canonical shortest `double` decimal string; its decimal value may differ from the exact binary64 rational.
- `new BigDecimal("0.1")`: exact decimal `0.1` from text; for exact financial decimals, **never parse through `double` first**.

`BigDecimal` rejects `NaN` and `Infinity`. If you pass a finite-precision `MathContext` to `add`, each addition rounds and becomes order-dependent again. To sum exact decimal source records, parse **source strings directly** rather than evaluating already-rounded `double`s.

### 10.1. Exact / Binned Accumulators

A **superaccumulator** or exponent-indexed bins can accumulate binary64 operands in an exact fixed-point integer representation and round once at the very end. With exact bin merging, final mathematical results become independent of summation order even in parallel runs.

This strengthens reproducibility and accuracy at extra memory and compute cost; the Java sample below uses `BigDecimal` as the oracle and fixed-block reduction for practical reproducibility.

## 11. `±0`, `NaN`, `Infinity`, Subnormals, and Overflow

IEEE special values require explicit policies:

- `+0.0 == -0.0` is `true`, yet `Double.doubleToRawLongBits(+0.0)` differs from `Double.doubleToRawLongBits(-0.0)`. Dividing `1.0/+0.0` vs. `1.0/−0.0` yields `+Infinity` vs. `−Infinity`.
- `Double.NaN == Double.NaN` is `false`; use `Double.isNaN`. `Double.doubleToLongBits` canonicalizes NaN payloads, whereas `Double.doubleToRawLongBits` exposes raw payload bits.
- Adding `+Infinity` and `−Infinity` produces `NaN`. When differing NaN payloads can arise, raw-bit reproducibility also depends on NaN propagation rules, not arithmetic value alone.
- Subnormals near 0 and underflow require separate analysis; simple relative error bounds can break down there.
- One grouping can overflow an intermediate sum to `Infinity` even when the exact mathematical sum after cancellation is finite. Never infer safety for all `double` evaluation orders solely from a bounded exact total.
- `Double.isFinite(x)` validates finite inputs when required; check intermediates as well on extreme magnitudes.

In the sample program, random inputs are finite and bounded to prevent overflow, and bitwise checks use `Double.doubleToRawLongBits`. If an application treats `+0` and `-0` as equivalent, **canonicalize explicitly by contract** rather than tweaking golden tests ad hoc.

## 12. FMA, `strictfp`, and Backend Changes

`Math.fma(a,b,c)` computes `a·b+c` with a **single rounding**. Plain `a*b+c` rounds after multiplying and again after adding. Thus the two can differ in bits; FMA typically lowers error yet represents a **numeric contract change** when legacy bits must be reproduced.

Java 17 enforces **always-strict floating-point semantics** via JEP 306, making `strictfp` redundant for intermediate precision rules. Still, strict semantics do not make addition associative, do not force parallel streams to share one fixed tree, and do not govern external JNI/native/GPU kernels.

Across GPUs, BLAS libraries, or fast-math compiler modes, pin kernel versions, FMA/reassociation flags, rounding modes, subnormal handling, and output semantics. Never infer "same source algorithm" implies "same bits across hardware."

## 13. Workflow for Designing Reproducible Computations

1. **Specify the guarantee:** bitwise reproducibility on one platform, bitwise equality across thread counts, tolerance-bounded error, or exact arithmetic.
2. **Fix the input:** element order, binary encoding, data version, parsing/locale, duplicates, and units.
3. **Fix partitioning:** block size and index boundaries **independent** of worker count.
4. **Eliminate shared accumulators:** each task builds a private subtotal from an immutable input snapshot.
5. **Key subtotals by block index:** completion order must never dictate addition order.
6. **Fix the reduction tree:** midpoint rule, operand order, and empty-input identity.
7. **Pick the summation algorithm:** forward, pairwise, Kahan, Neumaier, or `BigDecimal`/exact based on accuracy needs.
8. **Avoid silent arithmetic mixing:** FMA and `MathContext` change bit results.
9. **Handle special cases:** `NaN`, `±Infinity`, `±0`, and overflow risk.
10. **Verify against an independent oracle:** exact `BigDecimal` for finite binary64 or exact integer arithmetic on small inputs.
11. **Test across worker counts:** 1, 2, 4, 8 with **fixed block size**, checking raw bits.
12. **Include adversarial inputs:** heavy cancellation, huge/tiny mixtures, `n=0`, `n=1`, ragged blocks.
13. **Measure throughput and overhead:** `n`, block size, `q=ceil(n/b)`, futures, GC, memory, and span.
14. **Version the numerical policy:** changing `b`, tree shape, or backend requires updating golden tests.
15. **When stricter exactness is required:** consider decimal/fixed-point types or superaccumulators.

## 14. Standalone Java 17 Program

The Java code implements forward, reverse, fixed pairwise, Kahan, Neumaier, and exact `BigDecimal` summation. Its centerpiece is `fixedParallel`:

- Partitions blocks by **fixed `b`**, not worker count.
- Submits each block to `ExecutorService` with local subtotals and no shared accumulator.
- Stores `Future`s in **block-index** order.
- Collects `partials` via sequential `get()` in index order, then reduces with a fixed pairwise tree.
- Reuses three thread pools across all randomized trials instead of spawning thousands of pools in a loop.

The randomized suite calls `fixedParallel` across pools of 1, 2, and 4 workers comparing raw bits, and checks the exact `BigDecimal` oracle on both original and reversed arrays to confirm order independence of the exact reference.

## 15. Compile, Run, and Read Stdout

Save the entire class as `FloatingPointOrderDemo.java`:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class FloatingPointOrderDemo {
    private FloatingPointOrderDemo() {}

    static double forward(double[] a) {
        double sum = 0.0;
        for (double x : a) sum += x;
        return sum;
    }

    static double reverse(double[] a) {
        double sum = 0.0;
        for (int i = a.length - 1; i >= 0; i--) sum += a[i];
        return sum;
    }

    static double kahan(double[] a) {
        double sum = 0.0, c = 0.0;
        for (double x : a) {
            double y = x - c;
            double t = sum + y;
            c = (t - sum) - y;
            sum = t;
        }
        return sum;
    }

    static double neumaier(double[] a) {
        double sum = 0.0, correction = 0.0;
        for (double x : a) {
            double t = sum + x;
            if (Math.abs(sum) >= Math.abs(x)) {
                correction += (sum - t) + x;
            } else {
                correction += (x - t) + sum;
            }
            sum = t;
        }
        return sum + correction;
    }

    static double fixedPairwise(double[] a) {
        if (a.length == 0) return 0.0;
        return pairwise(a, 0, a.length);
    }

    private static double pairwise(double[] a, int left, int right) {
        if (right - left == 1) return a[left];
        int mid = left + (right - left) / 2;
        return pairwise(a, left, mid) + pairwise(a, mid, right);
    }

    // Exact decimal representation of finite binary64 operands,
    // not necessarily the original decimal values before parsing.
    static BigDecimal exactBinarySum(double[] a) {
        BigDecimal total = BigDecimal.ZERO;
        for (double x : a) {
            if (!Double.isFinite(x)) {
                throw new IllegalArgumentException("non-finite input");
            }
            total = total.add(new BigDecimal(x));
        }
        return total;
    }

    static boolean sameRawBits(double a, double b) {
        return Double.doubleToRawLongBits(a)
            == Double.doubleToRawLongBits(b);
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    // Block indices depend only on array length and blockSize.
    static double fixedParallel(
            double[] a, int blockSize, ExecutorService pool)
            throws InterruptedException, ExecutionException {
        if (a == null || blockSize < 1 || pool == null) {
            throw new IllegalArgumentException("invalid arguments");
        }
        List<Future<Double>> tasks = new ArrayList<>();
        for (int start = 0; start < a.length;) {
            final int lo = start;
            final int hi = lo + Math.min(blockSize, a.length - lo);
            tasks.add(pool.submit(() -> {
                double subtotal = 0.0;
                for (int i = lo; i < hi; i++) subtotal += a[i];
                return subtotal;
            }));
            start = hi;
        }

        // Completion order is irrelevant: get in submission order.
        double[] partials = new double[tasks.size()];
        for (int i = 0; i < tasks.size(); i++) {
            partials[i] = tasks.get(i).get();
        }
        return fixedPairwise(partials);
    }

    static void reverseArray(double[] a) {
        for (int i = 0, j = a.length - 1; i < j; i++, j--) {
            double temp = a[i];
            a[i] = a[j];
            a[j] = temp;
        }
    }

    public static void main(String[] args) throws Exception {
        double a = 1e16, b = -1e16, c = 1.0;
        System.out.println("(a+b)+c: " + ((a + b) + c));
        System.out.println("a+(b+c): " + (a + (b + c)));

        double[] xs = {1e16, 1.0, -1e16, 1.0};
        System.out.println("Input: " + Arrays.toString(xs));
        System.out.println("Forward: " + forward(xs));
        System.out.println("Reverse: " + reverse(xs));
        System.out.println("Fixed pairwise: " + fixedPairwise(xs));
        System.out.println("Kahan: " + kahan(xs));
        System.out.println("Neumaier: " + neumaier(xs));
        System.out.println(
            "Exact binary64 sum: " +
            exactBinarySum(xs).toPlainString());

        ExecutorService pool1 = Executors.newFixedThreadPool(1);
        ExecutorService pool2 = Executors.newFixedThreadPool(2);
        ExecutorService pool4 = Executors.newFixedThreadPool(4);
        try {
            double w1 = fixedParallel(xs, 2, pool1);
            double w4 = fixedParallel(xs, 2, pool4);
            double changedBlock = fixedParallel(xs, 4, pool1);
            System.out.println("Fixed block 2 (1 worker): " + w1);
            System.out.println("Fixed block 2 (4 workers): " + w4);
            System.out.println(
                "Same bits across workers: " + sameRawBits(w1, w4));
            System.out.println(
                "Changed block size 4: " + changedBlock);

            Random random = new Random(5312026L);
            for (int trial = 0; trial < 500; trial++) {
                int n = random.nextInt(81);
                double[] data = new double[n];
                for (int i = 0; i < n; i++) {
                    switch (random.nextInt(6)) {
                        case 0 -> data[i] = 1e16;
                        case 1 -> data[i] = -1e16;
                        case 2 -> data[i] = 1.0;
                        case 3 -> data[i] = -1.0;
                        case 4 -> data[i] = random.nextInt(2001) - 1000;
                        default ->
                            data[i] =
                                (random.nextInt(2001) - 1000) / 8.0;
                    }
                }

                double base = fixedParallel(data, 8, pool1);
                double other2 = fixedParallel(data, 8, pool2);
                double other4 = fixedParallel(data, 8, pool4);
                check(sameRawBits(base, other2),
                    "two worker mismatch " + trial);
                check(sameRawBits(base, other4),
                    "four worker mismatch " + trial);
                check(Double.isFinite(base),
                    "unexpected overflow in bounded test");

                double[] reversed = data.clone();
                reverseArray(reversed);
                check(exactBinarySum(data).compareTo(
                    exactBinarySum(reversed)) == 0,
                    "exact sum depends on order");
            }
            System.out.println("Fixed partition random trials: 500 PASS");
        } finally {
            pool1.shutdown();
            pool2.shutdown();
            pool4.shutdown();
        }

        System.out.println(
            "0.1+0.2==0.3: " + (0.1 + 0.2 == 0.3));
        System.out.println(
            "Signed zero bits differ: " +
            !sameRawBits(+0.0, -0.0));
        System.out.println(
            "NaN equals itself: " + (Double.NaN == Double.NaN));
    }
}
```

Compile with JDK 17 or later and run:

```bash
javac -encoding UTF-8 FloatingPointOrderDemo.java
java FloatingPointOrderDemo
```

**Deterministic output:**

```text
(a+b)+c: 1.0
a+(b+c): 0.0
Input: [1.0E16, 1.0, -1.0E16, 1.0]
Forward: 1.0
Reverse: 0.0
Fixed pairwise: 0.0
Kahan: 1.0
Neumaier: 2.0
Exact binary64 sum: 2
Fixed block 2 (1 worker): 0.0
Fixed block 2 (4 workers): 0.0
Same bits across workers: true
Changed block size 4: 1.0
Fixed partition random trials: 500 PASS
0.1+0.2==0.3: false
Signed zero bits differ: true
NaN equals itself: false
```

### 15.1. Interpreting the Results

- `(a+b)+c` is 1 whereas `a+(b+c)` is 0: binary64 addition is non-associative.
- The four-element sequence sums mathematically to 2; forward gives 1, reverse/pairwise give 0—results depend on order.
- Neumaier and `BigDecimal` yield 2 here. **`BigDecimal` is an oracle** for the exact sum of the represented `double`s, not proof that original decimal inputs were preserved prior to `double` conversion.
- With `b=2`, the array splits into `[10¹⁶,1]` and `[−10¹⁶,1]`, giving subtotals `±10¹⁶` that sum to `0`. One-worker and four-worker pools output identical raw bits because **the partition and merge tree are identical**.
- Changing `b=4` puts everything in one block, summing forward to `1`. Changing `b` changes the numerical algorithm, so bit equality with `b=2` is not expected.
- The 500 random trials generate arrays of length 0..80 mixing large cancelling numbers, small integers, and exact `m/8` dyadic rationals. Each runs with block size 8 across 1-, 2-, and 4-worker pools verifying raw-bit equality, then reverses the array and compares exact `BigDecimal` sums to verify order independence of the oracle.
- The last three lines remind us that equality checks depend on the goal: numerical equality, raw-bit equality, or `NaN` detection.

### 15.2. Limitations and Extensions

Randomized checks **do not by themselves prove** bit identity across all machines; the fixed-block and fixed-tree structural proof in Section 6 does. Likewise, testing against `BigDecimal` does not claim fixed-block summation has smaller error than all alternatives. For massive datasets, bound live `Future`s, tune block size and memory footprint, and parallelize the merge tree **with a fixed tree topology**.

Tasks only read the input, yet the program **does not copy the input array** before submitting; callers must ensure no other thread mutates the array during computation. Production libraries require data versioning/snapshots, `Future.get()` error handling, pool shutdown, and memory bounds on block counts.

## 16. Common Pitfalls

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Treating `double` addition as associative | Each step rounds | Fix evaluation order or use exact arithmetic |
| Assuming bitwise difference implies a data race | Race-free runs can vary in merge order | Separate concurrency correctness from numerical order |
| Using `synchronized` and calling results reproducible | Lock entry order varies | Index subtotals by block ID |
| Merging in completion order | Alters addition order | Merge by index and fixed tree |
| Partitioning by worker count | Changing workers changes grouping | Fix `b` by data indices |
| Calling a fixed-tree output exact | Fixed trees still round | Compare against an exact oracle |
| Assuming Kahan/Neumaier are always exact | Compensation still uses `double` | State bounds and test cancellation cases |
| Assuming pairwise is always best | Error bounds do not rank every input | Measure on real data |
| Using parallel reduce without associativity | Frameworks may regroup freely | Enforce a fixed reduction policy |
| Confusing unit roundoff with `Double.MIN_VALUE` | `MIN_VALUE` is smallest subnormal | `u=2^-53` |
| Parsing decimals through `double` into `BigDecimal` | Input precision can be lost | `new BigDecimal(String)` |
| Using `BigDecimal.valueOf` as exact binary64 oracle | Uses shortest decimal text | Use `new BigDecimal(double)` for finites |
| Using `MathContext` rounding and calling `BigDecimal` exact | Rounding reintroduces order dependence | Add without `MathContext` for the oracle |
| Comparing raw bits via `==` | `+0 == -0` while bits differ | `Double.doubleToRawLongBits` |
| Testing `NaN==NaN` | `NaN` never equals itself | `Double.isNaN` |
| Replacing `a*b+c` with `Math.fma` unannounced | FMA rounds once instead of twice | Pin formula and update tests |
| Thinking Java `strictfp` makes `+` associative | Strict semantics keep IEEE rounding | Never reassociate arbitrarily |
| Ignoring `Infinity`/overflow/underflow | Errors exceed standard bounds | Bound domains and throw explicitly |
| Failing to prevent input mutation during tasks | Workers observe torn snapshots | Guarantee immutable input |
| Testing one run and declaring reproducibility | Scheduling can vary later | Prove structure and test multiple worker counts |

## 17. Exercises with Answers

**Exercise 1.** Why is `double` addition non-associative? *Answer:* each addition rounds and may drop low-order bits before the next addition.

**Exercise 2.** For `a=10¹⁶, b=−10¹⁶, c=1`, what is `(a+b)+c`? *Answer:* 1.

**Exercise 3.** For the same three numbers, what is `a+(b+c)`? *Answer:* 0.

**Exercise 4.** What is the exact sum of `[10¹⁶,1,−10¹⁶,1]`? *Answer:* 2.

**Exercise 5.** Forward sum on that sequence? *Answer:* 1.

**Exercise 6.** Reverse sum on that sequence? *Answer:* 0.

**Exercise 7.** Pairwise sum on that sequence? *Answer:* 0.

**Exercise 8.** Standard Kahan on the example? *Answer:* 1.

**Exercise 9.** Neumaier on the example? *Answer:* 2.

**Exercise 10.** Does deterministic mean exact? *Answer:* no; a fixed tree can repeat the exact same rounding error.

**Exercise 11.** Does race-freedom guarantee identical bits in reduction? *Answer:* no, if combination order varies.

**Exercise 12.** What matters most for reproducibility across worker counts? *Answer:* identical block partitioning, in-block addition order, and fixed merge tree.

**Exercise 13.** Can changing block size change output bits? *Answer:* yes.

**Exercise 14.** Why store `Future`s in submission order? *Answer:* so block `j`'s subtotal is merged by block index rather than completion time.

**Exercise 15.** With `n` elements and block size `b`, how many partials? *Answer:* `ceil(n/b)`.

**Exercise 16.** Work of fixed-block summation? *Answer:* `O(n+ceil(n/b))`.

**Exercise 17.** Height of the pairwise tree over `q` partials? *Answer:* `O(log q)`.

**Exercise 18.** Meaning of `u=2^-53`? *Answer:* binary64 unit roundoff in standard rounding error models.

**Exercise 19.** When is the summation condition number large? *Answer:* when large terms cancel out, leaving a tiny net sum compared with the sum of absolute values.

**Exercise 20.** When exact sum `S=0`, is standard relative error defined? *Answer:* no; use absolute error instead.

**Exercise 21.** What does `new BigDecimal(double)` do? *Answer:* represents the exact finite binary64 value in decimal.

**Exercise 22.** How should you store decimal `0.1` exactly? *Answer:* `new BigDecimal("0.1")` from `String`.

**Exercise 23.** Can `MathContext` make `BigDecimal` sums order-dependent? *Answer:* yes, if each addition rounds.

**Exercise 24.** How does FMA differ from `a*b+c`? *Answer:* FMA performs a single rounding for the entire multiply-add.

**Exercise 25.** Does `strictfp` in Java 17 make addition associative? *Answer:* no.

**Exercise 26.** In Java, what is `0.1+0.2==0.3`? *Answer:* `false`.

**Exercise 27.** Is `+0.0 == -0.0`? *Answer:* `true`, though raw bits differ.

**Exercise 28.** Is `Double.NaN == Double.NaN`? *Answer:* `false`.

**Exercise 29.** When should tests check raw bits? *Answer:* when the contract requires bitwise reproducibility, paired with explicit `NaN`/`±0` policies.

**Exercise 30.** For financial data requiring exact decimals, what should you consider? *Answer:* `BigDecimal` parsed from `String`, or exact integers in minor currency units.

**Exercise 31.** If a parallel sum collects all partials yet merges by completion order, does it have a concurrency bug? *Answer:* it can be completely race-free, yet not bitwise reproducible.

**Exercise 32.** If another thread mutates input during reads, is a fixed tree enough? *Answer:* no; an immutable snapshot or synchronization is required.

**Exercise 33.** How can an exact accumulator make results order-independent? *Answer:* by accumulating exact values and rounding only once at the end, assuming exact merging.

**Exercise 34.** What must be done when switching backends from CPU to GPU? *Answer:* pin numeric policies, check reassociation/FMA, version configs, and update golden-bit tests.

## 18. Conclusion and Checklist

- Distinguish reproducibility, numerical accuracy, and race freedom.
- Test cancellation cases such as `[10¹⁶,1,−10¹⁶,1]`.
- Document numeric types, rounding rules, special values, and parsing.
- Fix block indices, block size, and reduction tree when bitwise repeatability is required.
- Never let completion order dictate addition order.
- Measure errors against an independent oracle with appropriate tolerances.
- Never assume Kahan or Neumaier is unconditionally exact.
- Use `BigDecimal(String)` for exact decimals and `new BigDecimal(double)` for exact binary64 operands.
- Test `+0/−0`, `NaN`, `Infinity`, subnormals, and overflow.
- Test across multiple worker counts while holding the numerical algorithm fixed.
- Version `b`, backend, compiler/JDK, and FMA policies alongside golden outputs.
- When order-independent reproducibility is needed, evaluate exact/binned accumulators.

**Conclusion:** floating-point addition is not strictly associative, so parallel algorithms can change outputs whenever partitioning or merging changes. Fixing **partitioning and the reduction tree** ensures bitwise reproducibility under an explicit contract, though it does not guarantee ideal mathematical accuracy. **Kahan, Neumaier, pairwise, and `BigDecimal`** address different facets of precision; choose the algorithm based on whether you need bitwise repeatability, bounded tolerance, or exact arithmetic.
