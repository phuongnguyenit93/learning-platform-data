# Comparing Partial Selection vs. Full Sorting

## 1. Goal and Central Question

In many algorithmic problems, the question is not "what is the fastest way to sort?" but rather **"how much ordering information does the problem actually require?"** If only a single rank-k element, the top k items of a leaderboard, or a threshold is needed, sorting the entire sequence can do unnecessary work. Conversely, if the entire sorted sequence must be output, very many ranks are queried, or the order is reused repeatedly, full sorting can be more sensible.

After this lesson, you will:

- Distinguish **selection** (picking an element by rank), **top-k**, **partial sorting**, and **full sorting**.
- Know how to specify rank k using 0-based or 1-based indexing, count duplicate elements, and handle ties.
- Compare single-scan, **Quickselect**, size-k heap, Quickselect-then-sort-k, and full-sort strategies.
- Understand the difference between randomized Quickselect's **expected O(n)** and **worst-case O(n²)**; know when worst-case O(n) selection is applicable.
- Choose an algorithm based on n, k, query count, static vs. streaming data, memory, and stability requirements.
- Implement, run, and test these approaches in **Java 17+**.

Consider the sequence:

```text
Original data:    [7, 2, 9, 2, 5, 9, 1]
Sorted ascending: [1, 2, 2, 5, 7, 9, 9]
Sorted descending:[9, 9, 7, 5, 2, 2, 1]
```

If asked only "what is the largest number?", the answer `9` does not require knowing the order of the remaining 6 elements. If asked "what are the 3 largest elements?", the multiset answer `{9,9,7}` still does not require sorting all 7 elements. If the problem asks to "print the entire sequence in ascending order," then producing the total order is an integral part of the output contract.

## 2. Exact Specification Before Choosing an Algorithm

Some questions sound very similar in phrasing yet differ in output:

| Requirement | Example output | Actually needed |
| --- | --- | --- |
| Minimum value | `1` | One extremum |
| Maximum value | `9` | One extremum |
| 3rd smallest element, counting duplicates | `2` | One order statistic |
| 3rd largest element, counting duplicates | `7` | One order statistic |
| Top-3 largest, order not required | Multiset `{7,9,9}` | Select 3 occurrences |
| Top-3 largest, descending | `[9,9,7]` | Select 3 then sort just those 3 elements |
| Full ascending sequence | `[1,2,2,5,7,9,9]` | Sort everything |
| Many "k-th element" queries on a fixed sequence | `b[k-1]` on sorted array `b` | Can prepare full order once |

Information that must be clear in the API contract:

1. **Where does k start counting?** For rank k, many specs use **1-based** k (`1≤k≤n`); many libraries use **0-based** indexing (`0≤index<n`).
2. **Are duplicate values counted as separate occurrences?** For instance, two `2`s occupy two rank positions in the sorted sequence.
3. **Must exact k elements be returned?** With ties at the threshold, "return everyone with the tied score" can produce **more than k** results.
4. **Do selected elements need to be ordered?** "Top-k" can mean just the candidate set, whereas "top-k by descending score" also requires ordering.
5. **Do data items carry identity?** Two different records with the same score may need to preserve arrival order.
6. **May the source data be modified?** Quickselect may swap elements; if input must remain intact, copy it or use a non-mutating approach.
7. **Can the data be re-read?** Single-pass streaming data differs from an array residing in RAM.

**Distinct element count** is also a different contract. With `[1,2,2,5,7,9,9]`, the 3rd smallest element **counting duplicates** is `2`, while the 3rd smallest distinct value is `5`. Never swap the two definitions.

## 3. Selection and Order Statistics

Let `b` be a copy of array `a` sorted ascending, of length `n`. For `1≤k≤n`:

\[
\operatorname{kthSmallest}(a,k)=b[k-1].
\]

To obtain the **k-th largest** element, compute:

\[
\operatorname{kthLargest}(a,k)=b[n-k].
\]

Example `n=7`:

- `kthSmallest(a,3)=b[2]=2`.
- `kthLargest(a,3)=b[4]=7`.
- `kthLargest(a,2)=b[5]=9`, since both occurrences of `9` are counted.

Crucially, **only the value at one rank is needed**, not the full order of all elements. This is why selection can have faster algorithms than full sorting on general inputs.

The median is also a rank-selection problem:

- For odd `n`, the median is `b[n/2]` (with 0-based indexing).
- For even `n`, many conventions take the mean `(b[n/2-1]+b[n/2])/2`; **two ranks** are needed, and in Java you should widen to a larger type before adding to prevent integer overflow.
- Some applications choose the lower median or upper median instead of the average. State the definition explicitly.

Likewise, the 90th percentile depends on interpolation and rank-rounding rules. The selection algorithm does not decide the statistical convention for you.

## 4. Extrema: Only a Single Scan Needed

If only the maximum or minimum element is needed, the simplest solution is a single scan over n elements:

```text
MAXIMUM(a):
    require: n >= 1
    best = a[0]
    for i = 1..n-1:
        if a[i] > best:
            best = a[i]
    return best
```

- Time `Θ(n)`; in the comparison model, finding the max of n distinct elements requires at least `n-1` comparisons.
- Auxiliary space `O(1)`.
- No n-element result array allocation.
- For an empty array, throw an error or define an optional return type; `a[0]` cannot be read.

If both min **and** max are needed, a linear scan still works without sorting. Pairwise-comparison variants even reduce comparison counts; the core point is that **full sorting creates excess information** for one or two extrema.

## 5. Quickselect: Finding Rank k Without Sorting the Whole Sequence

**Quickselect** inherits the **partition** step from the quicksort family, but continues processing only the region containing the target rank. With `target=k-1` (1-based k), the algorithm:

1. Picks a `pivot` inside the active segment.
2. Partitions into elements **less than**, **equal to**, and **greater than** the pivot.
3. If `target` is in the smaller region, search only that region.
4. If `target` is in the larger region, search only that region.
5. If `target` lies in the equal-to-pivot region, return `pivot` immediately.

```text
Before partition: [keys in unknown order]
After partition:  [ < pivot ][ == pivot ][ > pivot ]
                    left       middle      right
```

This is **three-way partitioning (Dutch national flag partition)**. It is especially useful when data has many duplicates: one partition pass can resolve every rank in the equal-to-pivot band.

### Pseudocode

```text
QUICKSELECT(a, target):
    require: 0 <= target < n
    left = 0
    right = n-1

    while true:
        pivot = randomly pick an element in a[left..right]
        partition segment by pivot into:
            [left, less)      : values < pivot
            [less, greater]   : values = pivot
            (greater, right]  : values > pivot

        if target < less:
            right = less - 1
        else if target > greater:
            left = greater + 1
        else:
            return pivot
```

**Correctness invariant:** `target` always stays inside the segment currently processed, unless it already falls in the exact rank band equal to the pivot. Discarded elements lie entirely on the side that cannot contain the target rank, so they cannot affect the k-th value. Whenever it does not return yet, the active segment shrinks.

### Expected Time and Worst Case

One partition over m elements takes `O(m)`. If pivots regularly split the remaining segment into significantly smaller parts, total work looks like:

\[
n+n/2+n/4+\ldots=O(n).
\]

With a **uniformly random pivot drawn from the active segment**, Quickselect has **expected `O(n)` time** over the random pivot choices, even without assuming the input follows a uniform distribution.

However, if pivots are repeatedly terrible, we can get:

\[
n+(n-1)+(n-2)+\cdots=\Theta(n^2).
\]

Thus **standard Quickselect's worst case can be `O(n²)`**. "Expected `O(n)`" does not mean "every run is `O(n)`," nor "random arrays are guaranteed `O(n)`."

