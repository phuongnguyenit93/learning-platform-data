# Introsort and Combining Multiple Sorting Strategies

Every sorting algorithm typically has strengths in some situations and weaknesses in others. **Quicksort** is often fast in practice thanks to in-place partitioning, yet can slow down to `O(n²)` if it repeatedly picks skewed pivots. **Heapsort** guarantees `O(n log n)` in the worst case yet generally has less favorable memory access patterns. **Insertion sort** is `O(n²)` on long ranges, yet very simple with low fixed overhead when a range has few elements.

**Introsort (introspective sort)** combines the strengths of these strategies:

1. **Start with Quicksort-style partitioning** to take advantage of its typical speed.
2. **Track a partition depth budget.** If partitioning goes too deep while the range is still large, **switch to Heapsort** to protect the worst-case time bound.
3. **Use Insertion sort for small ranges**, where a simple algorithm usually saves overhead compared to continuing to subdivide.

This is an example of **hybrid algorithm design**: choosing a strategy based on the problem's state rather than forcing a single algorithm to handle all sizes and data distributions. Switching strategies must uphold the sorting contract: the final result is **non-decreasing** and contains **the exact input elements**, including duplicates.

## 1. Comparing the Roles of the Three Algorithms

| Strategy | Core Idea | Time Typically of Interest | Strengths and Limitations |
|---|---|---|---|
| Quicksort | Pick a `pivot` value, separate elements smaller/larger than the pivot, then process subranges | `O(n log n)` with reasonably balanced splits; worst `O(n²)` without a safeguard | In-place partitioning, favorable on many real datasets; vulnerable to skewed splits |
| Heapsort | Build a **max-heap**, repeatedly move the largest element to the end of the active range | `Θ(n log n)` in the worst case | Tight upper bound and `O(1)` auxiliary space iteratively; memory access is typically less contiguous |
| Insertion sort | Insert each element into an already sorted prefix | `O(k²)` on a range of length `k`; `O(k)` if already sorted | Compact structure, well-suited to very short or nearly sorted ranges |
| **Introsort** | Quicksort first, Heapsort when depth budget runs out, Insertion sort for short ranges | **`O(n log n)` worst case** for `n≥2` | Combines practical efficiency with theoretical guarantee; requires careful bounds and strategy switching |

Asymptotics only describe growth rates as input gets large. Specific cutoff thresholds depend on CPU, caches, `pivot` selection, data types, and comparison costs. For instance, `16` or `24` elements are tunable implementation choices to benchmark, **not mandatory constants in Introsort's definition**.

### Why Not Use Quicksort Alone?

Suppose a pivot rule repeatedly creates partitions of size `0` and `n-1`. Work follows:

\[
T(n)=T(n-1)+\Theta(n),
\]

giving `T(n)=Θ(n²)`. Random pivots or median-of-three sampling can improve typical behavior, yet **do not by themselves guarantee an `O(n log n)` worst-case bound** across all inputs. Introsort controls that risk with a fallback algorithm carrying a hard guarantee: Heapsort.

### Why Is Insertion Sort Inside an `O(n log n)` Algorithm?

For a range of just a handful of elements, choosing a pivot, partitioning, and managing calls can incur non-trivial fixed overhead. Insertion sort needs only simple comparisons and shifts. If the length limit for Insertion sort ranges is a constant `K`, total work across all small ranges is bounded by `O(nK)=O(n)`, preserving Introsort's `O(n log n)` guarantee.

## 2. Introsort Dispatch Flow

A typical version applied to sequence `a[0..n-1]`:

```text
introSort(a):
    if n < 2: return
    depthLimit = 2 * floor(log2(n))
    sortRange(a, 0, n, depthLimit)

sortRange(a, from, to, depthLimit):
    if range is very short:
        insertionSort(a, from, to)
        return

    if depthLimit == 0:
        heapSort(a, from, to)
        return

    pick pivot and partition range
    call sortRange on remaining subranges
        with depthLimit - 1
```

We use **half-open intervals `[from,to)`**: index `from` is inclusive, index `to` is exclusive. Segment length equals `to-from`. An empty range has `from==to`. Keeping one convention prevents off-by-one bugs at endpoints.

**Priority order:** if the range is already short, Insertion sort suffices; if the range is still long and the depth budget is exhausted, use Heapsort; if neither condition triggers, continue Quicksort partitioning.

