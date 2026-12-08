# Selecting Top-k by Partitioning and Sorting Only the Returned Slice

**Top-k** is the problem of selecting the **exact k smallest or largest elements** from a sequence of n elements. In many applications, the result must also be **returned in sorted order** (e.g., the k smallest numbers in ascending order, or the k largest numbers in descending order). Sorting all n elements is not strictly required to achieve this.

A very effective strategy is:

1. Use **partitioning** and **quickselect** to move the exact group of k needed values to one side of the array, without requiring internal order within this group.
2. **Sort only the k-element group to be returned**, not all n elements.
3. Return a result array of **exactly k** elements.

With random pivots and proper partitioning, quickselect runs in **expected O(n)** time; sorting k elements typically costs **O(k log k)**. Thus total time is commonly expressed as **expected O(n + k log k)**, compared to O(n log n) for sorting the entire sequence with a comparison sort. Quickselect's worst case can still be **O(n²)** if skewed pivots are repeatedly chosen.

This lesson belongs to **selection and order**: we must distinguish **finding the top-k group** from **sorting that group itself**, handle duplicates accurately at the k boundary, and pick the strategy suited to the data.

## 1. Defining the Problem Contract

Given an integer array `a` of length n and `k`, with **0 ≤ k ≤ n**.

- **k smallest (smallest k):** take the exact k smallest elements **counting multiplicities**. Return them in non-decreasing ascending order.
- **k largest (largest k):** take the exact k largest elements **counting multiplicities**. Return them in non-increasing descending order.
- If `k = 0`, the result is an empty array.
- If `k = n`, the result contains the whole sequence in the requested order.
- If `k < 0` or `k > n`, the input is invalid.
- For an empty array, only `k = 0` is valid.
- This lesson returns **values**, not original indices or record identities. If those are needed, a tie-breaking rule must be specified for equal keys.

Example:

```text
a = [9, 1, 5, 3, 5, 7, 1, 8, 2]

k=4, smallest in ascending order: [1, 1, 2, 3]
k=4, largest in descending order: [9, 8, 7, 5]
k=5, largest in descending order: [9, 8, 7, 5, 5]
```

The two `1`s are **two occurrences**, so both can be selected; the same applies to the two `5`s. Top-k here does not mean k **distinct values**. Asking for the "k largest distinct keys" requires deduplication and is a different problem.

### Tie-Breaking Rules at the Top-k Boundary

Suppose `a = [9,8,5,5,5,1]`, asking for the **3 largest numbers**. The value-based result is `[9,8,5]`: only **one** of the three copies of `5` is needed to make 3 elements. If the array holds objects with individual IDs, an explicit tie-breaker is needed to decide which `5` record to pick.

If the problem asks to "return **all** records whose key is at least the key of the k-th element," the result count can **exceed k**. Never silently change that requirement into "exactly k."

## 2. Possible Solution Approaches

| Approach | Idea | Typical time | Space / suitability |
| --- | --- | --- | --- |
| Full sort | `sort(a)` then take first/last k | O(n log n) with suitable comparison sort | Easy, suitable when nearly the full order is needed |
| Maintain size-k heap | Scan n elements, keep k best candidates; sort k candidates when returning | O(n log k + k log k) for 1 ≤ k ≤ n | Typically O(k), good for streams and small k |
| **Quickselect + sort k elements** | Find rank boundary by partitioning; sort only the returned group | **Expected O(n + k log k)** | Good when array is in memory and one top-k result is needed |
| Worst-case linear select + sort k | Use guaranteed O(n) selection, e.g., median-of-medians | O(n + k log k) with guaranteed sort | Strong guarantee, more complex implementation |

Note that the exact cost of `Arrays.sort(int[])` depends on the JDK's underlying implementation. In general analysis, write **expected O(n) + T_sort(k)**; using an O(k log k) sort for k elements gives expected O(n + k log k). Do not turn expected guarantees into worst-case guarantees.

## 3. Partitioning: Splitting Both Sides Without Sorting Everything

