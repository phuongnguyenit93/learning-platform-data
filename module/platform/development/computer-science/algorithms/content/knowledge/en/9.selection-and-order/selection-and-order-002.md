# The k-th Smallest Element Problem and Numbering Conventions

**The k-th smallest element problem** (also called the *k-th order statistic*) asks for the value at position `k` if the elements are arranged in non-decreasing order. We usually want that **value**, without necessarily sorting the entire sequence or returning a sorted copy.

The easiest thing to confuse is not the comparison itself, but the **numbering convention**: in problem statements, "k-th smallest" usually counts from **1**; in Java arrays, indices count from **0**. In addition, one must clarify **whether duplicate elements are counted multiple times or only distinct values are counted**.

Example with an unsorted sequence:

```text
Input:             [7, 2, 7, 4, 2, 9]
After sorting asc: [2, 2, 4, 7, 7, 9]
Rank   (1-based):   1  2  3  4  5  6
Index  (0-based):   0  1  2  3  4  5
```

If **counting every occurrence**, the `3`-rd smallest element is `4`, the `2`-nd smallest is `2`, and the `5`-th smallest is `7`. If the problem asks for the **`2`-nd smallest distinct value**, the result is `4`, because the distinct values in order are `[2,4,7,9]`.

These two interpretations are **not equivalent**, especially when the input contains many duplicates. One must decide clearly in the problem contract before choosing an algorithm.

## 1. Exact Definition and Numbering Conventions

Given an array `a` of `n` elements, `n>0`. Consider a permutation `b` of the elements in `a`, sorted in non-decreasing order:

```text
b[0] <= b[1] <= ... <= b[n - 1]
```

Under the **1-based rank** convention, the `k`-th smallest element is:

```text
kthSmallest(a, k) = b[k - 1], with 1 <= k <= n.
```

This is **selection**, not sorting itself. A selection algorithm may find just one value and leave the rest not fully sorted.

### Convention Conversion Table

| Meaning | Rank k (1-based) | Index in sorted array (0-based) |
|---|---:|---:|
| Smallest element | `1` | `0` |
| Second smallest element | `2` | `1` |
| Third smallest element | `3` | `2` |
| Last smallest element (largest) | `n` | `n - 1` |
| Largest element | `1` from the large end | `n - 1` |
| Second largest element | `2` from the large end | `n - 2` |
| k-th largest element | `k` from the large end | `n - k` |

In summary:

- **k-th smallest, 1-based rank:** index position `k - 1`.
- **k-th largest, 1-based rank:** index position `n - k` in an array sorted **ascending**.
- If an API directly accepts a **0-based target index `targetIndex`**, do not subtract `1` again.
- Valid ranks for counting with duplicates are `1 <= k <= n`. `k=0`, `k>n`, or an empty array **have no answer** under this contract.

If a problem uses "**k-th element**", "**index k**", or passes `k` from another API, read carefully whether it means **rank** or **array index**. Two variables are often named differently in code, such as `rank` (1-based) and `targetIndex` (0-based), to reduce off-by-one bugs.

### Duplicate Data: Rank with Duplicates or Distinct?

Consider `[7,2,7,4,2,9]`:

| k | k-th smallest **counting occurrences** | k-th smallest **by distinct value** |
|---:|---:|---:|
| 1 | 2 | 2 |
| 2 | 2 | 4 |
| 3 | 4 | 7 |
| 4 | 7 | 9 |
| 5 | 7 | Does not exist |
| 6 | 9 | Does not exist |

In the **standard order statistic** definition, duplicate elements still occupy **separate ranks**. A value `7` appearing twice occupies two positions in the sorted array. The "`k`-th smallest distinct value" problem is a different problem: duplicates' effects must be removed before or during selection.

**Value rank** and **specific element position** also differ: when multiple elements are equal, there is no single **original index** uniquely determined from the `k`-th smallest value alone. If the problem requires returning a **position in the input array**, a tie-breaking rule must be specified, such as preferring the earliest index, and original index information must be preserved.

## 2. How Is k-th Smallest Different from Similar Problems?