A common budget is `2⌊log₂n⌋`. This is **the allowed number of partition levels along one execution path**, not the array size and not a comparison counter. When recursing into child branches, the budget decreases. If only one branch keeps skewing, that branch quickly runs out of budget and switches to Heapsort. Subranges do not necessarily switch strategies at the same time.

Industrial implementations may apply further optimizations: Insertion sort thresholds, `pivot` selection, and stack management can all vary. What defines Introsort is **starting with a practical fast-path algorithm and falling back to a worst-case-bounded algorithm when signs of degeneration appear**.

## 3. Three-Way Partitioning for Duplicate Elements

Basic Quicksort typically partitions into two sides relative to `pivot`. When many values are equal, repeatedly reprocessing duplicate elements wastes work. The implementation in this lesson uses **three-way partitioning**:

- `[from,lt)` holds values **less than** `pivot`.
- `[lt,gt+1)` holds values **equal to** `pivot` once partitioning finishes.
- `[gt+1,to)` holds values **greater than** `pivot`.

During scanning, an extra pointer `i` maintains the invariant:

```text
[from ... lt)   [lt ... i)    [i ... gt]    (gt ... to)
   < pivot       = pivot       unexamined     > pivot
```

Initially `lt=i=from` and `gt=to-1`. While `i<=gt`:

1. If `a[i]<pivot`, swap `a[i]` with `a[lt]`, then increment both `lt` and `i`.
2. If `a[i]==pivot`, increment only `i`.
3. If `a[i]>pivot`, swap `a[i]` with `a[gt]` and decrement `gt`; **do not increment `i`**, because the element swapped from the back has not been classified yet.

For example, with `pivot=4`, partitioning `[4,2,4,7,1,4,9]` can yield regions equivalent to:

```text
[2, 1] | [4, 4, 4] | [9, 7]
 < 4   |    = 4    |  > 4
```

After partitioning, **the equal-to-pivot region needs no further sorting** since all values in it are identical. Only the smaller and larger regions need further work. If the whole segment equals `pivot`, partitioning scans it once and both child regions are empty. This is very helpful for sequences with many duplicates.

In the code, `pivot` is selected via **median-of-three sampling**: the first, middle, and last elements of the range. This is a common heuristic to reduce the chance of picking an obvious extremum; it **does not guarantee** balanced partitions. Correctness comes from placing every element into its right region, while the worst-case time guarantee comes from the Heapsort fallback.

## 4. Fallback Heapsort and Subrange Insertion Sort

### Heapsort for Range `[from,to)`

If the depth budget reaches `0` while the range is still large, we sort **only that subrange** with Heapsort. Never accidentally re-sort the entire array from index 0 or modify elements outside the assigned bounds.

The max-heap uses indices **relative** to `from`:

- Relative node `r` has left child `2r+1` and right child `2r+2` when those indices are less than the heap size.
- The actual array element is `a[from+r]`.
- After building the heap, `a[from]` holds the largest remaining value in the heap region.
- Swap the root with the last heap slot, shrink heap size, and sift down to place the next largest value.

Heap construction takes `O(k)` for a range of length `k`, and extractions take `O(k log k)` total. The implementation below writes `siftDown` iteratively, giving Heapsort `O(1)` auxiliary space.

### Insertion Sort on Small Ranges

For ranges of at most `16` elements, scan left to right, keeping a sorted prefix and inserting each new element into its proper spot by shifting larger values right.

Insertion sort invariant: before iteration `i`, prefix `a[from..i-1]` is non-decreasing and contains the exact original elements of that prefix. After shifting larger elements and inserting old `a[i]`, the prefix grows by one element while remaining ordered.

Although a single range of length `k` can take `Θ(k²)`, capping `k<=16` bounds each range's work by a constant. Total cost across all small ranges is therefore linear in the number of elements.

## 5. Complete Java 17+ Program

The code below is **an illustrative Introsort implementation** independent of library sorting routines. It combines:

- Quicksort with **median-of-three** and **three-way partitioning**.
- Heapsort when the depth budget is exhausted.
- Insertion sort for ranges of at most `16` elements.
- Recursing **only on the smaller segment** and looping over the larger segment to bound call-stack frames.

Results are sorted ascending **directly in the input array**. The public method treats `null` as invalid input and throws `IllegalArgumentException`. Empty and single-element arrays are valid and require no work.

Save as **`IntroSortDemo.java`**:

```java
import java.util.Arrays;

public final class IntroSortDemo {
    private static final int INSERTION_THRESHOLD = 16;

    private IntroSortDemo() {
    }

    public static void introSort(int[] a) {
        if (a == null) {
            throw new IllegalArgumentException("array must not be null");
        }
        if (a.length < 2) {
            return;
        }

        // floor(log2(n)) for n >= 2; avoids floating-point log.
        int floorLog2 = 31 - Integer.numberOfLeadingZeros(a.length);
        int depthLimit = 2 * floorLog2;
        sortRange(a, 0, a.length, depthLimit);
    }

    // Processes half-open range [from, to).
    private static void sortRange(
            int[] a, int from, int to, int depthLimit) {
        while (to - from > INSERTION_THRESHOLD) {
            if (depthLimit == 0) {
                heapSort(a, from, to);
                return;
            }
            depthLimit--;

            int mid = from + (to - from) / 2;
            int pivot = medianOfThree(a[from], a[mid], a[to - 1]);

            int lt = from;
            int i = from;
            int gt = to - 1;

            // [from,lt): < pivot
            // [lt,i): == pivot
            // [i,gt]: unexamined
            // (gt,to): > pivot
            while (i <= gt) {
                if (a[i] < pivot) {
                    swap(a, lt, i);
                    lt++;
                    i++;
                } else if (a[i] > pivot) {
                    swap(a, i, gt);
                    gt--;
                    // Do not increment i: value swapped from end is unexamined.
                } else {
                    i++;
                }
            }

            // [lt,gt+1) equals pivot and needs no further sorting.
            int leftLength = lt - from;
            int rightLength = to - (gt + 1);

            // Recurse only on the smaller segment.
            if (leftLength < rightLength) {
                sortRange(a, from, lt, depthLimit);
                from = gt + 1;
            } else {
                sortRange(a, gt + 1, to, depthLimit);
                to = lt;
            }
            // The while loop continues processing the larger segment.
        }

        insertionSort(a, from, to);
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

    private static void insertionSort(int[] a, int from, int to) {
        if (to - from < 2) {
            return;
        }
        for (int i = from + 1; i < to; i++) {
            int value = a[i];
            int j = i - 1;
            while (j >= from && a[j] > value) {
                a[j + 1] = a[j];
                j--;
            }
            a[j + 1] = value;
        }
    }

    // Heapsort only within [from,to); heap indices are relative.
    private static void heapSort(int[] a, int from, int to) {
        int length = to - from;

        // Build max-heap bottom-up from parent nodes.
        for (int root = length / 2 - 1; root >= 0; root--) {
            siftDown(a, from, root, length);
        }

        for (int end = length - 1; end > 0; end--) {
            swap(a, from, from + end);
            siftDown(a, from, 0, end);
        }
    }

    private static void siftDown(
            int[] a, int base, int root, int heapSize) {
        // Nodes in the second half have no children; this check also
        // avoids computing 2*root+1 when root is large.
        while (root < heapSize / 2) {
            int child = 2 * root + 1;
            if (child + 1 < heapSize
                    && a[base + child] < a[base + child + 1]) {
                child++;
            }
            if (a[base + root] >= a[base + child]) {
                return;
            }
            swap(a, base + root, base + child);
            root = child;
        }
    }

    private static void swap(int[] a, int i, int j) {
        int temp = a[i];
        a[i] = a[j];
        a[j] = temp;
    }

    public static void main(String[] args) {
        int[] mixed = {
            9, 4, 7, 3, 8, 1, 2, 5, 6, 0, 9,
            3, -2, 12, 10, 11, 4, 7, 5, 5, 1
        };
        introSort(mixed);
        System.out.println("Mixed: " + Arrays.toString(mixed));

        // Intentionally pass depth 0 to test the Heapsort fallback
        // branch; this tests an internal helper method directly.
        int[] forcedHeap = {
            19, 8, 14, 3, 0, 11, 5, 18, 7, 12,
            4, 16, 1, 10, 6, 17, 2, 13, 9, 15
        };
        sortRange(forcedHeap, 0, forcedHeap.length, 0);
        System.out.println("Heap fallback: "
                + Arrays.toString(forcedHeap));

        int[] allEqual = new int[40];
        Arrays.fill(allEqual, 7);
        introSort(allEqual);
        boolean allSeven = true;
        for (int x : allEqual) {
            if (x != 7) {
                allSeven = false;
                break;
            }
        }
        System.out.println("All equal: " + allSeven);

        int[] reverse = new int[32];
        for (int i = 0; i < reverse.length; i++) {
            reverse[i] = reverse.length - 1 - i;
        }
        introSort(reverse);
        System.out.println("Reverse endpoints: "
                + reverse[0] + ", " + reverse[reverse.length - 1]);

        int[] already = {-3, -1, 0, 5, 5, 9};
        introSort(already);
        System.out.println("Already sorted: "
                + Arrays.toString(already));

        int[] empty = {};
        introSort(empty);
        System.out.println("Empty length: " + empty.length);

        int[] one = {42};
        introSort(one);
        System.out.println("One: " + Arrays.toString(one));
    }
}
```