**Partition** takes a segment and pivot p, then moves elements so the **smaller** group lies on the left and the **larger** group lies on the right. To handle many duplicate keys cleanly, we use **three-way partitioning** (*Dutch National Flag*):

```text
[ < pivot | = pivot | > pivot ]
  lo..lt-1   lt..gt   gt+1..hi
```

While processing closed segment `[lo,hi]`, maintain three indices `lt, i, gt`:

```text
[ < pivot | = pivot | unknown | > pivot ]
  lo..lt-1   lt..i-1   i..gt    gt+1..hi
```

Initialize `lt=lo, i=lo, gt=hi` and choose a pivot value from the segment. While `i <= gt`:

- If `a[i] < pivot`, swap `a[i]` with `a[lt]`, then increment **lt and i**.
- If `a[i] > pivot`, swap `a[i]` with `a[gt]`, then **decrement gt while keeping i unchanged**.
- If `a[i] == pivot`, increment only i.

Keeping i unchanged after the `> pivot` branch is mandatory: the element swapped from gt into i came from the unclassified region and must be inspected.

**Partition completion** returns `lt, gt`, defining the equal-to-pivot range. Every element before lt is less than p; every element after gt is greater than p. Elements inside each region are **not necessarily sorted ascending**.

Core Java snippet (the full program will provide `swap`):

```java
int lt = lo, i = lo, gt = hi;
while (i <= gt) {
    if (a[i] < pivot) {
        swap(a, lt++, i++);
    } else if (a[i] > pivot) {
        swap(a, i, gt--); // Do not increment i
    } else {
        i++;
    }
}
```

**Invariant:** at the start of each iteration, everything before lt is less than p, `[lt,i)` equals p, `[i,gt]` is unclassified, and everything after gt is greater than p. Each branch moves one element from the unknown region into a known region while preserving the invariant.

**Termination proof:** the unknown count `gt-i+1` is non-negative while the loop runs and **decreases by 1 every iteration**: either i increments or gt decrements. Partitioning an m-element segment takes **Θ(m)** time and **O(1)** auxiliary space.

## 4. Quickselect: Finding Only the Necessary Rank Boundary

Suppose we number ascending ranks from **0 to n−1**: rank 0 is the minimum, rank n−1 is the maximum. **Quickselect** finds rank position `r` without fully sorting the array.

Iterative algorithm:

1. Keep the active segment `[lo,hi]`, initially the whole array.
2. Pick **a random pivot** in the segment.
3. Three-way partition to obtain the equal range `[lt,gt]`.
4. If `r < lt`, continue only on the left: `hi = lt−1`.
5. If `r > gt`, continue only on the right: `lo = gt+1`.
6. If `lt ≤ r ≤ gt`, rank r falls inside the equal-to-pivot range: **stop**.

Unlike quicksort, quickselect **follows only one side**, rather than recursively sorting both sides. After quickselect stops at rank r, the element at r belongs to the rank-r value of the sorted sequence, and we have the threshold property:

```text
all a[0 .. r-1] <= a[r]
all a[r+1 .. n-1] >= a[r]
```

Elements within the left and right segments **may still be scrambled**. This property suffices to select top-k, though not yet to return them in the desired order.

### Illustrating One Selection Step

Given `[8, 2, 5, 1, 5, 4, 9]`, seeking the k=3 smallest numbers. Choosing pivot=5 and three-way partitioning, a valid result is:

```text
[2, 1, 4 | 5, 5 | 8, 9]
   < 5      = 5      > 5
```

We need **r = k−1 = 2** (3rd smallest value). The equal region occupies indices 3..4, so r=2 lies **on the left**. Continue quickselect only on the three elements `[2,1,4]`. Once r is found, the first three elements are definitely the three smallest values, though they might still be ordered `[2,1,4]`; those three elements must be sorted separately to return `[1,2,4]`.

Similarly, to get the k=3 largest numbers, we need the threshold at rank `r = n−k = 4`. After quickselect, positions `n−k` through `n−1` contain the exact three largest elements; then sort only that slice in descending order.

