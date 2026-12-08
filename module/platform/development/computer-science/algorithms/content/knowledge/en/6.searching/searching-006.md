# Lower Bound and Upper Bound

When searching in a **sorted sequence**, the question is not always "does the value `x` exist?". We often need the **first occurrence position**, the **position right after the last occurrence**, the **number of elements equal to a value**, or **how many elements lie within a range**. The two operations **lower bound** and **upper bound** form the foundation for answering these questions via binary search, even when the sequence contains many duplicate values.

This lesson focuses on **positional meaning**, **the sortedness requirement**, **loop invariants**, **off-by-one-free proofs**, **applications**, **complexity**, and a standalone Java 17+ example. In this context, "lower bound" and "upper bound" name **two position-finding operations**, not the asymptotic complexity bounds `Ω(f(n))` or `O(f(n))` in algorithm analysis.

## 1. Exact definitions on an ascending array

Given an array `a` of length `n`, **sorted nondecreasingly**: `a[0] ≤ a[1] ≤ ... ≤ a[n−1]`. Indexing starts at `0`.

- **`lowerBound(a, x)`:** The smallest index `i` such that `a[i] ≥ x`.
- **`upperBound(a, x)`:** The smallest index `i` such that `a[i] > x`.

If no index satisfies the condition, both functions return **`n`**, the position immediately after the last element. For an empty array, `n=0` so both return `0`.

Think of them as **two split points** in a sorted sequence:

- Before `lowerBound(x)`, every element is **less than** `x`.
- From `lowerBound(x)` onward, every element is **greater than or equal to** `x`.
- Before `upperBound(x)`, every element is **less than or equal to** `x`.
- From `upperBound(x)` onward, every element is **greater than** `x`.

Thus the sequence is partitioned into three **half-open** segments:

```text
[0, lowerBound(x))             : values < x
[lowerBound(x), upperBound(x)) : values = x
[upperBound(x), n)             : values > x
```

The notation `[l, r)` means **inclusive of index `l` and exclusive of index `r`**. This convention handles empty intervals, intervals ending at `n`, and counting via endpoint subtraction cleanly.

**Remember:** "upper bound" returns the **first index greater than `x`**, not the last index equal to `x`. The last index equal to `x` is `upperBound(x)−1` **if and only if `x` actually exists**.

## 2. Visual example with duplicate values

Given:

```text
Index:  0  1  2  3  4  5
Value:  1  2  2  2  4  7
```

| Value `x` | `lowerBound(x)`: first `≥x` | `upperBound(x)`: first `>x` | Count `=x` |
| --- | ---: | ---: | ---: |
| `0` | `0` | `0` | `0` |
| `1` | `0` | `1` | `1` |
| `2` | `1` | `4` | `3` |
| `3` | `4` | `4` | `0` |
| `4` | `4` | `5` | `1` |
| `7` | `5` | `6` | `1` |
| `9` | `6` | `6` | `0` |

Example `x=2`: the first `2` is at index `1`, and the last is at index `3`. Thus `lowerBound(2)=1` and `upperBound(2)=4`. The interval of elements equal to `2` is `[1,4)`, containing exactly `4−1=3` elements.

Example `x=3`: no element equals `3`. The first position containing a value **at least `3`** is `4`, and the first position containing a value **greater than `3`** is also `4`. Equal bounds are not an error; that index is the **insertion point for `3`** that preserves order.

Example `x=9`: no element is `≥9` or `>9`. Both functions return `n=6`; this is the insertion index at the end, and **you must not access `a[6]`**.

## 3. Why can binary search be used?

Binary search is not merely "comparing the middle value". It requires a **predicate monotonic with respect to index**, having the shape:

```text
false false false ... false true true ... true
                         ^
                    first true
```

On a nondecreasing array:

- `P_lower(i) = (a[i] >= x)` is `false` in the prefix and `true` in the suffix. The first `true` position is the lower bound.
- `P_upper(i) = (a[i] > x)` also has the form `false ... true`. The first `true` position is the upper bound.

If all evaluations are `false`, the answer is `n`. If the condition is true right at the first element, the answer is `0`.

**Mandatory precondition:** The array must be sorted by the **same ordering relation used in the search comparisons**. If the array is unsorted, the `false ... true` pattern is not guaranteed, and the algorithm may skip valid positions. For descending arrays, **change the comparison condition** or define bounds via the corresponding comparator.