- **Find the k-th smallest value:** returns only a single value `v` at rank `k` counting all copies.
- **Find the k smallest elements:** returns a *multiset* of `k` elements (possibly unsorted); if there are multiple equal elements at the boundary, how specific elements are chosen must be specified when indices are needed.
- **Find the k-th smallest distinct value:** rank counted after collapsing equal values into one.
- **Find the k-th largest element:** count from the end of the ascending sorted list; convert `k` to index `n-k`.
- **Find the median:** one or two central ranks. For odd `n`, the order median is the `(n+1)/2`-th smallest. For even `n`, the median definition may choose the **lower median**, **upper median**, or the average of the two central values; know which one the problem requires.
- **Find percentiles/quantiles:** there are multiple interpolation standards and rank-selection conventions; do not assume every quantile formula corresponds to a single integer rank.

If only the `k`-th value is needed, **sorting the entire sequence may do more work than necessary**. This motivates using dedicated selection algorithms such as Quickselect.

## 3. Simplest Solution: Sort Then Index

Direct approach:

1. Sort a copy `b` of the array in non-decreasing order.
2. Ensure `1 <= k <= n`.
3. Return `b[k-1]`.

If the `k`-th largest is needed, return `b[n-k]`. If the `k`-th smallest distinct value is needed, scan the sorted array and increment a counter only when encountering a value different from the previous one.

**Pros:** concise, easy to verify, suitable when other ranks are also needed or the entire data must already be sorted. **Cons:** usually takes `O(n log n)` time with comparison sort; if copying the array to preserve the input, it needs `O(n)` auxiliary space. Once the sorted array exists, querying a specific rank takes only `O(1)` to read the value.

Note: sorting **directly on the input array** mutates its order. If the contract requires keeping the original array intact, copy it before sorting; do not silently modify data that the caller still needs.

## 4. Quickselect: Process Only the Side That Can Contain Rank k

**Quickselect** shares the **partition** step with Quicksort, but differs in that: after one partition, it continues processing **only the side containing the target index**, rather than recursing to sort both sides.

Set `targetIndex=k-1` (0-based). Choose a `pivot` value in the unprocessed segment and split the segment into:

- Elements `< pivot`.
- Elements `== pivot`.
- Elements `> pivot`.

With **three-way partitioning**, suppose after partitioning we obtain:

```text
[lo, lt)      [lt, gt]          (gt, hi]
  < pivot      == pivot          > pivot

targetIndex < lt          → search left side only
lt <= targetIndex <= gt   → answer equals pivot
targetIndex > gt          → search right side only
```

Because the regions are partitioned by **value**, every element on the left is smaller than every element in the equal-to-pivot region, and the equal region is smaller than every element on the right. Any rank belonging to the equal region has value `pivot`. If the target lies on the left or right, the other side **cannot contain the value of the sought rank**, so it can be discarded completely.

### Partition Example with Many Duplicates

Given `a=[7,2,7,4,2,9]` and `k=3`, meaning `targetIndex=2`. If `pivot=7` is chosen, a valid three-way partition can be:

```text
[2, 4, 2] | [7, 7] | [9]
  < 7     |  = 7   | > 7
indices:    0 1 2     3 4    5

targetIndex = 2 lies in the < 7 region.
Continue selecting only within indices [0, 2].
```

The next partition on `[2,4,2]` determines the third smallest is `4`. **There is no need to finish sorting the whole array.** The array after Quickselect might not be completely sorted, yet the returned value is still correct.

**Why choose three-way partitioning?** With very many copies equal to the pivot, all positions in the `== pivot` region are resolved immediately. Two-way partitioning can still be correct, but indices and duplicates must be handled carefully to avoid redundant work or degradation on duplicate data.

### Invariant of the Partition Phase

Within the active range `[lo,hi]`, maintain indices `lt`, `i`, `gt` so that always:

```text
[lo,lt)      [lt,i)          [i,gt]          (gt,hi]
 < pivot     == pivot        unexamined      > pivot
```

- When `a[i]<pivot`: swap `a[i]` with `a[lt]`, increment `lt` and `i`.
- When `a[i]==pivot`: increment `i`.
- When `a[i]>pivot`: swap `a[i]` with `a[gt]`, decrement `gt` but **do not increment `i`** because the element swapped from the end has not been classified yet.