### Role of the Equal-to-Pivot Region

If many equal copies exist, `[lt,gt]` can hold multiple elements. When r lies in this region, **no further partitioning is needed to determine the threshold value**. For exact k elements, the partitioned array will have r elements before r and n−r−1 elements after; copies equal to the threshold may fall on both sides of r without changing the top-k **value multiset**.

For objects with IDs and equal scores, the algorithm does not guarantee which record in a tied group gets picked. If the problem requires a tie-breaker, define a total order such as **score descending, then ID ascending**, and use that comparator across all selection and sorting steps.

## 5. Selecting the Exact k Smallest Elements Then Sorting

Suppose `1 ≤ k < n` and we want to return the k smallest elements **in ascending order**.

**Step A — Select threshold:** Quickselect at rank `r=k−1`. Afterward `a[0..k−1]` holds the **exact k smallest values** as a multiset, though unordered.

**Step B — Extract returned slice:** Copy `a[0..k)` into a result array of length k (or sort the prefix directly if mutating the input array is acceptable).

**Step C — Sort:** Sort the k-element result array in ascending order. Do no extra sorting on the remaining n−k elements.

```text
Input:           [9, 1, 5, 3, 5, 7, 1, 8, 2], k=4
After selection: [1, 2, 1, 3 | remaining elements in arbitrary order]
                  4 smallest numbers (unsorted)

Sort return:     [1, 1, 2, 3]
```

This **illustrates one valid state**, not a fixed intermediate ordering for code using random pivots.

**Case k=0:** Return an empty array; never call quickselect at rank -1. **Case k=n:** No threshold selection is needed since all elements are taken; simply copy and sort all n values.

## 6. Selecting the Exact k Largest Elements Then Sorting

To get the k **largest elements in descending order**:

1. Set **r = n−k**, corresponding to the first position of the k largest elements when the whole sequence is sorted ascending.
2. Quickselect at rank r; afterward `a[r..n)` holds the exact k largest values, including duplicates.
3. Copy that tail slice, sort the k elements ascending, then **reverse** to return descending order.

Example:

```text
a = [9, 1, 5, 3, 5, 7, 1, 8, 2]
n = 9, k = 4, r = 5

Tail after selection contains (order unfixed): [5, 9, 7, 8]
Sort ascending: [5, 7, 8, 9]
Reverse: [9, 8, 7, 5]
```

Do not use `r=k−1` for selecting largest elements unless you have changed the rank definition to descending order. This presentation uses **solely ascending rank** to avoid confusion.

As with smallest elements, if k=n simply sort the whole copy descending; if k=0 return empty.

## 7. Why Do Two Steps Give the Right Result?

### Lemma 1 — Three-Way Partitioning Is Correct

The four regions in Section 3 have a clear invariant. Each iteration classifies one element without altering the multiset since it only swaps. When the unknown region is empty, the segment is split into `<, =, > pivot` groups. Thus every element left of the equal region is no larger than any element in the equal/right regions, and symmetrically for the right side.

### Lemma 2 — Quickselect Finds the Exact Rank

Let r be the 0-based rank to select. After each partition:

- If r lies **left of the equal region**, no element in the equal/right regions can be the (r+1)-th smallest value; we can discard them.
- If r lies **right of the equal region**, the entire left/equal portion has ranks smaller than or equal to elements on the right, so we only need to search on the right.
- If r lies **inside the equal region**, the pivot value is the **rank-r threshold value** (even with duplicates), so we can stop.

Discarded regions always lie on the correct side of the threshold by the partition property. The algorithm loops until r falls in the equal region, at which point values **left of r are no larger than the value at r**, and values right of r are no smaller than the value at r. Whenever it does not stop, `[lo,hi]` shrinks strictly, so quickselect terminates.

### Lemma 3 — Exactly k Elements Are Extracted

- For **k smallest**, choose r=k−1. Indices `0..k−1` hold the k smallest values (counting occurrences). No value outside this group is **smaller** than any value kept inside.
- For **k largest**, choose r=n−k. Indices `n−k..n−1` hold the k largest values. No value outside this group is **larger** than any value kept inside.

