# Sieve of Eratosthenes and Marking Multiples

## 1. Problem and Core Idea

Given a nonnegative integer **`n`**, determine **all prime numbers in `[0, n]`**, or build a table to quickly answer: is `x` (`0 ≤ x ≤ n`) prime?

A **prime number** is an integer **greater than 1** with exactly two positive divisors: `1` and itself. Examples are `2, 3, 5, 7, 11`. A **composite number** is an integer greater than `1` with more than two positive divisors, such as `4=2×2`, `6=2×3`, `9=3×3`. **The numbers `0` and `1` are neither prime nor composite.**

The Sieve of Eratosthenes does not test each number independently via trial division. It maintains a boolean table and repeatedly **marks multiples of each prime** to eliminate composites.

~~~text
Suppose n = 30:

2  3  4  5  6  7  8  9  10 11 12 13 14 15 16
17 18 19 20 21 22 23 24 25 26 27 28 29 30

After sieving:
2  3  5  7  11 13 17 19 23 29
~~~

A single boolean table suffices:

~~~text
isPrime[x] = true  if x is prime
isPrime[x] = false if x is not prime
~~~

The sieve requires roughly **`O(n log log n)` preprocessing time** and **`O(n)` space**. Afterward, querying `isPrime[x]` within the sieved range takes `O(1)` time. This is an efficient choice when answering many primality queries or listing all primes up to a limit that fits in RAM.

### Conventions to Establish

- **The bound `n` is inclusive:** sieving up to `n` includes `x=n`.
- **The array has `n+1` elements:** indices from `0` to `n`.
- **`0` and `1` must always be `false`.**
- **`2` is the first prime** and the only even prime.
- If `n=0` or `n=1`, the prime list is empty.
- If `n` is negative, the API in this lesson treats it as invalid input and throws `IllegalArgumentException`.
- Both time and memory scale with `n`; never run the standard sieve up to an `n` far larger than available memory.

## 2. How Marking Multiples Works

Start by assuming **every `x≥2` is prime**, then progressively cross out numbers having small prime factors.

First pick `p=2`, the smallest prime. Its multiples strictly greater than itself are:

~~~text
4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30
~~~

All of these are composite because they are divisible by `2` and greater than `2`. **Do not mark `2` itself as composite.**

Next, the smallest unmarked number is `p=3`. Multiples of `3` from `9` to `30`:

~~~text
9, 12, 15, 18, 21, 24, 27, 30
~~~

Of these, `12, 18, 24, 30` were already marked during `p=2`. The numbers **newly switched from unmarked to composite** are:

~~~text
9, 15, 21, 27
~~~

Next, `p=4` is already marked, so **skip `4` as a sieve base**. For `p=5`, mark multiples starting at `25`:

~~~text
25, 30
~~~

Only **`25`** is newly marked; `30` was eliminated earlier.

We have processed all prime bases not exceeding `√30` (about `5.47`), so we stop. The indices `≥2` still `true` are:

~~~text
[2, 3, 5, 7, 11, 13, 17, 19, 23, 29]
~~~

### Trace Table for `n=30`

| Base `p` | Start at `p²` | Multiples actually visited | Newly marked | New count |
| ---: | ---: | --- | --- | ---: |
| 2 | 4 | 4,6,8,…,30 | 4,6,8,10,12,14,16,18,20,22,24,26,28,30 | 14 |
| 3 | 9 | 9,12,15,18,21,24,27,30 | 9,15,21,27 | 4 |
| 5 | 25 | 25,30 | 25 | 1 |

In total there are **24 multiple visits** (`14+8+2`), yet only **19 distinct composites** newly marked (`14+4+1`). Among the 29 numbers from `2` to `30`, there are `10` primes and `19` composites, matching the output.

Distinguishing **multiple visits** from **first-time composite marks** is important when reading traces or analyzing running time. A composite number is visited multiple times if it has multiple distinct prime factors.

## 3. Why Start at `p²` Instead of `2p`?

When processing a prime base `p`, you could mark `2p,3p,4p,…`, but that repeats work already done.

Consider a multiple **`k·p`** with `2 ≤ k < p`:

- `k` has some prime factor `q ≤ k < p`.
- Therefore `k·p` is also divisible by `q`.
- When the sieve loop processed the smaller prime base `q`, `k·p` was already marked.

Hence **every multiple `p·k` with `2≤k<p` has already been eliminated**. The smallest multiple that might still be unmarked is **`p²`**.

Example:

~~~text
p = 5

2p = 10  already marked by 2
3p = 15  already marked by 3
4p = 20  already marked by 2
5p = 25  start here
6p = 30  already marked by 2, though revisited
~~~

Starting at `p²` **does not mean every multiple from `p²` onward is newly marked**. For example, `30` was marked earlier, yet the `p=5` loop still visits `30`; setting `isPrime[30]=false` again is harmless.

### Why Still Step by `p`?

