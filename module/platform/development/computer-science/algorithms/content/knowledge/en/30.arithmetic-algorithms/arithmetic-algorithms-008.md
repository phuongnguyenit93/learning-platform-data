# Segmented Sieve and Processing Large Number Ranges

The **segmented sieve** is a technique for finding **prime numbers within an integer interval `[L,R]`** **without allocating an array of size `R`**. Instead of sieving every integer from `0` to `R`, we only compute small primes up to **\(\lfloor\sqrt R\rfloor\)**, then use them to mark composites inside successive **small windows** across the target interval.

This is a key tool in **number-theoretic algorithms** when `R` is large, such as around \(10^{12}\), while the interval `[L,R]` is relatively short. The standard Sieve of Eratosthenes requires `O(R)` array space, which is infeasible when `R` reaches trillions; a segmented sieve stores only the **base primes** and one window of size `B`.

However, **a segmented sieve does not automatically handle every `long`-sized `R`**. The classical version still needs **all primes up to \(\sqrt R\)**. If `R` approaches `Long.MAX_VALUE`, \(\sqrt R\) is roughly \(3{,}037{,}000{,}499\), and creating the base sieve array or prime list can exceed memory budgets. This lesson clarifies **feasibility limits**, overflow-safe marking, and alternatives for very distant ranges.

Main topics:

- Understanding the exact requirement of "counting/listing primes in the **closed interval `[L,R]`**."
- Proving why only base primes \(\le\lfloor\sqrt R\rfloor\) are needed.
- Computing the first multiple to cross out: \(\max(p^2,\lceil blockLow/p\rceil p)\).
- Splitting the range into windows of size `B` to bound memory, **without** allocating `boolean[R+1]`.
- Avoiding `long` overflow when computing block bounds, first multiples, squares, and indices.
- Counting results **without storing all primes** in memory; retaining only a small sample of the first primes.
- Self-contained Java 17+ code, compile/run commands, deterministic stdout, brute-force verification, and a large example around \(10^{12}\).
- Realistic complexity analysis in terms of \(R\), interval width, and window size.

## 1. Problem Definition and Conventions

An integer \(x\) is **prime** if \(x\ge2\) and its only positive divisors are `1` and `x`.

Examples:

- `2, 3, 5, 7, 11, 13, 17, 19` are prime.
- `4, 6, 8, 9, 10, 12, 15` are composite.
- `0`, `1`, and negative integers **are not prime**.

Given two integers `long L` and `long R` with `L<=R`, the problem is:

\[
\boxed{\text{Find all }p\in\mathbb Z\text{ such that }L\le p\le R\text{ and }p\text{ is prime}.}
\]

Variants may ask to:

1. **List** all primes in ascending order.
2. **Count** the primes.
3. **Retrieve the first `K` primes** for display or verification.
4. Answer **multiple range queries** bounded by the same `R`.

In this lesson, the interval is **closed `[L,R]`**: both `L` and `R` are included if prime. If an API uses half-open `[L,R)`, adjust length formulas and loop bounds accordingly.

### Small Examples

For \([10,30]\):

\[
11,\ 13,\ 17,\ 19,\ 23,\ 29.
\]

There are **6** primes. Although `L=10` and `R=30` are not prime, both endpoints belong to the tested range.

For \([1,10]\), the result is \([2,3,5,7]\), count `4`. For \([-10,10]\), the result is **still** \([2,3,5,7]\) because all values below `2` are excluded.

For \([14,16]\), there are no primes. For \([17,17]\), there is a single prime, `17`.

**Input policy:** if `L>R`, the program throws an error instead of swapping endpoints or silently returning empty. If `R<2`, the valid result is an empty list and `count=0`.

## 2. Why Full-Range Sieve of Eratosthenes Fails

The **Sieve of Eratosthenes** for `2` through `N` uses an array marking composites and crosses out multiples of small primes.

General outline:

~~~text
isComposite[0..N] = false

for p = 2 .. floor(sqrt(N)):
    if not isComposite[p]:
        mark p*p, p*p+p, p*p+2p, ... <= N

all unmarked numbers >=2 are prime
~~~

Familiar complexity:

\[
O(N\log\log N)\text{ time},\qquad O(N)\text{ space}.
\]

If you need every prime from `1` to \(10^6\), this works well. Yet for the query:

\[
L=10^{12},\qquad R=10^{12}+100
\]

there are **only 101 candidates**. Allocating an array of size \(10^{12}\) is wildly wasteful and impossible.

### Trial Division per Candidate Is Also Suboptimal

Another option tests whether each `x` in `[L,R]` is divisible by any `d` from `2` to \(\sqrt x\). With `W=R−L+1` candidates, direct cost can reach:

\[
O(W\sqrt R).
\]

When `R` is around \(10^{12}\), \(\sqrt R=10^6\); if the range spans hundreds of thousands of candidates, naive trial division performs far too many operations.

The segmented sieve combines the best of both:

- **Only** generate small primes once up to \(\sqrt R\).
- Use those primes to **batch-mark** all composites inside the queried range.
- Never allocate an array proportional to `R`.

## 3. Foundational Theorem: Only Prime Factors up to `√R` Matter

**Proposition.** If \(x\ge2\) is composite, then `x` has at least one prime factor `p` satisfying:

\[
\boxed{p\le\sqrt x}.
\]

**Proof.** Because `x` is composite, there exist \(a,b>1\) such that \(x=ab\). If both `a` and `b` exceeded \(\sqrt x\), then \(ab>x\), a contradiction. Hence at least one factor does not exceed \(\sqrt x\). That factor has a prime divisor `p` no larger than itself, so \(p\le\sqrt x\).

For every `x` in `[L,R]` with `x≥2`:

\[
\sqrt x\le\sqrt R.
\]

Therefore **every composite in the interval** has a prime factor in the set:

\[
P=\{p:\ p\text{ is prime},\ p\le\lfloor\sqrt R\rfloor\}.
\]

Once all relevant multiples of every `p` in `P` are crossed out, the remaining candidates `x≥2` are precisely the primes.

### Why Use `floor(√R)` Instead of `floor(√L)`?

A composite near `R` can have a prime factor larger than \(\sqrt L\), especially across wide intervals. Using \(\lfloor\sqrt L\rfloor\) as the base-prime bound is **insufficient** in general.