Ties at the threshold do not break the proof: swapping an element equal to the threshold inside the group with one equal to the threshold outside the group leaves the **result value multiset unchanged**.

### Theorem — Sorting Only the Returned Slice Suffices

Quickselect already guarantees the **exact target value multiset**. Sorting the k elements only **changes the order** within that set, neither adding nor losing elements. Therefore, after sorting ascending or descending, the output has both the exact k top-k values and the requested order. Discarded elements need not be sorted.

## 8. Time and Space Analysis

With n elements, k in [0,n], and assuming O(1) integer comparison/swap:

| Phase | Time |
| --- | --- |
| Copy n elements to preserve input | O(n) |
| Quickselect with random pivot and three-way partition | **Expected O(n)**, **O(n²)** worst-case |
| Copy k selected elements | O(k) |
| Sort the k elements alone | `T_sort(k)`, typically O(k log k) for comparison sort |
| Reverse k elements (k largest) | O(k) |
| **Typical total** | **Expected O(n + k log k)** when sorting k is O(k log k) |
| **Total under bad quickselect** | **O(n² + T_sort(k))** |

**Why is quickselect expected O(n)?** Each partition scans m elements in the active range and draws a random pivot. On average, the remaining segment after partitioning shrinks fast enough that the sum of scan sizes is O(n). Not every pivot sequence is good: if elements near extrema are repeatedly picked, pass sizes can be n, n−1, n−2, ... summing to Θ(n²).

**When all keys are equal:** three-way partitioning forms an equal region covering **all n elements**; r falls in that region and quickselect stops after a single O(n) pass. Afterward the algorithm still sorts the k elements to satisfy the sorted output contract. If all keys are known to be equal, sorting could be skipped too, though the sample program does not add that shortcut.

**Distinguish space components:**

- The **in-place** partition + quickselect core uses **O(1)** auxiliary variables (excluding external storage).
- The sample program **deliberately clones the full array** to avoid mutating the input, using **O(n)** space for `work`.
- The result allocates an additional **O(k)** slots.
- Sorting k elements may use extra internal memory/stack depending on the API and data type; never claim every sort implementation uses strictly O(1) space.

If mutating the input array is permitted, quickselect can run directly on it, avoiding the O(n) copy. However, the **in-place** nature of partitioning does not make a function returning a new result array O(1) total space: the k-element output alone requires O(k).

**When k approaches n:** sorting k elements nearly sorts all n elements, reducing the advantage over a full sort. For k=n, the program skips quickselect and sorts the whole copy. When k is very small, sorting k is cheap and expected O(n) selection dominates.

## 9. Complete Java 17+ Program

The program returns the exact k **values** sorted, without modifying the passed array. It uses iterative quickselect to avoid deep stacks during selection and **three-way partitioning** to avoid re-selecting over many duplicates. Pivots are drawn randomly via `Random`; a fixed seed makes selection reproducible during testing, **does not change the sorted result**, and provides no worst-case time guarantee.

Save file **`TopKPartitionSort.java`**:

```java
import java.util.Arrays;
import java.util.Objects;
import java.util.Random;

public class TopKPartitionSort {
    static void swap(int[] a, int i, int j) {
        int tmp = a[i];
        a[i] = a[j];
        a[j] = tmp;
    }

    // Select value at rank (0-based, ascending order).
    // On return, every element before rank <= a[rank],
    // every element after rank >= a[rank].
    static void selectRank(int[] a, int rank, Random random) {
        int lo = 0;
        int hi = a.length - 1;

        while (lo <= hi) {
            int pivot = a[lo + random.nextInt(hi - lo + 1)];
            int lt = lo;
            int i = lo;
            int gt = hi;

            while (i <= gt) {
                if (a[i] < pivot) {
                    swap(a, lt, i);
                    lt++;
                    i++;
                } else if (a[i] > pivot) {
                    swap(a, i, gt);
                    gt--; // keep i unchanged: new value unknown
                } else {
                    i++;
                }
            }

            if (rank < lt) {
                hi = lt - 1;
            } else if (rank > gt) {
                lo = gt + 1;
            } else {
                return;
            }
        }
        throw new AssertionError("rank must be valid");
    }

    static void checkK(int[] input, int k) {
        Objects.requireNonNull(input, "input must not be null");
        if (k < 0 || k > input.length) {
            throw new IllegalArgumentException(
                    "k must be between 0 and n");
        }
    }

    public static int[] smallestSorted(int[] input, int k) {
        checkK(input, k);
        if (k == 0) {
            return new int[0];
        }

        int[] work = input.clone();
        if (k < work.length) {
            selectRank(work, k - 1, new Random(2026L));
        }
        int[] result = Arrays.copyOf(work, k);
        Arrays.sort(result);
        return result;
    }

    public static int[] largestSorted(int[] input, int k) {
        checkK(input, k);
        if (k == 0) {
            return new int[0];
        }

        int[] work = input.clone();
        int boundary = work.length - k;
        if (boundary > 0) {
            selectRank(work, boundary, new Random(2026L));
        }

        int[] result = Arrays.copyOfRange(
                work, boundary, work.length);
        Arrays.sort(result);
        for (int left = 0, right = result.length - 1;
                left < right; left++, right--) {
            swap(result, left, right);
        }
        return result;
    }

    public static void main(String[] args) {
        int[] input = {9, 1, 5, 3, 5, 7, 1, 8, 2};

        System.out.println("Top 4 smallest: "
                + Arrays.toString(smallestSorted(input, 4)));
        System.out.println("Top 4 largest: "
                + Arrays.toString(largestSorted(input, 4)));
        System.out.println("Top 5 largest: "
                + Arrays.toString(largestSorted(input, 5)));
        System.out.println("k=0: "
                + Arrays.toString(smallestSorted(input, 0)));
        System.out.println("k=n smallest: "
                + Arrays.toString(
                        smallestSorted(input, input.length)));
        System.out.println("all equal k=3: "
                + Arrays.toString(
                        smallestSorted(new int[]{4, 4, 4, 4}, 3)));

        int[] extreme = {
            Integer.MIN_VALUE, 0, Integer.MAX_VALUE, -1
        };
        System.out.println("extreme smallest: "
                + Arrays.toString(smallestSorted(extreme, 2)));
        System.out.println("extreme largest: "
                + Arrays.toString(largestSorted(extreme, 2)));

        System.out.println("input unchanged: "
                + Arrays.toString(input));

        try {
            smallestSorted(input, -1);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid k: " + ex.getMessage());
        }
    }
}
```

Compile and run:

```bash
javac TopKPartitionSort.java
java TopKPartitionSort
```

Exact stdout output:

```text
Top 4 smallest: [1, 1, 2, 3]
Top 4 largest: [9, 8, 7, 5]
Top 5 largest: [9, 8, 7, 5, 5]
k=0: []
k=n smallest: [1, 1, 2, 3, 5, 5, 7, 8, 9]
all equal k=3: [4, 4, 4]
extreme smallest: [-2147483648, -1]
extreme largest: [2147483647, 0]
input unchanged: [9, 1, 5, 3, 5, 7, 1, 8, 2]
invalid k: k must be between 0 and n
```

**Explaining the output:**

- `[9,1,5,3,5,7,1,8,2]` contains two `1`s and two `5`s. Top 4 smallest includes both `1`s; top 5 largest includes both `5`s.
- When k=0, quickselect is skipped and an empty array is returned.
- When k=n, quickselect is unnecessary since all elements are chosen; only the copy is sorted.
- An array of all `4`s has a full-length equal-to-pivot region, so quickselect finishes without repeated recursive branching.
- Negative values, `Integer.MIN_VALUE`, and `Integer.MAX_VALUE` work properly because comparisons are direct, avoiding overflowing differences.
- Input data remains intact because both methods call `input.clone()` before partitioning.
- `k=-1` is rejected before allocating or indexing; `k>n` is rejected similarly.

