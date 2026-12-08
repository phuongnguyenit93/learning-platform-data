# Counting Inversions with Merge Sort

An **inversion** is an ordered pair of positions in a sequence whose values are out of ascending order. Given an array `a` of length `n`, an index pair `(i, j)` is an inversion if and only if:

\[
0 \le i < j < n \quad \text{and} \quad a[i] > a[j].
\]

**Problem:** count the **total number of index pairs** satisfying the condition above. Return **a single count**, not a list of all pairs. Equal elements **do not form an inversion** because the comparison is `>`, not `>=`. Different occurrences of the same value are still distinct elements at different positions, so count by **index pairs**, not by distinct value pairs.

Example:

```text
Index:  0  1  2  3  4
Array: [2, 4, 1, 3, 5]

Inversion pairs (by value):
  (2,1)  from indices (0,2)
  (4,1)  from indices (1,2)
  (4,3)  from indices (1,3)

Total = 3.
```

Testing all `n(n - 1) / 2` index pairs yields a straightforward `O(n²)` approach. For large `n`, however, we can count faster using **divide and conquer** combined with the **merge step of Merge Sort**, achieving `O(n log n)` time.

The key insight is: when **both halves are sorted in ascending order**, a single comparison can count **many inversions at once**, without iterating over every pair.

## 1. Understanding "Inversion" Accurately

Consider several cases to pin down the problem contract:

| Initial Sequence | Inversion Count | Explanation |
|---|---:|---|
| `[]` | 0 | No index pairs |
| `[7]` | 0 | Single element forms no pairs |
| `[1,2,3,4]` | 0 | Already non-decreasing |
| `[4,3,2,1]` | 6 | Every pair `i < j` satisfies `a[i] > a[j]` |
| `[2,4,1,3,5]` | 3 | Pairs `(2,1)`, `(4,1)`, `(4,3)` |
| `[3,3,2,2]` | 4 | Each of the two `3`s precedes each of the two `2`s |
| `[2,2,2]` | 0 | Equal values are not counted |
| `[-1,-3,2]` | 1 | Only `-1 > -3` |
| `[2,1,2,1]` | 3 | Two copies of `2` form three pairs with trailing `1`s |

Inversion count can be interpreted as a measure of **how far a sequence is from non-decreasing order**. The inversion count is `0` if and only if the sequence is already non-decreasing. The maximum count over `n` elements is:

\[
\frac{n(n-1)}{2},
\]

achieved when all elements are **distinct** and strictly decreasing. With duplicate values, some pairs cannot be inversions, so the maximum for that multiset can be lower than the formula above.

**Note:** inversions do not have to be **adjacent** elements. In `[3, 1, 2]` there are two inversions, `(3, 1)` and `(3, 2)`, even though only one adjacent pair is out of order in the original array. Counting only adjacent inversions does not solve the problem.

## 2. Splitting the Problem into Three Pair Categories

Suppose we are processing the half-open index range `[lo, hi)` of the array, choosing the midpoint:

```text
mid = lo + (hi - lo) / 2

Left range:  [lo, mid)
Right range: [mid, hi)
```

Every inversion pair in the range belongs to **exactly one** of three categories:

1. **Left-half inversions:** both `i` and `j` lie in `[lo, mid)`.
2. **Right-half inversions:** both indices lie in `[mid, hi)`.
3. **Cross inversions:** `i` lies in the left half and `j` lies in the right half. Because every left index is smaller than every right index, `i < j` holds automatically; we only need `a[i] > a[j]`.

Since these three categories are **disjoint and cover all pairs**, we have:

\[
\text{inv}(lo,hi)
= \text{inv}(lo,mid)
+ \text{inv}(mid,hi)
+ \text{cross}(lo,mid,hi).
\]

We recursively count inversions in each half while **sorting each half** so that the merge step can quickly count cross inversions.

This combines two tasks in one function:

- Return the **inversion count** of the range in its pre-sorted state.
- Rearrange that range into **non-decreasing order** so higher-level merges run efficiently.

Understand that sorting is an **auxiliary mechanism** for counting; it is not the primary answer. If the API requires preserving the input, count on a copy.

## 3. The Core Insight: Counting Cross Pairs During Merge

Suppose both halves are sorted in ascending order:

```text
Left:  [2, 4]
Right: [1, 3, 5]

While merging in ascending order:
  2 > 1  → take 1 from right half; add 2 inversions
           since both remaining 2 and 4 on the left are > 1.
  2 <= 3 → take 2 from left half; add nothing.
  4 > 3  → take 3 from right half; add 1 inversion
           since only 4 remains on the left and 4 > 3.
  4 <= 5 → take 4 from left half; add nothing.
  Then take 5.

Merged array: [1, 2, 3, 4, 5]
Cross inversions: 2 + 1 = 3.
```

During the merge step, we maintain:

- `i` pointing to the first unprocessed element of the left half `[lo, mid)`.
- `j` pointing to the first unprocessed element of the right half `[mid, hi)`.
- `write` pointing to the next position in the temporary array.
- Both halves sorted in **non-decreasing** order.

At each step:

**Case A — `a[i] <= a[j]`**

Copy `a[i]` into the temporary array and increment `i`. Because `a[j]` is the **smallest remaining** value in the right half and `a[i] <= a[j]`, `a[i]` is not greater than any remaining element on the right. Thus **no cross inversions** start at `a[i]` with unprocessed right elements. Add nothing.

The **`<=`** comparison is critical: on ties, take from the left first so equal elements are not miscounted as inversions. This also makes the merge stable with respect to original order, though stability is not required solely to return the count.

**Case B — `a[i] > a[j]`**

Copy `a[j]` into the temporary array and increment `j`. Because the left half is sorted, every remaining element at indices `i, i + 1, ..., mid - 1` satisfies:

\[
a[i] \le a[i+1] \le \cdots \le a[mid-1],
\]

so whenever `a[i] > a[j]`, **all `mid - i` unprocessed elements of the left half are also greater than `a[j]`**. Each of those elements originally appeared before `a[j]` across the two halves, forming a cross inversion.

Therefore, add **`mid - i`** in a single step, not `1`.

```java
if (a[i] <= a[j]) {
    temp[write++] = a[i++];
} else {
    inversions += mid - i;   // Count all remaining left elements > a[j].
    temp[write++] = a[j++];
}
```

Once one side runs out of elements, copy the remaining elements from the other side. Do not add any more inversions when copying the remainder, because **every cross pair that needed counting was already accounted for** when the right element was merged ahead of larger remaining left elements.

Finally, copy the merged segment from the temporary array back into the main array so `[lo, hi)` is sorted for the parent recursion level.

## 4. Concrete Walkthrough: Splitting and Merging `[2, 4, 1, 3, 5]`

We split along the midpoint boundary:

```text
                        [2,4,1,3,5]
                        /         \
                    [2,4]        [1,3,5]
                    /   \         /   \
                  [2]   [4]     [1]   [3,5]
                                          / \
                                        [3] [5]
```

At the lowest level, single-element ranges have **0 inversions** and are already sorted.

- Merge `[2]` with `[4]`: no cross inversions; left becomes `[2, 4]`.
- Merge `[3]` with `[5]`: no cross inversions; segment becomes `[3, 5]`.
- Merge `[1]` with `[3, 5]`: no cross inversions; right becomes `[1, 3, 5]`.
- Merge `[2, 4]` with `[1, 3, 5]`:
  - `2 > 1`, add `2`;
  - `2 <= 3`, add nothing;
  - `4 > 3`, add `1`;
  - remaining elements produce no further cross inversions.

The sum from both halves is `0 + 0`, cross pairs are `3`, so the final answer is **`3`**.