The numbers to cross out are **multiples** of `p`. After `p²`, the next multiples are `p²+p, p²+2p, …`; thus the step size is strictly `p`.

~~~text
multiple = p*p
while multiple <= n:
    isPrime[multiple] = false
    multiple += p
~~~

Starting at `p²` and stepping by `1` would mark numbers **not divisible by `p`**, which is wrong. Starting at `p` and stepping by `p` would mark the prime `p` itself, also wrong.

## 4. Why Process Only `p ≤ √n`?

Any composite `x>1` can be written `x=a·b` with `1<a≤b`. Then:

~~~text
a*a <= a*b = x
=> a <= sqrt(x)
~~~

At least one factor of `x` does not exceed `√x`. That factor has a **prime divisor `q`**, so:

~~~text
q <= sqrt(x) <= sqrt(n)
~~~

Thus every composite `x≤n` has a prime factor `p≤√n`. When processing `p`, `x` is a multiple of `p` and was either marked earlier or will be marked in `p`'s multiple loop.

**There is no need to process bases `p>√n`.** Attempting to start at `p²` gives `p²>n`, leaving no multiples inside the sieve range.

### Avoiding `Math.sqrt` Inside the Loop

A safe Java pattern for nonnegative `n` is:

~~~java
for (int p = 2; p <= n / p; p++) {
    if (!isPrime[p]) {
        continue;
    }
    // Mark multiples from p*p.
}
~~~

The condition `p <= n/p` is equivalent to `p²≤n` for `p>0`, without **multiplying `p*p` in `int`**, preventing overflow on the boundary check.

Boundary examples:

- `n=24`: `p=5` is skipped since `25>24`.
- `n=25`: `p=5` runs and marks `25`.
- `n=49`: `p=7` runs and marks `49`.
- `n=50`: `p=7` still runs, marking only `49` within `50`.
- `n=2` or `n=3`: no base `p≥2` has `p²≤n`; both `2` and `3` remain `true`.

Writing `p < sqrt(n)` instead of `p <= sqrt(n)` with careless floating-point arithmetic can miss **squares of primes** right on the boundary.

## 5. Standard Sieve of Eratosthenes Pseudocode

~~~text
sieve(n):
    require n >= 0

    isPrime[0..n] = true
    isPrime[0] = false
    if n >= 1:
        isPrime[1] = false

    for p = 2 while p*p <= n:
        if isPrime[p] == false:
            continue

        for multiple = p*p; multiple <= n; multiple += p:
            isPrime[multiple] = false

    return isPrime
~~~

In real code, use `p <= n/p` and `long` for `multiple` to prevent overflow.

### Base-Loop Invariant

Before inspecting `p`, all composite numbers in the range having **a prime factor smaller than `p`** have already been marked. Since no prime is ever marked by mistake, if `isPrime[p]` is still `true`, then `p` is prime and valid as a marking base.

If `p` is already `false`, it is composite, and its multiples already have a smaller prime factor; there is no need to process `p`.

### Two Array Naming Conventions

Some texts use `isComposite[x]`, initialized to `false` and set to `true` for multiples, whereas this lesson uses `isPrime[x]`, initialized to `true` for `x≥2` and set to `false` for multiples.

Either convention is fine, provided you **stay consistent**:

~~~text
isPrime[x]     true = prime
isComposite[x] true = composite
~~~

Never return a composite array directly as a prime array. Both conventions must handle `0` and `1` explicitly.

## 6. Java 17: Complete Runnable Implementation

The code below includes:

- `sieve(n)`: builds `boolean[] isPrime` for **`[0,n]`**.
- `primesUpTo(n)`: lists primes in ascending order.
- `countPrimesUpTo(n)`: counts primes at most `n`.
- `prefixPrimeCounts(...)`: precomputes prime counts in `[0,x]` for range queries.
- `sieveWithTrace(30)`: prints multiples **newly marked for the first time** in each pass `p`.
- `isPrimeTrialDivision(x)`: independent oracle for verification.
- `verifySmallLimits(200)`: verifies every pair `(n,x)` with `0≤n≤200` and `0≤x≤n`, totaling **20,301 pairs**.