For instance, if you only prepare primes up to \(\sqrt{10}=3\) and sieve `[10,49]`, `49=7×7` will not be crossed out even though it is composite. The right bound for the whole interval is \(\lfloor\sqrt{49}\rfloor=7\).

### Do We Need to Mark Using Every Number from `2` to `√R`?

No. Using only **prime** bases suffices. If a candidate is divisible by a composite `d`, it is also divisible by at least one prime factor of `d`; marking by `d` is redundant.

Thus the first stage is simply a regular sieve over the **small domain `[2, floor(√R)]`**.

## 4. Two Phases of the Segmented Sieve

Suppose:

\[
L=10^{12},\quad R=10^{12}+100.
\]

Then \(\lfloor\sqrt R\rfloor=10^6\). We execute:

**Phase A — Base Primes**

Run a regular Sieve of Eratosthenes from `2` to `1,000,000`. There are roughly 78 thousand base primes (precisely `78,498` primes at most `1,000,000`), keeping memory and compute quite small compared to sieving up to \(10^{12}\).

**Phase B — Mark Only the Target Interval**

Allocate a boolean array for just the `101` values:

~~~text
array index:   0       1      ... 100
actual value:  10^12  10^12+1 ... 10^12+100
~~~

Iterate through the base primes and cross out multiples inside the interval. Unmarked positions correspond to primes.

The output array does not need indices as large as the huge integers themselves. We use **local index mapping**:

\[
\boxed{index(x)=x-blockLow}.
\]

For example, in a block starting at `blockLow=1_000_000_000_000`, the number `blockLow+17` resides at array index **17**, not at index one trillion.

## 5. First Multiple to Mark: The Crucial Formula

Given a closed window \([A,B]\) with \(A\ge2\), and a base prime `p`:

We want the smallest multiple of `p` **not before `A`**:

\[
firstMultiple=\left\lceil\frac Ap\right\rceil p.
\]

However, **do not** start at `p` if the window contains `p`, because **`p` itself is prime**, not composite. The Sieve of Eratosthenes marks composites starting from \(p^2\). Hence:

\[
\boxed{start=\max\left(p^2,\ \left\lceil\frac Ap\right\rceil p\right)}.
\]

If `start>B`, `p` marks nothing in this window. Otherwise, mark:

\[
start,\ start+p,\ start+2p,\ldots\le B.
\]

### Why Take `max` with `p²`?

Consider `[2,10]`, `p=2`:

- The first multiple of `2` in the window is `2`.
- Crossing out starting from `2` falsely marks **prime `2`**.
- Using \(\max(2^2,2)=4\) marks `4,6,8,10`, leaving `2` unmarked, which is right.

For `[2,10]`, `p=3`:

- \(\lceil2/3\rceil\cdot3=3\).
- \(p^2=9\).
- Start marking at `9`, leaving `3` unmarked.

General reason: if a composite `x` is a multiple of `p` with `x<p²`, the factor `x/p` is smaller than `p`. It already has a prime factor smaller than `p` and was crossed out in an earlier pass. Thus starting at `p²` never misses any composite.

### Why Not Just Start at `p²`?

If the window \([A,B]\) is very far out, say `A=10^{12}`, `p²` can be tiny compared to `A`. Starting a loop at `p²` and stepping by `p` all the way to `A` is **catastrophically slow**, defeating the entire purpose of the segmented sieve.

We must jump straight to **the first multiple in the window**, then compare against `p²`.

### Example `[10,30]`

Base primes up to \(\lfloor\sqrt{30}\rfloor=5\) are `2,3,5`:

| Prime `p` | `p²` | First multiple `≥10` | `start` | Marked |
|---|---:|---:|---:|---|
| 2 | 4 | 10 | 10 | 10,12,14,16,18,20,22,24,26,28,30 |
| 3 | 9 | 12 | 12 | 12,15,18,21,24,27,30 |
| 5 | 25 | 10 | 25 | 25,30 |

Remaining unmarked numbers `≥2`:

\[
\boxed{11,\ 13,\ 17,\ 19,\ 23,\ 29.}
\]

This is the desired list of primes.

## 6. Avoiding Overflow When Computing the First Multiple

The mathematical formula \(\lceil A/p\rceil p\) is clean, yet a `long` implementation must avoid expressions that can overflow.

A common idiom for `A≥0` is:

~~~java
long first = ((A + p - 1) / p) * p;
~~~

However, **`A+p-1` can overflow `long`** when `A` is near `Long.MAX_VALUE`; the trailing multiplication also risks overflow if the next multiple exceeds `long`.

### Safer Remainder-Based Approach

Because we only sieve windows with `blockLow>=2`, `p>0` and the remainder `blockLow%p` is nonnegative:

~~~java
long remainder = blockLow % p;
long delta = remainder == 0 ? 0 : p - remainder;
~~~

`delta` is the distance to the next multiple of `p`, lying in `[0,p−1]`.

If `delta > blockHigh-blockLow`, **no multiple of `p` exists inside the window**, so we can skip `p` **without performing an overflow-prone addition**.

Otherwise:

~~~java
long firstMultiple = blockLow + delta;
long start = Math.max((long) p * p, firstMultiple);
~~~

Adding `blockLow+delta` is safe because `delta<=blockHigh-blockLow` ⇒ `blockLow+delta<=blockHigh`.

When marking `x` and advancing to `x+p`, also check:

~~~java
if (x > blockHigh - p) {
    break;
}
x += p;
~~~

This avoids stepping past `blockHigh` before comparing, which is especially helpful near maximum integer bounds.

### Multiply `p*p` in `long`, Not `int`

If `p` is `int`, `p*p` multiplies in `int` **before** widening to `long`. Once `p` exceeds roughly `46,340`, `p*p` exceeds `Integer.MAX_VALUE` and overflows.

Correct:

~~~java
long square = 1L * p * p;
~~~

Wrong for large `p`:

~~~java
long square = p * p; // Integer multiplication may overflow first.
~~~

The demo caps `sqrt(R)` by a **configurable memory budget**, and multiplies `p*p` in `long`.

## 7. Splitting the Range into Small Windows: Block-Based Segmented Sieve