The key point is that we count relative to the **original relative positions between recursive halves**, not pairs in the sorted array at the end. Sorting eliminates all inversions as a side effect, while the **accumulator variable** has preserved the exact inversion count of the initial input.

## 5. Runnable Java 17+ Program

The example below intentionally provides two distinct APIs:

- `countInversions(input)`: **leaves the original array unchanged**; copies before counting and sorting.
- `countAndSort(a)`: counts inversions in the initial order and **sorts the passed array in place**. This still allocates an **`O(n)` temporary array**, so do not describe it as "in-place sort with `O(1)` auxiliary space".

Both return `long` to hold counts that can exceed `int` range. `null` input is rejected with `IllegalArgumentException`; empty arrays, single elements, and duplicates are all valid.

Save the complete program to **`InversionCountDemo.java`**:

```java
import java.util.Arrays;

public final class InversionCountDemo {
    private InversionCountDemo() {
    }

    // Preserves the input array; returns its inversion count.
    public static long countInversions(int[] input) {
        if (input == null) {
            throw new IllegalArgumentException("input must not be null");
        }
        int[] copy = Arrays.copyOf(input, input.length);
        return countAndSort(copy);
    }

    // Returns the inversion count of a as passed in,
    // and sorts a in ascending order upon completion.
    public static long countAndSort(int[] a) {
        if (a == null) {
            throw new IllegalArgumentException("array must not be null");
        }
        int[] temp = new int[a.length];
        return sortAndCount(a, temp, 0, a.length);
    }

    // Half-open range [lo, hi): lo is inclusive, hi is exclusive.
    // Upon return: a[lo..hi) is sorted and the inversion count is exact.
    private static long sortAndCount(
            int[] a, int[] temp, int lo, int hi) {
        if (hi - lo <= 1) {
            return 0L;
        }

        int mid = lo + (hi - lo) / 2;

        long count = sortAndCount(a, temp, lo, mid);
        count += sortAndCount(a, temp, mid, hi);

        // Both halves [lo,mid) and [mid,hi) are now sorted.
        int i = lo;
        int j = mid;
        int write = lo;

        while (i < mid && j < hi) {
            if (a[i] <= a[j]) {
                // Equal values are not inversions.
                temp[write++] = a[i++];
            } else {
                // a[i], ..., a[mid-1] are all > a[j].
                count += (long) (mid - i);
                temp[write++] = a[j++];
            }
        }

        while (i < mid) {
            temp[write++] = a[i++];
        }
        while (j < hi) {
            temp[write++] = a[j++];
        }

        // Copy back only the just-merged [lo,hi) range.
        System.arraycopy(temp, lo, a, lo, hi - lo);
        return count;
    }

    public static void main(String[] args) {
        int[] sample = {2, 4, 1, 3, 5};
        System.out.println("Sample count: "
                + countInversions(sample));
        System.out.println("Original: "
                + Arrays.toString(sample));

        int[] work = Arrays.copyOf(sample, sample.length);
        System.out.println("Count and sort: "
                + countAndSort(work));
        System.out.println("Sorted: "
                + Arrays.toString(work));

        System.out.println("Duplicates: "
                + countInversions(new int[] {3, 3, 2, 2}));
        System.out.println("All equal: "
                + countInversions(new int[] {7, 7, 7}));
        System.out.println("Already sorted: "
                + countInversions(new int[] {1, 2, 2, 3}));
        System.out.println("Reverse five: "
                + countInversions(new int[] {5, 4, 3, 2, 1}));
        System.out.println("Mixed signs: "
                + countInversions(new int[] {-1, -3, 2}));
        System.out.println("Empty: "
                + countInversions(new int[0]));
        System.out.println("Singleton: "
                + countInversions(new int[] {42}));

        // Requires long: 100000 * 99999 / 2 > Integer.MAX_VALUE.
        int n = 100_000;
        int[] reverse = new int[n];
        for (int index = 0; index < n; index++) {
            reverse[index] = n - index;
        }
        System.out.println("Reverse 100000: "
                + countInversions(reverse));
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac InversionCountDemo.java
java InversionCountDemo
```