**Save the following block as `EratosthenesMultiplesDemo.java`:**

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class EratosthenesMultiplesDemo {

    // All indices 0..limit are included.
    public static boolean[] sieve(int limit) {
        return sieveInternal(limit, false);
    }

    // Trace marks only values becoming composite for the first time.
    private static boolean[] sieveInternal(
            int limit, boolean trace) {

        if (limit < 0) {
            throw new IllegalArgumentException(
                    "limit must be >= 0");
        }
        // Creating an array of limit+1 would overflow int here.
        if (limit == Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "limit too large for an array");
        }

        boolean[] isPrime = new boolean[limit + 1];
        Arrays.fill(isPrime, true);

        isPrime[0] = false;
        if (limit >= 1) {
            isPrime[1] = false;
        }

        // p <= limit/p avoids overflow of p*p in the condition.
        for (int p = 2; p <= limit / p; p++) {
            if (!isPrime[p]) {
                continue;
            }

            List<Integer> newlyMarked =
                    trace ? new ArrayList<>() : null;

            // Use long so multiple += p cannot overflow int.
            for (long multiple = (long) p * p;
                    multiple <= limit; multiple += p) {

                int m = (int) multiple;
                if (trace && isPrime[m]) {
                    newlyMarked.add(m);
                }
                isPrime[m] = false;
            }

            if (trace) {
                System.out.println(
                        "base p=" + p
                        + ", first=" + ((long) p * p)
                        + ", newlyMarked=" + newlyMarked);
            }
        }

        return isPrime;
    }

    public static List<Integer> primesUpTo(int limit) {
        boolean[] flags = sieve(limit);
        List<Integer> result = new ArrayList<>();

        for (int value = 2; value < flags.length; value++) {
            if (flags[value]) {
                result.add(value);
            }
        }

        return List.copyOf(result);
    }

    public static int countPrimesUpTo(int limit) {
        boolean[] flags = sieve(limit);
        int count = 0;
        for (int value = 2; value < flags.length; value++) {
            if (flags[value]) {
                count++;
            }
        }
        return count;
    }

    // prefix[x] = number of primes in [0,x].
    public static int[] prefixPrimeCounts(boolean[] isPrime) {
        int[] prefix = new int[isPrime.length];
        int count = 0;

        for (int x = 0; x < isPrime.length; x++) {
            if (isPrime[x]) {
                count++;
            }
            prefix[x] = count;
        }

        return prefix;
    }

    // Independent O(sqrt(x)) primality oracle.
    private static boolean isPrimeTrialDivision(int x) {
        if (x < 2) {
            return false;
        }
        for (int divisor = 2; divisor <= x / divisor;
                divisor++) {
            if (x % divisor == 0) {
                return false;
            }
        }
        return true;
    }

    // Validate every (limit,x) with limit in 0..200 and x in 0..limit.
    private static int verifySmallLimits(int maxLimit) {
        int checked = 0;

        for (int limit = 0; limit <= maxLimit; limit++) {
            boolean[] flags = sieve(limit);

            for (int x = 0; x <= limit; x++) {
                boolean expected = isPrimeTrialDivision(x);
                if (flags[x] != expected) {
                    throw new AssertionError(
                            "Mismatch limit=" + limit
                            + ", x=" + x);
                }
                checked++;
            }
        }

        return checked;
    }

    public static void main(String[] args) {
        for (int n : new int[] {0, 1, 2, 10, 30}) {
            System.out.println(
                    "primes <= " + n + " = " + primesUpTo(n));
        }

        System.out.println(
                "count <= 100 = " + countPrimesUpTo(100));
        System.out.println(
                "count <= 1000 = " + countPrimesUpTo(1000));

        boolean[] table = sieve(100);
        System.out.println(
                "97 is prime = " + table[97]);
        System.out.println(
                "1 is prime = " + table[1]);

        int[] prefix = prefixPrimeCounts(sieve(30));
        System.out.println(
                "primes in [10,30] = "
                + (prefix[30] - prefix[9]));

        System.out.println("marking <= 30:");
        sieveInternal(30, true);

        System.out.println(
                "oracle (n,x) pairs = " + verifySmallLimits(200));

        try {
            sieve(-1);
        } catch (IllegalArgumentException e) {
            System.out.println("negative limit: "
                    + e.getMessage());
        }
    }
}
~~~

**Compile and run commands** (JDK 17 or later):

~~~bash
javac EratosthenesMultiplesDemo.java
java EratosthenesMultiplesDemo
~~~

**Exact program stdout:**

~~~text
primes <= 0 = []
primes <= 1 = []
primes <= 2 = [2]
primes <= 10 = [2, 3, 5, 7]
primes <= 30 = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29]
count <= 100 = 25
count <= 1000 = 168
97 is prime = true
1 is prime = false
primes in [10,30] = 6
marking <= 30:
base p=2, first=4, newlyMarked=[4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30]
base p=3, first=9, newlyMarked=[9, 15, 21, 27]
base p=5, first=25, newlyMarked=[25]
oracle (n,x) pairs = 20301
negative limit: limit must be >= 0
~~~

### Why Is This Program Self-Contained?

- Both the filename and `public class` name are `EratosthenesMultiplesDemo`.
- Uses only `Arrays`, `ArrayList`, and `List` from the JDK.
- Requires no console input or external files.
- `isPrime[0]` is always `false`; `isPrime[1]` is accessed only when array length is at least `2`.
- Never marks the base `p` itself; the multiple loop starts at `p²`.
- `p <= limit / p` avoids overflow in the loop condition.
- `multiple` is a `long` so neither `p²` nor incrementing multiples overflows `int`.
- `sieveInternal(30,true)` prints **only newly marked elements**, even though composites like `12,18,24,30` are visited again.
- `verifySmallLimits(200)` uses independent trial division, catching any bug in the sieve logic.