**Space:** iterative partitioning can be implemented in-place with `O(1)` auxiliary variables, though it **scrambles the input array**. If the input must stay intact, `clone()` the array, adding `O(n)` space and `O(n)` copy time.

### When a Linear Worst-Case Guarantee Is Required

The **median of medians** algorithm picks a guaranteed pivot to solve selection in **worst-case `O(n)`** in the comparison model. Implementation is more complex and constants can be larger; it is an option for strict worst-case requirements, not a mandatory replacement for every program.

**Note:** picking a fixed pivot like the "middle element" or "first element" is not the same as a **random** pivot, so it cannot claim the same expected guarantee without extra assumptions.

## 6. Top-k Using a Bounded Size-k Min-Heap

If the **k largest elements** are needed, maintain a **min-heap** holding at most k candidates. The heap top is the **smallest element among the k currently selected elements**.

As each new element arrives:

- If the heap has fewer than k elements, add it.
- If it already has k and the new element is **greater than** the top, remove the top and insert the new element.
- If the new element is less than or equal to the top, leave the heap unchanged under a **value-only** comparison contract.

```text
TOP_K_LARGEST(a, k):
    require: 0 <= k <= n
    if k == 0: return []
    heap = empty min-heap

    for value in a:
        if size(heap) < k:
            add(heap, value)
        else if value > min(heap):
            removeMin(heap)
            add(heap, value)

    return values in heap
```

**Invariant:** after reading the first i elements, the heap contains the `min(i,k)` largest occurrences of the prefix read so far. When a new candidate beats the weakest element in the top-k group, replacing it preserves the invariant.

With `a=[7,2,9,2,5,9,1]` and `k=3`:

| Item just examined | Current top-3 kept (written ascending for clarity, not actual heap layout) |
| --- | --- |
| `7` | `{7}` |
| `2` | `{2,7}` |
| `9` | `{2,7,9}` |
| `2` | `{2,7,9}` |
| `5` | `{5,7,9}` |
| `9` | `{7,9,9}` |
| `1` | `{7,9,9}` |

The result is the multiset `{7,9,9}`. Wanting descending output `[9,9,7]` requires extra work to **extract/sort in order**. A heap by itself **does not** maintain total order across all internal elements.

### Cost and Streaming Applications

For `1≤k≤n`:

- Processing n elements: `O(n log(k+1))`.
- Extracting k values in order via repeated `poll`: add `O(k log(k+1))`.
- Auxiliary space: `O(k)`.

When `k=1`, consider a direct max scan, `O(n)` time and `O(1)` space. When `k≈n`, a heap loses its clear advantage over full sorting.

A heap is especially useful when data **arrives as a stream** and retaining all n elements is impossible or undesirable: memory grows only with k. However, if a user later raises k from 10 to 100 after elements outside the top-10 were dropped, the top-100 cannot be recovered without replay or stored data.

**Top-k smallest:** use a **size-k max-heap** and evict the **largest** element in the heap when a smaller candidate arrives. Never switch algorithms merely by swapping the words "largest" and "smallest."

## 7. Sorting Only the k Selected Elements

When the problem asks for **ordered top-k**, there are three main routes:

1. **Size-k heap:** scan input, keep top-k, then extract/sort only the heap's elements.
2. **Quickselect + sort k:** partition to isolate the k largest elements, then sort only **those k elements**.
3. **Full sort + take tail:** sort the whole array, then take the last k elements when sorted ascending.

With randomized Quickselect and an `O(k log(k+1))` sort for the k elements, expected time is:

\[
O(n+k\log(k+1)).
\]

If top-k ordering is unnecessary, drop the k-element sort to achieve expected `O(n)` for selection (plus the cost to emit k elements). If input must remain unmodified, a copy takes `O(n)` extra space.

### Tie Boundaries