**Exact output:**

```text
Sample count: 3
Original: [2, 4, 1, 3, 5]
Count and sort: 3
Sorted: [1, 2, 3, 4, 5]
Duplicates: 4
All equal: 0
Already sorted: 0
Reverse five: 10
Mixed signs: 1
Empty: 0
Singleton: 0
Reverse 100000: 4999950000
```

Explanation of notable results:

- `countInversions(sample)` returns `3` while **`sample` remains `[2, 4, 1, 3, 5]`**, because the method copies first.
- `countAndSort(work)` returns the same `3` and turns `work` into `[1, 2, 3, 4, 5]`. Calling `countAndSort(work)` again right afterward returns `0`, because the **input order changed on the second call**.
- `[3, 3, 2, 2]` has four inversions: both positions holding `3` precede both positions holding `2`. The two equal `3`s do not form an inversion with each other, nor do the two `2`s.
- `[7, 7, 7]` and `[1, 2, 2, 3]` have `0` inversions because no pair of indices satisfies `a[i] > a[j]`.
- A reversed sequence of `100,000` distinct values has `100000 × 99999 / 2 = 4,999,950,000` inversions, exceeding `int`'s limit of `2,147,483,647`; `long` is required to store this result.

### Why Use `long` Instead of `int`?

The maximum number of index pairs is `n(n - 1) / 2`. Even at `n = 65,537`, that reaches `2,147,516,416`, exceeding `Integer.MAX_VALUE = 2,147,483,647`. Using an `int` counter will **overflow and produce wrong answers** even if partitioning and merging logic are completely sound.

In the code, `count` is `long` and incrementing casts `(long) (mid - i)`. Floating-point types are unnecessary. If you compute the theoretical upper bound for an `int` length `n`, cast **before multiplying**:

```java
long maxPossible = (long) n * (n - 1) / 2;
```

Writing `n * (n - 1)` in `int` before assigning to `long` can already overflow before the assignment occurs.

For Java arrays whose length `n` fits in `int`, the mathematical maximum pair count `n(n - 1) / 2` still fits comfortably inside `long`. Memory required to actually allocate a huge array is separate from the return type.

## 6. Proving Correctness by Induction

We prove the contract of `sortAndCount(a, temp, lo, hi)`:

> Upon return, `a[lo..hi)` is sorted in **non-decreasing** order, contains the exact multiset of elements present at the time of call, and the return value equals the **inversion count of the range as ordered before the call**.

**Base case:** if the range has length `0` or `1`, no pairs `i < j` exist. The method returns `0L` and the range is already sorted; the contract holds.

**Inductive hypothesis:** for both smaller halves, the recursive calls return the exact **internal** inversion counts of each half and leave each half sorted non-decreasingly without altering its multiset of values.

**Merge step:**

1. Every inversion in the range lies wholly in the left half, wholly in the right half, or crosses between them. These three sets of pairs are disjoint, so their counts sum without double-counting.
2. Internal inversions of the left and right halves were counted accurately by the inductive hypothesis.
3. When `a[i] <= a[j]`, the current left element forms no inversions with any remaining right element; leaving the counter unchanged is correct.
4. When `a[i] > a[j]`, every left element from `i` to `mid - 1` exceeds `a[j]`; they form **exactly `mid - i` cross pairs** discovered when `a[j]` is placed. Each right element is placed once, so each cross inversion is counted exactly once.
5. Always taking the smaller element (preferring left on ties) produces a non-decreasing temporary array. Copying back preserves all original values, changing only their order.

Hence `leftCount + rightCount + crossCount` equals the exact total inversion count, and the range is properly sorted. The contract holds for the current range. By induction, the root call `[0, n)` returns the inversion count of the entire original array.

### Merge Loop Invariant

Before each iteration:

- `temp[lo..write)` holds the smallest elements from the two halves in their proper multiplicities, in non-decreasing order.
- `a[i..mid)` and `a[j..hi)` are the unconsumed tails of the two sorted halves.
- `count` has recorded every cross inversion whose **right element** has already been written to the temporary array ahead of larger waiting left elements.

If one half runs out, the remaining tail is already ordered and introduces no uncounted cross inversions. Afterward, `write = hi` and the entire range is merged.

This correctness relies on two conditions: **both halves must be sorted before merging**, and **the inversion condition must be strict greater-than**. Dropping either condition invalidates adding `mid - i`.

## 7. Complexity: Why Is This Faster Than Two Nested Loops?

Let `T(n)` be the work for a range of length `n`. The two halves have total size `n`; the merge step visits each element a constant number of times, taking `Θ(n)`. This yields the approximate recurrence:

\[
T(n)=2T(n/2)+\Theta(n),
\]

which solves via the Master theorem or recursion tree to:

\[
T(n)=\Theta(n\log n) \quad (n\ge 2).
\]

When `n` is not a power of two, the halves can differ by one element; the asymptotic bound remains identical.

**Level-by-level intuition:** there are about `log₂ n` splitting levels. Across any single level, the total length of all merged ranges is at most `n`; thus total work is roughly `n × log₂ n`. Unlike brute force, this approach never loops separately for every individual inversion pair. A single `count += mid - i` step can count thousands of pairs at once when all remaining left elements exceed the current right element.

| Approach | Time | Auxiliary Space | Notes |
|---|---|---|---|
| Test all pairs `i < j` | `Θ(n²)` | `O(1)` | Simple, great as a small-input oracle |
| Merge-based counting as shown | `Θ(n log n)` for `n ≥ 2` | `Θ(n)` temp array; `O(log n)` stack | Counts while sorting; handles negatives and duplicates |
| Counting on a copy (`countInversions`) | `Θ(n log n)` for `n ≥ 2` | `Θ(n)` for copy and temp array | Preserves caller's array order |
| Fenwick Tree + coordinate compression | Typically `O(n log n)` | `O(n)` | Alternative when rank-based frequency queries are needed |

**Space:** the code allocates one `temp[]` of length `n` once for the entire recursion tree rather than allocating per merge. Recursion depth is `O(log n)`, so space beyond the input array is **`Θ(n)`**, dominated by `temp[]`. The non-mutating API also clones an `n`-element copy; asymptotically still `Θ(n)` with a larger constant factor.

**Not an in-place `O(1)` auxiliary-space sort:** although `countAndSort` mutates the passed array directly, it still uses `temp[]`. "Mutates the input array" and "in-place with constant extra space" are two distinct concepts.

### Time Budget Considerations

At `n = 100,000`, the number of pairs can reach roughly **5 billion**. Checking every pair requires roughly `5 × 10^9` checks in the worst case, easily timing out. Merge-based counting takes asymptotically `n log₂ n` steps. Never translate Big-O directly into exact seconds; actual runtime depends on JVM, CPU, memory, and data.

## 8. Alternative Counting Approaches and Practical Scenarios

### 8.1. Nested Loops: An Easy-to-Verify Baseline

Pseudocode:

```text
answer = 0
for i from 0 to n-1:
    for j from i+1 to n-1:
        if a[i] > a[j]:
            answer++
```

This uses `O(1)` auxiliary space and is trivial to prove correct because it visits every `i < j` pair once, yet takes `Θ(n²)` time. Useful for small `n` or for **differential testing** against divide and conquer.

If written in Java, `answer` should still be `long` even when the nested loops are simple.

### 8.2. Fenwick Tree (Binary Indexed Tree)

Another approach scans the sequence **from right to left**, recording counts of values seen so far. At `a[i]`, the number of inversions starting at `i` is simply how many elements **already seen on the right are strictly smaller than `a[i]`**.