### Storage Limits

`limit + 1` must still be a valid array length and fit in physical RAM. The code explicitly rejects `Integer.MAX_VALUE` because adding `1` overflows `int`. Even for a smaller large `n`, the JVM can throw `OutOfMemoryError`; an overflow guard is **not a guarantee that RAM is sufficient**.

The `List<Integer>` output also consumes memory for every listed prime. If you only need the **count**, use `countPrimesUpTo`; if answering many primality queries, keep the sieved `boolean[]` rather than re-running the sieve each time.

## 7. Proof of Correctness

To prove the sieve correct, we must establish two claims: **no prime is ever falsely marked**, and **every composite in `[2,n]` is marked**.

### Claim 1: Every Marked Number Is Composite

A marking occurs at `multiple = p*p + t*p = p*(p+t)` where `p≥2` and `t≥0`. Both factors are `≥2`, so `multiple` is composite. Hence the algorithm never marks a prime number.

This remains true even if a composite is marked multiple times. Setting `false` repeatedly does not affect correctness.

### Claim 2: Every Composite Is Marked

Let `x≤n` be composite. Let `p` be the **smallest prime factor** of `x`. Then `p≤√x≤√n`: if `p>√x`, then `x/p<√x`, contradicting `p` being the smallest prime factor because `x/p>1` would have a prime factor smaller than `p`.

Since `x` is divisible by `p`, write `x=p·k`. Because `p` is the smallest prime factor, we must have `k≥p`; otherwise `k>1` would have a prime factor smaller than `p`. Thus `x≥p²`.

When the outer loop reaches `p`, `isPrime[p]` is still `true` by Claim 1. The multiple loop starts at `p²` and steps by `p`, so it hits `x` and marks it `false`.

**Conclusion:** after all `p≤√n` are processed, precisely the primes from `2` to `n` remain `true`.

### Claim 3: The Stopping Condition Is Sufficient

Every composite has a prime factor `p≤√n`, as just proved. Thus we never need to process bases `p>√n`. Stopping at `p<=n/p` misses no composite.

### Consequence for `0` and `1`

The proof above applies to integers `≥2`. `0` and `1` are explicitly set to `false` before the outer loop, matching the definition of prime numbers.

## 8. Complexity Analysis

### Initialization Cost

Allocating `boolean[n+1]` and calling `Arrays.fill(...,true)` takes **`O(n)`** time and **`O(n)`** space for the flags. Setting `0,1` to `false` is `O(1)`.

### Marking Cost

Only prime `p` not exceeding `√n` enter the inner loop. For each `p`, the number of multiple visits is at most roughly `n/p`. Total visits are bounded by:

~~~text
sum over primes p <= sqrt(n) of O(n/p)

= O(n * sum over primes p<=sqrt(n) of 1/p)
~~~

By the classical theorem on the sum of reciprocals of primes, that sum grows like **`log log n`**, so total sieving time is **`O(n log log n)`**.

Without invoking that number-theoretic result, a weaker elementary bound sums over **all integers** `p≥2` instead of only primes:

~~~text
O(n * sum_{p=2}^{sqrt(n)} 1/p)
= O(n log n)
~~~

The `O(n log n)` bound is valid but looser than `O(n log log n)`. Never mistake standard Eratosthenes for `O(n²)` simply because it has two nested loops.

### Output Extraction Cost

- Returning the boolean table: `O(n)` space and `O(n log log n)` preprocessing time.
- Collecting all primes: `O(n)` table scan, storing `π(n)` primes in `O(π(n))` output space.
- Counting primes: `O(n)` table scan using `O(1)` extra variables.
- Building `prefixCount`: `O(n)` time and `O(n)` extra space; each range-count query afterward is `O(1)`.
- Querying `isPrime[x]`: `O(1)` if `0≤x≤n` and the table is already built.

If you re-run the sieve from scratch for **each query**, total cost multiplies by the query count. For multiple queries, build the table **once** and reuse it.

### Multiple Visits Do Not Equal Composite Count

For `n=30`, there are `19` composites yet `24` multiple visits. The difference comes from numbers with multiple prime factors, such as `30` being visited under `p=2,3,5`. That is why time complexity must count **every visit**, not just first-time marks.

## 9. Memory Optimization via Odd-Only Sieving

Except for `2`, every prime is **odd**. Thus we can halve the number of flags by storing only odd integers `≥3`.

One indexing scheme:

~~~text
index = (oddValue - 3) / 2
oddValue = 2*index + 3

index 0 -> 3
index 1 -> 5
index 2 -> 7
index 3 -> 9
index 4 -> 11
...
~~~