Do not mechanically use `a[i] == x` as a "first true" condition: in `[1,2,2,3]`, it produces `false, true, true, false`, which is **not monotonic**. Use `>=` or `>` to locate the **boundaries** of the group of equal values.

## 4. Binary search template with a half-open interval

Use two variables `lo` and `hi` to hold the **candidate interval `[lo, hi)`**. Start with `lo=0` and `hi=n`. Each step picks `mid = lo + (hi−lo)/2` (integer division), then discards one half that cannot hold the desired boundary.

### Lower bound — first element `≥x`

```java
static int lowerBound(int[] a, int x) {
    int lo = 0;
    int hi = a.length;
    while (lo < hi) {
        int mid = lo + (hi - lo) / 2;
        if (a[mid] < x) {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }
    return lo;
}
```

If `a[mid] < x`, by ascending order **all indices from `lo` through `mid` have values less than `x`**, so none can be the lower bound; discard `mid` and continue at `mid+1`.

Conversely, if `a[mid] >= x`, `mid` **could be the answer itself**. Keep `mid` in the candidate interval by setting `hi=mid`; never use `hi=mid−1` in this half-open template.

### Upper bound — first element `>x`

```java
static int upperBound(int[] a, int x) {
    int lo = 0;
    int hi = a.length;
    while (lo < hi) {
        int mid = lo + (hi - lo) / 2;
        if (a[mid] <= x) {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }
    return lo;
}
```

Only change the left-branch condition from `a[mid] < x` to `a[mid] <= x`. Elements **equal to** `x` are also excluded from the upper bound target region, so the result always lands **after the entire group equal to `x`**.

**Why compute `mid` this way?** `(lo+hi)/2` can overflow the integer type if the sum is large. `lo+(hi−lo)/2` avoids adding two large indices; here `0≤lo≤hi≤n`, so `hi−lo` is nonnegative and never exceeds the array length.

**When does it stop?** When `lo==hi`, the interval `[lo,hi)` is empty; the boundary is determined. Because the loop uses `lo<hi`, `a[n]` is never accessed even when `n` is a valid answer.

## 5. Correctness proof for lower bound

Let `b` be the desired lower-bound position. To prove the algorithm does not merely "seem right", we prove the invariant across every iteration:

1. `0 ≤ lo ≤ hi ≤ n`.
2. For all `i<lo`, `a[i] < x`: positions on the left **definitely fail** the condition.
3. For all `i≥hi` and `i<n`, `a[i] ≥ x`: positions on the right **definitely satisfy** the condition.
4. The transition boundary `b` always lies in the **closed interval `[lo,hi]`**; `hi=n` is valid when no element qualifies.

**Initialization.** `lo=0` and `hi=n`. Both excluded outer regions are empty, so their claims hold; `b` certainly lies in `[0,n]`.

**Maintenance.** Pick `mid` in `[lo,hi)`:

- If `a[mid]<x`, since the array is ascending, every `i≤mid` satisfies `a[i]<x`. Setting `lo=mid+1` does not exclude `b`; the entire newly discarded prefix fails the condition.
- If `a[mid]≥x`, every `i≥mid` satisfies `a[i]≥x`. Setting `hi=mid` retains `mid` without excluding `b`; every position from the new `hi` rightward satisfies the condition.

**Termination.** Whenever `lo<hi`, we have `lo≤mid<hi`. The left branch increases `lo` by at least one; the right branch decreases `hi` by at least one. The width `hi−lo` is a strictly decreasing nonnegative integer, so the loop terminates.

**Correct result.** At termination, `lo=hi=p`. Every index before `p` is less than `x` and every index from `p` to the end is greater than or equal to `x`. Thus `p` is the **first index satisfying `a[i]≥x`**, or `p=n` if none exists.

The upper bound proof is **completely analogous**, changing the clauses to: every `i<lo` has `a[i]≤x` and every `i≥hi` has `a[i]>x`. The result is the first boundary with value `>x`.

The crucial point is **not discarding candidate `mid` in the "condition already met" branch**. The bug `hi=mid−1` in this template can skip over the very first qualifying position.

## 6. Problems derived directly from the two bounds

Given a nondecreasing array of length `n`, let `L=lowerBound(a,x)` and `U=upperBound(a,x)`:

| Question | Formula / condition | Note |
| --- | --- | --- |
| Does value `x` appear? | `L<n && a[L]==x` | Check `L<n` before accessing |
| First position equal to `x` | `L` if present | If absent, do not treat `L` as an occurrence |
| Last position equal to `x` | `U−1` if present | Return not-found sentinel if `L==U` |
| Number of elements less than `x` | `L` | Exactly `L` elements sit at `0..L−1` |
| Number of elements ≤ `x` | `U` | `[0,U)` holds exactly the values `≤x` |
| Number of elements equal to `x` | `U−L` | Equals 0 if absent |
| Number of elements greater than `x` | `n−U` | Can be 0 |
| Number of elements ≥ `x` | `n−L` | Can be `n` |
| Last index with value `<x` | `L−1` | `−1` indicates none exists |
| Last index with value `≤x` | `U−1` | `−1` indicates none exists |
| Insertion position for `x` **before** equal values | `L` | Inserting at `L` preserves nondecreasing order |
| Insertion position for `x` **after** equal values | `U` | Inserting at `U` also preserves nondecreasing order |

### Counting elements in a value range

To count elements in the **closed interval `[low,high]`**, with `low≤high`:

```text
count(low <= a[i] <= high)
  = upperBound(a, high) - lowerBound(a, low)
```

Reason: `lowerBound(low)` is the first boundary of values that can belong to the range; `upperBound(high)` is the boundary right after the last values that can belong to the range. Their difference is the length of the index span holding values inside the range.

Example `a=[1,2,2,2,4,7]`, `[low,high]=[2,4]`: `lowerBound(2)=1` and `upperBound(4)=5`, so `5−1=4` elements fall in the range (`2,2,2,4`).

If `low>high`, the value range is empty and the convention is `0`; check this before subtracting bounds. Avoid the trick `lowerBound(high+1)` when `high` is an `int`: `high+1` can **overflow** at `Integer.MAX_VALUE`. Using `upperBound(high)` directly is safer.

### Finding the span of all duplicates

The index interval **`[L,U)`** consists precisely of the elements equal to `x`. To process each copy, iterate `i` from `L` to `U−1`. To check if there is only one copy, check `U−L==1`. To check if there are at least two copies, check `U−L>=2`.

For example, in the duplicate table above, `x=2` has `L=1`, `U=4`, giving exactly three occurrences at `1,2,3`. This is a much clearer way to handle duplicates than finding **one** arbitrary position.

## 7. General pattern: first true on a monotonic condition

Both bounds are instances of the problem:

> Given a predicate `P(i)` that transitions from `false` to `true` at most once as the index increases, find the smallest index `i` where `P(i)` is true; if none exists, return `n`.

General Java template:

```java
// Illustrative snippet: predicate.test(i) must have shape false...true.
static int firstTrue(int n, java.util.function.IntPredicate predicate) {
    int lo = 0;
    int hi = n;
    while (lo < hi) {
        int mid = lo + (hi - lo) / 2;
        if (predicate.test(mid)) {
            hi = mid;
        } else {
            lo = mid + 1;
        }
    }
    return lo;
}
```

Applications:

- Lower bound: `P(i) = (a[i] >= x)`.
- Upper bound: `P(i) = (a[i] > x)`.
- First index where prefix sum reaches threshold `T`: `P(i) = (prefix[i] >= T)` **only when** prefix sums are nondecreasing, e.g., when all terms are nonnegative.
- Minimum capacity or time to finish a job: define `P(k) = "completable within threshold k"`; use binary search only after proving monotonicity: if threshold `k` suffices, every larger threshold also suffices.

Never blindly apply binary search to a predicate shaped `false,true,false`, or where higher thresholds can flip from true back to false. **Proving monotonicity** is the engineering prerequisite for searching the "minimum feasible answer".

### What if the array is sorted descending?

With `a=[9,7,7,4,1]`, do not reuse the ascending condition verbatim. If you need the **first index with value `≤7`** in a descending array, the predicate is `a[i]≤7` and the boundary is `1`. The first index with value `<7` is `3`.

In general, for objects with comparator `cmp`, lower bound under the **order defined by `cmp`** means "first index with `cmp(a[i],x) >= 0`", and upper bound means "first index with `cmp(a[i],x) > 0`". The array must be sorted with **that exact comparator**; with a reversed comparator, "less than" here means **according to the comparator**, not necessarily ordinary numerical value.

## 8. Java 17+: implementation, edge cases, and reference checks