**Code note:** `selectRank` is an internal helper. It is called only when **0 ≤ rank < a.length**; both public methods enforce that condition. The result of `selectRank` is not a fully sorted array; it is solely a **partition around the rank threshold**. `Arrays.sort(result)` produces the final order for the k returned elements.

## 10. Edge-Case Testing and Output Correctness

| Data / condition | Expected result |
| --- | --- |
| `n=0, k=0` | Return `[]` |
| `n=0, k>0` | Throw `IllegalArgumentException` |
| `k=0` | Skip selection and sorting, return `[]` |
| `k=1` | Return corresponding min or max as a 1-element array |
| `k=n` | Sort all n elements in the requested order |
| `k<0` or `k>n` | Throw `IllegalArgumentException` |
| All values equal | Return k copies of that value |
| Many duplicates at threshold | Return **exact k** elements, possibly only a subset of threshold copies |
| Mix of negative and positive | Direct integer comparisons work properly |
| `null` input array | Sample code throws `NullPointerException` via `Objects.requireNonNull` |
| Need original order of tied records preserved | Must add tie-breaking/stable approach; int sorting does not provide that |

### Caution with Keyed Records and IDs

If the input is a list of `(score, id)` rather than `int[]`, **tied records are no longer freely swappable** when asked to "return exact k records." Define, for instance:

- Prefer higher score.
- If scores tie, prefer smaller ID.
- If both score and ID tie, prefer earlier input index.

You can run quickselect with a **consistent comparator** across both partitioning and sorting the returned slice, though in-place partitioning is **not stable** in preserving initial arrival order. If "preserving original order in the output" is required, design selection, sorting, and tie handling explicitly.

### What About Returning Unsorted Top-k?

If only **a group of exact k values** is needed without ordering, drop `Arrays.sort(result)`. Then the selection algorithm's expected time is **O(n)**, plus O(k) to copy the result (already absorbed into O(n) since k≤n). This is why reading the prompt carefully matters: "select" and "select then sort the returned slice" have different costs.

## 11. When to Use Heap, Quickselect, or Full Sort?

**Quickselect + sort returned slice** makes sense when all data is in memory, only one or a few top-k queries run on the array, and k is much smaller than n. It avoids ordering the n−k discarded elements.

**Size-k heap** makes sense when data arrives as a stream, storing all n elements is undesirable, or top-k must be maintained continuously. For instance, keeping the k largest uses a k-element **min-heap**: the smallest item in the heap is the eviction threshold; replace it whenever a larger value arrives. After one scan, sort the k heap elements if descending order is required. Time is roughly O(n log k + k log k), space O(k).

**Full sort** fits when the order of remaining elements is also needed, many different queries will follow, or k is near n so sorting k alone saves little. Moreover, library sorts are heavily optimized and can run faster on small data even when Big-O differs theoretically.

**Worst-case-guaranteed top-k** should be considered when worst-case latency is a strict requirement. Randomized quickselect only guarantees expected O(n); if O(n) selection is required in the worst case, a deterministic selector like median-of-medians can be used, trading implementation simplicity and constant factors.

## 12. Common Mistakes and How to Avoid Them

