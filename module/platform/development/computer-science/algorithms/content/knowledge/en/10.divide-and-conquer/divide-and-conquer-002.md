# Base Cases and Ensuring Size Reduction

In **divide and conquer**, a large problem is split into subproblems, each is solved, and the results are combined. For this approach to be a finite and correct algorithm, two questions must be answered before writing any recursive call:

1. **When does it stop?** This is the **base case** and the action that returns a result directly.
2. **Why does every subsequent call move closer to the base case?** This is the **size-reduction guarantee** measured by a clear metric.

If you have a base case but one branch still receives the original problem unchanged, the program can recurse infinitely and throw a `StackOverflowError`. If the size shrinks but you lack handling for the smallest case or empty boundary, the program can still access invalid indices or compute the wrong result.

This lesson belongs to the **Divide and Conquer** group of Computer Science Algorithms. We will use **half-open array ranges `[lo, hi)`**, merge sort, and finding the maximum value as examples, then extend the reasoning to binary search, Quicksort, and other divide-and-conquer problems.

## 1. Distinguishing Termination, Correctness, and Complexity

Three properties are often confused:

- **Termination:** calls eventually return instead of recursing forever.
- **Correctness:** the return value or mutated array satisfies the specification, even when the input is empty or contains duplicates.
- **Complexity:** the total number of operations and the amount of memory/stack used.

An algorithm that reduces size by 1 each step **may terminate** yet still have `O(n)` recursion depth. An algorithm that halves the size typically has `O(log n)` depth, yet total time still depends on the **number of subproblems** and the combine cost. Thus, proving "size decreases" is only part of the argument—it does not automatically prove `O(log n)` time.

The right mental framework is: **input domain specification → base case → progress metric → division → strict reduction proof → combine step → proof by induction → testing**.

## 2. Choosing a Non-Negative Metric to Prove Progress

Suppose a function operates on an array range **`[lo, hi)`**, consisting of positions `i` satisfying `lo ≤ i < hi`. Requiring **`0 ≤ lo ≤ hi ≤ a.length`**, define:

~~~text
m = hi - lo
~~~

Because the bounds are valid, `m` is a **non-negative** integer. This metric `m` is called a *variant* or *ranking function* when used to prove termination.

To prove recursion is finite, every call not yet at a base case must only invoke subproblems with a metric **strictly smaller** than the parent's `m`, and the work performed at each node must also be finite.

Specifically, when `m ≥ 2`, choose:

~~~text
mid = lo + (hi - lo) / 2
left  = [lo, mid)
right = [mid, hi)
~~~

Integer division rounds down. We have **`lo < mid < hi`** whenever `m ≥ 2`, so:

- Left length = `mid − lo = floor(m/2)`, lying in `[1, m − 1]`.
- Right length = `hi − mid = ceil(m/2)`, lying in `[1, m − 1]`.
- The two ranges do not overlap and their union equals the parent range.

Because no infinite strictly decreasing sequence of non-negative integers exists, every recursive path must eventually reach a range with `m` equal to `0` or `1`. This reasoning is known as **well-foundedness** of the recursion metric.

**Note:** "average size reduction" is not enough for a termination proof. You must know that **every individual recursive call** reduces the metric. When an algorithm uses multiple parameters, you may need a composite metric or a lexicographic pair, though the principle of strict progress remains the same.

## 3. Base Cases Must Match the Specification, Not Just Be an Arbitrary `if`

For the range `[lo, hi)`, `m = hi − lo` has three cases to distinguish:

| Case | Element Count | Meaning Across Problems |
| --- | ---: | --- |
| **`m = 0`** | 0 | Sorting an empty range: already done; sum: usually returns 0; max: usually has no valid result |
| **`m = 1`** | 1 | Sorting: already done; sum: returns the element; max: returns that element |
| **`m ≥ 2`** | At least 2 | Can be split into two non-empty subranges, both smaller than the parent |

Therefore, the base case **is not identical across all problems**:

- For merge sort, empty ranges and single-element ranges are already sorted: use **`if (m <= 1) return`**.
- For range sum, `0` is the additive identity, so an empty range can return `0` if the specification allows it.
- For range maximum, you cannot return `0` for an empty array: for example, `[-5, -2]` has max `= -2`, not `0`. You must reject empty arrays or define a special result type.
- In the recursive max Java example, the public method **rejects `n = 0`** with an `IllegalArgumentException`; thus the internal helper only receives `m ≥ 1`, making **`m = 1`** a valid base case.

The base case must also **return the right type and right value**, not merely prevent stack overflow. Stopping early with a wrong value still makes the algorithm wrong.

## 4. Half-Open Splitting Rules: No Skips, No Double Processing

When using `[lo, hi)`, split points must follow one consistent convention:

~~~text
solve(lo, hi):
    m = hi - lo
    if m <= 1:
        return appropriate base result
    mid = lo + m / 2
    leftResult  = solve(lo, mid)
    rightResult = solve(mid, hi)
    return combine(leftResult, rightResult)
~~~

The left range covers `lo..mid − 1`, and the right range covers `mid..hi − 1`. The two ranges are **adjacent, disjoint**, and cover all `m` elements of the parent range.

The formula `mid = lo + (hi − lo) / 2` also avoids computing a large `lo + hi` sum in situations bounded by `int` indices. In Java, valid array indices are non-negative and `hi ≥ lo`, so `hi − lo` is directly meaningful.

**Example with `m = 5`:** `[0, 5)` splits into `[0, 2)` with 2 elements and `[2, 5)` with 3 elements; next `[0, 2)` splits into `[0, 1)` and `[1, 2)`, while `[2, 5)` splits into `[2, 3)` and `[3, 5)`. The `[3, 5)` branch splits into `[3, 4)` and `[4, 5)`. Every leaf has one element, and each position `0..4` belongs to exactly one leaf.

## 5. Call Tree and Proof of Size Reduction

For five elements, the splitting tree can be drawn as:

~~~text
[0, 5)  m=5
├── [0, 2)  m=2
│   ├── [0, 1)  m=1  -> base
│   └── [1, 2)  m=1  -> base
└── [2, 5)  m=3
    ├── [2, 3)  m=1  -> base
    └── [3, 5)  m=2
        ├── [3, 4)  m=1  -> base
        └── [4, 5)  m=1  -> base
~~~

Along every parent → child edge, `m` decreases: from 5 to 2 or 3; from 3 to 1 or 2; from 2 to 1. No child ever receives a range of the same size as its parent.

We must prove this **for all `m ≥ 2`**, not just `m = 5`. That is why the `floor(m/2)` and `ceil(m/2)` formulas matter more than a specific diagram.

Even though both child calls execute, the program runs them sequentially; on a single call stack at any moment, only **one ancestor chain** exists. This explains why call stack memory generally scales with **tree depth**, not total node count.

## 6. Merge Sort: Base Case and Combine Step

Merge sort splits `[lo, hi)` into two halves, sorts each half, and **merges** the two sorted halves into one sorted range.

**Contract:** for any non-null `int` array, the final result resides in the input array itself, sorted in non-decreasing order while preserving the multiplicity of every value. Empty and single-element ranges already satisfy the contract.

**Structure:**

1. If `hi − lo ≤ 1`, return.
2. Compute `mid` inside the range ensuring **`lo < mid < hi`**.
3. Recursively sort `[lo, mid)` and `[mid, hi)`.
4. Merge the two sorted ranges into a buffer and copy the result back into `[lo, hi)`.

Merge invariant: the elements written to the buffer from `lo` to `write − 1` are the smallest elements taken from the two halves in non-decreasing order; both `left` and `right` pointers only move forward. When one half finishes, the remainder of the other half is already sorted and simply copied over.

In the code, when two values are equal, **`a[left] <= a[right]`** favors the left half's element. Extending this pattern to keyed records while keeping record copying intact is the principle behind **stable merging**. For primitive `int` values, two equal integers have no distinct identity to observe stability.

## 7. Divide-and-Conquer Maximum: Same Split, Different Base Case

Finding the maximum illustrates that the split can match merge sort while the specification and base case differ completely.

- **Precondition:** array is non-null and non-empty.
- **Base case:** `m = 1`, return `a[lo]`.
- **Divide step:** for `m ≥ 2`, split `[lo, hi)` into two non-empty subranges.
- **Combine step:** return `Math.max(leftMax, rightMax)`.
- **Side effects:** leaves the array unchanged.