Each step reduces the number of elements in the unexamined region, so partitioning terminates. Every swap operates only within the current range and preserves the multiplicity of every value.

### Complexity of Quickselect

If after each partition, the remaining part containing the answer has size at most a fixed fraction of the previous range, the operation count has the form:

```text
T(n) = T(c*n) + O(n), for some constant c < 1,
so T(n) = O(n).
```

If consecutive partitions eliminate very few elements, we can encounter:

```text
T(n) = T(n-1) + O(n) = O(n^2).
```

Choosing the pivot via **median of three** often improves behavior on many inputs, but **does not guarantee `O(n)` worst-case**. With an independently and uniformly randomly chosen pivot in the current range, Quickselect has **`O(n)` expected time**, though worst-case can still be `O(n²)`. A deterministic pivot strategy like **median of medians (BFPRT)** can achieve `O(n)` worst-case under standard comparison-model assumptions, at the cost of more complex implementation and potentially larger runtime constants.

The Quickselect below uses iteration and median-of-three to focus on the rank-selection mechanism. Because the algorithm partitions in-place and is non-recursive, **the auxiliary space of the Quickselect core is `O(1)`**. However, the API version that preserves the input array copies `n` elements first, making total auxiliary space **`O(n)`**.

## 5. Java 17+: A Runnable Program with Four Selection Approaches

The program clearly illustrates both conventions: the `rank` argument is always **1-based rank**, whereas `targetIndex` inside Quickselect is **0-based index**.

The program includes these methods:

- `kthSmallest(a,rank)`: returns the `rank`-th smallest value, **counting duplicates** and **not modifying the input array**.
- `kthSmallestInPlace(a,rank)`: same answer, but **allows reordering elements** in the passed array, using three-way partitioned Quickselect.
- `kthLargest(a,rank)`: returns the `rank`-th largest, counting duplicates, by converting `rank`.
- `kthDistinctSmallest(a,rank)`: returns the `rank`-th smallest **distinct** value after sorting a copy and skipping duplicates.
- `kthSmallestHeap(a,rank)`: uses a **max-heap of at most `rank` elements** as an alternative solution, convenient when `rank` is small and data is read sequentially.

For functions using occurrence-based rank, an empty array, `rank<1`, or `rank>n` is reported with `IllegalArgumentException`. For the distinct version, `rank` exceeding the number of **distinct values** is also invalid.

Save the file as **`KthSmallestDemo.java`**:

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.PriorityQueue;

public final class KthSmallestDemo {
    private KthSmallestDemo() {
    }

    private static void requireRank(int[] a, int rank) {
        if (a == null) {
            throw new IllegalArgumentException("array must not be null");
        }
        if (rank < 1 || rank > a.length) {
            throw new IllegalArgumentException(
                "rank must be between 1 and array length"
            );
        }
    }

    // 1-based rank, counting all duplicates.
    // Does not modify the input array.
    public static int kthSmallest(int[] a, int rank) {
        requireRank(a, rank);
        int[] copy = Arrays.copyOf(a, a.length);
        return kthSmallestInPlace(copy, rank);
    }

    // Quickselect core: 1-based rank -> 0-based targetIndex.
    // Array a may be reordered; NOT guaranteed to be sorted.
    public static int kthSmallestInPlace(int[] a, int rank) {
        requireRank(a, rank);

        int targetIndex = rank - 1;
        int lo = 0;
        int hi = a.length - 1;

        while (lo <= hi) {
            int mid = lo + (hi - lo) / 2;
            int pivot = medianOfThree(a[lo], a[mid], a[hi]);

            int lt = lo;
            int i = lo;
            int gt = hi;

            // [lo,lt) < pivot
            // [lt,i) == pivot
            // [i,gt] unexamined
            // (gt,hi] > pivot
            while (i <= gt) {
                if (a[i] < pivot) {
                    swap(a, i, lt);
                    i++;
                    lt++;
                } else if (a[i] > pivot) {
                    swap(a, i, gt);
                    gt--;
                    // Do not increment i: new a[i] is not classified yet.
                } else {
                    i++;
                }
            }

            if (targetIndex < lt) {
                hi = lt - 1;
            } else if (targetIndex > gt) {
                lo = gt + 1;
            } else {
                return a[targetIndex]; // Equals pivot.
            }
        }

        throw new IllegalStateException("unreachable for a valid rank");
    }