For `[10,9,9,9,4]`, `k=2`, the top-2 threshold is `9`. Filtering **all** elements `>=9` yields `[10,9,9,9]`, which is **4 elements**, not 2.

Therefore:

- If the contract requires **exact k occurrences**, take all elements **strictly better than the threshold** plus **just enough** from the threshold-equal group.
- If the contract requires **all elements tied at the threshold**, output count can exceed k.
- For records with `id`, specify who is selected first when multiple entries share the same key.

Never treat score-based selection as equivalent to stable record selection when ties occur at the threshold.

## 8. Full Sorting: When Is It Worth Doing?

**Full sorting** establishes the ordering relation among all n elements. In the **comparison-only model on distinct keys**, there is an `\Omega(n log n)` lower bound for general sorting, and algorithms like mergesort/heapsort achieve `O(n log n)` worst-case.

Full sorting makes sense when:

- The entire list must be output in sorted order.
- Very many rank-k queries must be answered on **the same static data**.
- k is close to n so "sorting only k elements" already processes almost the whole output.
- The sorted result enables subsequent steps like binary search, finding adjacent duplicates, range queries, or ordered traversal.
- A full sort is simpler, easier to test, and meets worst-case/stability requirements better than a custom selection routine.

If there is only **one** rank-k query, sorting the entire array usually does extra work. If **hundreds of thousands** of rank-k queries target an unchanging array, the one-time sort cost is amortized across many `O(1)` lookups.

**A note on Java's library:** `Arrays.sort(int[])` is the primitive-array sort API. Do not assume every `Arrays.sort` overload or implementation shares the same worst-case and space guarantees. When stating a strict theoretical bound, name the specific algorithm carrying that guarantee rather than attributing undisclosed internal properties to every API.

## 9. Comparison Table of Options

The table below assumes n elements, k in `1..n` (except top-0), and the basic key-comparison model:

| Need | Approach | Time | Auxiliary space / notes |
| --- | --- | --- | --- |
| Min/max only | Single scan | `Θ(n)` | `O(1)` |
| Single rank-k value | Randomized Quickselect | Expected `O(n)`, worst-case `O(n²)` | Can be in-place; `O(n)` copy if preserving input |
| Single rank-k value, worst-case bound needed | Median of medians | `O(n)` worst-case | Harder to implement |
| Unordered top-k | Quickselect then take k | Expected `O(n)` | Handle ties per contract |
| Streaming top-k | Size-k min-heap | `O(n log(k+1))` | `O(k)` |
| Ordered top-k (heap) | Heap + extract k | `O(n log(k+1)+k log(k+1))` | `O(k)` |
| Ordered top-k on array | Quickselect + sort k | Expected `O(n+k log(k+1))` | May mutate input or require a copy |
| Total order | Well-bounded comparison sort | `O(n log n)` worst-case with standard mergesort/heapsort | Space/stability depend on algorithm |
| Many rank queries on static array | Sort once, then index | `O(n log n+q)` for q queries | Sort and store once |

Note that bounds in the table describe the **stated algorithms**, not a guarantee that real tools always match in raw speed. For example, a Java heap holding `Integer` has object/boxing overhead compared to `int[]`.

### Small k, Large k, and Query Count

- **Very small k:** a top-k heap helps when n elements cannot be held; for k=1, a direct min/max scan is even simpler.
- **k close to n:** returning nearly the entire sorted sequence can make full sorting more sensible.
- **Single rank-k query:** randomized Quickselect is usually worth considering if a hard worst-case bound is not required.
- **Many rank queries:** sorting once can beat running selection repeatedly.
- **Continuously changing data:** a sorted copy quickly goes stale; dynamic order-statistics structures and update-cost analysis may be needed.
- **Non-replayable stream:** a top-k heap stores little state, yet cannot answer queries asking for k larger than its configured capacity.

## 10. Multiple Queries and Preparation Cost

Suppose there are q questions "what is the k-th smallest element?" on the same **unchanging** array.