Use JDK 17 or later:

```bash
javac IntroSortDemo.java
java IntroSortDemo
```

Exact output:

```text
Mixed: [-2, 0, 1, 1, 2, 3, 3, 4, 4, 5, 5, 5, 6, 7, 7, 8, 9, 9, 10, 11, 12]
Heap fallback: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19]
All equal: true
Reverse endpoints: 0, 31
Already sorted: [-3, -1, 0, 5, 5, 9]
Empty length: 0
One: [42]
```

**Reading the example:**

- `mixed` contains negatives, positives, and duplicates. The output preserves the **frequency** of each value and is non-decreasing.
- `forcedHeap` has `20 > 16` elements and invokes `sortRange` with budget `0`, thus exercising the **Heapsort fallback** branch. This deliberately tests an internal code path, not a typical API call.
- `allEqual` checks a sequence full of identical values. Three-way partitioning eliminates the entire equal block without re-splitting each copy.
- `reverse` tests initially descending data; `already` tests already ascending data; `empty` and `one` verify boundary cases.

### Why Does the Code Recurse Only on One Side?

After partitioning, the `< pivot` and `> pivot` sides are independent. Instead of recursing on both sides, `sortRange` **recurses on the smaller side** and updates `from` or `to` to handle the larger side inside the active `while` loop.

Because the recursed side has size at most half the active range, **concurrent recursion frames** are bounded by `O(log n)`. This limits deep-stack risk even before accounting for the depth budget. The full program still uses `O(log n)` auxiliary stack space, even though partitioning, Heapsort, and Insertion sort allocate no extra arrays.

## 6. Correctness Analysis

To prove Introsort correct, verify each component and the transitions between them.

**(1) Partitioning preserves the element multiset.** Each partition step only swaps elements within `[from,to)`, neither adding nor dropping values. The four-region invariant ensures that when `i>gt`, all left elements are smaller than the pivot, middle elements equal the pivot, and right elements exceed the pivot. Thus sorting both outer regions sorts the entire range.

**(2) Partitioning never stalls.** Each step either increments `i` or decrements `gt`, so unexamined elements `gt-i+1` decrease every iteration. Upon completion, at least one element sits in the equal region because `pivot` was drawn from the range itself. Subsequent calls handle strictly smaller ranges or hit a stopping condition.

**(3) Insertion sort is correct on small ranges.** The sorted-prefix invariant and right-slot insertion guarantee `[from,to)` is ordered upon completion. It only shifts and reinserts existing elements within the range, preserving the value multiset.

**(4) Heapsort is correct on the assigned subrange.** The max-heap holds the largest element at its root. Each swap with the heap's end moves a maximum to the back of the unsorted region; shrinking `end` and sifting down extends the sorted suffix. When done, the whole range is ordered and all swaps stay strictly within `[from,to)`.

**(5) Strategy switching preserves invariants.** At any call to `sortRange`, elements outside the range are already placed in valid regions by ancestor partitions. Switching algorithms for **the remainder of that same range** only permutes elements inside it. Whether Insertion sort, Heapsort, or continued Quicksort runs, the final contract remains satisfied.

**(6) The algorithm terminates.** Partitioning shrinks segment size or decrements the depth budget. Once small enough, Insertion sort finishes in finite steps; once the budget hits `0`, Heapsort finishes in finite loops. Hence no execution path can run indefinitely on valid finite inputs.

**Scope of the claim:** this sorts `int[]` in natural numerical order. If adapted to sort objects with a custom comparator, the comparator must be **consistent** with an ordering relation (especially transitive); a self-contradictory comparator breaks the proof.

## 7. Why Does Introsort Have an `O(n log n)` Worst-Case Bound?