    private static int medianOfThree(int x, int y, int z) {
        if (x < y) {
            if (y < z) {
                return y;
            }
            return x < z ? z : x;
        }
        if (x < z) {
            return x;
        }
        return y < z ? z : y;
    }

    private static void swap(int[] a, int i, int j) {
        int tmp = a[i];
        a[i] = a[j];
        a[j] = tmp;
    }

    // rank-th largest (1-based), counting duplicates.
    public static int kthLargest(int[] a, int rank) {
        requireRank(a, rank);
        return kthSmallest(a, a.length - rank + 1);
    }

    // rank-th smallest among DISTINCT VALUES.
    // Does not modify the input array.
    public static int kthDistinctSmallest(int[] a, int rank) {
        if (a == null) {
            throw new IllegalArgumentException("array must not be null");
        }
        if (rank < 1) {
            throw new IllegalArgumentException("rank must be positive");
        }

        int[] copy = Arrays.copyOf(a, a.length);
        Arrays.sort(copy);
        int distinctCount = 0;

        for (int i = 0; i < copy.length; i++) {
            if (i == 0 || copy[i] != copy[i - 1]) {
                distinctCount++;
                if (distinctCount == rank) {
                    return copy[i];
                }
            }
        }
        throw new IllegalArgumentException(
            "rank exceeds number of distinct values"
        );
    }

    // Max-heap keeping the rank smallest elements seen so far.
    // Each duplicate is still counted as one occurrence.
    public static int kthSmallestHeap(int[] a, int rank) {
        requireRank(a, rank);
        PriorityQueue<Integer> heap =
            new PriorityQueue<>(Comparator.reverseOrder());

        for (int value : a) {
            if (heap.size() < rank) {
                heap.offer(value);
            } else if (value < heap.peek()) {
                heap.poll();
                heap.offer(value);
            }
        }
        return heap.peek();
    }