If `[L,R]` has a small width `W`, we can allocate one array of size `W` and mark it once. If `W` is very large, even an array of size `W` could exhaust memory.

The solution is to split:

~~~text
[L, R] into blocks of length at most B:

block 1: [L, min(L+B-1,R)]
block 2: [high1+1, min(high1+B,R)]
block 3: ...
~~~

In the program, we start from \(\max(2,L)\), since integers below `2` are never prime.

With `B=16` and `[1,40]`, the blocks actually processed are:

~~~text
[2,17]     at most 16 numbers
[18,33]    at most 16 numbers
[34,40]    7 numbers
~~~

Each block uses a `boolean[] composite` array sized exactly to the block's length, at most `B`. After processing a block, we update `count` and record sample primes, then **release the array** before the next block.

### Should Base Primes Be Reused Across Blocks?

**Yes, and they should be.** The base primes up to \(\sqrt R\) are computed once and suffice to mark composites in **every block** of `[L,R]`. Never re-sieve from `2` for each block.

### Computing `blockHigh` Without Overflow

The expression:

~~~java
long blockHigh = Math.min(blockLow + blockSize - 1, right);
~~~

is conceptually right, yet `blockLow+blockSize-1` can overflow `long` **before `Math.min` executes**.

Safer:

~~~java
long blockHigh = blockLow
    + Math.min((long) blockSize - 1, right - blockLow);
~~~

Inside the loop, `blockLow<=right` and `blockSize>=1`. Thus `right-blockLow>=0`, so adding at most the remaining distance to `right` can never overflow.

**After the last block**, never blindly execute `blockLow=blockHigh+1` if `right` sits at the `long` maximum. Safely guard it:

~~~java
if (blockHigh == right) {
    break;
}
blockLow = blockHigh + 1;
~~~

While the demo caps `sqrt(R)` to a feasible budget, this block-boundary idiom is good defensive practice.

### Do Not Store All Answers

If you only need the **count** and the **first `K` primes**, avoid storing millions of results. Scan unmarked entries in ascending order:

~~~text
if not composite[offset]:
    prime = blockLow + offset
    count++
    if sample.size < K:
        sample.add(prime)
~~~

Output memory drops to `O(K)`. If a problem requires printing **every** prime, stream or emit them as they are discovered instead of accumulating a giant `List<Long>`.

## 8. Hand Trace of Multiple Blocks on a Small Range

Consider `[2,30]` with window size `B=10`:

~~~text
block 1: [2,11]
block 2: [12,21]
block 3: [22,30]
~~~

Base primes up to \(\lfloor\sqrt{30}\rfloor=5\): `[2,3,5]`.

**Block `[2,11]`:**

- `p=2`: start at `max(4,2)=4`, mark `4,6,8,10`.
- `p=3`: start at `max(9,3)=9`, mark `9`.
- `p=5`: since `25>11`, skip this block.
- Primes: `2,3,5,7,11`.

**Block `[12,21]`:**

- `p=2`: mark `12,14,16,18,20`.
- `p=3`: mark `12,15,18,21`.
- `p=5`: `25>21`, skip.
- Primes: `13,17,19`.

**Block `[22,30]`:**

- `p=2`: mark `22,24,26,28,30`.
- `p=3`: mark `24,27,30`.
- `p=5`: mark `25,30`.
- Primes: `23,29`.

Combining blocks in order:

\[
[2,3,5,7,11,\ 13,17,19,\ 23,29].
\]

There are exactly `10` primes in `[2,30]`.

### When Can a Block Stop Iterating Over Base Primes?

If `p*p>blockHigh`, every prime larger than `p` also has its square beyond `blockHigh`. All composites in the block already have a prime factor smaller than those primes. Since base primes are sorted ascending, we can **`break`** out of the base-prime loop for that block.

This `p*p>blockHigh` break does not replace **filtering out values below 2**. If a block could contain `0` or `1`, they would remain unmarked; therefore the first block must start at `max(2,L)` or mark `0,1` explicitly.

## 9. Example Large Range Around `10¹²`

Consider the closed interval:

\[
L=1\,000\,000\,000\,000,\quad
R=1\,000\,000\,000\,100.
\]

Even though `R` is huge, the width is only **`101`**. The root bound is:

\[
\lfloor\sqrt R\rfloor=1\,000\,000.
\]

Sieve base primes up to one million and mark across 32-element blocks. There are **4 primes**:

~~~text
1000000000039
1000000000061
1000000000063
1000000000091
~~~

All lie inside `[L,R]` and can be verified independently with a suitable primality test. All other integers in the interval are composite.

This shows that **large endpoints do not require memory proportional to the endpoint value**. Window memory is just 32 booleans, while dominant memory is the base primes up to 1 million.

### Do Not Over-Extrapolate This Result

Handling `[10^{12},10^{12}+100]` smoothly **does not** mean the same sieve handles `[10^{18},10^{18}+100]` effortlessly. Around `R≈10^{18}`, `√R` is roughly one billion, and generating all base primes up to one billion is heavy in both memory and time.

The segmented sieve **scales memory with interval width**, yet does not eliminate the `√R` cost of generating base primes.

## 10. Computing Exact `floor(√R)` on `long`

Many programs write:

~~~java
int root = (int) Math.sqrt((double) right);
~~~

This carries two risks:

1. `Math.sqrt` uses `double`, which suffers rounding error on very large `long` values, so casting down to an integer can be off by `1` near perfect squares.
2. The square root of a `long` can **exceed `Integer.MAX_VALUE`**, making an `int` cast unsuitable without checking the sieve budget.

In our program, we use `Math.sqrt` only as an **initial `long` estimate**, then adjust using **integer division**:

~~~java
static long floorSqrt(long value) {
    if (value < 0) {
        throw new IllegalArgumentException("negative square-root input");
    }
    if (value == 0) {
        return 0L;
    }

    long root = (long) Math.sqrt((double) value);
    while (root > value / root) {
        root--;
    }
    while (root + 1 <= value / (root + 1)) {
        root++;
    }
    return root;
}
~~~

After adjustment:

\[
\boxed{root^2\le value<(root+1)^2.}
\]

Comparing `root<=value/root` avoids computing `root*root` where squaring might overflow. `root+1` is safe because the square root of any nonnegative `long` is at most ~3.04 billion, far below `Long.MAX_VALUE`.