1. **Full sorting by default when returning only k elements.** If discarded elements need no order, quickselect + sort k can do less work.
2. **Thinking quickselect already sorted the k elements.** It only puts the group on the right side of the threshold; `sort` the returned slice if order is required.
3. **Wrong 0-based rank:** k smallest uses `r=k−1`; k largest uses `r=n−k`. `k=0` must be handled separately.
4. **Confusing two-way and three-way partitioning:** with many copies equal to the pivot, three-way partitioning can terminate as soon as rank falls in the equal region without discarding copies one by one.
5. **Incrementing i right after swapping with gt:** the element moved into i is unknown and must be checked. Incrementing i here corrupts partitioning.
6. **Forgetting bounds when picking random pivot index/rank:** only sample within valid ranges; `random.nextInt(hi-lo+1)` requires `hi>=lo` and positive length.
7. **Believing randomized quickselect is always O(n).** It is only expected linear; worst-case remains O(n²).
8. **Ignoring clone memory.** The sample code creates an O(n) `work` array and O(k) result array, even though partitioning alone uses O(1) auxiliary space.
9. **Keeping everyone tied at the threshold when exact k is asked.** With ties at the boundary, the output must contain **exact k**. "All tied entries" is a different problem.
10. **Flipping sort direction without changing selection.** Selecting k smallest and sorting descending does **not** give k largest; you must first select around the proper threshold.
11. **Using subtraction to compare ints.** `a[i]-pivot` can overflow at extreme values; use `<`, `>` directly.
12. **Assuming stability.** Swaps during partitioning do not preserve original relative order of equal-key records.
13. **Calling `Arrays.sort` on `work` instead of `result`.** Sorting all of `work` after selection pays the full-sort cost and defeats the optimization.
14. **Using a heap without sorting the returned slice when order is requested:** a heap only enforces parent-child priority, not total sorted order of all k elements.
15. **Ignoring error contracts:** handle `n=0`, `k=0`, `k>n`, `null`, and `k=n` cleanly to avoid invalid rank access.

## 13. Review Questions with Answers

**Question 1.** Given `a=[7,2,9,2,5,4]`, k=3. What are the sorted k smallest and k largest results?

**Answer:** Ascending smallest: `[2,2,4]`. Descending largest: `[9,7,5]`.

**Question 2.** Given `n=10` and `k=3`. What 0-based ascending ranks must quickselect find for k smallest and k largest?

**Answer:** k smallest: `r=k−1=2`. k largest: `r=n−k=7`. The returned groups are the first three or last three elements after threshold selection.

**Question 3.** Why is quickselect's result usually not ready to return as an ascending list of k smallest elements?

**Answer:** Partitioning only guarantees all values in the selected group are no larger than discarded values; it does not sort elements **inside the group**. You must sort the k selected elements if order is required.

**Question 4.** `a=[10,8,8,8,1]`, k=2 largest. What is the value-based result? Must all three `8`s be returned?

**Answer:** `[10,8]`. Take only **one** of the three `8` copies to make exact k=2; do not take all three unless the problem specifies otherwise.

**Question 5.** If the result-sorting step is removed, what is randomized quickselect's expected complexity?

**Answer:** O(n) for threshold selection (plus O(k) to extract the result, already no larger than O(n)). Worst case remains O(n²).

**Question 6.** Why can this algorithm need O(n) space in the Java example even though in-place partitioning uses O(1)?

**Answer:** Both methods clone the length-n input array into an O(n) `work` array to avoid mutating the input, plus allocate an O(k) result array. Partitioning directly on the input avoids cloning at the cost of mutating it.

**Question 7.** When all elements are equal, how does three-way partitioning help?

**Answer:** The whole range lies in the equal-to-pivot region; the target rank also falls in this region so quickselect stops after one O(n) partition pass instead of reprocessing duplicates.

**Question 8.** If data arrives continuously and all n elements cannot be retained, which strategy is more practical?

**Answer:** A size-k heap usually fits best: scan and maintain the k best candidates in O(k) space; sort only the k elements when ordered output is needed.

**Question 9.** Requirement: "top 3 students by score, tie-breaking by smaller ID." What needs to change?

**Answer:** Use the composite key **score descending, ID ascending** consistently across both selection and sorting. You cannot rely on an `int[]` of scores and expect partitioning to pick the right IDs among tied scores.

## Key Takeaways

The **ordered top-k** problem consists of two distinct steps: **selecting the exact k values by rank threshold** and **sorting only the k values to return**. Quickselect with three-way partitioning handles duplicate values efficiently and achieves **expected O(n)** time for selection; sorting k elements typically adds **O(k log k)**. Selecting k smallest uses **rank k−1**, and selecting k largest uses **rank n−k** (0-based, ascending order). Account for `k=0`/`k=n`, duplicate occurrences, cloning space, and the distinction between expected guarantees and worst-case bounds before applying it.