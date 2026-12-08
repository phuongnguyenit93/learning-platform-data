# Property-Based Testing and Answer-Preserving Transformations

**Topic:** Computer Science Algorithms · Implementation and Testing

## 1. Testing Algorithms Is More Than Checking One Sample Output

Suppose a function takes an integer array and returns the length of its **longest strictly increasing subsequence** (strict Longest Increasing Subsequence, LIS). For the array:

~~~text
[3, 1, 2, 2, 5, 4]
~~~

the right answer is 3, e.g., `[1,2,5]` or `[1,2,4]`. A unit test checking against 3 is necessary yet insufficient. The program must also handle empty arrays, singletons, repeated values, negative/positive numbers, numeric type limits, ascending/descending sequences, and cases well beyond handwritten examples.

Another challenge is the **oracle problem**: on inputs of millions of elements, a fast algorithm runs easily, yet computing an independent expected output for every real input is infeasible. Comparing a program only against itself lets a consistent bug pass every test.

In **Implementation and Testing**, three key ideas are:
1. **Property-based testing:** state invariants that must hold across all valid inputs and generate diverse inputs to verify them.
2. **Metamorphic testing:** transform input x into T(x), then check the required mathematical relationship between f(x) and f(T(x)).
3. **Differential testing:** on small inputs, compare a fast algorithm against an independent reference oracle, typically slower yet easy to verify.

This lesson focuses on **answer-preserving** transformations while distinguishing them from transformations that **shift the answer predictably**. Every relation used needs a **proof and preconditions**; writing a false relation causes tests to reject a completely correct algorithm.

## 2. Four Test Styles and Their Roles

### 2.1. Unit Tests with Known Expected Outputs

A traditional test is an input/expected pair:

\[
f(x)=y.
\]

Strict LIS examples:

| Input | Answer |
|---|---:|
| [] | 0 |
| [7] | 1 |
| [1,1] | 1 |
| [1,2,3,4] | 4 |
| [4,3,2,1] | 1 |
| [3,1,2,2,5,4] | 3 |

Strengths: clear, deterministic, great for regressions. Limitation: handwritten examples cover a tiny fraction of the input domain.

### 2.2. Property-Based Testing

A **property** is a predicate that must hold for an entire class of inputs. For strict LIS L(a):

- \(0\le L(a)\le |a|\).
- If a is empty, L(a)=0.
- If a is nonempty, L(a)≥1.
- L(a) never exceeds the number of distinct values.
- If a is strictly increasing, L(a)=|a|.
- If a is nonincreasing and nonempty, L(a)=1.

Test suites generate many arrays and assert these predicates. Good generators go beyond large random integers: they emit empty arrays, heavy duplicates, negative numbers, boundary lengths, sorted arrays, and reverse-sorted arrays.

**Simply generating data and printing outputs is not property-based testing.** A test adds value only when you know what to assert.

### 2.3. Differential Testing

Build two independent solutions for **the exact same specification**:
- Fast strict LIS in O(n log n) using a `tails` array and `lower_bound`.
- Simple strict LIS in O(n²) using `dp[i]` dynamic programming.

On small inputs, any discrepancy yields a counterexample to investigate. An independent oracle should rely on a different algorithmic idea from the code under test: two implementations sharing the same logic and bug create only **a false sense of safety**.

Differential testing is not a formal proof; both algorithms could still share a bug or follow a wrong spec. Combine proofs, unit tests, and metamorphic relations.

### 2.4. Metamorphic Testing

When exact y is hard to compute, instead of asking only "what does f(x) equal?", ask:

> After transforming x into T(x), how **must** the new output relate to the old output?

A general metamorphic relation has the form:

\[
P(x)\Longrightarrow
R(x,T(x),f(x),f(T(x))),
\]

where:
- P is the precondition making the transformation valid.
- T is the input transformation.
- f is the function under test.
- R is the required relation between original and transformed inputs/outputs.

Two major forms:

**Answer-preserving:**

\[
\boxed{f(T(x))=f(x).}
\]

**Predictably changing answer:**

\[
\boxed{f(T(x))=g(f(x)).}
\]

Not every metamorphic relation is an invariance. Sometimes the output must increment by one, scale by a factor, relabel identifiers, or satisfy an inequality. Conversely, an unproved "plausible-looking" relation can be **a bug in the test itself**.

## 3. Specification of the Running Example: Strict LIS

Given sequence \(a[0],\ldots,a[n-1]\), choose indices:

\[
0\le i_1<i_2<\cdots<i_k<n
\]

such that:

\[
a[i_1]<a[i_2]<\cdots<a[i_k],
\]

maximizing k. Let the answer be L(a); if n=0, L(a)=0.

**Subsequence is not subarray:**
- A subsequence preserves relative order while allowing skipped positions.
- A subarray requires contiguous positions.
- Strictly increasing uses **`<`**, not ≤.
- Longest nondecreasing subsequence allows equal elements and is a different problem.

Example:

~~~text
Input:     [3, 1, 2, 2, 5, 4]
Valid LIS: [1, 2, 5]   (length 3)
Valid LIS: [1, 2, 4]   (length 3)
Invalid:   [1, 2, 2, 5]  because 2 is not < 2
~~~

### 3.1. Fast O(n log n) Algorithm

Maintain `tails[len−1]` as the **smallest possible ending value** of a strictly increasing subsequence of length `len` in the processed prefix.

For each x:
1. Binary search for the **first position** `tails[pos]≥x` (`lower_bound`).
2. Assign `tails[pos]=x`.
3. If `pos` equals the current `size`, increment `size`.
4. After scanning all elements, return `size`.