Setting `isCompositeOdd[index] = true` indicates that the corresponding odd integer is marked composite.

Odd-only sieve loop:

~~~text
for odd prime p = 3 while p*p <= n:
    if p is already marked composite:
        continue

    for multiple = p*p; multiple <= n; multiple += 2*p:
        mark multiple as composite
~~~

**The step size is `2p`**, not `p`, because starting from odd `p²`, `p²+p` is even and already known composite; we only need to mark subsequent **odd multiples**.

### Example `p=3`

~~~text
3*3 = 9
3*5 = 15
3*7 = 21
3*9 = 27

Step size 2*p = 6
~~~

Even multiples `12,18,24,30` are never stored. `2` is handled separately as prime when `n≥2`.

### Pros and Trade-offs

Odd-only still runs in about `O(n log log n)` time, using roughly **`n/2` flags** and fewer writes. In exchange:

- You must map between integers and array indices.
- `2` must be handled separately.
- Boundary cases `n=0,1,2` and even/odd limits require extra care.
- Space still scales linearly with `n`; unsuitable when `n` is huge.
- `long` is still needed for `p²` and multiples near `int` overflow.

Start with the full-integer version for learning and verification, then apply odd-only optimization when profiling shows it is needed.

## 10. `BitSet`: `n` Bits vs. `n` Booleans

A Java `boolean[]` stores one element per number from `0` to `n`. On typical JVMs, each `boolean` element occupies roughly one byte, though the Java specification does not mandate exact physical size, plus array object overhead.

When memory matters, Java's `BitSet` packs flags into bits, greatly shrinking footprint compared to `boolean[]`:

~~~java
import java.util.BitSet;

BitSet composite = new BitSet(n + 1);
// composite.get(x) = true means x has been marked composite.
~~~

However, choosing `BitSet` changes only **flag storage**, not the sieve mathematics:

- `0,1` must still be handled explicitly.
- Only prime bases up to `√n` are needed.
- Still start marking at `p²` and step by `p` (or `2p` for odd-only).
- When using `BitSet`, document whether `true` means **composite** or **prime** to prevent inversion bugs.

`BitSet` carries method-call and bit-manipulation overhead; actual speed depends on the JVM, `n`, and access patterns. Never assume it is faster in every scenario just because it uses less RAM.

## 11. Segmented Sieve When `[0,n]` Is Too Large

The basic Sieve of Eratosthenes requires an array of length `n+1`. If you only want primes inside an interval **`[L,R]`** where `R` is very large yet width `R−L+1` is moderate, use a **segmented sieve**:

1. Sieve base primes `p≤√R` using the regular sieve.
2. Allocate a table for **only the segment `[L,R]`**.
3. For each `p`, mark multiples of `p` falling in the segment.
4. Exclude values smaller than `2` explicitly.
5. Remaining unmarked positions are primes in the segment.

For a base `p`, the first multiple to mark in the segment is:

~~~text
first = max(p*p, ceil(L/p)*p)
~~~

**Why take `max` with `p²`:** if `L` is less than `p²`, the first multiple in `[L,R]` could be `p` itself, and marking it would erase the prime `p`.

**Why `ceil(L/p)`:** jump straight to multiples inside `[L,R]`, instead of walking from `0` or `p²` when the segment is far away.

Example `[100,120]`, base `p=2`:

~~~text
first = max(4, 100) = 100
mark 100, 102, 104, ..., 120
~~~

For `p=3`:

~~~text
first = max(9, 102) = 102
mark 102, 105, 108, 111, 114, 117, 120
~~~

`ceil(L/p)*p` must be computed in a wide enough integer type with overflow checks, especially when `L` or `R` approaches `long` limits. For `L≥0`, compute quotient and remainder, incrementing the quotient if the remainder is nonzero, while still guarding the subsequent multiplication against overflow.

### Complexity

Let `B=R−L+1` be the segment width. Standard analysis: base sieving up to `√R` takes roughly `O(√R log log R)` time and `O(√R)` space; marking the segment takes roughly `O(B log log R)` operations across the bases, using `O(B)` segment space. Across consecutive segments, the base primes can be reused.

The segmented sieve **extends the multiple-marking principle**; it is not calling the regular sieve up to `R` and slicing the array. When `R` is huge, `√R` calculation and multiple boundaries must also guard against overflow.

## 12. Prime Sieve vs. Smallest Prime Factor (SPF) Sieve

`isPrime[]` answers: **is `x` prime?** It does not directly provide the prime factors of `x`.

If you need prime factorization for many numbers, preprocess an array:

~~~text
spf[x] = smallest prime factor of x
~~~

Examples:

~~~text
spf[12] = 2
spf[15] = 3
spf[49] = 7
~~~

You can build SPF using a sieve variant and factorize `x` in a loop:

~~~text
while x > 1:
    p = spf[x]
    output p
    x = x / p
~~~