**Option 1:** run randomized Quickselect independently q times, each expected `O(n)`. Total expected `O(qn)`; plus possible copy cost if preserving input.

**Option 2:** sort the array once with an `O(n log n)` algorithm, then each query indexes a slot in `O(1)`. Total `O(n log n+q)`.

When q is large, Option 2 can pay off. When q is very small, Option 1 avoids preparing the full order unnecessarily.

If a **small batch of ranks** is known upfront to be selected together, multiselection or partition reuse can be considered, though it requires separate proof; never assume all q queries are solved by a single Quickselect pass.

If required to return **records** by rank where equal-key records have a priority policy, indexing from a sorted copy must also rely on a comparator matching the contract.

## 11. Duplicate Values, Score Ties, and Stability

Consider these records:

```text
A: 95 points
B: 90 points
C: 90 points
D: 85 points
```

For k=2, there are at least three contracts:

- **Exact 2 records, favoring earlier arrival on tie:** return `[A,B]`.
- **All records tied with the k-th position's score:** return `[A,B,C]`, since the top-2 threshold is 90.
- **Exact 2 records, no tie rule:** both `[A,B]` and `[A,C]` can be valid.

For deterministic, repeatable output, define an explicit comparison order, e.g.:

1. Score descending.
2. On equal score, input index ascending.
3. If needed, use unique `id` as final tie-breaker.

**Quickselect is not inherently stable:** element swaps can invert the order of records with equal keys. **A top-k heap whose comparator inspects only score** likewise does not automatically preserve arrival order on boundary ties.

With integer arrays, equal occurrences carry no observable identity. To test stability, use records containing an `id` alongside the comparison key.

### Rank k "by Distinct Value" Is a Different Problem

`a=[7,2,9,2,5,9,1]` has:

- 3rd smallest counting duplicates: `2`.
- 3rd smallest by distinct value: `5`.
- 2nd largest counting duplicates: `9`.
- 2nd largest distinct: `7`.

If asked for the **top-k distinct values**, selecting k occurrences and then deduplicating is insufficient because fewer than k values may remain. Maintain a distinct set or use an algorithm tailored to the new definition, and handle cases where the total number of distinct values is less than k.

## 12. Java 17+: Comparing Solutions on the Same Data

The standalone program below is named **`SelectionVsSortDemo.java`**. It demonstrates max scan, three-way randomized Quickselect, min-heap top-k, and full sort, while **leaving the input array unmodified**.