`tails` stores optimal **ending values** by length; it is not necessarily an actual longest subsequence of the input.

~~~text
strict LIS:
  if tails[mid] < x:
      lo = mid + 1
  else:
      hi = mid
~~~

The comparison sign is critical. Changing it to `tails[mid]≤x` turns the algorithm into **longest nondecreasing subsequence**; on `[1,1]` it returns 2 instead of strict LIS 1.

### 3.2. Independent Slow O(n²) Oracle

Let `dp[i]` be the length of the strict LIS **ending at i**:

\[
dp[i]=1+
\max_{\substack{j<i\\a[j]<a[i]}}dp[j],
\]

with max of an empty set equal to 0. The answer is \(\max_i dp[i]\), returning 0 on an empty array.

The oracle uses two nested loops and direct comparison, without binary search or `tails`. It is straightforward to audit on small n, though unsuited for huge production inputs.

## 4. First Transformation: Shifting Every Value by a Constant

Define:

\[
T_c(a)=[a_0+c,a_1+c,\ldots,a_{n-1}+c].
\]

Provided additions **do not overflow** and preserve type ordering:

\[
a_i<a_j\iff a_i+c<a_j+c.
\]

Because every pair preserves `<` and indices stay fixed, the set of valid strictly increasing subsequences is unchanged. Therefore:

\[
\boxed{L(T_c(a))=L(a).}
\]

Example:

~~~text
Original: [3, 1, 2, 2, 5, 4]         LIS = 3
Add +10:  [13, 11, 12, 12, 15, 14]  LIS = 3
~~~

**Do not drop the precondition:** if `int` overflows, order can invert. In Java, `Math.addExact` catches overflow so tests distinguish an "invalid transformation" from an "algorithm bug." Adding position-dependent offsets offers **no** such guarantee.

## 5. Second Transformation: Positive Affine Scaling

For k>0 and arbitrary b:

\[
T(a_i)=k\,a_i+b.
\]

When arithmetic is exact without overflow:

\[
a_i<a_j\iff ka_i+b<ka_j+b.
\]

Hence:

\[
\boxed{L([ka_i+b]_i)=L(a)}.
\]

Demo uses k=3, b=7:

~~~text
Original: [3, 1, 2, 2, 5, 4]       LIS = 3
3x + 7:   [16, 10, 13, 13, 22, 19] LIS = 3
~~~

In general, any **strictly increasing** map on the input's value set preserves strict LIS length.

Cases that fail to generalize:
- k=0 makes all values equal, collapsing any nonempty array to strict LIS length 1.
- k<0 reverses comparisons, changing LIS length.
- Rounding or truncation can collapse distinct values to equal ones.
- Arithmetic overflow breaks the transformation.

Counterexample for negative scaling: `[1,2,3]` has LIS length 3; `[-1,-2,-3]` has LIS length 1. **Never use negative scaling as an LIS-preserving transformation.**

## 6. Third Transformation: Order-Preserving Coordinate Compression

**Coordinate compression** maps distinct values in ascending order to ranks 0,1,2,...

~~~text
Original:          [3, 1, 2, 2, 5, 4]
Unique sorted:     [1, 2, 3, 4, 5]
Compressed ranks:  [2, 0, 1, 1, 4, 3]
LIS length: 3 -> 3
~~~

Since equal values receive equal ranks and relative order of distinct values is preserved:

\[
a_i<a_j\iff rank(a_i)<rank(a_j).
\]

Thus:

\[
\boxed{L(compress(a))=L(a).}
\]

This checks whether the implementation mistakenly depends on absolute values, signs, or gaps between keys. It also reduces huge inputs to small readable values **while preserving comparison structure**.

Distinguish carefully:
- Ranking by **sorted value**: valid.
- Assigning ranks by **first-appearance order**: does not preserve `<`.
- Assigning distinct ranks to equal values: breaks strict inequality semantics.

## 7. Fourth Transformation: Adjacent Element Duplication

Construct:

\[
duplicateAdjacent(a)=
[a_0,a_0,a_1,a_1,\ldots,a_{n-1},a_{n-1}].
\]

For strict LIS:

\[
\boxed{L(duplicateAdjacent(a))=L(a).}
\]

Example:

~~~text
Original: [3, 1, 2, 2, 5, 4]
Doubled:  [3, 3, 1, 1, 2, 2, 2, 2, 5, 5, 4, 4]
Length:   3 -> 3
~~~

### 7.1. Proof via Two Inequalities

**Lower bound:** pick one copy of each index chosen in any strict LIS of the original array. They stay in the same relative order with identical values, so:

\[
L(new)\ge L(old).
\]

**Upper bound:** in any strictly increasing subsequence of the doubled array, at most one of the two equal copies from any original position can be chosen. Replacing each chosen copy with its original index produces a strictly increasing subsequence of the original array of equal length. Hence:

\[
L(new)\le L(old).
\]

Both inequalities imply equality.

**This relation is especially effective at catching strict LIS vs. nondecreasing LIS confusion**, because a nondecreasing implementation can pick both equal copies and inflate the answer.

Do not generalize to **arbitrary insertions**. For instance, `[1,3]` has LIS 2; inserting 2 between them gives `[1,2,3]` with LIS 3.

## 8. Fifth Transformation: Prepending a Strict Minimum

If `a` is nonempty, choose z<min(a) and form:

\[
T_{\mathrm{left}}(a)=[z]\mathbin{+\!\!+}a.
\]

Every strict LIS of `a` extends by prepending `z`, so L(new)≥L(old)+1.