For `a = [7, −2, 7, 3, 0]`, the left half's max is 7 and the right half's max is also 7, giving 7. For an empty range, there is no witness element for the maximum value, so the demo API **throws `IllegalArgumentException`** instead of assuming max `= 0`.

The key takeaway is not "add one more base case", but **choose a base case compatible with the combine operation**. Sum has an identity element `0` for empty ranges; maximum over integers has no finite identity in `int` if all inputs are valid and no special result wrapper is used.

## 8. Java 17+: Two Standalone Runnable Examples

The following program includes **`mergeSort`** and **`maxDivideConquer`**, sharing the same half-open range convention while using different base cases. Public methods guard against `null` inputs; max also guards against empty arrays. Merge sort allocates a single shared buffer of size `n` and reuses it across all calls, avoiding allocating a new array at every recursion level.

Save the complete code below as **`DivideConquerTermination.java`**:

~~~java
import java.util.Arrays;

public final class DivideConquerTermination {
    private DivideConquerTermination() {
    }

    private static void requireArray(int[] a) {
        if (a == null) {
            throw new IllegalArgumentException("array must not be null");
        }
    }

    public static void mergeSort(int[] a) {
        requireArray(a);
        int[] temp = new int[a.length];
        sort(a, temp, 0, a.length);
    }

    private static void sort(int[] a, int[] temp, int lo, int hi) {
        int length = hi - lo;
        if (length <= 1) {
            return;
        }

        int mid = lo + (hi - lo) / 2;
        sort(a, temp, lo, mid);
        sort(a, temp, mid, hi);
        merge(a, temp, lo, mid, hi);
    }

    private static void merge(int[] a, int[] temp,
                              int lo, int mid, int hi) {
        int left = lo;
        int right = mid;
        int write = lo;

        while (left < mid && right < hi) {
            if (a[left] <= a[right]) {
                temp[write++] = a[left++];
            } else {
                temp[write++] = a[right++];
            }
        }
        while (left < mid) {
            temp[write++] = a[left++];
        }
        while (right < hi) {
            temp[write++] = a[right++];
        }
        System.arraycopy(temp, lo, a, lo, hi - lo);
    }

    public static int maxDivideConquer(int[] a) {
        requireArray(a);
        if (a.length == 0) {
            throw new IllegalArgumentException("maximum of empty array");
        }
        return max(a, 0, a.length);
    }

    private static int max(int[] a, int lo, int hi) {
        int length = hi - lo;
        if (length == 1) {
            return a[lo];
        }

        int mid = lo + (hi - lo) / 2;
        int leftMax = max(a, lo, mid);
        int rightMax = max(a, mid, hi);
        return Math.max(leftMax, rightMax);
    }

    private static void checkOne(int[] original) {
        int[] expected = original.clone();
        Arrays.sort(expected);
        int[] actual = original.clone();
        mergeSort(actual);
        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError(
                "Sort mismatch: " + Arrays.toString(original)
            );
        }