The following program uses an `int[]` array **sorted nondecreasingly**, returning indices under the `[0,n]` convention. It **does not mutate the array** during boundary searches. The final check function generates all arrays of length `0..5` from `−1,0,1`, sorts each array, and compares `lowerBound`/`upperBound` against linear scanning across five targets `−2..2`.

Save the entire code in **`BoundSearchDemo.java`**:

```java
import java.util.Arrays;

public class BoundSearchDemo {
    // Array must be sorted nondecreasingly.
    // Returns first index with a[i] >= x; if none, returns a.length.
    static int lowerBound(int[] a, int x) {
        int lo = 0;
        int hi = a.length;
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (a[mid] < x) {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }
        return lo;
    }

    // Returns first index with a[i] > x; if none, returns a.length.
    static int upperBound(int[] a, int x) {
        int lo = 0;
        int hi = a.length;
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (a[mid] <= x) {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }
        return lo;
    }

    static boolean contains(int[] a, int x) {
        int first = lowerBound(a, x);
        return first < a.length && a[first] == x;
    }

    static int countEqual(int[] a, int x) {
        return upperBound(a, x) - lowerBound(a, x);
    }

    // Count within closed value range [low, high].
    static int countInClosedRange(int[] a, int low, int high) {
        if (low > high) {
            return 0;
        }
        return upperBound(a, high) - lowerBound(a, low);
    }

    // Exhaustive cross-check on small inputs.
    static int checkSmallCases() {
        int representations = 1;
        int checked = 0;
        for (int n = 0; n <= 5; n++) {
            for (int encoded = 0; encoded < representations; encoded++) {
                int[] a = new int[n];
                int code = encoded;
                for (int i = 0; i < n; i++) {
                    a[i] = code % 3 - 1;
                    code /= 3;
                }
                Arrays.sort(a);

                for (int x = -2; x <= 2; x++) {
                    int expectedLower = 0;
                    while (expectedLower < a.length
                            && a[expectedLower] < x) {
                        expectedLower++;
                    }

                    int expectedUpper = 0;
                    while (expectedUpper < a.length
                            && a[expectedUpper] <= x) {
                        expectedUpper++;
                    }

                    int actualLower = lowerBound(a, x);
                    int actualUpper = upperBound(a, x);
                    if (actualLower != expectedLower
                            || actualUpper != expectedUpper) {
                        throw new AssertionError(
                            "input=" + Arrays.toString(a)
                            + ", x=" + x
                            + ", expected=[" + expectedLower + ","
                            + expectedUpper + "]"
                            + ", actual=[" + actualLower + ","
                            + actualUpper + "]");
                    }
                    checked++;
                }
            }
            representations *= 3;
        }
        return checked;
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 2, 2, 4, 7};
        int[] before = a.clone();

        for (int x : new int[]{0, 2, 3, 7, 9}) {
            System.out.println(
                "x=" + x
                + ": lower=" + lowerBound(a, x)
                + ", upper=" + upperBound(a, x)
                + ", count=" + countEqual(a, x)
                + ", found=" + contains(a, x));
        }

        System.out.println("Count [2,4]: "
                           + countInClosedRange(a, 2, 4));
        System.out.println("Count [5,2]: "
                           + countInClosedRange(a, 5, 2));
        System.out.println("Last < 2: " + (lowerBound(a, 2) - 1));
        System.out.println("Last <= 2: " + (upperBound(a, 2) - 1));

        int[] empty = {};
        System.out.println("Empty: "
                           + lowerBound(empty, 3) + ", "
                           + upperBound(empty, 3));
        int[] extremes = {Integer.MIN_VALUE, Integer.MAX_VALUE};
        System.out.println("Upper(MAX_VALUE): "
                           + upperBound(extremes, Integer.MAX_VALUE));

        System.out.println("Input unchanged: "
                           + Arrays.equals(a, before));
        System.out.println("Exhaustive small check: OK ("
                           + checkSmallCases() + " queries)");
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac -encoding UTF-8 BoundSearchDemo.java
java BoundSearchDemo
```

Stdout:

```text
x=0: lower=0, upper=0, count=0, found=false
x=2: lower=1, upper=4, count=3, found=true
x=3: lower=4, upper=4, count=0, found=false
x=7: lower=5, upper=6, count=1, found=true
x=9: lower=6, upper=6, count=0, found=false
Count [2,4]: 4
Count [5,2]: 0
Last < 2: 0
Last <= 2: 3
Empty: 0, 0
Upper(MAX_VALUE): 2
Input unchanged: true
Exhaustive small check: OK (1820 queries)
```