After coordinate-compressing distinct values into ascending ranks `1..U`, a Fenwick Tree can:

1. Query the count of seen elements with rank **smaller than `rank(a[i])`**, i.e., `prefixSum(rank - 1)`.
2. Add that count to `answer`.
3. Increment the frequency at `rank(a[i])` by `1`.

Each query/update takes `O(log U)`; coordinate compression usually sorts values first, yielding `O(n log n)` total time. **Remember to query `rank - 1`**, not `rank`, to exclude equal values from inversions.

Fenwick Trees shine when the problem extends to dynamic frequency queries; for a static array needing a single inversion count, merging is a natural expression of **divide and conquer**.

### 8.3. Relationship to Adjacent Swaps

Every swap of **two out-of-order adjacent elements** reduces the inversion count by exactly `1`. Therefore, the inversion count equals the **minimum number of adjacent swaps** needed to sort the array into non-decreasing order. It is also the number of swaps standard Bubble Sort performs when swapping only when the left element strictly exceeds the right.

However, the inversion count does **not** equal the minimum number of swaps when **arbitrary** positions may be swapped; a long-distance swap can fix many inversions simultaneously. Do not confuse the two operations.

### 8.4. When the Problem Changes the Pair Definition

The standard condition is `i < j` and `a[i] > a[j]`. Changing it to `a[i] >= a[j]`, or a scaled inequality like `a[i] > 2 * a[j]`, creates a **different pair-counting problem**. Divide and conquer may still help, yet the comparison and cross-counting step must be redesigned; you cannot just flip `<=` to `<` inside merge and assume everything holds without proof.

For example, under **`>=`**, equal values count; if merging handles ties on the opposite side, you must verify every equal cross pair is counted **exactly once**. Special variants should be specified and proved individually.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Writing `a[i] >= a[j]` for standard inversions | Overcounts equal pairs | Enforce strict `a[i] > a[j]`; favor left on `a[i] <= a[j]` during merge |
| Adding `1` instead of `mid - i` when `a[i] > a[j]` | Misses remaining left elements also greater than `a[j]` | Add **`mid - i`** |
| Adding `hi - j` instead of `mid - i` | Wrong count because remaining right length is not left elements exceeding `a[j]` | Track that `mid` ends left half and `i` is left pointer |
| Counting pairs before halves are sorted | Cannot deduce all remaining left elements exceed `a[j]` | Recursively sort **both halves before** merging |
| Using `int` for the accumulator | Overflows past roughly 65k reversed elements | Return `long` and accumulate in `long` |
| Computing `n * (n - 1) / 2` in `int` before casting | Product overflows before assignment | Use `(long) n * (n - 1) / 2` |
| Wrong `[lo, hi)` bounds | Skips elements or reads out of bounds | Keep `mid` as start of right half, `hi` exclusive |
| Forgetting to copy `temp[lo..hi)` back to `a` | Parent merge receives an unsorted half | Copy back the merged range after each step |
| Allocating a new temp array per call | Excessive allocations hurting speed and memory | Allocate one shared `temp` and pass it down |
| Forgetting that counting API mutates array | Unexpectedly reorders caller's data | Separate non-mutating `countInversions` from `countAndSort` |
| Counting only adjacent pairs | Misses non-adjacent inversions | Count all pairs `i < j` |
| Testing only distinct elements | Hides equality-handling bugs | Test all-equal sequences and interleaved duplicates |
| Comparing ints via `a[i] - a[j]` | Can integer-overflow and flip sign | Use `<`, `>`, `<=` directly |

## 10. Systematic Differential Testing

You can verify the algorithm by writing a simple brute-force checker over all pairs for small `n`, then comparing against merge-based counting:

```java
// Reference snippet for differential testing, not a standalone program.
static long countBruteForce(int[] a) {
    long total = 0L;
    for (int i = 0; i < a.length; i++) {
        for (int j = i + 1; j < a.length; j++) {
            if (a[i] > a[j]) {
                total++;
            }
        }
    }
    return total;
}
```