```java
import java.util.Arrays;
import java.util.Objects;
import java.util.PriorityQueue;
import java.util.concurrent.ThreadLocalRandom;

public class SelectionVsSortDemo {

    static int maximum(int[] input) {
        Objects.requireNonNull(input, "input");
        if (input.length == 0) {
            throw new IllegalArgumentException("empty array");
        }
        int best = input[0];
        for (int i = 1; i < input.length; i++) {
            if (input[i] > best) {
                best = input[i];
            }
        }
        return best;
    }

    private static void swap(int[] a, int i, int j) {
        int temporary = a[i];
        a[i] = a[j];
        a[j] = temporary;
    }

    // Rank is 1-based; equal values count as separate occurrences.
    static int kthSmallest(int[] input, int rank) {
        Objects.requireNonNull(input, "input");
        if (rank < 1 || rank > input.length) {
            throw new IllegalArgumentException("rank not in [1, n]");
        }

        int[] a = input.clone();
        int target = rank - 1;
        int left = 0;
        int right = a.length - 1;

        while (left <= right) {
            int pivot = a[
                    ThreadLocalRandom.current().nextInt(left, right + 1)];

            int less = left;
            int scan = left;
            int greater = right;

            while (scan <= greater) {
                if (a[scan] < pivot) {
                    swap(a, less++, scan++);
                } else if (a[scan] > pivot) {
                    swap(a, scan, greater--);
                } else {
                    scan++;
                }
            }

            if (target < less) {
                right = less - 1;
            } else if (target > greater) {
                left = greater + 1;
            } else {
                return a[target];
            }
        }

        throw new AssertionError("valid rank must be found");
    }

    // Output is the top-k multiset in ASCENDING order.
    static int[] topKLargestHeap(int[] input, int k) {
        Objects.requireNonNull(input, "input");
        if (k < 0 || k > input.length) {
            throw new IllegalArgumentException("k not in [0, n]");
        }
        if (k == 0) {
            return new int[0];
        }

        PriorityQueue<Integer> heap = new PriorityQueue<>();
        for (int value : input) {
            if (heap.size() < k) {
                heap.offer(value);
            } else if (value > heap.peek()) {
                heap.poll();
                heap.offer(value);
            }
        }

        int[] result = new int[k];
        for (int i = 0; i < k; i++) {
            result[i] = heap.poll();
        }
        return result;
    }

    static int[] fullSort(int[] input) {
        Objects.requireNonNull(input, "input");
        int[] result = input.clone();
        Arrays.sort(result);
        return result;
    }

    static int[] topKFromFullSort(int[] input, int k) {
        Objects.requireNonNull(input, "input");
        if (k < 0 || k > input.length) {
            throw new IllegalArgumentException("k not in [0, n]");
        }
        int[] sorted = fullSort(input);
        return Arrays.copyOfRange(
                sorted, sorted.length - k, sorted.length);
    }

    public static void main(String[] args) {
        int[] values = {7, 2, 9, 2, 5, 9, 1};

        System.out.println("Original: " + Arrays.toString(values));
        System.out.println("Maximum: " + maximum(values));
        System.out.println("3rd smallest: " + kthSmallest(values, 3));
        System.out.println("3rd largest: "
                + kthSmallest(values, values.length - 3 + 1));
        System.out.println("Top-3 via heap (asc): "
                + Arrays.toString(topKLargestHeap(values, 3)));
        System.out.println("Full sort (asc): "
                + Arrays.toString(fullSort(values)));
        System.out.println("Top-3 via full sort (asc): "
                + Arrays.toString(topKFromFullSort(values, 3)));
        System.out.println("Top-0: "
                + Arrays.toString(topKLargestHeap(values, 0)));
        System.out.println("Input unchanged: "
                + Arrays.toString(values));
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac SelectionVsSortDemo.java
java SelectionVsSortDemo
```

Exact standard output (Quickselect values are invariant across pivot choices):

```text
Original: [7, 2, 9, 2, 5, 9, 1]
Maximum: 9
3rd smallest: 2
3rd largest: 7
Top-3 via heap (asc): [7, 9, 9]
Full sort (asc): [1, 2, 2, 5, 7, 9, 9]
Top-3 via full sort (asc): [7, 9, 9]
Top-0: []
Input unchanged: [7, 2, 9, 2, 5, 9, 1]
```

### Explaining the Code and Complexity

- `maximum` keeps only one `best` variable; empty input is rejected.
- `kthSmallest` requires **1-based** rank. `rank=3` corresponds to `target=2`; invalid ranks throw an exception.
- `input.clone()` preserves the source array. Quickselect operates on the copy, taking extra `O(n)` space and copy work.
- The pivot is drawn within the active range via `ThreadLocalRandom.current().nextInt(left,right+1)`. Three-way partitioning organizes around the pivot key, returning only once the target rank is resolved.
- `topKLargestHeap` uses `PriorityQueue<Integer>`, a min-heap by default. When `k>0`, `peek` is always non-null once the heap reaches size k; using `>` rather than `>=` stays accurate for **value** multisets.
- `poll()` pops the **smallest** item in the heap, so the method returns top-k **ascending**; reverse the output after extracting all k items if descending is wanted.
- `fullSort` clones then calls `Arrays.sort`. `topKFromFullSort` slices the length-k tail; if `k=0`, the tail slice is empty.
- The 3rd largest element converts to the `(n-3+1)`-th smallest rank, rank 5 in the example, returning `7`.
- All three strategies handle duplicate values. No precondition that the source array is sorted is needed.