**Explanation of the small test:** `1+3+9+27+81+243=364` arrays are generated (before sorting, sequences may differ even if they match after sorting). Each array is tested with `5` target values, yielding `364×5=1,820` queries. The baseline scans left to right to find the first `≥x` and first `>x`. Both methods must return the exact same indices across all small queries.

This testing catches off-by-one errors, especially on empty or duplicate inputs, yet **does not replace the loop-invariant proof** above. The code uses `int` to compute `mid` safely via index difference and never performs `x+1`, so it handles `Integer.MAX_VALUE`.

## 9. Comparison with binary search returning an arbitrary index

Java provides `Arrays.binarySearch(a, x)` on ascending arrays. When a value appears multiple times, the result is **one matching index**, with no guarantee of being the first or last occurrence. Therefore you cannot directly use the positive return value in place of `lowerBound` or `upperBound` to count copies or locate the entire run equal to `x`.

If the value does not exist, `Arrays.binarySearch` returns `-(insertionPoint)-1`, where `insertionPoint` is the insertion index preserving order (the first position greater than the target when no element equals it). However, this negative encoding **differs** from the lower/upper bound API in this lesson: our functions always return an integer from `0` to `n`, even when `x` is absent.

What matters is not the function name, but the **return contract**. If an API only returns "present or not", do not infer bound positions. If an API returns "one found position", do not assume it is the **first/last** position in a duplicate group.

### In the Java Collections library

`Collections.binarySearch(list, key)` also focuses on finding one matching position and encoding the insertion point when missing; it does not directly provide both bounds for duplicates. For a `List` without efficient random access (like a linked list), repeated calls to `get(mid)` can make total time worse than on an array or `ArrayList`. When claiming `O(log n)` for binary search, both **sorted data** and **cheap middle-element access** are required.

## 10. Cost, preprocessing, and multiple queries

On a sorted array with `O(1)` indexed access:

- Each lower bound or upper bound call shrinks the candidate interval by at least half, thus using **`O(log(n+1))` time** and **`O(1)` auxiliary space** in an iterative implementation.
- Counting elements equal to `x` takes **two** binary searches; the total remains `O(log n)`.
- Counting elements in value range `[low,high]` also needs two bounds; the total remains `O(log n)`.
- If all `k` elements equal to `x` must be listed, finding the bounds is `O(log n)`, but **outputting `k` elements costs an additional `Ω(k)` time**.

If the input is **unsorted**, you must account for copying (if the original must stay intact) and sorting upfront: typically `O(n log n)` time and at least `O(n)` space for a copy, plus `O(q log n)` for `q` queries. With a single query and a small array, an `O(n)` linear scan may be simpler and avoid sort overhead. With thousands of queries on static data, sorting once and querying both bounds many times is often worthwhile.

Bounds remain meaningful only while the data order **stays valid**. Adding, deleting, or modifying elements can break sortedness; you must maintain an ordered data structure or re-sort before querying. If insertions/deletions happen frequently, an array may incur `O(n)` shifting cost per update even though finding the insertion point is `O(log n)`. In such cases, consider an ordered structure tailored to the update and query profile.

**Do not confuse with complexity bounds.** In algorithm analysis, `O(f(n))` is an upper bound on cost growth, `Ω(f(n))` is a lower bound, and `Θ(f(n))` describes a tight bound. Here, `lowerBound` and `upperBound` are **indices partitioning a sequence under a comparison relation**. An operation named "lower bound" can itself have `O(log n)` time complexity.

## 11. Common pitfalls

**1. Confusing `<` and `<=`.** Lower bound skips values **less than** `x`; upper bound also skips values **equal to** `x`. A single-character difference directly impacts duplicate counts.

**2. Returning the last index instead of the position past the end.** Upper bound returns `U`; to get the last index equal to `x`, use `U−1` **after verifying existence**. If `x` is absent, `U−1` may point to a different element.

**3. Accessing `a[n]` when the result equals `n`.** `n` is a **valid sentinel** for "no qualifying element found", not a valid array index. Check `L<n && a[L]==x` to verify presence.