Let `n` be the number of elements, `K=16` the small-range threshold, and `D=2⌊log₂n⌋` the initial partition budget.

**Quicksort phase.** Partitioning a range of length `m` scans it a number of times proportional to `m`, i.e., `O(m)`. At any partition level, active subranges are disjoint, so at most `n` total elements are scanned per level. Along any branch, partition depth never exceeds `D=O(log n)`. Total partitioning work is therefore bounded by **`O(n log n)`**, even if splits are severely skewed.

**Heapsort phase.** Ranges handed off to Heapsort are **disjoint** subranges left over after partitioning. A range of length `m` is sorted by Heapsort in `O(m log m)`. Summing across all Heapsort ranges cannot exceed `O(n log n)` because their total length is at most `n`.

**Insertion sort phase.** Remaining ranges each have at most `K` elements. A range of length `m<=K` takes `O(mK)`; summing over all gives at most `O(nK)`. Since `K` is constant, this phase is `O(n)`.

Adding all three phases yields the worst-case bound **`O(n log n)`** for `n>=2`. Typical cases with balanced splits are also `O(n log n)`. When all elements are equal, three-way partitioning can finish the whole range in `O(n)` in this implementation; that is a favorable case and does not change the worst-case bound.

| Criterion | For the Introsort Implementation Above |
|---|---|
| Worst-case time | `O(n log n)` for `n>=2` |
| Typical time | Near `O(n log n)`, depending on data and operation costs |
| Partitioning on all-equal sequence | `O(n)` when range is long enough for three-way partitioning |
| Auxiliary memory | `O(log n)` stack; no auxiliary array proportional to `n` |
| In-place | **Yes**, in the sense of requiring no `Θ(n)` auxiliary array |
| Stable | **Not guaranteed** |
| Element count & multiplicity preservation | **Yes**, because it only swaps/shifts inside the array |

### In-Place vs. Stable

**In-place** concerns memory; **stable** concerns relative order among elements sharing equal keys. Introsort is generally unstable because swaps during partitioning and Heapsort can reorder equal-key records.

For instance, two records `(score=8, name=A)` and `(score=8, name=B)` originally appear as A then B. A stable sort must keep A before B when sorting by score; the illustrated Introsort **makes no such promise**. On `int[]`, equal copies look identical so stability cannot be observed from plain numeric values.

If stability is required, choose a sorting method with a stability contract or intentionally include the original index in the sort key. That may affect memory cost and data structures.

## 8. When to Use Introsort and What to Consider

**Introsort fits well when:**

- You need **general-purpose comparison sorting** with a strict worst-case bound.
- You want Quicksort's practical speed without risking skewed splits degrading cost to `Θ(n²)`.
- In-place sorting is acceptable and stability is not required.
- Data spans many sizes; short segments benefit from a dedicated small-range strategy.

**Not automatically the best choice when:**

- You need a **stable sort** for equal-key records; settle that contract first.
- Data permits non-comparison sorting, such as integer keys in a small range: Counting sort or Radix sort may fit better once memory bounds are checked.
- Data already has many sorted runs and an adaptive algorithm can exploit them; a run-aware merge approach may perform better.
- Data exceeds RAM and disk I/O dominates; consider external sorting.
- The standard library already provides a sort matching your contract; in production code, prefer well-tested, tuned library routines first, and write a custom Introsort only when specific control is needed.

**Do not infer library internals from this example:** this Java program is a custom educational implementation. The existence of `Arrays.sort` does not mean every array/object type or every JDK version uses these exact three strategies or threshold `16`.

## 9. Common Mistakes When Combining Algorithms