SPF and Eratosthenes are related yet **store different data**. `boolean[] isPrime` keeps one flag for primality, whereas SPF stores a factor value. If you only need primality queries, the boolean sieve is simpler and generally leaner.

There is also a **linear sieve** designed to assign each composite its smallest prime factor via a different mechanism in `O(n)` time and `O(n)` space. That is a distinct algorithm; never call Eratosthenes' multiple-marking loop a "linear sieve" merely because it has two loops.

## 13. Choosing the Right Tool

| Requirement | Suitable approach | Notes |
| --- | --- | --- |
| List all primes `≤n`, `n` fits in RAM | Sieve of Eratosthenes | `O(n log log n)`, `O(n)` space |
| Hundreds of thousands of `isPrime(x)` queries (`x≤n`) | Preprocess `isPrime[]` once | `O(1)` per query |
| Thousands of prime-count queries on `[L,R]` (`R≤n`) | Sieve + prefix counts | `O(1)` per query after `O(n)` preprocessing |
| Check a single small/medium `x` | Trial division up to `√x` | No large array needed |
| Find primes in `[L,R]`, huge `R`, short range | Segmented sieve | Uses base primes up to `√R` |
| Factorize many integers `≤n` | SPF sieve | Stores smallest prime factor |
| Moderate `n`, tight memory | Odd-only or `BitSet` | Shrinks flag storage |
| Test a single huge 64-bit integer | Dedicated primality test like Miller–Rabin | Do not allocate an array up to `x` |

Each method has its scope. The sieve does not replace dedicated 64-bit primality tests; conversely, single-number trial division is inefficient for listing millions of primes.

## 14. Common Pitfalls When Marking Multiples

| Bug | Consequence | Fix |
| --- | --- | --- |
| Setting `isPrime[1]=true` | `1` falsely reported prime | Set `0,1` to `false` |
| Ignoring `n=0` | Index `1` out of bounds | Check `n>=1` before setting `1` |
| Starting multiple loop at `p` | Marks prime `p` composite | Start at `p²` |
| Calling `2p` start "incorrect" instead of suboptimal | Confuses correctness with performance | `2p` works if skipping `p`; `p²` is better |
| Incrementing multiple by `1` | Marks numbers not divisible by `p` | Step by `p` |
| Not skipping composite `p` | Redundant multiple passes | Process only if `isPrime[p]` is `true` |
| Stopping at `p<√n` | Can miss `p=√n` when `n` is a square | Use `p≤n/p` |
| Looping `p` all the way to `n` | Unnecessary base iterations | Only `p≤√n` |
| Sieving to `n` with array of length `n` | `isPrime[n]` out of bounds | Allocate `n+1` |
| Computing `p*p` in `int` for large `n` | Overflow and bad indexing | Use `long` |
| Using `int` for `multiple += p` near limit | Overflow / broken loop | Make `multiple` a `long` |
| Counting visits as newly marked composites | Wrong statistics | Separate visits from first-time marks |
| Using composite flags but returning as prime | Inverted results | Keep naming and conventions clear |
| Re-running the sieve on every query | Huge wasted time | Reuse the table |
| Allocating huge `n` regardless of RAM | `OutOfMemoryError` | Segmented / `BitSet` / odd-only |
| Not clamping `x` in `[0,n]` | `ArrayIndexOutOfBounds` | Validate query bounds |
| Mixing inclusive/exclusive bounds | Misses prime equal to `n` | Explicitly specify `[0,n]` |
| Stepping by `p` in odd-only sieve | Hits unstored even multiples | Step by `2p` |
| Forgetting prime `2` in odd-only | Misses the only even prime | Emit `2` separately |
| Segmented sieve using only `ceil(L/p)*p` | May falsely mark `p` | Use `max(p², first multiple)` |
| Not excluding `0,1` in segment | Reports `0` or `1` prime | Handle explicitly |
| Using `Math.sqrt` cast to `int` for arbitrary `long` | Wrong boundary for large squares | Check/adjust integer sqrt |
| Using `boolean[]` and assuming 1 bit per element | Wrong RAM estimate | Distinguish `boolean[]` vs. `BitSet` |
| Calling Eratosthenes a linear sieve | Wrong complexity claim | Standard version is `O(n log log n)` |

## 15. Correctness Testing on Small Inputs

A sieve is short to write yet prone to off-by-one bugs. Always use an **independent trial-division oracle** on small `n`.

### Trial-Division Oracle

An integer `x≥2` is prime if it has no divisor `d` from `2` to `√x`:

~~~text
isPrimeSlow(x):
    if x < 2:
        return false
    for d=2 while d*d <= x:
        if x mod d == 0:
            return false
    return true
~~~

In Java, use `d<=x/d` to avoid `d*d` overflow. This `O(√x)` oracle is too slow for millions of queries, yet ideal for verifying the sieve on small ranges.

### Checking Every Pair `(n,x)`

In the sample program:

~~~text
for n=0..200:
    flags=sieve(n)
    for x=0..n:
        assert flags[x] == isPrimeTrialDivision(x)
~~~

Total number of pairs:

~~~text
1+2+...+201
= 201*202/2
= 20301
~~~

Testing multiple limits `n` catches bugs tied to **the sieve boundary**, such as skipping `p` at `n=p²`, which testing only a single table at `n=200` might miss.

### Known Reference Counts

| `n` | Primes or count |
| ---: | --- |
| 0 | `[]` |
| 1 | `[]` |
| 2 | `[2]` |
| 3 | `[2,3]` |
| 4 | `[2,3]` |
| 10 | `[2,3,5,7]` |
| 25 | 9 primes |
| 30 | 10 primes |
| 49 | 15 primes |
| 100 | 25 primes |
| 1,000 | 168 primes |
| 10,000 | 1,229 primes |

In particular, `n=25` and `n=49` catch bugs that omit **the square of a prime** at the upper bound. `25=5²` and `49=7²` must be marked composite. There are `9` primes `≤25` and `15` primes `≤49`.

### Property-Based Tests

1. `flags.length == n+1`.
2. `flags[0] == false`, and if `n≥1`, `flags[1]==false`.
3. For every `x≥2` still `true`, no divisor `d` exists from `2` to `√x`.
4. For every composite `x`, some prime `p` divides `x` with `p≤√x`.
5. `countPrimesUpTo(n)` equals the number of `true` entries in `[2,n]`.
6. Emitted primes are strictly increasing with no duplicates.
7. For `n` larger than `m`, the prefix `sieve(n)[0..m]` matches `sieve(m)` under the same convention.
8. Prime count is non-decreasing as `n` increases, incrementing by `1` iff the new `n` is prime.
9. In the `n=30` trace, `newlyMarked` sums to `14+4+1=19` and visits sum to `14+8+2=24`.
10. No prime is ever marked.
11. Composite `p` never triggers an extra multiple loop.
12. No out-of-bounds access on `[0,n]`, including `n=0,1`.
13. With prefix counts, `prefix[R]−prefix[L−1]` matches a manual count on `[L,R]`.
14. With a segmented sieve, segment results match the corresponding slice of a full sieve for RAM-feasible `R`.

### Randomized Testing

Generate random `n` in `[0,5000]`, compare the table against trial division; bias toward values near prime squares, even numbers, highly composite numbers, and primes near `n`. For larger bounds, check structural properties and known benchmarks; timing benchmarks **do not** replace correctness proofs.

## 16. Edge Cases and Data Type Safety

### Negative `n`, `n=0`, `n=1`

This lesson defines `sieve(n)` for nonnegative `n`. Negative values throw `IllegalArgumentException`. For `0`, the array has length `1`, containing only `isPrime[0]=false`. For `1`, length `2`, both `0` and `1` are `false`. Never access index `1` when `n=0`.

### `n` Equal to a Prime Square

Values `4,9,25,49,121,...` must be marked when their corresponding `p` is processed. The condition `p≤n/p` is critical. Writing `p<n/p` or `p<sqrt(n)` in the outer loop stops too early on those boundaries.

### Repeated Multiples

A composite like `30` has prime factors `2,3,5`; setting `false` multiple times is safe. If you want to **count composites**, count `false` entries in `[2,n]`, never sum multiple-loop iterations directly.

### Overflow When Computing `p²` or Stepping Multiples

Java `int` has finite range. For large `n`, `int` expressions `p*p` or `multiple+=p` can overflow, producing negative indices or infinite loops. Use:

~~~java
for (int p = 2; p <= n / p; p++) {
    if (isPrime[p]) {
        for (long multiple = (long) p * p;
                multiple <= n; multiple += p) {
            isPrime[(int) multiple] = false;
        }
    }
}
~~~

You still need enough RAM to allocate the array and ensure `limit+1` does not overflow `int`. For 64-bit numbers, the standard sieve is impractical; pick a segmented sieve or an appropriate primality test.

### `OutOfMemoryError`

A valid array length does not guarantee sufficient RAM. A table of hundreds of millions of elements takes significant memory, plus prime lists, prefix counts, and JVM overhead. Optimize with `BitSet`, odd-only, segmented sieve, or a different approach when needed.

## 17. Extension: Range Queries and Prefix Counts

Once `isPrime[0..n]` is built, you can construct:

~~~text
prefix[x] = number of primes in [0,x]
prefix[x] = prefix[x-1] + (isPrime[x] ? 1 : 0)
~~~

For any range `[L,R]` (`0≤L≤R≤n`):

~~~text
primeCount(L,R) =
    prefix[R]                     if L=0
    prefix[R] - prefix[L-1]       if L>0
~~~

For instance, `[10,30]` contains `11,13,17,19,23,29`, yielding count **`6`**. The Java program prints this exact count from the `n=30` sieve prefix array.