**4. Mixing closed and half-open interval conventions.** `[lo,hi)` goes with `hi=n`, `while(lo<hi)`, `hi=mid`. `[lo,hi]` uses a different rule set. Never drop a line from one template into the other without re-proving it.

**5. Discarding `mid` when it might be the answer.** In the `a[mid]>=x` branch of lower bound, `mid` may be the very first qualifying position; using `hi=mid−1` in the half-open template can drop the answer.

**6. Failing to verify the array is sorted.** Passing one random test does not guarantee the predicate is monotonic. Descending arrays or custom comparators require matching definitions and comparison conditions.

**7. Using `x+1` instead of upper bound.** When `x=Integer.MAX_VALUE`, `x+1` wraps around to `Integer.MIN_VALUE` for `int`; moreover, there is no clear "next value" for many data types. Search directly using `a[mid]>x`.

**8. Forgetting empty, single-element, and all-equal arrays.** These cases expose `hi=n−1` mistakes, non-progressing loops, or out-of-bounds accesses.

**9. Assuming binary search is always faster than scanning.** On unsorted data, single queries, or slow random-access structures, the setup cost for binary search can outweigh its benefits.

**10. Using one result from `Arrays.binarySearch` to infer the whole duplicate span.** The library does not promise the first or last occurrence. Call both bound searches when boundaries are required.

## 12. Practice exercises

**Exercise 1 — Hand trace.** With `a=[-3,-1,-1,0,0,0,5]`, compute lower/upper bound for `−4,−1,0,1,5,6`. From these, determine the occurrence counts of `−1` and `0`.

*Hint:* `lowerBound(0)=3`, `upperBound(0)=6`, count of `0` is `3`.

**Exercise 2 — Range counting.** On the array above, count elements in `[-1,0]`, `[1,4]`, and `[5,Integer.MAX_VALUE]`. Explain why `upperBound(high)−lowerBound(low)` should be used instead of `lowerBound(high+1)−lowerBound(low)`.

*Hint:* The three results are `5`, `0`, `1` respectively.

**Exercise 3 — Invariant proof.** Write the three invariant clauses of lower bound: left positions fail, right positions satisfy, answer lies between. Prove each update branch and termination.

**Exercise 4 — Reverse direction.** Given `a=[9,7,7,4,1]` sorted descending, define "first position `≤x`" and "first position `<x`" for `x=7`. Write the corresponding condition in the `firstTrue` template and compute both results.

*Hint:* `1` and `3`; comparison direction differs from ascending.

**Exercise 5 — Differential test generation.** Use a linear scan as an oracle for both bounds. Generate arrays with many duplicates, plus empty inputs; compare results with binary search for `x` less than min, equal to min, in between, equal to max, and greater than max. Discuss why tests are helpful yet cannot replace a general proof.

**Exercise 6 — Query scale.** Given `n=100,000` unsorted values and `q=10,000` queries counting elements equal to `x`. Compare the cost of sorting once plus `q` dual-bound lookups against scanning the whole array per query. State the assumption that data does not mutate across queries.

**Exercise 7 — Searching an answer via predicate.** A problem has a time threshold `T`. If completable within `T`, every larger threshold is also completable. Define predicate `feasible(T)` and explain how to find the smallest feasible integer time using the `firstTrue` template, including when no feasible threshold exists in the given domain.

## 13. Checklist for correct application

Before writing lower/upper bound in a new problem, verify:

1. Is the data **already sorted under the right comparator**? If not, what is the preparation cost?
2. Do you need the first position `>=x` or `>x`? Or the last position `<x` / `<=x` derived from the two bounds?
3. When no qualifying element exists, does the API return `n` and does the caller check bounds before accessing the array?
4. Does the search interval use `[lo,hi)` consistently with `hi=n`, `while(lo<hi)`, `hi=mid`?
5. Is the index condition **monotonic false→true**? If not, binary search with this template is unfounded.
6. Are duplicates, empty inputs, extreme numeric values, or inverted value ranges `low>high` accounted for?
7. Have you verified invariant, termination, correctness, and accounted for sorting, multiple queries, updates, and output volume in performance comparisons?

**Completion criteria:** You can state in words and notation `lowerBound(x)=first i with a[i]>=x`, `upperBound(x)=first i with a[i]>x`, trace duplicate examples by hand, prove the half-open loop, write off-by-one-free Java 17+ code, and use both bounds to search, count, or insert with accurate cost analysis.