Conversely, any increasing subsequence of the new array:
- Either excludes `z`, having length at most L(old).
- Or starts with `z`; dropping `z` leaves an increasing subsequence of `a` of length at most L(old), so total length is at most L(old)+1.

Hence:

\[
\boxed{L(T_{\mathrm{left}}(a))=L(a)+1.}
\]

Example:

~~~text
Before: [3, 1, 2, 2, 5, 4]     LIS = 3
After:  [0, 3, 1, 2, 2, 5, 4]  LIS = 4
~~~

When `a` is empty, prepending any element creates a singleton, moving 0→1 and still matching the formula.

**Precondition:** `z<min(a)`, not merely `z≤min(a)`. For inputs containing `Integer.MIN_VALUE`, no smaller `int` exists; `Math.subtractExact` flags that the transformation cannot be applied as defined.

## 9. Sixth Transformation: Appending a Strict Maximum

Choose z>max(a) and form:

\[
T_{\mathrm{right}}(a)=a\mathbin{+\!\!+}[z].
\]

Any strict LIS of `a` can append `z` at the end, increasing length by at least 1. Any subsequence of the new array uses at most **one** new element, increasing length by at most 1:

\[
\boxed{L(T_{\mathrm{right}}(a))=L(a)+1.}
\]

Example:

~~~text
Before: [3, 1, 2, 2, 5, 4]     LIS = 3
After:  [3, 1, 2, 2, 5, 4, 6]  LIS = 4
~~~

If input is empty, pick singleton `[0]` and length goes 0→1. If input contains `Integer.MAX_VALUE`, forming `z=max+1` in `int` is **invalid**.

**These two sentinel-addition relations do not preserve the answer**; they **shift the answer predictably by +1**. Combining invariant relations with +1 relations strengthens the suite.

## 10. Six Relations Together in One Test Suite

For an input `a`, let `L=fastLIS(a)`:

| Transformation T(a) | Required Output | Condition |
|---|---|---|
| Add constant +10 | L | No overflow |
| Multiply by 3 then add 7 | L | Positive multiplier, no overflow |
| Duplicate each element adjacently | L | Strict LIS; array capacity fits |
| Coordinate compression | L | Preserves `<` and equality |
| Prepend `min−1` | L+1 | No overflow; empty uses singleton |
| Append `max+1` | L+1 | No overflow; empty uses singleton |

A typical test iteration:
1. Generate `a` and compute `fastLIS(a)`.
2. On small inputs, compute the O(n²) oracle and assert equality.
3. Build **six transformed inputs**.
4. Check all six metamorphic relations against `L`.
5. Run the oracle on **every transformed input** too, catching bugs in either the fast implementation or the transformations themselves.
6. On failure, print seed, test index, relation name, original input, transformed input, expected, and actual.

Across 1,200 arrays:
- 1,200×6=**7,200 metamorphic assertions**.
- 1,200×7=**8,400 oracle comparisons** (original plus six transformed inputs).

**Never confuse "many assertions ran" with "proved correct for all inputs."** Tests explore generated samples; proofs, boundary tests, and mutant checks remain essential.

## 11. A Mutant: Using `upper_bound` Instead of `lower_bound`

In strict LIS with `tails`:
- **Correct:** first position with `tails[pos]≥x`.
- **Wrong for strict LIS:** first position with `tails[pos]>x`.

Using the wrong comparison allows equal elements into fresh slots, computing **nondecreasing LIS**.

~~~text
Input: [1, 1]
Correct strict LIS:       1
Buggy non-decreasing LIS: 2
~~~

The Java code includes `nonDecreasingBug` as an intentionally wrong mutant to demonstrate mutation testing, never to be used as a solution.

### 11.1. Why Can a Single MR Miss a Bug?

That mutant still satisfies:
- Constant shifting by c.
- Positive affine scaling.
- Coordinate compression.

Because it solves a different problem that still depends only on relative value ordering, those MRs pass even though the base logic is wrong. You still need:
- Unit test `[1,1]` expecting 1.
- Independent O(n²) oracle enforcing `<`.
- The `duplicateAdjacent` relation and strict-semantics checks.

**Metamorphic testing complements oracles; it never replaces them.** A consistently wrong implementation can still satisfy many valid relations.

## 12. Purposeful Test Data Generation

### 12.1. Reproducible Seeds

Use a fixed seed for regressions:

~~~java
Random random = new Random(5452026L);
~~~

When test #417 fails, log `seed=5452026`, `test index=417`, original array, transformed array, MR name, and both answers. On the same JDK and `Random` call sequence, the exact failing input replays deterministically.

Even when rotating seeds in CI, **always log the seed actually used**. Never allow a test to fail once unrepeatably.

### 12.2. Duplicate-Rich Distributions

Sampling n elements from a huge range rarely creates duplicates. Yet strict vs. nondecreasing bugs surface primarily on equal values.

The demo draws n in `[0,25]` and values in `[-15,15]`. This choice:
- Produces plenty of duplicates.
- Includes negatives, 0, and positives.
- Covers empty and tiny arrays.
- Allows `3x+7`, `+10`, `min−1`, and `max+1` without overflowing `int`.
- Keeps transformed arrays small enough for the O(n²) oracle.

Supplement with handwritten tests: all-increasing, all-decreasing, all-equal, long plateaus, alternating high-low, `Integer.MIN_VALUE`, and `Integer.MAX_VALUE` (running only MRs valid on extremes).

### 12.3. Generators Must Respect Preconditions