**The code does not attempt to sieve up to the square root of arbitrary `long` values.** It checks `root<=MAX_BASE_LIMIT` before allocating the base array and prime list, throwing a clear error if exceeded.

## 11. Java 17+: Block-Based Segmented Sieve Using `long`

**SegmentedSieveDemo.java** processes the **closed interval `[left,right]`**, returning `long count` and a list of **the first `sampleLimit` primes**. It avoids retaining all primes when only counting is needed.

Intentional guardrails:

- `MAX_BASE_LIMIT=10_000_000` requires \(\lfloor\sqrt R\rfloor\le10^7\); this cap prevents the example from allocating huge base arrays. When `R` exceeds that budget, the program **rejects with an explanation** rather than returning wrong results.
- `1<=blockSize<=1_000_000`, bounding per-block array memory and preventing oversized `new boolean[]` allocations.
- `0<=sampleLimit<=1000`, retaining at most `1,000` primes.
- If `left>right`, throws an error. If `right<2`, returns `count=0`.
- Uses `long` for `L,R`, all `p²` products, actual candidate values, and counters.
- Base sieving runs **once per query**.
- Each block marks starting at \(\max(p^2,\lceil blockLow/p\rceil p)\), using remainders to compute the next multiple safely.
- Returned prime list holds only **the first `K` primes**, not all primes if more than `K` exist in the range.