        if (original.length > 0) {
            int expectedMax = original[0];
            for (int value : original) {
                expectedMax = Math.max(expectedMax, value);
            }
            if (maxDivideConquer(original) != expectedMax) {
                throw new AssertionError(
                    "Max mismatch: " + Arrays.toString(original)
                );
            }
        }
    }

    private static void verifySmallArrays() {
        int[] alphabet = {-2, 0, 2};
        int checked = 0;

        for (int length = 0; length <= 6; length++) {
            int combinations = 1;
            for (int i = 0; i < length; i++) {
                combinations *= alphabet.length;
            }

            for (int code = 0; code < combinations; code++) {
                int[] values = new int[length];
                int rest = code;
                for (int i = 0; i < length; i++) {
                    values[i] = alphabet[rest % alphabet.length];
                    rest /= alphabet.length;
                }
                checkOne(values);
                checked++;
            }
        }

        checkOne(new int[] {
            Integer.MAX_VALUE, Integer.MIN_VALUE, 0,
            Integer.MAX_VALUE
        });
        checkOne(new int[] {8, 7, 6, 5, 4, 3, 2, 1});
        checkOne(new int[] {1, 2, 3, 4, 5, 6, 7, 8});

        System.out.println("Verified " + checked + " generated arrays: PASS");
        System.out.println("Additional edge cases: PASS");
    }

    public static void main(String[] args) {
        int[] numbers = {7, -2, 7, 3, 0};
        System.out.println("max = " + maxDivideConquer(numbers));
        mergeSort(numbers);
        System.out.println("sorted = " + Arrays.toString(numbers));

        int[] empty = {};
        mergeSort(empty);
        System.out.println("empty sorted = " + Arrays.toString(empty));

        try {
            maxDivideConquer(empty);
            throw new AssertionError("Empty max should be rejected");
        } catch (IllegalArgumentException expected) {
            System.out.println("empty max rejected = true");
        }

        System.out.println(
            "single max = " + maxDivideConquer(new int[] {-8})
        );
        verifySmallArrays();
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac DivideConquerTermination.java
java DivideConquerTermination
~~~

Exact program output:

~~~text
max = 7
sorted = [-2, 0, 3, 7, 7]
empty sorted = []
empty max rejected = true
single max = -8
Verified 1093 generated arrays: PASS
Additional edge cases: PASS
~~~

The line **`Verified 1093 generated arrays: PASS`** comes from the test harness generating every sequence of length 0 to 6 over the value set `{-2, 0, 2}`. The number of arrays tested is:

~~~text
3^0 + 3^1 + 3^2 + 3^3 + 3^4 + 3^5 + 3^6
= 1 + 3 + 9 + 27 + 81 + 243 + 729
= 1093.
~~~

For each sequence, merge sort is compared against `Arrays.sort` on a copy; when non-empty, divide-and-conquer max is compared against linear max. Then the program tests ascending arrays, descending arrays, and arrays containing `Integer.MIN_VALUE`/`Integer.MAX_VALUE`. Passing indicates coverage of this specific test suite and **does not replace a correctness proof for all arrays**.

## 9. Proving Termination Using Metric `m`

For merge sort, the input domain invariant is `0 ≤ lo ≤ hi ≤ n`. The metric **`m = hi − lo`** is a non-negative integer.

- **`m = 0` or `m = 1`:** the function returns immediately with no recursive call.
- **`m ≥ 2`:** `mid = lo + floor(m/2)`, so the two calls have sizes `floor(m/2)` and `ceil(m/2)`, both in `[1, m − 1]`.
- Each call executes a finite number of operations to split, recurse, and merge; both `while` loops in `merge` advance pointers or `write` within finite bounds.

Since every recursive path carries a strictly decreasing sequence of `m` down to `1`, all calls terminate. No cycle can ever return to the same parent range.

For `maxDivideConquer`, the public method only enters the helper when `n ≥ 1`. Hence **`m = 1`** is both reachable and sufficient as the base case; when `m ≥ 2`, both children have strictly smaller `m` and are at least `1`. The entire recursion terminates.

**Proving termination is only half the job:** you must still prove that the subranges cover the data properly, the combine step is valid, and input constraints are handled according to specification.

## 10. Proving Correctness by Induction on Size

**Merge sort:** assume every range shorter than `m` is sorted correctly and preserves its multiset of elements.

- If `m ≤ 1`, the range is already non-decreasing and its multiset is preserved.
- If `m ≥ 2`, both subranges are shorter than `m`, so by the inductive hypothesis they are sorted and preserve their elements.
- The `merge` step always picks the smaller of the two front unconsumed elements (or the left element on ties), so the output is non-decreasing; every element from both halves is taken exactly once. Thus the parent range is both sorted and multiset-preserving.

**Divide-and-conquer max:** for `m = 1`, `a[lo]` is the maximum of the range. For `m ≥ 2`, the max of the union of two disjoint ranges equals **`max(max of left half, max of right half)`**; by the inductive hypothesis, both subcalls return the true max of their halves, so `Math.max` produces the true max of the entire range.

In both problems, a split satisfying size reduction plays **two roles**: guaranteeing termination and enabling the inductive hypothesis on each subproblem.

## 11. Complexity: Size Reduction Does Not Mean `O(log n)` Time

At each level of merge sort, the total number of elements participating in merges is `O(n)`. Since the range is roughly halved and there are `O(log n)` levels, we have:

~~~text
T(n) = T(floor(n/2)) + T(ceil(n/2)) + O(n), n >= 2
T(0) = O(1), T(1) = O(1)
=> T(n) = O(n log n) for n >= 2.
~~~

- **Merge sort time:** `O(n log n)` for `n ≥ 2`.
- **Merge sort auxiliary space:** `O(n)` for the buffer, plus `O(log n)` call stack from balanced splitting, so total auxiliary space remains `O(n)`.
- **Divide-and-conquer max time:** `O(n)`, since each element becomes a leaf and combining max at each node takes `O(1)`.
- **Divide-and-conquer max auxiliary space:** `O(log n)` stack from near-halving, without an `O(n)` buffer.

If an algorithm calls only **one** branch of size `n/2` per step with `O(1)` work, runtime can be `O(log n)`, like binary search. If it calls **two** branches of size `n/2` with `O(n)` combine work, runtime is `O(n log n)`, like merge sort. If it reduces `n` to `n − 1` each step and does `O(n)` work, runtime can be `O(n²)`, even though it still terminates.

When describing complexity, clearly separate **recursion depth**, **total node count**, and **work per node**. A binary splitting tree does not turn every algorithm on that tree into an `O(log n)` algorithm.

## 12. Common Mistakes That Cause Infinite Recursion or Wrong Results

| Mistake | Example / Cause | How to Fix by Reasoning? |
| --- | --- | --- |
| Base case only checks `m = 1` | Calling sort on empty range has `m = 0`, `mid = lo`; a branch stays empty | For sort, use `m ≤ 1` |
| Splitting does not shrink child | With `m = 2` and `mid = lo + 1`, calling `[lo, mid + 1)` repeats `[lo, hi)` | Prove `m(child) < m(parent)` for every branch |
| Mixing interval conventions | One function uses `[lo, hi)`, helper uses `[lo, hi]` | Document inclusive vs. exclusive bounds explicitly |
| Skipping or duplicating an index | Using `[lo, mid)` and `[mid + 1, hi)` drops `mid` | Prove the two subranges are disjoint and cover the parent |
| Wrong base case value | Returning `0` for max on empty or single-element ranges | Derive base case from the specification and combine operator |
| Missing bounds guard | Accessing `a[mid]` when `m = 0` | Check `m` and indices before reading |
| Checking size reduction on only one branch | One call shrinks while the other gets the original range | Inspect **all** recursive calls |
| Terminates but too deep | Reducing `n` to `n − 1` millions of times | Estimate stack depth, balance splits, or use a loop |
| Wrong combine step | Concatenating two sorted halves instead of merging | Prove the combine postcondition |
| Index overflow | Computing `mid` from `lo + hi` near integer limits | Use `lo + (hi − lo) / 2` |

**Small counterexamples are valuable:** with `m = 2`, if you mistakenly split into `[lo, mid + 1)` and `[mid, hi)`, the left branch has length 2, equal to the parent. Just a two-element array suffices to expose a termination bug; you do not need huge arrays.

## 13. Applying These Ideas to Binary Search and Quicksort

**Binary search:** after inspecting the middle element, you continue on only the one half that cannot be eliminated. Depending on the variant, the new range may be `[lo, mid)` or `[mid + 1, hi)`, but it must be strictly smaller than the old range. Base cases and outputs differ between "find an element equal to target" and "find the lower-bound position". You cannot copy update formulas blindly without stating the invariant.

**Quicksort with Lomuto:** partitioning places the pivot at a fixed index `p`, then recurses on two ranges excluding `p`: `[lo, p − 1]` and `[p + 1, hi]` with closed intervals. For `n ≥ 2`, both ranges have fewer than `n` elements.

**Quicksort with Hoare:** partitioning typically returns a **boundary index `j`**, not the pivot's final resting spot. You must use ranges compatible with Hoare's convention—for example `[lo, j]` and `[j + 1, hi]` with closed intervals—while ensuring partitioning cannot return a boundary that leaves either branch equal to the whole range. Never mechanically swap Hoare's partition into Lomuto's recursion bounds.

**Fast exponentiation:** for a non-negative exponent `e`, the base case `e = 0` returns `1`, and recursing on `floor(e/2)` strictly reduces the exponent for every `e ≥ 1`. The combine step must handle even and odd `e`. This is divide and conquer over **an integer**, not an array slice, yet the shrinking metric `e` still proves termination.

**General rule:** every variant must have a **progress metric and base case compatible** with its own problem structure.

## 14. Edge Cases Worth Testing

| Input / Scenario | Merge sort | Divide-and-conquer max |
| --- | --- | --- |
| Empty array `[]` | Returns empty array | `IllegalArgumentException` |
| Single element `[−8]` | Keeps `[−8]` | `−8` |
| Two elements `[3, 1]` | `[1, 3]` | `3` |
| Odd length `[7, −2, 7, 3, 0]` | `[−2, 0, 3, 7, 7]` | `7` |
| Equal values `[2, 2, 2]` | Keeps all three `2`s | `2` |
| Already ascending `[1, 2, 3]` | Preserves order | `3` |
| Already descending `[3, 2, 1]` | `[1, 2, 3]` | `3` |
| Negative numbers `[−5, −2, −7]` | `[−7, −5, −2]` | `−2` |
| `int` extremes `[MIN_VALUE, MAX_VALUE]` | `[MIN_VALUE, MAX_VALUE]` | `MAX_VALUE` |
| `null` | `IllegalArgumentException` | `IllegalArgumentException` |

Testing should observe **both correctness and termination**. While some bugs fail immediately with stack overflow even on small calls, bugs where size shrinks too slowly may still pass small tests. Therefore, pair tests with a size-reduction proof and formulaic boundary checks rather than running just a few arrays.

When encountering a `StackOverflowError`, do not blindly raise the stack limit or insert an arbitrary `if`. Ask: does the metric shrink across **every branch**; is the base case reachable; could the code accidentally recurse on the exact same original range?

## 15. Design Checklist and Practice Exercises

Before writing a divide-and-conquer function:

1. **Lock down the contract:** what inputs are valid, what is the output, and how are empty and `null` inputs handled?
2. **Define the subproblem:** e.g., `solve(a, lo, hi)` operates on `[lo, hi)`, not an unspecified slice.
3. **Choose a progress metric:** length `hi − lo`, unprocessed vertices, tree size, exponent, or an appropriate non-negative variable.
4. **Write the base case:** specify the exact smallest domain and specification-compliant return value.
5. **Prove the split:** every child lies within a valid domain; no elements are dropped or double-counted if partitioning is required.
6. **Prove strict reduction:** for every child, the metric must be strictly smaller than the parent's; do not rely on vague examples.
7. **Prove the combine step:** if all subcalls are correct, the parent result is correct.
8. **Analyze cost:** number of branches, size of each branch, combine work, recursion depth, and scratch space.
9. **Test:** empty, single, two elements, even/odd lengths, negatives, duplicates, type extremes, and invalid preconditions.

**Exercise 1 — Range sum:** implement `sum(a, lo, hi)` on `[lo, hi)`. Set base cases `m = 0` returning `0` and `m = 1` returning `a[lo]`; split at `mid` when `m ≥ 2` and sum the two results. Prove the subranges sum to the parent range and the metric strictly decreases.

**Exercise 2 — Fix a broken recursion:** suppose `sort` on `[lo, hi)` when `m ≥ 2` calls `sort(lo, mid + 1)` and `sort(mid, hi)`. For `m = 2`, draw the call tree and prove which branch fails to shrink. Fix it using `[lo, mid)` and `[mid, hi)`.

**Exercise 3 — Depth counting:** for an array of `n = 17`, list the maximum length at each recursion level when halving down to `m = 1`. Using that sequence, explain why depth grows as `log n` even though total calls can grow as `n`.

**Summary questions:** When is `m ≤ 1` right as a base case while `m = 1` is insufficient? Why does splitting into two parts labeled "halving" still fail to guarantee both children are smaller than the parent? Why does a termination proof not imply good runtime performance?

**Conclusion:** in divide and conquer, a recursive call is valid only when there is clear justification that it moves closer to a base case. **A sound base case + strict metric reduction on every branch + a correct combine step** form the foundation for designing algorithms that are finite, verifiable, and analyzable.