The LIS algorithm must handle any non-null `int[]`. However, a **specific transformation** can be undefined when arithmetic overflows or no sentinel exists below min or above max.

Separate:
- **General-domain algorithm tests:** extremes, long inputs, hard shapes.
- **Arithmetic-MR tests:** use safe ranges, or skip a transformation when its precondition fails.

Never treat an overflowing transformation as an "LIS bug."

## 13. Shrinking: Minimizing Counterexamples

If a 200-element random test fails, diagnosing the root cause is tedious. **Shrinking** finds a smaller input still triggering the same bug.

Simple procedure:
1. Try dropping half the array.
2. If the failure persists, keep the smaller half.
3. Try deleting slices or individual elements.
4. Try shrinking large numbers toward 0, ±1, or closer values.
5. **Recompute T(x)** from the shrunk input rather than slicing an old transformed array arbitrarily.
6. Accept a shrink step only when preconditions still hold and the failure still reproduces.

For the nondecreasing mutant, a minimal counterexample is:

~~~text
Input: [1, 1]
Expected: strict LIS = 1
Actual buggy result: 2
~~~

After fixing the bug, preserve this input as a **permanent regression test**.

### 13.1. Why Preserve Preconditions During Shrinking?

If an MR requires `z<min(a)`, deleting elements can change `min`. An old `z` may no longer satisfy the precondition unless `T(x)` is recomputed. Skipping re-generation can turn an invalid test into a false positive.

Likewise for graphs, a shrinker must preserve preconditions such as connectivity, nonnegative weights, or labeling constraints.

## 14. Complete Java 17 Program: `MetamorphicLISDemo.java`

Standalone program using only the Java standard library, no external test frameworks:
- `strictLisFast`: O(n log n), `lower_bound`.
- `lisQuadratic`: O(n²) independent oracle.
- `translate`, `affinePositive`, `duplicateAdjacent`, `compressRanks`.
- `prependSmaller`, `appendLarger`.
- `nonDecreasingBug`: **intentionally wrong code** demonstrating test-suite strength.
- `require`: throws `AssertionError` directly without needing `-ea`.
- `runRandomTests`: 1,200 inputs, each with 6 MRs and 7 oracle checks.
- `main`: concrete examples, mutation check, random tests, and deterministic stdout.

~~~java
import java.util.Arrays;
import java.util.Objects;
import java.util.Random;

public final class MetamorphicLISDemo {
    private MetamorphicLISDemo() {
    }

    // O(n log n); strict LIS needs lower_bound (first >= x).
    public static int strictLisFast(int[] a) {
        Objects.requireNonNull(a, "array");
        int[] tails = new int[a.length];
        int size = 0;

        for (int x : a) {
            int lo = 0;
            int hi = size;

            while (lo < hi) {
                int mid = lo + ((hi - lo) >>> 1);
                if (tails[mid] < x) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }

            tails[lo] = x;
            if (lo == size) {
                size++;
            }
        }
        return size;
    }

    // Independent O(n^2) oracle, no tails/binary search.
    public static int lisQuadratic(int[] a) {
        Objects.requireNonNull(a, "array");
        int[] dp = new int[a.length];
        int best = 0;

        for (int i = 0; i < a.length; i++) {
            dp[i] = 1;
            for (int j = 0; j < i; j++) {
                if (a[j] < a[i]) {
                    dp[i] = Math.max(dp[i], dp[j] + 1);
                }
            }
            best = Math.max(best, dp[i]);
        }
        return best;
    }

    public static int[] translate(int[] a, int offset) {
        int[] b = a.clone();
        for (int i = 0; i < b.length; i++) {
            b[i] = Math.addExact(b[i], offset);
        }
        return b;
    }

    public static int[] affinePositive(
            int[] a, int k, int offset) {
        if (k <= 0) {
            throw new IllegalArgumentException(
                    "Multiplier must be positive");
        }
        int[] b = a.clone();
        for (int i = 0; i < b.length; i++) {
            b[i] = Math.addExact(
                    Math.multiplyExact(b[i], k), offset);
        }
        return b;
    }

    public static int[] duplicateAdjacent(int[] a) {
        int[] b = new int[Math.multiplyExact(a.length, 2)];
        for (int i = 0; i < a.length; i++) {
            b[2 * i] = a[i];
            b[2 * i + 1] = a[i];
        }
        return b;
    }

    // Compress each distinct value to its increasing rank.
    public static int[] compressRanks(int[] a) {
        int[] sorted = a.clone();
        Arrays.sort(sorted);

        int unique = 0;
        int[] untouched = sorted.clone();
        for (int x : untouched) {
            if (unique == 0 || sorted[unique - 1] != x) {
                sorted[unique++] = x;
            }
        }

        int[] b = new int[a.length];
        for (int i = 0; i < a.length; i++) {
            int position = Arrays.binarySearch(
                    sorted, 0, unique, a[i]);
            if (position < 0) {
                throw new AssertionError("Missing compressed rank");
            }
            b[i] = position;
        }
        return b;
    }

    public static int[] prependSmaller(int[] a) {
        int smaller = 0;
        if (a.length > 0) {
            int min = a[0];
            for (int x : a) {
                min = Math.min(min, x);
            }
            smaller = Math.subtractExact(min, 1);
        }

        int[] b = new int[a.length + 1];
        b[0] = smaller;
        System.arraycopy(a, 0, b, 1, a.length);
        return b;
    }

    public static int[] appendLarger(int[] a) {
        int larger = 0;
        if (a.length > 0) {
            int max = a[0];
            for (int x : a) {
                max = Math.max(max, x);
            }
            larger = Math.addExact(max, 1);
        }

        int[] b = Arrays.copyOf(a, a.length + 1);
        b[a.length] = larger;
        return b;
    }