    public static void main(String[] args) {
        int[] data = {7, 2, 7, 4, 2, 9};
        int[] sorted = Arrays.copyOf(data, data.length);
        Arrays.sort(sorted);

        System.out.println("Sorted: " + Arrays.toString(sorted));
        System.out.println("Smallest rank 1: " + kthSmallest(data, 1));
        System.out.println("Smallest rank 2: " + kthSmallest(data, 2));
        System.out.println("Smallest rank 3: " + kthSmallest(data, 3));
        System.out.println("Smallest rank 5: " + kthSmallest(data, 5));
        System.out.println("Largest rank 2: " + kthLargest(data, 2));
        System.out.println("Distinct rank 2: "
            + kthDistinctSmallest(data, 2));
        System.out.println("Heap rank 3: "
            + kthSmallestHeap(data, 3));

        int[] work = Arrays.copyOf(data, data.length);
        System.out.println("In place rank 3: "
            + kthSmallestInPlace(work, 3));
        System.out.println("Original: " + Arrays.toString(data));

        int[] withNegative = {-5, -5, 0, 8};
        System.out.println("Negative rank 1: "
            + kthSmallest(withNegative, 1));
        System.out.println("Negative rank 4: "
            + kthSmallest(withNegative, 4));
        System.out.println("Singleton: "
            + kthSmallest(new int[] {42}, 1));
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac KthSmallestDemo.java
java KthSmallestDemo
```

Standard output:

```text
Sorted: [2, 2, 4, 7, 7, 9]
Smallest rank 1: 2
Smallest rank 2: 2
Smallest rank 3: 4
Smallest rank 5: 7
Largest rank 2: 7
Distinct rank 2: 4
Heap rank 3: 4
In place rank 3: 4
Original: [7, 2, 7, 4, 2, 9]
Negative rank 1: -5
Negative rank 4: 8
Singleton: 42
```

### Explaining the Output

- Ranks `1` and `2` are both `2` because **two copies of `2` occupy the first two positions**. Rank `3` is `4`; rank `5` is `7`.
- The `2`-nd largest is `7`: in the ascending sequence, that is index `n - 2 = 4`. Counting from the large end does not remove duplicates.
- The `2`-nd smallest distinct value is `4` because `[2,4,7,9]` are the values being counted.
- Heap and Quickselect return the same value `4` for `3`-rd smallest, despite organizing data differently.
- `kthSmallest` copies the data so `data` remains in its original order after queries. `kthSmallestInPlace` is called on `work`, which may change the order in `work` without altering `data`.
- Negative numbers are compared by normal numerical order. A single element has only one valid rank, `1`.

**Java note:** the code uses `<`, `>`, and `==` comparisons on `int`, not subtraction between two numbers to determine order, thereby avoiding **`int` overflow when computing `a-b`**. If choosing a different data type or comparator, apply a consistent ordering relation and avoid comparisons using subtraction that could overflow.

## 6. Why Do Quickselect and Heap Return the Right Rank?

### Selection Invariant of Quickselect

Suppose we are searching for index `targetIndex` in a sequence partitioned across multiple rounds. At the start of the loop, the discarded regions are guaranteed **not to contain the element at the target rank** of the original multiset.

After one three-way split `<pivot`, `==pivot`, `>pivot`:

1. Every value in the left region is no larger than any value in the middle/right regions.
2. The middle region consists solely of `pivot` values; every position with index from `lt` to `gt` has **rank value equal to `pivot`**.
3. The right region has values greater than the pivot; if the target is in the left region, the right region cannot contain the answer, and vice versa.

Because every operation only **swaps elements**, the multiset of values does not change. After each step, the algorithm either returns the pivot directly if `targetIndex` lies in the equal region, or restricts the active range to the single side containing the target rank. The range size shrinks because the pivot appears in the current segment and forms a non-empty equal region. Therefore, the algorithm terminates and returns the exact `k`-th value.

In particular, Quickselect **does not guarantee order among the remaining elements**, and having the element at position `k-1` in place after selection **does not mean the whole array is sorted**.

### Invariant of the Size-k Max-Heap

After viewing the first `t` elements, the heap holds a multiset of the **`min(t,k)` smallest values seen so far**, counting occurrences. While there are fewer than `k` elements, insert all of them. Once the heap has `k` elements, **the heap top is the largest among the `k` smallest values kept**.

If a new element `x` is smaller than the top, remove the top and insert `x`: we replaced a larger candidate with a smaller one. If `x>=top`, the new element cannot improve the set of `k` smallest values; it can be skipped. For equal values at the boundary, which copy is kept does not affect the **value** of the `k`-th element, as long as the count of copies in the heap is accurate.

After reading all `n` elements (`n>=k`), the heap top is the `k`-th smallest value. This method is useful if data arrives as a **stream**, since storing the entire array is unnecessary: only a heap of at most `k` elements is needed.

## 7. Comparing Approaches by Resource Constraints

Assume `n` elements, `1<=k<=n`; comparing `int` takes `O(1)`.

| Approach | Time | Auxiliary space | When useful |
|---|---|---|---|
| Sort a copy, read `[k-1]` | Typically `O(n log n)` | `O(n)` for copy; plus sorting algorithm cost | Simple, many rank queries, whole sorted sequence needed |
| In-place partitioned Quickselect | Usually `O(n)` with balanced splits; **worst-case `O(n²)`** | `O(1)` for iterative version | Only one rank needed; mutating array order acceptable |
| Quickselect on a copy | Same as Quickselect core | `O(n)` due to copying | Only one rank needed but original array must stay intact |
| Randomized-pivot Quickselect | **Expected `O(n)`**, worst-case `O(n²)` | `O(1)` besides RNG source for iterative version | Reduces dependence on input pattern; still understand expected guarantee |
| Median of medians (BFPRT) | **Worst-case `O(n)`** when implemented properly | Implementation-dependent | Strict linear guarantee needed |
| Size-`k` max-heap | `O(n log k)` for `k>=2`, `O(n)` for `k=1` | `O(k)` | Small `k`, sequential data, or hard to store entire array |
| Frequency counting in small value range | `O(n+U)` for allocatable value range `U` | `O(U)` | Integer keys in a small range with known bounds |

Complexity tables should be read under the **exact contract**: `k`-th smallest by occurrence count, not `k`-th among distinct values. If distinct values are needed, the work to identify which values have appeared must be accounted for.

### Note on Heap Complexity

With a max-heap of at most `k` elements, each insert/remove operation takes `O(log k)` when `k>=2`; after `n` elements, the total cost is `O(n log k)` in standard notation. When `k=1`, the algorithm only keeps the minimum value, so it uses `O(n)` time and `O(1)` space. **Do not write `O(n log 1)=O(0)`**: reading the data still must happen.

If the **`k`-th largest in a stream** is needed, use a **size-`k` min-heap** and keep the `k` largest elements; the top is the `k`-th largest. Do not mistakenly use a max-heap when reversing the rank direction.

### Another Option: Binary Search on the Value Range

If an integer value range `[minValue,maxValue]` is known, one can define `countLessOrEqual(x)` counting elements `<=x`. This counting function is **non-decreasing** as `x` increases. The `k`-th smallest value is the smallest integer `x` such that `countLessOrEqual(x)>=k`.

This is **binary search on the answer**, taking about `O(log R)` checks for range width `R`, with each count typically taking `O(n)`; total time is about `O(n log R)`, and auxiliary space can be `O(1)`. Compute the midpoint using a wide-enough type to avoid overflow. This option is usually worth considering only when counting is faster due to problem structure or a special value range, not automatically better than Quickselect.

## 8. Determining the Answer When Many Values Are Equal

With `b` as the sorted array, if `v=b[k-1]`, the rank can be described using two counts:

- `L`: number of elements **strictly less than** `v`.
- `E`: number of elements **equal to** `v`.

Then `v` is the `k`-th smallest value **if and only if**:

```text
L < k <= L + E.
```

For example, the sequence `[2,2,4,7,7,9]` with `v=7` has `L=3` and `E=2`, so `7` occupies ranks `4` and `5`. This formula is an effective way to verify the answer **without needing to define precisely which copy of `7` is "fourth" or "fifth"**.

When the problem uses **distinct rank**, the multiplicity `E` no longer determines how many ranks `v` occupies: all copies of `v` yield **one distinct value**. Thus one cannot switch from duplicate-counting rank to distinct rank merely by adjusting `k-1` or `n-k`; the counting method must change.

### Equal Elements and Original Indices

If the problem only returns the **value**, returning `7` for rank `4` or `5` is complete. If the problem requires returning **a specific record** with key `7`, tie-breaking must be stated explicitly, for example by the composite key `(value, originalIndex)`. In that case, comparison order is no longer by `value` alone; the record's position after selection is determined by both the key and the original index.

Do not assume Quickselect is **stable selection**: `swap` operations can invert the relative order among records with equal keys. Stability is unnecessary if the goal is only the `k`-th smallest value, but may be required when returning an ordered list of records.

## 9. Edge Cases and Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing 1-based `k` with an array index | Returns `(k+1)`-th smallest or goes past array end | Set `targetIndex=k-1` exactly **once** |
| Using `n-k+1` as 0-based index of `k`-th largest | Off by one | 0-based index of `k`-th largest is `n-k` |
| Calling it "k-th smallest distinct" while counting duplicates | Wrong when values repeat | Deduplicate/count distinct values per contract |
| Forgetting to check `k<1`, `k>n`, or empty array | Invalid index access or meaningless result | Validate input preconditions before selecting |
| Choosing a pivot and recursing on **both** sides | Performs Quicksort, doing extra work | Quickselect only processes the side containing `targetIndex` |
| Swapping element `>pivot` and immediately incrementing `i` | Skips the newly swapped unclassified element | Decrement `gt`, recheck position `i` |
| Returning `a[k-1]` after any single partition | Target is not guaranteed to be in the equal region | Return only if `lt<=targetIndex<=gt` |
| Believing Quickselect is always `O(n)` | Underestimates extremely skewed partitions | Distinguish expected/typical case from worst case |
| Returning the array after Quickselect as if sorted | Other elements may still be out of order | Guarantee only the selected value, not a full sort |
| Mutating the input array directly when caller needs it intact | Destroys original order | Make a copy or make the `InPlace` method explicit |
| Using the heap in the wrong direction | Returns `k`-th largest instead of `k`-th smallest | `k`-th smallest: max-heap holding `k` smallest |
| Using `a-b` as a comparator with large integers | Can overflow `int`, wrong order | Use `Integer.compare(a,b)` or direct comparison operators |
| Testing only distinct-value inputs | Misses bugs in duplicate handling | Test all-equal arrays and heavy duplicates |
| Confusing "k-th value" with "first k values" | Wrong output shape | Confirm whether a single value or a collection is needed |

### Cross-Check Testing

For small arrays, a reliable verification approach is:

1. Copy the original array.
2. Sort the copy using a suitable library function.
3. For every valid `k` from `1` to `n`, compare `kthSmallest(a,k)` with `sorted[k-1]`.
4. Compare `kthLargest(a,k)` with `sorted[n-k]`.
5. For the distinct version, scan the sorted array and keep each value once.
6. If using the `InPlace` version, verify the array afterward still contains **the same multiset of values**, even if the order differs.

Test cases to include: empty array; single-element array; all elements equal; already ascending; descending; many negative numbers; `Integer.MIN_VALUE` and `Integer.MAX_VALUE`; `k=1`; `k=n`; `k` right in the middle of a large duplicate block; and invalid `k` values.

**Random testing** helps uncover implementation bugs, while **proving the partition invariant and rank condition** is the basis for trusting the algorithm on all valid inputs.

## 10. Practice Exercises

**Exercise 1 — Index System Conversion.** An array has length `n=12`. If the problem asks for the `k=4`-th smallest, what is Quickselect's target index? If it asks for the `k=4`-th largest, what is its index in the ascending sorted array?

*Answer:* 4th smallest has index `3`; 4th largest has index `12-4=8`.

**Exercise 2 — Duplicates and Distinct.** Given `[5,1,5,2,2,8,2]`. Find the `4`-th smallest counting duplicates, and the `3`-rd smallest distinct value.

*Answer:* sorting ascending gives `[1,2,2,2,5,5,8]`, so the `4`-th smallest is `2`. The distinct values are `[1,2,5,8]`, so the `3`-rd smallest distinct value is `5`.

**Exercise 3 — Rank Condition Calculation.** For `[3,3,3,6,8,8,10]`, determine `L` and `E` for `v=8`. Which ranks have value `8`?

*Answer:* `L=4`, `E=2`, so `8` occupies ranks `5` and `6` because `4<k<=6`.

**Exercise 4 — Choosing an Approach.** Given `n=5,000,000` integers read sequentially, needing the `10`-th smallest with limited RAM. Which method is typically suitable among full sorting, Quickselect on a copy, and a size-`10` max-heap?

*Hint:* a max-heap holding at most `10` elements uses `O(10)` space and one pass; Quickselect or sorting a copy usually needs to retain much more data. Check whether requirements permit sequential reading and whether data is stored for random access.

**Exercise 5 — Proving Quickselect.** Why is returning `pivot` after three-way partitioning correct when `targetIndex` lies in `[lt,gt]`, even though elements on both sides are not yet sorted?

*Hint:* every element on the left is smaller than the pivot, every element in the middle equals the pivot, and every element on the right is larger than the pivot; hence all positions in the equal-to-pivot region have the exact same rank value.

**Exercise 6 — Time Guarantees.** State the differences in complexity among Quickselect with median-of-three pivot, Quickselect with random pivot, and the median-of-medians pivot version.

*Hint:* median-of-three can still be `O(n²)` worst-case; independent random pivot gives `O(n)` expected time but still `O(n²)` worst-case; median-of-medians can achieve `O(n)` worst-case when implemented properly.

## Key Takeaways

**The `k`-th smallest element is usually the value at index `k-1` of the ascending sorted sequence, counting duplicates.** For the **`k`-th largest**, the index is `n-k`. Clarify immediately **1-based rank vs. 0-based index**, **whether duplicates are counted**, **whether the value or original index is needed**, and **whether mutating the input array is allowed**.

If only one rank is needed, **Quickselect** avoids a full sort and usually works efficiently by continuing only on the side containing the answer; remember that the worst-case bound depends on the pivot selection strategy. If `k` is small or data arrives as a stream, a **size-`k` max-heap** is a useful option. If many ranks or the full order are needed, **sorting** can be simpler and more appropriate.