### Answering Many Queries

If there are `Q` range-count queries within `[0,n]`:

- Sieve preprocessing: `O(n log log n)`.
- Building `prefix`: `O(n)`.
- Each query: `O(1)`, total `O(Q)`.
- Space: `O(n)` for flags plus `O(n)` for `prefix`.

If there are only a few queries, `prefix` may be unnecessary; scanning the range works, costing the range width per query. If queries involve ranges with huge `R`, consider a segmented sieve or more specialized algorithms.

## 18. Practice Exercises

1. Define prime and composite numbers, and explain why `0` and `1` are neither.
2. List all primes `≤30` by hand.
3. Using the `n=30` table, list all multiples visited for `p=2,3,5`.
4. Distinguish the number of multiple visits (`24`) from newly marked composites (`19`).
5. Prove that `2p,3p,...,(p−1)p` were already marked before base `p` runs.
6. Explain why every composite `≤n` has a prime factor `≤√n`.
7. Write sieve pseudocode using `isPrime[]` with clear `true/false` semantics.
8. Convert to `isComposite[]`; verify handling of `0,1`.
9. Implement the sieve for `n=0,1,2,3` without out-of-bounds accesses.
10. Use `n=25` and `n=49` to test the stopping condition.
11. Contrast `O(n²)` with `O(n log log n)` of the sieve; explain why two nested loops do not automatically imply `O(n²)`.
12. Write a program printing the first 25 primes using the sieve with a known sufficient bound or controlled bound expansion.
13. Build prefix counts and return the prime count in `[10,30]`.
14. For `Q=10000` `isPrime[x]` queries, measure the difference between reusing one table and re-sieving every time.
15. Write an `O(√x)` trial-division oracle and verify all `x≤1000`.
16. Generate 100 random limits `n` and compare the sieve against the oracle.
17. Implement an odd-only sieve, mapping index `t` to `2t+3`.
18. Explain why odd-only steps by `2p` rather than `p`.
19. Use `BitSet` to store composite flags; compare memory usage against `boolean[]`.
20. Run a segmented sieve on `[100,120]` and list the primes in the interval.
21. Compute `first=max(p²,ceil(L/p)p)` and explain why `max` is required.
22. Implement SPF for all `x≤n` and compare stored information against boolean `isPrime`.
23. Handle `n=Integer.MAX_VALUE` without array-allocation overflow; explain why standard sieving up to that `n` is still impractical.
24. Prove that no prime is ever marked by `multiple=p*(p+t)` with `p≥2, t≥0`.
25. Write a test verifying `sieve(n)` preserves the prefix when `n` increases.
26. Count primes `≤100`, `≤1000`, `≤10000` and verify `25, 168, 1229`.
27. Optimize memory by skipping the prime list when only the count is required.
28. Analyze combined memory of boolean flags, `int[]` prefix counts, and `List<Integer>` output.
29. Compare when single-number trial division beats running the full sieve.
30. Explain why the standard Sieve of Eratosthenes should not be called a linear sieve.

## 19. Application Checklist

- Does the problem ask for primes `≤n` or `<n`? Is the bound clearly inclusive?
- Are `0` and `1` marked **non-prime**?
- Does the array have `n+1` elements?
- Does the base loop run only while `p²≤n` and only for unmarked `p`?
- Does the multiple loop start at `p²` and step by `p`?
- Did you use `long` to avoid multiple overflow and `n/p` for the loop bound?
- Did you test `n=0,1,2`, prime squares, and large `n`?
- Do you distinguish multiple visits from newly marked composites?
- For multiple queries, is the sieve table reused?
- If counting ranges, are prefix counts built and bounds checked properly?
- Did you account for the memory of flags, prefix array, and output list?
- If `n` is very large, have you considered odd-only, `BitSet`, or segmented sieve?
- If testing a single large 64-bit integer, did you consider a dedicated primality test instead of allocating an array up to it?
- Did you cross-check with independent trial division on small ranges and known reference counts?

## 20. Summary

The Sieve of Eratosthenes relies on a simple yet powerful idea: **mark multiples of each prime base** to cross out all composites. When reaching `p`, multiples smaller than `p²` already have a prime factor smaller than `p` and have been handled; hence the marking loop **starts at `p²`**. Every composite `≤n` has a prime factor not exceeding `√n`, so only **`p≤√n`** need to be processed.

The result is a primality table for `[0,n]` in **`O(n log log n)` time and `O(n)` space**, enabling `O(1)` queries after preprocessing. For `n=30`, bases `p=2,3,5` make `24` multiple visits, newly mark `19` composites, and leave `10` primes. In Java, pay special attention to **`0,1`**, **inclusive `n`**, `p<=n/p`, `long` multiples, and verification against a trial-division oracle. At larger scales, **odd-only, `BitSet`, and segmented sieve** variants reuse the same multiple-marking principle while trading off speed, memory, and implementation complexity.