    // Intentionally WRONG for strict LIS: this is upper_bound.
    public static int nonDecreasingBug(int[] a) {
        int[] tails = new int[a.length];
        int size = 0;

        for (int x : a) {
            int lo = 0;
            int hi = size;
            while (lo < hi) {
                int mid = lo + ((hi - lo) >>> 1);
                if (tails[mid] <= x) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }
            tails[lo] = x;
            if (lo == size) {
                size++;
            }
        }
        return size;
    }

    private static void require(boolean ok, String info) {
        if (!ok) {
            throw new AssertionError(info);
        }
    }

    // 1200 * 6 = 7200 MRs.
    // 1200 * 7 = 8400 independent oracle comparisons.
    private static void runRandomTests() {
        Random random = new Random(5452026L);
        String[] names = {
            "translate", "affine", "duplicate",
            "compress", "prepend", "append"
        };

        for (int test = 0; test < 1200; test++) {
            int n = random.nextInt(26);
            int[] input = new int[n];
            for (int i = 0; i < n; i++) {
                input[i] = random.nextInt(31) - 15;
            }

            int base = strictLisFast(input);
            require(base == lisQuadratic(input),
                    "Base oracle mismatch: test=" + test
                    + " input=" + Arrays.toString(input));

            int[][] changed = {
                translate(input, 10),
                affinePositive(input, 3, 7),
                duplicateAdjacent(input),
                compressRanks(input),
                prependSmaller(input),
                appendLarger(input)
            };

            int[] expected = {
                base, base, base, base, base + 1, base + 1
            };

            for (int i = 0; i < changed.length; i++) {
                int actual = strictLisFast(changed[i]);
                String report = "seed=5452026"
                        + " test=" + test
                        + " relation=" + names[i]
                        + " input=" + Arrays.toString(input)
                        + " transformed="
                        + Arrays.toString(changed[i])
                        + " expected=" + expected[i]
                        + " actual=" + actual;

                require(actual == expected[i],
                        "Metamorphic violation: " + report);
                require(actual == lisQuadratic(changed[i]),
                        "Oracle violation: " + report);
            }
        }
    }

    public static void main(String[] args) {
        int[] sample = {3, 1, 2, 2, 5, 4};

        System.out.println(
                "Input: " + Arrays.toString(sample));
        System.out.println(
                "Strict LIS: " + strictLisFast(sample));
        System.out.println(
                "Quadratic oracle: " + lisQuadratic(sample));
        System.out.println(
                "Translate(+10): "
                + strictLisFast(translate(sample, 10)));
        System.out.println(
                "Affine(3x+7): "
                + strictLisFast(
                    affinePositive(sample, 3, 7)));
        System.out.println(
                "Adjacent duplicates: "
                + strictLisFast(duplicateAdjacent(sample)));
        System.out.println(
                "Coordinate compression: "
                + strictLisFast(compressRanks(sample)));
        System.out.println(
                "Prepend smaller: "
                + strictLisFast(prependSmaller(sample)));
        System.out.println(
                "Append larger: "
                + strictLisFast(appendLarger(sample)));

        int[] sorted = sample.clone();
        Arrays.sort(sorted);
        System.out.println(
                "Sorted input: " + strictLisFast(sorted));

        int[] equal = {1, 1};
        int wrong = nonDecreasingBug(equal);
        int right = strictLisFast(equal);
        boolean caught = wrong != right
                && lisQuadratic(equal) == right;

        System.out.println(
                "Nondecreasing bug [1, 1]: " + wrong);
        System.out.println(
                "Strict correct [1, 1]: " + right);
        System.out.println(
                "Mutation caught: " + caught);
        require(caught, "Mutation was not detected");
        System.out.println(
                "Empty LIS: " + strictLisFast(new int[0]));

        runRandomTests();
        System.out.println("Random seed: 5452026");
        System.out.println("Random cases: 1200");
        System.out.println("Metamorphic assertions: 7200");
        System.out.println("Oracle comparisons: 8400");
        System.out.println("ALL TESTS PASS");
    }
}
~~~

### 14.1. Compile and Run

Requires **JDK 17 or higher**, file named **MetamorphicLISDemo.java**:

~~~bash
javac -encoding UTF-8 MetamorphicLISDemo.java
java MetamorphicLISDemo
~~~

**Expected stdout:**

~~~text
Input: [3, 1, 2, 2, 5, 4]
Strict LIS: 3
Quadratic oracle: 3
Translate(+10): 3
Affine(3x+7): 3
Adjacent duplicates: 3
Coordinate compression: 3
Prepend smaller: 4
Append larger: 4
Sorted input: 5
Nondecreasing bug [1, 1]: 2
Strict correct [1, 1]: 1
Mutation caught: true
Empty LIS: 0
Random seed: 5452026
Random cases: 1200
Metamorphic assertions: 7200
Oracle comparisons: 8400
ALL TESTS PASS
~~~

### 14.2. Explaining Stdout

**Strict LIS 3 and Oracle 3:** fast algorithm and DP agree with the known result on the sample array.

**Translate/Affine/Adjacent duplicates/Coordinate compression all 3:** the four transformations preserve strict LIS length by keeping all relevant comparisons intact.

**Prepend smaller/Append larger both 4:** a new extreme element extends every existing LIS and can add at most one element.

**Sorted input 5:** the sample has five distinct values; after sorting ascending, strict LIS becomes 5. **Permuting/sorting input is NOT an LIS-preserving metamorphic relation.**