Tests should cover:

1. **Boundaries:** empty array, one element, two elements in both orders.
2. **Ascending / descending:** returns `0` and `n(n - 1) / 2` when values are distinct.
3. **Duplicates:** all equal, duplicate pairs within one half, multiple copies spanning both halves.
4. **Negative and extreme values:** test `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, `-1`, `0` to catch comparison bugs.
5. **Non-mutation:** after `countInversions`, every element of the original array must remain untouched.
6. **Sorting on mutating API:** after `countAndSort`, the array must be non-decreasing and preserve the original **multiset of values**.
7. **Count overflow:** a reversed array of length `100,000` must report `4,999,950,000` inversions.

For randomly generated small arrays, compare `countInversions` against `countBruteForce`; on mismatch, print the array alongside expected and actual counts. Differential testing excels at catching off-by-one errors in `mid`, `<=` mistakes, and `temp` copy bugs. Still, **induction proofs and merge invariants** remain the general foundation for all valid inputs.

## 11. Practice Exercises

**Exercise 1 — List all pairs.** For `a = [4, 1, 3, 2]`, list every inversion explicitly, not just the count.

*Answer:* `(4, 1)`, `(4, 3)`, `(4, 2)`, `(3, 2)`, total **`4`**.

**Exercise 2 — Duplicates.** For `a = [2, 2, 1, 1]`, how many inversions exist? Do equal elements form pairs?

*Answer:* both `2`s precede both `1`s, giving `2 × 2 = 4` inversions; `(2, 2)` and `(1, 1)` are not counted.

**Exercise 3 — Counting during merge.** Given sorted halves `L = [1, 5, 8]` and `R = [2, 3, 9]`, record every point where `count` increases during merge.

*Answer:* when placing `2` from right, `5, 8` remain on left so add `2`; when placing `3`, `5, 8` still remain so add `2`; total cross inversions **`4`**.

**Exercise 4 — Time analysis.** Why do two recursive calls plus a linear merge produce `O(n log n)` rather than `O(n²)`? State the number of levels and total elements processed per level.

*Hint:* there are roughly `log₂ n` levels. Total length of merged ranges within a single level is `O(n)`; multiplying gives `O(n log n)`.

**Exercise 5 — Numeric range check.** Compute the maximum inversion count for `100,000` distinct integers. Does it fit in an `int`?

*Answer:* `100000 × 99999 / 2 = 4,999,950,000`, which exceeds `Integer.MAX_VALUE` and requires `long`.

**Exercise 6 — Distinguishing contracts.** Explain the difference between `countInversions(a)` and `countAndSort(a)` in the program. If `countAndSort(a)` is called twice in a row on the same array, what does the second call return?

*Answer:* the first clones the array so `a` stays unchanged; the second sorts `a` in non-decreasing order. After the first call, the array is sorted, so the second call returns **`0`**.

**Exercise 7 — Connection to swaps.** Given `[3, 1, 2]` with `2` inversions, find a shortest sequence of **adjacent** swaps to sort it ascending.

*Answer:* swap `[3, 1, 2] → [1, 3, 2] → [1, 2, 3]`, exactly **2** adjacent swaps.

## Key Takeaways

**An inversion is an index pair `i < j` with `a[i] > a[j]`; strict greater-than excludes equal pairs.** Splitting into two halves partitions all inversions into **left-internal, right-internal, or cross pairs**. Recursively count and sort each half; during merge, whenever `a[i] > a[j]`, **immediately add `mid - i`** because all remaining unprocessed left elements exceed the current right element.

In this way, merging both maintains the sorted order needed by parent levels and counts cross pairs, yielding **`Θ(n log n)`** time, **`Θ(n)`** auxiliary space, and a **`long`** result wide enough for large pair counts. Double-check **half-open bounds, equality handling, temporary array copying, and whether sorting mutates the caller's input**.