| Mistake | Consequence | Fix |
|---|---|---|
| Picking a better `pivot` and claiming `O(n log n)` worst case | Adversarial inputs can still skew Quicksort repeatedly | Track depth and fall back to a truly bounded algorithm |
| Forgetting to decrement `depthLimit` after partitioning | Heapsort fallback fails to trigger in time | Decrement the budget at each partition level |
| Switching to Heapsort yet sorting the whole array | Corrupts ancestor partition boundaries, causing extra work or errors | Pass `[from,to)` strictly and operate only inside that range |
| Swapping an element `> pivot` and immediately incrementing `i` | Skips the unexamined element swapped from the end | Decrement `gt` and re-inspect `a[i]` |
| Forgetting the `== pivot` region | Pointlessly re-sorts duplicate copies | Use three-way partitioning and skip the equal region |
| Inconsistent `[from,to)` bounds | Off-by-one bugs, missing last element or out-of-bounds access | Consistently use `to-from` and `to-1` |
| Computing midpoint as `(from+to)/2` | Sum of two indices can overflow `int` | Use `from+(to-from)/2` |
| Computing heap children as `2*root+1` for arbitrary `root` | Can overflow or access past heap bounds | Check child existence first; index relative to `from` |
| Using Insertion sort on too large a range | `O(k²)` cost starts dominating | Keep the threshold small; benchmark if tuning |
| Claiming Introsort is stable | Equal-key records can be reordered | Check the stability contract and switch solutions if needed |
| Skipping tests with many equal values | Can loop inefficiently or expose three-way logic bugs | Test all-equal and heavy-duplicate sequences |
| Testing only random data | Misses rarely triggered fallback paths | Explicitly exercise the Heapsort branch and boundary shapes |

### Meaningful Testing

Because Introsort is hybrid, tests should cover **all execution paths**, not just a few random inputs:

1. **Empty and singleton:** no out-of-bounds access.
2. **Small ranges:** verify Insertion sort preserves order and frequencies.
3. **Large ranges with heavy duplicates:** verify three-way partitioning handles them properly.
4. **Ascending, descending, nearly sorted, all-equal arrays:** expose `pivot` bias and boundary bugs.
5. **Negatives, `Integer.MIN_VALUE`, `Integer.MAX_VALUE`:** verify comparisons never use overflow-prone subtraction.
6. **Subrange Heapsort with `from>0`:** verify elements outside the range remain untouched.
7. **Exhausted depth budget:** invoke the Heap path explicitly like the example to confirm the fallback works.
8. **Cross-check many random arrays:** compare against a trusted sort and verify both **ordering** and **value multiset**.

Checking only `a[i]<=a[i+1]` is insufficient: a buggy routine that drops or duplicates elements can still output an ordered array. Comparing against a reference sort or checking value frequencies catches data-preservation bugs.

## 10. Practice Exercises

**Exercise 1 — Strategy selection.** With `n=64` and threshold `K=16`, what is the initial budget `2⌊log₂64⌋`? If a branch is still longer than `16` after exhausting its budget, what happens next?

*Check answer:* budget is `12`; the still-large branch switches to Heapsort instead of continuing Quicksort partitioning.

**Exercise 2 — Three-way invariant.** Suppose `pivot=5` and `a[i]>5`. Why is it valid to decrement `gt` after swapping `a[i]` with `a[gt]` while **not** incrementing `i` right away?

*Hint:* the value just moved from `gt` to `i` is unclassified; incrementing `i` risks skipping it.

**Exercise 3 — Fallback correctness.** Why does sorting a subrange with Heapsort not break the guarantees established by higher-level partitions?

*Hint:* the subrange holds only values belonging to `< pivot` or `> pivot` per ancestor invariants; Heapsort swaps **strictly inside that range**, leaving cross-partition relations intact.

**Exercise 4 — Total cost.** If there are many small ranges, each of length at most `K` and sorted by `O(K²)` Insertion sort, why does total cost not become `O(n²)`?

*Hint:* total length across all ranges cannot exceed `n`. A range of length `m<=K` takes `O(mK)`, so the sum is `O(nK)`; for fixed `K`, that is `O(n)`.

**Exercise 5 — Stability.** Given records `(8,A)`, `(3,C)`, `(8,B)` sorted ascending by numeric key, which result proves the algorithm is unstable?

*Answer:* `(3,C),(8,B),(8,A)` is sorted by key yet reverses the two key-`8` records relative to the input.

**Exercise 6 — Testing the Heap segment.** Create an array with distinct sentinel values outside `[from,to)`, call Heapsort directly on the middle range, and verify that both outer regions remain unmodified.

*Hint:* put recognizable sentinel values at start/end, pick `from>0`, `to<a.length`, and assert the outer regions before and after sorting.

## Remember

**Introsort is a situation-aware strategy dispatcher:** use Quicksort for fast partitioning, switch to Heapsort if a partition branch goes too deep, and use Insertion sort for short segments. You must understand **partition invariants, the depth budget, subrange boundaries, and the sorting contract** together. The right combination delivers **`O(n log n)` worst-case time**, `O(log n)` stack space, and strong practical speed across diverse inputs, though it is not stable by default.