**Nondecreasing bug 2 / Strict correct 1:** `upper_bound` uses the wrong comparison sign; `[1,1]` catches the semantic bug.

**Mutation caught true:** oracle and strict fast agree on 1, differing from the mutant's 2. This demonstrates checking test-suite strength, not part of the algorithm solution.

**Empty LIS 0:** empty array returns 0.

**Random seed 5452026 / 1200 cases:** reproducible generator; lengths 0..25 and values `[-15,15]` yield frequent duplicates.

**7200 metamorphic assertions:** six relations per array. **8400 oracle comparisons:** oracle run on both the original and all six transformed arrays.

**ALL TESTS PASS:** printed only if all `require` checks succeed; otherwise an `AssertionError` logs seed, input, relation, and expected/actual.

### 14.3. Implementation Details Worth Checking

- **`strictLisFast`:** `tails[mid]<x` advances `lo`; this is `lower_bound` for strict LIS. Changing to `<=` creates the mutant.
- **`lisQuadratic`:** uses `a[j]<a[i]` in nested loops, independent of `tails`.
- **`translate`:** `Math.addExact` prevents silent wraparound.
- **`affinePositive`:** `Math.multiplyExact` + `Math.addExact`, checks `k>0`.
- **`duplicateAdjacent`:** puts each `a[i]` at `b[2i]` and `b[2i+1]` without reordering original items.
- **`compressRanks`:** sorts a copy, deduplicates, and maps equal keys to identical ranks.
- **`prependSmaller`/`appendLarger`:** new values strictly outside min/max; uses `Math.subtractExact`/`addExact`.
- **`runRandomTests`:** checks oracle **before and after** transformations, rather than comparing one implementation solely with itself.
- **`require`:** throws `AssertionError` directly instead of Java `assert`, which can be disabled without `-ea`.

The code is educational and independent of timing or shared mutable state; all sample outputs are deterministic.

## 15. Transformations That Do NOT Preserve LIS

This is essential when designing metamorphic tests: **false relations produce false positives against right code**.

| Transformation | Preserves Strict LIS? | Example / Explanation |
|---|---|---|
| Add constant c, no overflow | Yes | Preserves all `<` comparisons |
| Scale by k>0 and shift, no overflow | Yes | Strictly increasing map |
| Coordinate compression | Yes | Preserves `<` and equality |
| Duplicate adjacent | Yes | Cannot use two equal copies |
| Prepend value < all elements | **No**, answer increases by 1 | MR follows rule L+1 |
| Append value > all elements | **No**, answer increases by 1 | MR follows rule L+1 |
| Arbitrary position permutation | No | Sample L=3; sorted L=5 |
| Reverse array | No | `[1,2,3]` L=3; `[3,2,1]` L=1 |
| Scale by negative factor | No | Reverses value ordering |
| Insert arbitrary number | No | `[1,3]` L=2; insert 2 in middle gives L=3 |
| Delete arbitrary element | No | `[1,2,3]` L=3; delete 2 leaves L=2 |
| Replace all values with constant | No | Nonempty array drops to L=1 |

Never take an MR valid for **sorting** and apply it to **LIS**. Sorting ignores input positions in the sorted value multiset; LIS depends directly on **positional order** in the input.

## 16. Metamorphic Relations in Other Algorithms

### 16.1. Sorting

For value sorting:
- **Input permutation:** sorted values stay identical (multiset conserved).
- **Shift all keys by c:** sorted output shifts by c, when overflow-free.
- **Idempotence:** `sort(sort(a))=sort(a)`.
- **Insert one element:** output adds one occurrence and stays sorted.

If **stability** is required, verify relative order of equal-key records via original IDs/payloads; checking sorted keys alone is insufficient.

### 16.2. Binary Search

For sorted input and **existence** queries on key x:
- Shift array and query x by c without overflow ⇒ boolean exists is preserved.
- Scale values and query by k>0 ⇒ boolean exists is preserved.

When the output is an **index**, inserting an element before target shifts the index. MRs must match the exact contract (first index, last index, or exists) rather than checking existence when index accuracy matters.

### 16.3. Shortest Path

For graphs with **nonnegative** weights using Dijkstra:
- Bijective relabeling of vertex IDs and corresponding source/target ⇒ distances preserved.
- Scaling all weights by k>0 ⇒ finite distances scale by k, without overflow.
- Adding an isolated vertex leaves distances among existing vertices unchanged.
- Adding edges can **decrease** distances, not preserve them.

Keep unreachable vertices marked unreachable rather than scaling a sentinel infinity value and overflowing.

### 16.4. Minimum Spanning Tree

In a connected undirected graph:
- Bijective vertex renaming ⇒ MST total weight unchanged.
- Scaling all weights by k>0 ⇒ MST weight scales by k.
- Adding c to **every edge** ⇒ every spanning tree weight shifts by \((n-1)c\), since every spanning tree has n−1 edges. This MR **transforms the output by formula**, rather than preserving it.

If the graph can be disconnected, clarify whether the problem expects a minimum spanning forest or rejects disconnected graphs.

### 16.5. Counting Problems

- Per-key frequency count: permuting input preserves frequencies; duplicating input doubles frequencies.
- Counting **distinct keys**: duplicating input **does not change** the count.

The exact same duplication transforms **two distinct outputs differently**. Read the spec carefully before writing MRs.

### 16.6. Geometry and Number Theory