Actual runtime of Java's `PriorityQueue` also reflects boxing and allocation overhead; never conclude timing differences from one small run. To evaluate speed, benchmark across varying n/k sizes, data types, and workloads.

## 13. Brief Proofs of Correctness

**Max scan:** after each examined prefix, `best` is the maximum element of that prefix. Upon reading a new value, take the max of it and `best`. After n steps, the invariant gives the global max of the array.

**Three-way Quickselect:** after partitioning, values before `less` are smaller than pivot, those in `[less,greater]` equal pivot, and those after `greater` exceed pivot. Because these regions are ordered relative to the whole sequence, if the target rank is in the equal region the returned value is pivot; otherwise one side can be safely discarded. The unprocessed segment shrinks, so the algorithm terminates.

**Top-k heap:** after the first i elements, the heap holds the exact `min(i,k)` largest occurrences. If a new candidate does not exceed the weakest element in the group, skipping it cannot lose a needed top-k value. If it is larger, replacing the weakest element preserves the invariant. After scanning n elements, the heap holds the top-k; popping minimums yields them in ascending order.

**Full sort then slice:** once the array is sorted ascending, the last k elements are no smaller than any element before them. Hence the tail slice holds the exact k largest occurrences.

These proofs address **values** only. Proving stability over records requires additional conditions on the comparator and tie ordering.

## 14. Common Mistakes

1. **Full sorting to get max or one rank k** without considering scanning or selection.
2. **Confusing rank k with index k:** 1-based rank k corresponds to `aSorted[k-1]`.
3. **Confusing top-k with k-th:** top-k needs k elements, k-th needs just one value.
4. **Confusing unordered top-k with sorted top-k:** a heap does not fully sort itself.
5. **Using a min-heap for top-k smallest** without reversing comparison direction; that case usually requires a max-heap.
6. **Treating Quickselect as always `O(n)` worst-case;** standard linear performance is expected under random pivots.
7. **Forgetting to clone when input must stay unmodified:** many partitioning algorithms reorder elements.
8. **Ignoring duplicate elements,** yielding wrong ranks or wrong counts in top-k.
9. **Filtering all keys `>=threshold`** and assuming exact k records are returned despite ties.
10. **Omitting a tie-breaker policy** when two records share a score but have different IDs.
11. **Using invalid k:** k-th needs `1≤k≤n`; top-k may specify `0≤k≤n`.
12. **Equating every `Arrays.sort` overload** with the same internal algorithm and same worst-case bound.
13. **Counting only lookup work while ignoring output emission cost:** top-k has output-writing cost at least `\Omega(k)`.
14. **Ignoring query count:** selecting k elements once differs from serving millions of rank queries on a static array.

## 15. Testing Outputs and Edge Cases

| Input / requirement | Right output |
| --- | --- |
| `[]`, top-0 | `[]` |
| `[]`, k-th rank 1 | Invalid |
| `[5]`, k-th rank 1 | `5` |
| `[5]`, top-1 | `[5]` |
| `[3,3,3]`, top-2 counting duplicates | `[3,3]` |
| `[-5,-1,-9]`, top-2 largest ascending | `[-5,-1]` |
| `[-5,-1,-9]`, 2nd smallest | `-5` |
| `[7,2,9,2,5,9,1]`, 3rd smallest | `2` |
| `[7,2,9,2,5,9,1]`, top-3 ascending | `[7,9,9]` |
| `k<0` or `k>n` for top-k | Invalid |
| `rank=0` or `rank>n` for 1-based k-th | Invalid |

For testing on small arrays, use `Arrays.sort` on a **copy** as a test **oracle**:

1. Generate diverse arrays: already ascending, reversed, heavy duplicates, all elements equal, negative numbers, `Integer.MIN_VALUE` and `Integer.MAX_VALUE`.
2. Sort a copy into `sorted`.
3. For every `rank=1..n`, compare `kthSmallest(a,rank)` against `sorted[rank-1]`.
4. For every `k=0..n`, compare `topKLargestHeap(a,k)` against the tail slice `sorted[n-k..n)` in the same ascending order.
5. Verify input before/after is unchanged when required by the API contract.
6. For equal-key records, test cases with multiple entries tied at the k boundary to check tie-breaking.

Cross-checking against full sorting catches bugs across many tests, though it **does not replace proving** correctness or complexity guarantees for all inputs.

## 16. Self-Check Exercises

**Exercise 1.** For `a=[7,2,9,2,5,9,1]`, find the 3rd largest, 3rd smallest, and descending top-3 largest. Does any of these require sorting **the entire sequence**?

**Exercise 2.** For `a=[4,4,4,8,8,1]`, what are the "2nd largest counting duplicates" and "2nd largest distinct"?

**Exercise 3.** Trace the top-3 min-heap while scanning `7,2,9,2,5,9,1`. After `5` and after the second `9`, what values does the heap hold?

**Exercise 4.** During three-way partitioning in Quickselect, why can it stop when rank k lies in the equal-to-pivot region? If the target rank lies on the right, which region continues?

**Exercise 5.** With `k=10` and very large n, what advantage does a top-k heap have over full sorting? When `k=n`, how does the conclusion change?

**Exercise 6.** Four records `A:95, B:90, C:90, D:85` need top-2. What is the result under (a) exact 2 records favoring earlier arrival; (b) taking everyone tied at the threshold score?

**Exercise 7.** Compare running Quickselect q times in expected `O(qn)` against sorting once in `O(n log n+q)`. Under what condition is sorting once worthwhile?

**Exercise 8.** Design the contract for `topKLargest` returning exact k occurrences, sorted ascending, preserving the source array, and allowing k=0. What are the main preconditions and postconditions?

### Suggested Answers

1. 3rd largest `7`; 3rd smallest `2`; descending top-3 `[9,9,7]`. None requires sorting all n elements.
2. 2nd largest counting duplicates `8`; 2nd largest distinct `4`.
3. After `5`: `{5,7,9}`; after the second `9`: `{7,9,9}`.
4. The entire middle region equals the pivot and occupies that rank interval; if `target>greater`, process `[greater+1,right]`.
5. The heap needs only `O(k)` space and `O(n log(k+1))` time. When `k=n`, the heap holds n items and ordered extraction costs `n log n`, diminishing the advantage.
6. (a) `[A,B]`; (b) `[A,B,C]`.
7. When q is large and the array does not change, the one-time sort cost amortizes over many `O(1)` queries. When data updates continuously, re-analyze.
8. Require `input!=null` and `0≤k≤n`. Result has length k, is non-decreasing, holds the k highest-valued occurrences; when `k>0`, every unselected value is no greater than the smallest selected value; input is unchanged; `k=0` returns `[]`.

## Key Takeaways

- **Only min/max needed:** single scan, `Θ(n)` time and `O(1)` auxiliary space.
- **Only rank-k value needed:** randomized Quickselect has **expected `O(n)` time**, though worst case can be quadratic; worst-case `O(n)` selection needs a dedicated algorithm.
- **Top-k needed with small k or streaming data:** a size-k heap uses `O(k)` space without retaining all data.
- **Sorted top-k needed:** select first then sort only k elements; clarify output order and tie handling.
- **Full order or many rank queries on a static array needed:** sorting once can be the better choice.
- **Always specify clearly** 0-based vs. 1-based k, duplicate counting, output count, tie-breaking policy, static vs. streaming data, and whether input mutation is allowed.