Save as **`SegmentedSieveDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class SegmentedSieveDemo {
    static final int MAX_BASE_LIMIT = 10_000_000;
    static final int MAX_BLOCK_SIZE = 1_000_000;
    static final int MAX_SAMPLE_SIZE = 1_000;

    record Summary(long count, List<Long> firstPrimes) {}

    static long floorSqrt(long value) {
        if (value < 0) {
            throw new IllegalArgumentException(
                "negative square-root input"
            );
        }
        if (value == 0) {
            return 0L;
        }

        long root = (long) Math.sqrt((double) value);
        while (root > value / root) {
            root--;
        }
        while (root + 1 <= value / (root + 1)) {
            root++;
        }
        return root;
    }

    static List<Integer> basePrimes(int limit) {
        boolean[] composite = new boolean[limit + 1];

        for (int p = 2; (long) p * p <= limit; p++) {
            if (!composite[p]) {
                for (long multiple = (long) p * p;
                        multiple <= limit; multiple += p) {
                    composite[(int) multiple] = true;
                }
            }
        }

        List<Integer> primes = new ArrayList<>();
        for (int p = 2; p <= limit; p++) {
            if (!composite[p]) {
                primes.add(p);
            }
        }
        return primes;
    }

    static Summary segmentedSieve(
        long left, long right, int blockSize, int sampleLimit
    ) {
        if (left > right) {
            throw new IllegalArgumentException(
                "left must be <= right"
            );
        }
        if (blockSize < 1 || blockSize > MAX_BLOCK_SIZE) {
            throw new IllegalArgumentException(
                "block size out of bounds"
            );
        }
        if (sampleLimit < 0 || sampleLimit > MAX_SAMPLE_SIZE) {
            throw new IllegalArgumentException(
                "sample size out of bounds"
            );
        }
        if (right < 2) {
            return new Summary(0L, List.of());
        }

        long root = floorSqrt(right);
        if (root > MAX_BASE_LIMIT) {
            throw new IllegalArgumentException(
                "sqrt(R) exceeds configured base-sieve budget"
            );
        }
        List<Integer> primes = basePrimes((int) root);

        long count = 0L;
        List<Long> firstPrimes = new ArrayList<>();

        for (long blockLow = Math.max(2L, left);
                blockLow <= right;) {
            long blockHigh = blockLow
                + Math.min((long) blockSize - 1, right - blockLow);

            boolean[] composite =
                new boolean[(int) (blockHigh - blockLow + 1)];

            for (int p : primes) {
                long square = (long) p * p;
                if (square > blockHigh) {
                    break;
                }

                // Nearest multiple of p that is >= blockLow.
                long remainder = blockLow % p;
                long delta = remainder == 0 ? 0 : p - remainder;

                // No multiple of p inside this block.
                if (delta > blockHigh - blockLow) {
                    continue;
                }

                long firstMultiple = blockLow + delta;
                long first = Math.max(square, firstMultiple);

                // Mark composites without risking overflow on x += p.
                for (long x = first; x <= blockHigh;) {
                    composite[(int) (x - blockLow)] = true;
                    if (x > blockHigh - p) {
                        break;
                    }
                    x += p;
                }
            }

            // The surviving values >= 2 are primes.
            for (int offset = 0; offset < composite.length;
                    offset++) {
                if (!composite[offset]) {
                    long prime = blockLow + offset;
                    count++;
                    if (firstPrimes.size() < sampleLimit) {
                        firstPrimes.add(prime);
                    }
                }
            }

            if (blockHigh == right) {
                break;
            }
            blockLow = blockHigh + 1;
        }

        return new Summary(count, List.copyOf(firstPrimes));
    }

    static boolean isPrimeByTrial(long x) {
        if (x < 2) {
            return false;
        }
        for (long d = 2; d <= x / d; d++) {
            if (x % d == 0) {
                return false;
            }
        }
        return true;
    }

    // Independent small-range oracle, not using any sieve.
    static void verifySmallRanges() {
        int cases = 0;
        for (int left = -4; left <= 40; left++) {
            for (int right = left; right <= left + 8; right++) {
                List<Long> reference = new ArrayList<>();
                for (long x = left; x <= right; x++) {
                    if (isPrimeByTrial(x)) {
                        reference.add(x);
                    }
                }

                for (int block : new int[] {1, 3, 8}) {
                    Summary got =
                        segmentedSieve(left, right, block, 50);
                    if (got.count() != reference.size()
                            || !got.firstPrimes().equals(reference)) {
                        throw new AssertionError(
                            "mismatch at [" + left + "," + right
                            + "], block=" + block
                        );
                    }
                    cases++;
                }
            }
        }
        System.out.println(
            "Small-range brute checks: PASS (" + cases + " cases)"
        );
    }

    static void show(
        long left, long right, int blockSize, int sampleLimit
    ) {
        Summary result =
            segmentedSieve(left, right, blockSize, sampleLimit);
        System.out.println(
            "[" + left + "," + right + "] block=" + blockSize
            + " -> count=" + result.count()
            + ", first=" + result.firstPrimes()
        );
    }

    public static void main(String[] args) {
        show(1, 30, 16, 10);
        show(-10, 10, 4, 10);
        show(14, 16, 16, 10);
        show(17, 17, 8, 10);
        show(100, 150, 16, 5);

        // Huge endpoints, but a short interval and feasible sqrt(R).
        show(1_000_000_000_000L, 1_000_000_000_100L, 32, 10);

        show(0, 1, 8, 10);
        show(2, 2, 8, 10);
        show(2, 100, 8, 10);

        verifySmallRanges();

        try {
            segmentedSieve(20, 10, 8, 5);
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Invalid range rejected: " + e.getMessage()
            );
        }

        try {
            segmentedSieve(2, Long.MAX_VALUE, 16, 5);
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Root budget enforced: " + e.getMessage()
            );
        }

        try {
            segmentedSieve(2, 100, 0, 5);
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Invalid window rejected: " + e.getMessage()
            );
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 SegmentedSieveDemo.java
java SegmentedSieveDemo
~~~

**Exact stdout for the given inputs and limits:**

~~~text
[1,30] block=16 -> count=10, first=[2, 3, 5, 7, 11, 13, 17, 19, 23, 29]
[-10,10] block=4 -> count=4, first=[2, 3, 5, 7]
[14,16] block=16 -> count=0, first=[]
[17,17] block=8 -> count=1, first=[17]
[100,150] block=16 -> count=10, first=[101, 103, 107, 109, 113]
[1000000000000,1000000000100] block=32 -> count=4, first=[1000000000039, 1000000000061, 1000000000063, 1000000000091]
[0,1] block=8 -> count=0, first=[]
[2,2] block=8 -> count=1, first=[2]
[2,100] block=8 -> count=25, first=[2, 3, 5, 7, 11, 13, 17, 19, 23, 29]
Small-range brute checks: PASS (1215 cases)
Invalid range rejected: left must be <= right
Root budget enforced: sqrt(R) exceeds configured base-sieve budget
Invalid window rejected: block size out of bounds
~~~

### Component Breakdown

**`basePrimes`:** generates base primes from `2` to \(\lfloor\sqrt R\rfloor\). The boolean array has size `limit+1`, depending only on **the square root of `R`**, not `R`. The inner marking loop starts from `(long)p*p`.

**`floorSqrt`:** obtains an initial estimate via `Math.sqrt`, then refines it exactly using integer division. Rejects negative inputs; `segmentedSieve` invokes it only after confirming `R≥2`.

**`MAX_BASE_LIMIT`:** an **intentional execution guardrail**. If \(\sqrt R>10^7\), the program errors out rather than trying to sieve an oversized base array. This cap is not a mathematical limitation of the segmented sieve and can be tuned after evaluating resources.

**`blockLow/blockHigh`:** forms a window of at most `blockSize` candidates without exceeding `right`. An array `offset` maps back to `blockLow+offset`.

**`remainder/delta`:** finds the smallest multiple of `p` at least `blockLow` without risking overflow in `blockLow+p-1`.

**`Math.max(square,firstMultiple)`:** preserves `p` itself as prime rather than marking it when `p` falls inside the block.

**`count`:** increments by `1` for every unmarked candidate. The counter is `long`; if only `count` is needed without samples, pass `sampleLimit=0` so nothing is appended to the list.

**`verifySmallRanges`:** does not use a sieve as its oracle; it checks small numbers via trial division up to the square root, verifying full lists across block sizes `1,3,8` for `1,215` configurations. This is crucial because results must be invariant to block size.

## 12. Proof of Correctness of the Segmented Sieve

The proof rests on three invariants.

### Invariant A — Every Marked Number Is Composite

The program only marks `x` when `x` is a multiple of some prime `p≥2` and:

\[
x\ge p^2.
\]

Thus \(x=pq\) with \(q\ge p\ge2\). Hence `x` has two positive factors other than `1` and itself; `x` is **composite**.

Furthermore, blocks begin at \(\max(2,L)\), so `0`, `1`, and negative integers never enter the output.

### Invariant B — Every Composite in `[L,R]` Is Marked

Take any composite `x` in the interval with `x≥2`. By the theorem in Section 3, `x` has a prime factor `p≤√x≤√R`. This prime `p` is guaranteed to be in the base primes list.

When processing the block containing `x`, we iterate over `p`. Because `x` is a composite divisible by `p`, `x` is a multiple of `p`. Moreover, taking `p` as the smallest prime factor of `x` ensures `x≥p²`; the algorithm starts marking at:

\[
\max(p^2,\lceil blockLow/p\rceil p).
\]

This starting value does not exceed `x`, so stepping by `p` hits `x` and marks it. Hence **no composite `x` remains unmarked**.

### Invariant C — Every Candidate Is Examined Exactly Once

Successive blocks are disjoint and cover the entire range from `max(2,L)` to `R`; within each block, array indices map one-to-one onto `blockLow+offset`. Thus every integer `≥2` in the range is inspected once during collection.

From A, B, and C:

- Any unmarked value `≥2` is guaranteed prime.
- Every prime in the range remains unmarked.
- No number is counted twice.

Thus both `count` and the sample list adhere to the contract.

### Why Does Changing `blockSize` Leave the Answer Unchanged?

Every `x` lies in **exactly one block**, regardless of how blocks are partitioned. The base primes remain the set `p≤√R`. The first-multiple formula only shifts where marking starts within a block, **without changing the set of multiples falling inside that block**. Therefore every `x` receives the exact same prime/composite classification.

`blockSize` affects only **performance and batching order**, never the result.

## 13. Time and Space Complexity

Let:

- \(S=\lfloor\sqrt R\rfloor\), with `R≥2`.
- \(U=R-\max(2,L)+1\), the actual number of candidates `≥2` in the range (`U=0` if `R<2`).
- `B` be the window size.
- \(\pi(S)\) be the number of primes at most `S`.
- `K` be the maximum number of sample primes retained.

**Base prime sieving:**

\[
O(S\log\log S)\text{ time},\qquad O(S)\text{ space}.
\]

**Allocating and scanning windows:** total slots across all blocks equal `U`; initializing arrays and scanning survivors take `O(U)`. For each prime `p`, the total multiples crossed out across the whole interval is roughly `U/p`, so marking work is roughly:

\[
O\!\left(U\sum_{p\le S}\frac1p\right)
=O(U\log\log S).
\]

Because the demo code **loops over the base-prime list for each block**, each block incurs overhead inspecting primes before marking multiples. With roughly \(\lceil U/B\rceil\) blocks, we must account for:

\[
O\!\left(\left\lceil\frac UB\right\rceil\pi(S)\right).
\]

A representative bound for this implementation is:

\[
\boxed{
O\!\left(
S\log\log S+
U\log\log S+
\left\lceil\frac UB\right\rceil\pi(S)
\right)
}
\]

for `U>0`, suppressing constant factors and assuming `O(1)` `long` operations.

Space:

\[
\boxed{O(S+B+K).}
\]

This covers the base-sieve array and prime list (bounded by `O(S)`), the single-block marking array `O(B)`, and `K` sample primes. If storing **all** primes in the range, add `O(P)` where `P` is the output count; when counting only, `K=0`.

### Why Can Very Small Blocks Be Slow?

For every block, the program scans base primes up to `sqrt(blockHigh)`, even if the block contains only a few numbers. If `B=1` and `U` is large, per-block prime-iteration overhead dominates. Increasing `B` lowers block count and improves locality, while an overly large `B` hurts RAM/cache.

Practical window sizes typically range from tens of thousands to a few million elements, depending on environment and representation (`boolean[]`, `byte[]`, bitset). This lesson caps `blockSize` at one million for safety; **there is no single universal optimal `B` across all machines**.

### Base-Prime Cost Can Dominate

When `R≈10^{12}` and `U` is only `101`, sieving base primes up to `S=1,000,000` takes far more work than marking 101 candidates. When querying only **a few isolated numbers**, a fast primality test is more appropriate.

The segmented sieve shines when **many contiguous candidates** must be classified or when the **base-prime list can be reused** across many intervals.

## 14. Practical Optimizations for Many Intervals

### Multiple Queries Bounded by a Maximum `R`

Given `Q` intervals \([L_i,R_i]\), compute:

\[
R_{\max}=\max_i R_i.
\]

Generate base primes **once** up to \(\lfloor\sqrt{R_{\max}}\rfloor\), then reuse them across every query. This avoids paying the base-sieve cost `Q` times.

When a block's `blockHigh` is smaller than `Rmax`, skip base primes once `p*p>blockHigh`. The demo omits a caching API for simplicity, though sharing `basePrimes` is straightforward.

### Sieving Odds Only

Aside from `2`, all primes are odd. You can:

1. Handle `2` separately if it lies in the interval.
2. Store and mark only odd candidates.
3. For odd `p`, mark odd multiples using step size \(2p\).

This roughly halves the candidate array and write operations, at the cost of trickier offset formulas. Do not optimize prematurely before verifying the even-and-odd version.

### Using a Bitset Instead of `boolean[]`

`boolean[]` is straightforward, though each element is not guaranteed to occupy a single bit. Bitsets pack flags at one bit per entry, saving RAM and improving cache utilization, at the expense of bit masking and potential CPU overhead. For learning the algorithm, `boolean[]` is a solid starting point.

### Parallelizing Blocks

Blocks can be processed independently once base primes are built. However:

- Each worker needs its own marking array.
- Total `count` must be accumulated in a wide enough integer type.
- To preserve **ascending** prime order, block outputs must be merged in block order.
- Avoid spawning overly tiny blocks/tasks where scheduling overhead outweighs parallelism.

Parallelization is an implementation optimization; it does not alter the marking proof.

## 15. When `R` Exceeds Base-Sieve Capacity

The segmented sieve solves **the `R`-sized array problem**, yet **the `√R`-sized base-prime problem** remains.

If \(R=10^{18}\):

\[
\sqrt R=10^9.
\]

Sieving and storing all base primes up to one billion is heavy and may blow past memory budgets, even if `[R-100,R]` holds just `101` integers.

### Better Choices for Other Regimes

**1. Test individual numbers with Miller–Rabin.** With few candidates and huge values, a fast primality test using **modular exponentiation** fits better. For the **64-bit** range, known Miller–Rabin base sets are provably deterministic across the stated domain, provided you use **the right base set and overflow-safe modular multiplication**.

The catch: when `a,b` approach \(10^{18}\), `a*b` overflows `long` before taking modulo. Never write `(a*b)%mod` and claim Miller–Rabin is exact. Use overflow-safe modular multiplication (e.g., `BigInteger`, controlled double-and-add, or wider-integer techniques).

**2. Multi-level base sieving or external storage.** If a wide interval at huge `R` is unavoidable, optimize base-prime generation and storage using compressed encodings or streaming files. Still, **the `√R` cost remains** in the classical sieve model.

**3. Counting primes up to `N` (\(\pi(N)\)).** If you only need **the count** of primes up to a huge `N`, specialized prime-counting algorithms outperform enumerating primes one by one. That is a different problem from listing primes inside `[L,R]`.

**4. Independent primality checks.** For only a handful of numbers, skip building base primes altogether. Conversely, to classify millions of consecutive numbers, segmented sieve typically wins.

### Avoid Promising "Supports Every `long`"

The Java demo **intentionally rejects** \(\sqrt R>10^7\). This is deliberate behavior, **not a hidden bug with large numbers**. Removing the guard to allocate billions of entries risks running out of memory or timing out.

Production libraries should **specify time/memory budgets**, query counts, maximum widths, and output requirements before choosing a strategy.

## 16. Edge Cases to Test

| Case | Result or handling |
|---|---|
| \([0,1]\) | No primes ⇒ `0` |
| \([-10,10]\) | `[2,3,5,7]`, count `4` |
| \([2,2]\) | Prime `2`, count `1` |
| \([1,2]\) | Only prime `2` |
| \([14,16]\) | No primes |
| \([17,17]\) | Single prime `17` |
| \([4,4]\) | Composite, count `0` |
| \([49,49]\) | Composite `7×7`, count `0`; verifies `7` is in base primes |
| \([10,30]\) | `11,13,17,19,23,29` ⇒ `6` |
| \([1,30]\) | `10` primes |
| \([100,150]\) | `10` primes |
| \([10^{12},10^{12}+100]\) | `4` primes, listed in Section 9 |
| `L>R` | Throws error, never swaps |
| `R<2` | Returns count `0` |
| `blockSize=1` | Valid though slower |
| `blockSize<=0` | Throws error |
| `sampleLimit=0` | Still counts, stores no samples |
| `sampleLimit<0` | Throws error |
| \(\sqrt R\) exceeds configured budget | Throws error, never allocates |
| Range with `R` near `Long.MAX` | Needs a different algorithm/budget in this demo |
| Multiple blocks, prime right on boundary | Each number must be inspected once |

### Prime Squares and Square-Root Off-by-One Errors

For `49=7*7`, if base primes only go up to `6`, `p=7` is missing to cross out `49`. Using \(\lfloor\sqrt{49}\rfloor=7\) and **checking `p²<=blockHigh`** handles it accurately.

If `Math.sqrt` rounding underestimates `root` by `1` on a large square, a composite can slip through as a false prime. Hence `floorSqrt` refines the `double` estimate via exact integer division.

### Block Bounds and Array Lengths

Suppose `blockLow=18, blockHigh=33`. The array holds:

\[
33-18+1=16
\]

elements, indexed `0` to `15`. `18` sits at index `0`, `33` at index `15`. Allocating `new boolean[high-low]` drops the right endpoint of the **closed** interval.

If the next block starts at `blockHigh` instead of `blockHigh+1`, boundary numbers are counted twice. If it starts at `blockHigh+2`, one number is skipped. Test with `blockSize` `1,2,3` to catch these bugs.

## 17. Common Pitfalls

1. **Sieving all the way from `0` to `R`** when `R` is in the trillions, exhausting RAM.
2. **Using all numbers up to `R`** as base primes, when only primes up to \(\sqrt R\) are needed.
3. **Using \(\sqrt L\) instead of \(\sqrt R\)**, missing prime factors of composites near `R`.
4. **Skipping `max` with `p²`**, accidentally crossing out the prime `p` itself.
5. **Starting at `p²` and stepping up to `L`**, making runtime heavily dependent on `L`.
6. **Computing `ceilDiv` as `(L+p-1)/p` in `long` without overflow checks**.
7. **Computing `long square=p*p` when `p` is `int`**, overflowing in `int` multiplication.
8. **Computing `blockHigh` with an overflowing addition** before calling `Math.min`.
9. **Advancing `x+=p` near `Long.MAX_VALUE`** without guarding against overflow.
10. **Confusing closed `[L,R]` with half-open `[L,R)`**, missing `R` or overcounting.
11. **Indexing with `offset=x` instead of `offset=x-blockLow`**, causing out-of-bounds access.
12. **Not excluding `0` and `1`**, returning non-primes.
13. **Forgetting negative integers are not prime**, misinitializing when `L` is negative.
14. **Re-sieving base primes in every block**, wasting massive time.
15. **Generating base primes only up to `sqrt(blockLow)`**, missing factors of composites at the end of the block.
16. **Resetting total `count` on each block**, keeping only the last block's count.
17. **Using too narrow a counter type for `count`**, risking `int` overflow on huge intervals.
18. **Storing every prime when only the count is needed**, creating memory pressure.
19. **Choosing tiny blocks** while ignoring per-block base-prime iteration overhead.
20. **Assuming segmented sieve is fast for every `long` `R`**, ignoring the cost of base primes up to `sqrt(R)`.
21. **Casting `Math.sqrt(double)` directly to `int`**, risking off-by-one square roots or `int` overflow.
22. **Omitting `p²<=blockHigh`** while marking with flawed bounds.
23. **Confusing "sieving primes in a range" with "counting primes `≤R`,"** leading to suboptimal algorithm choice.
24. **Not resetting the `composite` array between blocks**, letting old marks erase primes in the new block.
25. **Reporting `sample.size()` instead of `count`**, when the sample is capped at `K`.
26. **Mishandling a final block shorter than `B`**, reading or counting past `R`.
27. **Skipping comparison against a trial-division oracle on small ranges**, leaving off-by-one bugs hidden.
28. **Skipping `blockSize=1` and boundary-prime tests**, missing boundary skips or double counts.
29. **Assuming parallel block outputs stay sorted**, when collecting futures in completion order scrambles them.
30. **Implementing 64-bit Miller–Rabin with ordinary `long` multiplication before modulo**, failing due to overflow.

## 18. Independent Testing and QA Strategy

A segmented sieve has many index transformations and boundary conditions, so checking a single example like `[10,30]` is insufficient. A strong strategy **cross-checks against a direct trial-division oracle** on small values.

### Sieve-Free Oracle

~~~text
isPrimeByTrial(x):
    if x < 2:
        return false
    for d from 2 while d <= x/d:
        if x % d == 0:
            return false
    return true
~~~

Using `d<=x/d` avoids computing `d*d` for large `d`, and is intended only as a small-input oracle. For `x≈10^{12}`, naive trial division up to one million is slow; use stronger checks when validating large examples.

### Properties to Test

1. `sieve(L,R)` returns only values **within `[L,R]`**.
2. Every returned value is **`≥2`**.
3. The returned list is **strictly increasing**, with no duplicates across blocks.
4. For small intervals, the full list matches the trial-division oracle.
5. `count` matches the oracle count, **even when `sampleLimit=0`**.
6. If `sampleLimit>=count`, the sample contains **every** prime in the interval.
7. With a smaller `sampleLimit`, the sample equals **the first `K` primes of the oracle list**, while `count` remains the true total.
8. Varying `blockSize=1,2,3,7,16,...` does not change primes or `count`.
9. Merging results of `[L,M]` and `[M+1,R]` yields the same count as `[L,R]`.
10. Test boundaries \(R=p^2\), especially `4,9,25,49,121`.
11. Test `L<2`, `R<2`, `L=R`, `L>R`.
12. Test an interval with **huge numeric endpoints** yet **narrow width**.
13. Test exceeding the `sqrt(R)` budget: the program must **reject cleanly** rather than trying to allocate.
14. Test `blockSize=0` or out-of-bounds: must throw an error.
15. Test `firstMultiple` landing right on a block's start or end.
16. Test `p*p` before and after a block start to verify `p` itself is never crossed out.
17. Test spanning multiple blocks without re-sieving base primes.
18. Test when `count` exceeds `sampleLimit`, ensuring the two are never confused.

### Reference Outputs

| Interval `[L,R]` | Primes or count |
|---|---|
| `[0,1]` | 0 primes |
| `[-10,10]` | `2,3,5,7` |
| `[2,2]` | `2` |
| `[4,4]` | 0 primes |
| `[14,16]` | 0 primes |
| `[17,17]` | `17` |
| `[1,30]` | `2,3,5,7,11,13,17,19,23,29` |
| `[100,150]` | `101,103,107,109,113,127,131,137,139,149` |
| `[1000000000000,1000000000100]` | `1000000000039,1000000000061,1000000000063,1000000000091` |

In the Java demo, `verifySmallRanges` checks small intervals with `left` from `-4` to `40`, `right` from `left` to `left+8`, and `blockSize` in `{1,3,8}`. Total:

\[
45\cdot9\cdot3=\boxed{1215\text{ configurations}}.
\]

Each result is verified against the prime list produced by direct trial division, providing **independent verification** of the sieve marking logic.

## 19. Self-Study Questions and Exercises

**Exercise 1 — Range endpoints.** How many primes are in `[10,30]`?

*Answer:* **6**: `11,13,17,19,23,29`.

**Exercise 2 — Below 2.** Which primes are in `[-10,10]`?

*Answer:* **`2,3,5,7`**; `0,1`, and negatives are not prime.

**Exercise 3 — Base primes.** For `R=10,000`, up to what bound must base primes be sieved?

*Answer:* \(\lfloor\sqrt{10000}\rfloor=100\).

**Exercise 4 — Smallest prime.** For `[L,R]=[2,10]` and `p=2`, what is the first multiple to cross out?

*Answer:* **`4`**, not `2`, because `2` itself is prime.

**Exercise 5 — Squares.** For `[10,30]`, `p=5`, why start marking at `25`?

*Answer:* The first multiple of `5` `≥10` is `10`, but `p²=25`; use `max(25,10)=25`.

**Exercise 6 — First block multiple.** For `blockLow=28` and `p=3`, what is the first multiple not less than `blockLow`?

*Answer:* **`30`**, because `28%3=1`, `delta=3−1=2`, so `firstMultiple=28+2=30`.

**Exercise 7 — Final block.** How is `[2,40]` split using `blockSize=16`?

*Answer:* **`[2,17], [18,33], [34,40]`**.

**Exercise 8 — Mapping.** If `blockLow=1000`, at what index in `boolean[]` is `1017` stored?

*Answer:* **`17`**, equal to `1017−1000`.

**Exercise 9 — Empty prime interval.** Are there any primes in `[14,16]`?

*Answer:* **No**, `count=0`.

**Exercise 10 — Single element.** How many primes are in `[17,17]`?

*Answer:* **`1`**.

**Exercise 11 — Perfect square.** Why is prime `7` needed to sieve `[49,49]` accurately?

*Answer:* `49=7²`; without `7`, `49` would be falsely reported prime.

**Exercise 12 — Square overflow.** Why avoid `long square=p*p` when `p` is `int`?

*Answer:* Multiplication happens in **`int` before assignment**, so it can overflow; use `(long)p*p`.

**Exercise 13 — Huge `R`.** Can we use `new boolean[(int)(R+1)]` when `R=10^{12}`?

*Answer:* No; an array of size `R` is far too large, and casting to `int` overflows.

**Exercise 14 — Count vs. sample.** `K=5`, while the range has `100` primes. What does `count` return?

*Answer:* **`100`**, while `firstPrimes` contains only the first `5` primes.

**Exercise 15 — Reusing base primes.** Should base primes be re-sieved for every block?

*Answer:* **No.** Reuse the base primes already sieved up to \(\sqrt R\).

**Exercise 16 — Space bound.** With `S=floor(√R)`, window `B`, and sample `K`, what is the auxiliary space?

*Answer:* **`O(S+B+K)`** for the version retaining base primes and samples.

**Exercise 17 — When is Miller–Rabin better?** If only testing 10 numbers near \(10^{18}\), what should you consider?

*Answer:* A well-designed 64-bit primality test such as **Miller–Rabin**, since sieving all base primes up to \(10^9\) is too expensive.

**Exercise 18 — `Long.MAX`.** Why is `(L+p-1)/p` prone to overflow?

*Answer:* `L+p-1` can exceed `Long.MAX_VALUE` before division occurs.

**Exercise 19 — Splitting into blocks.** Does splitting a range into multiple blocks alter the set of primes found?

*Answer:* **No**. Every number appears in exactly one block and is marked by the exact same base primes.

**Exercise 20 — `sqrt` limit.** When \(\sqrt R>MAX_BASE_LIMIT\), what does the Java demo do?

*Answer:* It throws `IllegalArgumentException` explaining the base-sieve budget limit, **never** attempting to run or returning an incomplete prime list.

**Exercise 21 — Main difference.** What is the primary difference between the standard Sieve of Eratosthenes and the segmented sieve?

*Answer:* The standard sieve maintains an `N`-sized array, whereas the segmented sieve builds base primes up to `√R` and uses **local arrays over blocks of `[L,R]`**.

**Exercise 22 — Counting only.** If only counting primes in `[L,R]`, do you need to store all primes in a `List`?

*Answer:* **No**. Simply increment `count` for each unmarked slot, reducing output memory.

**Summary:** The **segmented sieve** finds primes in the closed interval **`[L,R]`** by sieving **base primes up to \(\lfloor\sqrt R\rfloor\)** and marking composites solely inside **windows** of the interval. For prime `p` and block \([A,B]\) (`A≥2`), the first multiple to mark is **\(\max(p^2,\lceil A/p\rceil p)\)**; starting earlier can erase `p` itself, while starting later misses composites. Map locally with `x-blockLow`, compute bounds overflow-safely with `long`, exclude values `<2`, build base primes once, and count without storing all primes. Windowed space is **`O(√R+B+K)`** instead of `O(R)`, though **the `√R` base-prime cost still remains**: for huge `R` and narrow intervals, a 64-bit primality test like Miller–Rabin may be more suitable.