- Euclidean distance: translating all points by one vector preserves distances; exact real-arithmetic rotation preserves distances too.
- Polygon area: scaling all coordinates by k>0 scales area by \(k^2\), not invariant.
- GCD of an integer list: permuting input preserves gcd; scaling all terms by nonzero integer k scales nonnegative gcd by |k|, minding integer extremes and `gcd(0,0)`.

Every metamorphic relation must specify **the exact output metric measured**, never vague "algorithm quality."

## 17. Testing Approximate and Floating-Point Outputs

For `double`:
- Addition is not bitwise associative due to rounding.
- Two mathematically equivalent paths can differ by a few ULPs.
- Check \(|actual-expected|\le atol+rtol\cdot|expected|\) with justified tolerances plus explicit NaN/Infinity/signed-zero rules.
- Overly loose tolerances mask bugs; overly tight ones create flaky tests.

In the strict LIS demo, outputs are `int` and arithmetic transforms check overflow, so **exact equality** applies without tolerance.

## 18. Testing Stateful APIs and Concurrency

For pure functions f(x), metamorphic relations are easy to state. For stateful or distributed APIs, account for:
- Operation history prior to the call.
- Ordering and dependencies among insert/delete/update.
- Side effects beyond return values.
- Timeouts, retries, and eventual consistency.
- Metadata like timestamps or request IDs outside core semantics.
- Snapshots and race conditions.

For example, in a set with idempotent `insert(x)`, calling `insert(x)` twice leaves logical set state identical to once, yet **does not necessarily** leave a `"requests_processed"` metric unchanged. Never claim every output field is invariant.

In an ordered queue, swapping two enqueues alters dequeue output. In a deliberately commutative system, swapping may hold within documented scope.

## 19. Checklist for Trustworthy Metamorphic Relations

Before adding an MR to CI, answer:

1. **What is the spec of f?** Which exact output is checked?
2. **What makes an input valid?** Sortedness, connectivity, nonnegativity, overflow limits?
3. **What is transformation T?** Is it simple and independently implemented?
4. **Is relation R proved?** Or merely guessed?
5. **Must output stay unchanged or transform by a formula?**
6. **Is there a counterexample breaking R?** If so, tighten preconditions or drop R.
7. **Is a small-input oracle available?** Combine with differential testing when feasible.
8. **Are duplicates, empty inputs, and boundary values well represented?**
9. **Are seed, input, and transformed input logged on failure?**
10. **Does shrinking preserve preconditions?**
11. **Does T avoid mutating the original input unintentionally?**
12. **Do floating-point checks use justified tolerances?**
13. **Would a simple mutant violate this relation?**
14. **Does test cost fit within CI budgets?**
15. **Are failing counterexamples archived as regression tests?**

Write each MR as a complete statement: "For every input x satisfying P, after transformation T, outputs must satisfy R." This lets reviewers audit **test quality** before tests run.

## 20. Common Mistakes

1. **Generating random inputs and printing outputs** without asserting properties.
2. **Calling every property an MR** when no input transformation exists.
3. **Assuming every MR preserves the exact answer.**
4. **Omitting preconditions P**, making transformations undefined or invalid.
5. **Arbitrarily permuting strict LIS inputs and expecting unchanged length.**
6. **Scaling by negative k and expecting LIS length to stay invariant.**
7. **Allowing `int` overflow in affine/translate**, corrupting value ordering.
8. **Using `upper_bound` for strict LIS**, counting equal values.
9. **Using the same `tails` algorithm for both oracle and implementation**, sharing bugs.
10. **Forgetting empty arrays**, asserting LIS length is always positive.
11. **Confusing subsequence with subarray**, testing the wrong problem.
12. **Inserting arbitrary values and expecting LIS invariance** without proof.
13. **Duplicating non-adjacently**, invalidating the proof.
14. **Compressing coordinates by appearance order**, breaking `<`.
15. **Computing `min−1` when `min=Integer.MIN_VALUE`**, overflowing.
16. **Treating passing MRs as absolute proof of correctness**, skipping oracles.
17. **Failing to log seeds/failing inputs**, losing reproducibility.
18. **Shrinking past preconditions**, causing false positives.
19. **Sampling from an overly wide range so duplicates rarely occur**, missing strict/nondecreasing bugs.
20. **Skipping lengths 0/1 and `2^k` boundaries.**
21. **Checking sorted keys without checking record stability.**
22. **Expecting a binary-search index to stay invariant after prepending elements**, which shifts indices.
23. **Running Dijkstra on negative-weight graphs**, violating preconditions.
24. **Scaling weights without checking overflow**, corrupting distances.
25. **Using overly loose tolerances**, hiding numerical bugs.
26. **Asserting bitwise float equality across valid rounding reorderings**, causing false failures.
27. **Having T mutate the original array in-place**, breaking independence of before/after comparisons.
28. **Running O(n²) oracles on huge inputs**, stalling CI.
29. **Equating high assertion counts with 100% coverage**, which is false.
30. **Failing to save counterexamples as regression tests**, letting bugs return.
31. **Relying on only one MR**, which a mutant can satisfy accidentally.
32. **Never testing comparison-sign mutants**, failing to verify test power.
33. **Confusing pure-operation idempotence with side-effecting API idempotence.**
34. **Reordering dependent stateful operations** and expecting invariants to hold.
35. **Failing to separate deterministic outputs from nondeterministic metadata**, miscomparing outputs.
36. **Failing to isolate test environments**, causing flaky runs.
37. **Never testing T itself against an oracle**, hiding bugs in T.
38. **Violating sorted/connected/nonnegative preconditions in transformed inputs.**
39. **Mixing strict and nondecreasing specs**, giving wrong expectations.
40. **Treating finite tests as mathematical proofs**, overclaiming.

## 21. Self-Check Questions

**Q1.** What does property-based testing verify?

**Answer:** Required properties holding across many generated inputs, rather than hardcoded expected values for a few examples.

**Q2.** How does metamorphic testing differ from unit testing?

**Answer:** It checks relationships between outputs of original and transformed inputs, often without knowing the exact ground-truth output upfront.

**Q3.** What is the oracle problem?

**Answer:** Difficulty determining the exact expected output for large or complex inputs.

**Q4.** What is differential testing?

**Answer:** Comparing an implementation against an independent solution to the same spec, typically a slow oracle on small inputs.

**Q5.** Must an MR always keep the output identical?

**Answer:** No; output may change predictably by a formula such as `+1` or `×k`.

**Q6.** How does strict LIS differ from nondecreasing LIS?

**Answer:** Strict uses `<`, whereas nondecreasing allows `≤`.

**Q7.** What is the strict LIS of `[1,1]`?

**Answer:** 1.

**Q8.** Why does shifting all values by c preserve LIS?

**Answer:** It preserves `<` across all pairs, provided no overflow occurs.

**Q9.** Why does scaling by k>0 preserve LIS?

**Answer:** A strictly increasing affine map preserves value order.

**Q10.** Does scaling by k<0 preserve LIS?

**Answer:** No; `[1,2,3]` becomes `[-1,-2,-3]`, turning 3 into 1.

**Q11.** What does coordinate compression preserve?

**Answer:** `<` and `=`, keeping strict LIS length unchanged.

**Q12.** How does adjacent duplication affect strict LIS?

**Answer:** Leaves length unchanged, because two equal copies cannot both appear in a strictly increasing subsequence.

**Q13.** How does prepending `min−1` affect LIS?

**Answer:** Increases length by exactly 1 when the new value is representable.

**Q14.** How does appending `max+1` affect LIS?

**Answer:** Increases length by exactly 1 when the new value is representable.

**Q15.** Does sorting the input preserve strict LIS length?

**Answer:** No; the sample array has LIS 3 yet sorting yields LIS 5.

**Q16.** Why include an O(n²) oracle?

**Answer:** To catch bugs in the fast solution via an independent algorithm on small inputs.

**Q17.** Why isn't the translation MR enough to catch the nondecreasing mutant?

**Answer:** The mutant also preserves output under value shifts, even though its base output is wrong.

**Q18.** Why use a seed?

**Answer:** To replay failing random inputs deterministically.

**Q19.** What is shrinking?

**Answer:** Reducing a counterexample while preserving both the failure and preconditions.

**Q20.** Why check overflow inside MRs?

**Answer:** Overflow can invert ordering, invalidating the mathematical relation.

**Q21.** 1,200 tests with six MRs yield how many relation assertions?

**Answer:** 7,200.

**Q22.** Running the oracle on original plus six transformed inputs yields how many comparisons?

**Answer:** 8,400.

**Q23.** Name a useful MR for nonnegative shortest paths.

**Answer:** Bijective vertex relabeling with corresponding source/target remapping preserves distances.

**Q24.** If a program passes all MRs, is it guaranteed bug-free?

**Answer:** No; MRs verify specific relations on finite tested inputs.

**Q25.** What should you do with a shrunk counterexample?

**Answer:** Keep it as a permanent regression test.

## 22. Hands-On Practice

**Exercise 1 — Proof:** prove independently that translation and coordinate compression preserve strict LIS on all precondition-satisfying inputs.

**Exercise 2 — Counterexamples:** construct three tiny inputs refuting "reversing / permuting / negative scaling preserves strict LIS."

**Exercise 3 — Mutation:** replace `tails[mid]<x` with `tails[mid]<=x`. Find the minimal counterexample and identify which MRs still PASS on this mutant.

**Exercise 4 — Shrinking:** implement a slice-deleting shrinker for inputs failing the mutant, recomputing transformed inputs at every step.

**Exercise 5 — Sort testing:** generate random arrays, assert sortedness, multiset conservation, idempotence, and permutation invariance; add stability checks with record payloads.

**Exercise 6 — Graph relabel:** generate nonnegative graphs and verify Dijkstra before/after bijective vertex renaming preserves source–target distances.

**Exercise 7 — Binary search:** shift sorted arrays and query targets by c to check boolean existence invariance, and construct a counterexample breaking an invalid index-invariance MR after insertion.

**Exercise 8 — Floating point:** design a justified tolerance for a geometry algorithm; test NaN, Infinity, large magnitudes, and tricky rounding cases.

**Exercise 9 — CI:** integrate fixed examples, fixed seeds, logged rotating seeds, small oracles, shrinking, and mutation checks.

## 23. Conclusion

**Property-based testing** asks "what must always hold across all valid inputs?", while **metamorphic testing** asks "after a proved input transformation, how must the output relate?" Both are especially valuable when ground-truth outputs are hard to compute directly.

For **strict LIS**, translation, positive affine scaling, coordinate compression, and adjacent duplication **preserve length**. Prepending a strict minimum or appending a strict maximum **increases length by exactly one**. Arbitrary permutations, reversals, and negative scaling **do not preserve it** in general.

A reliable test suite needs more than high assertion counts: it requires **explicit specs and preconditions, proved MRs, independent oracles where feasible, reproducible random seeds, counterexample shrinking and regressions, mutation checks, and boundary data**. Metamorphic testing offers powerful evidence, yet never replaces correctness proofs or independent verification.
