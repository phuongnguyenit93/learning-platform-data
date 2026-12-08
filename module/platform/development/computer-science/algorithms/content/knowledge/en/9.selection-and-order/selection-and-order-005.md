# Median of Medians and Guaranteed Pivot Selection

When a problem asks for the **k-th smallest value** of a sequence, sorting the entire sequence is not strictly necessary. Rank-selection algorithms (*selection*) only need to determine one specific **order statistic**. Quickselect uses **pivot** partitioning to discard elements that cannot contain the answer; it is usually fast, but can fall into a **Θ(n²)** worst case when pivots are repeatedly too skewed.

**Median of medians** (BFPRT, named after Blum–Floyd–Pratt–Rivest–Tarjan) is a **guaranteed pivot-selection** technique: divide the data into groups of 5, take the median of each group, and then use the median of those medians as the pivot. This pivot is not necessarily the exact median of the whole array, yet it guarantees enough elements on both sides so that selection takes only **O(n) time even in the worst case**.

This lesson explains the problem specification, grouping procedure, proof of the roughly 30% elimination bound, recurrence relation, updating partition bounds, a Java 17 program with tests, edge cases, and when to apply it.

## 1. Specification: Finding the Value at Rank k

**Input:** an array `a` of `n ≥ 1` integers, possibly negative, positive, or containing duplicates; an index `k` with `0 ≤ k < n`. **Output:** the value at index `k` if the array were sorted non-decreasing. This is **0-based rank**.

Example:

~~~text
Data:              [7, 2, 9, 2, 5]
Sorted for check:  [2, 2, 5, 7, 9]
k=0 -> 2; k=1 -> 2; k=2 -> 5; k=4 -> 9
~~~

The output is a **value**, not the index of a record in the original array. When values are equal, they are counted by **occurrence**. If a problem asks for the "t-th smallest element" using **1-based** counting, pass `k=t−1` to the 0-based API.

Letting the result be `v`, the specification can be stated without sorting:

~~~text
count(a[i] < v) <= k < count(a[i] <= v)
~~~

This condition is important when multiple elements equal `v`. One cannot demand exactly `k` elements **strictly smaller** than `v`: for example, `[2,2,2]` with `k=2` still has result `2`, even though no element is `< 2`.

For `n=0` or `k` outside `[0,n)`, no `k`-th value exists under this contract. The example Java method throws `IllegalArgumentException` to report violated preconditions.

**Distinguishing selection from sorting:** full sorting produces the order of **every** element. Selection needs only one rank. If thousands of independent rank queries must be answered afterward on static data, sorting once may be more advantageous than re-selecting each time.

## 2. Why Does the Pivot Change Complexity?

Suppose we are finding the `k`-th value in a segment. Pick pivot `p`, then partition into three regions:

~~~text
L: all elements < p
E: all elements = p
G: all elements > p
~~~

After partitioning:
- If k belongs to region L, discard all of E and G and continue inside L.
- If k belongs to region E, **return p** immediately.
- If k belongs to region G, discard L and E and continue inside G, with the corresponding rank if using local indexing.

One partition step does O(m) work on m elements. If the pivot is near the median, the largest branch is only about m/2; total work is near `m+m/2+m/4+...`, which is O(m).

Conversely, if the **smallest** element is always picked as pivot while searching for the largest element, each pass eliminates only one element:

~~~text
Sizes: n, n-1, n-2, ..., 2, 1
Total work ≈ n + (n-1) + ... + 1 = Θ(n²)
~~~

The symmetric situation can happen in quickselect choosing the last pivot on an ascending array when searching for the smallest element. A fixed pivot at the start or end of the data is easily unbalanced by adversarial inputs.

**Randomized-pivot quickselect** runs in **expected O(n)** time under the standard model, yet rare random sequences can still cause heavily skewed branches and O(n²) worst-case time. Median of medians does not rely on pivot luck to establish its time bound.

## 3. Median of Medians: The Group-of-5 Procedure

Consider a current segment of `m` elements. Procedure:

1. Divide sequentially into groups of **at most 5 elements**. The last group may have 1–4 elements.
2. Sort each small group; take the **middle value** as the group median. A full group of 5 has its median at the 3rd element after sorting. For an even-sized final group, consistently pick either the lower or upper median.
3. Collect the group medians into a sequence of `g=ceil(m/5)` elements.
4. Use the same deterministic selection method to find the **median of the sequence of medians**; call that result `p`.
5. Partition the entire original segment around `p` into three regions **< p, = p, > p**.
6. Recurse only on the region that can contain the desired rank; return immediately if the rank falls in the equal region.

A segment of at most 5 elements is the **base case**: sort the small segment and take the element at the target rank. No further grouping is needed when few elements remain.

**Cost of computing group medians:** each group has at most 5 elements, so sorting a group with insertion sort has cost bounded by a constant; there are about m/5 groups. Total work for sorting groups, collecting medians, and partitioning remains **O(m)**. Only finding the **median of the medians** spawns a recursive subproblem on roughly m/5 elements.

### Why Prefer Groups of 5?

In a sorted group of 5:

~~~text
v1 <= v2 <= v3 <= v4 <= v5
             ^
           median
~~~

At least **3 values are ≤ v3** and at least **3 values are ≥ v3**. Combining groups whose medians lie on one side of the pivot lets us deduce that sufficiently many global elements lie on that side.

Groups of 5 balance the cost of finding group medians against pivot quality. Do not assume every group size shares the same proof; other sizes require separate analysis. In particular, replacing 5 with 3 in the same simple recurrence no longer yields a subproblem coefficient sum < 1 as shown below.

## 4. Pivot Selection Example on 15 Elements

Given the array:

~~~text
[12, 3, 5, 7, 4, 19, 26, 6, 1, 8, 11, 2, 17, 9, 10]
~~~

Split into three groups and sort each separately:

| Group | Before sorting | After sorting | Median |
| --- | --- | --- | ---: |
| 1 | [12,3,5,7,4] | [3,4,5,7,12] | 5 |
| 2 | [19,26,6,1,8] | [1,6,8,19,26] | 8 |
| 3 | [11,2,17,9,10] | [2,9,10,11,17] | 10 |

The group-median sequence is **[5,8,10]**; the median of this sequence is **8**, so choose **p=8**.

Partitioning the entire array around p produces three value sets:

~~~text
Less than 8:    [3, 5, 7, 4, 6, 1, 2]       (7 elements)
Equal to 8:     [8]                          (1 element)
Greater than 8: [12, 19, 26, 11, 17, 9, 10] (7 elements)
~~~

The internal order within each region is merely illustrative: an in-place partitioning algorithm may produce a different order, as long as **every element goes into the right region**.

If `k=7` (the 8th element in 1-based counting), this index lies in the equal-to-pivot region, so return **8**. If `k=0`, we only need to continue on the smaller-elements side. If `k=14`, the answer lies on the larger-elements side.

In this example 8 also happens to be the **true median of all 15 elements**. However, the algorithm **does not guarantee** that the median of medians equals the global median on every input; it only guarantees the pivot is **not overly skewed**, which suffices for linear time complexity.

## 5. Proof of Eliminating Roughly 30% of Elements

Let `n` be the number of elements in the active segment, `p` be the median of medians, and `g≈n/5` be the number of group medians.

**Step 1.** Since p is the median of the sequence of g group medians, at least **about half** of the group medians are no smaller than p; and at least about half are no larger than p.

**Step 2.** Each **full 5-element group** whose median is ≥ p contains at least 3 elements ≥ p: the median itself and two elements not smaller than the median. Likewise, each full group whose median is ≤ p contains at least 3 elements ≤ p.

**Step 3.** We may ignore one potentially incomplete final group of fewer than 5 elements and constant boundary adjustments without altering the asymptotic ratio. Result:

\[
\#\{a_i\le p\}\ge \frac{3n}{10}-O(1),\qquad
\#\{a_i\ge p\}\ge \frac{3n}{10}-O(1).
\]

A commonly used bound is **at least about 3n/10 − 6** elements on each side under **non-strict** inequalities (≤ or ≥), depending on rounding at the last group.

**Step 4.** If the sought rank lies in the **< p** region, we discard all elements **≥ p**, at least roughly 30% of n. If the rank lies in **> p**, we discard all elements **≤ p**, also at least roughly 30% of n. If it lies in **= p**, we return p immediately. Thus the remaining branch processes at most **7n/10 + O(1)** elements.

### Case of Duplicate Elements

Do not misread this as "at least 30% **strictly** less than the pivot and 30% **strictly** greater than the pivot." If all elements are equal, zero elements are strictly less or strictly greater. The proof uses **≤ and ≥**, and three-way partitioning **discards the entire equal region** or returns immediately. This is why the three-way version is both correct and avoids futile repetition on inputs with many duplicate keys.

### Time Recurrence

In a call on n elements:
- Choosing the pivot requires a selection call on about **n/5** group medians.
- After partitioning, process **at most 7n/10+O(1)** elements on **one** side containing k.
- Splitting into groups, sorting groups of size at most 5, and partitioning take **O(n)**.

Therefore:

\[
T(n)\le T(\lceil n/5\rceil)+T(7n/10+O(1))+cn.
\]

Ignoring constant errors to see the structure, the sum of the two subproblem fractions is **1/5 + 7/10 = 9/10 < 1**. By substitution or summing work across levels, `T(n)=O(n)` in the worst case. General rank selection also has an Ω(n) lower bound in the appropriate comparison model, so the algorithm achieves **Θ(n) worst-case**.

Unlike quicksort, quickselect **continues on only one branch after partitioning**, not both branches. The call on n/5 medians is to find the pivot, not to sort the other half.

The O(n) guarantee concerns asymptotic growth. It **does not mean** BFPRT is always faster than randomized quickselect in practice: grouping and recursive median selection can increase constant factors.

## 6. Three-Way Partitioning and Updating Bounds

Use a **half-open interval [left,right)** containing the active candidates and two bounds `lt`, `gt`:

~~~text
[left, lt)      : elements < pivot
[lt, scan)      : elements = pivot
[scan, gt)      : unclassified
[gt, right)     : elements > pivot
~~~

Start: `lt=left`, `scan=left`, `gt=right`. Loop while `scan<gt`:

- If `a[scan]<pivot`: swap with `a[lt]`, increment both `lt` and `scan`.
- If `a[scan]==pivot`: increment `scan`.
- If `a[scan]>pivot`: decrement `gt`, swap with `a[gt]`, **do not increment scan**, because the value moved from the right into position scan has not been inspected yet.

End: `[scan,gt)` is empty; we have the three regions `[left,lt)`, `[lt,gt)`, `[gt,right)`.

If the function maintains `rank` as an **absolute index in the current array** across all calls, then:
- `rank<lt`: search in **[left,lt)**.
- `rank>=gt`: search in **[gt,right)**.
- `lt<=rank<gt`: return pivot value.

There is no need to shift rank each time because swaps occur only inside the active segment and outer regions were discarded in prior steps.

**Invariants** help prevent common bugs: `gt` is the start of the **> pivot** region, so going right must check `rank>=gt`; `right` is a half-open bound, so `a[right]` must never be read. Incrementing `scan` right after swapping with the element at `gt` can skip an unclassified element and give wrong results.

## 7. Java 17: In-Place Median of Medians and Testing

The following standalone program comprises the **`selectInPlace`** core (mutates the array) and the **`kthSmallest`** API (clones the array to preserve input data). It sorts each group of ≤5 with insertion sort, packs medians to the front of the segment, finds the median of medians, performs three-way partitioning, and continues only on the segment that can contain rank.

~~~java
import java.util.Arrays;

public class MedianOfMediansDemo {
    // Sorts half-open range [from, to); called only for at most 5 elements.
    static void insertionSortSmall(int[] a, int from, int to) {
        for (int i = from + 1; i < to; i++) {
            int key = a[i];
            int j = i - 1;
            while (j >= from && a[j] > key) {
                a[j + 1] = a[j];
                j--;
            }
            a[j + 1] = key;
        }
    }

    static void swap(int[] a, int i, int j) {
        if (i != j) {
            int temp = a[i];
            a[i] = a[j];
            a[j] = temp;
        }
    }

    // left <= rank < right, half-open range [left, right).
    static int selectInPlace(int[] a, int left, int right, int rank) {
        int length = right - left;

        if (length <= 5) {
            insertionSortSmall(a, left, right);
            return a[rank];
        }

        int groups = 0;

        // Pack one median per group of 5 to the start of the range.
        for (int start = left; start < right; ) {
            int end = start + Math.min(5, right - start);
            insertionSortSmall(a, start, end);
            int middle = start + (end - start - 1) / 2;
            swap(a, left + groups, middle);
            groups++;
            start = end;
        }

        // For even group count, take the upper median of the medians.
        int pivot = selectInPlace(
            a, left, left + groups, left + groups / 2
        );

        int lt = left;
        int scan = left;
        int gt = right;

        // DNF: smaller | equal | unexamined | larger.
        while (scan < gt) {
            if (a[scan] < pivot) {
                swap(a, lt, scan);
                lt++;
                scan++;
            } else if (a[scan] > pivot) {
                gt--;
                swap(a, scan, gt);
                // Do not increment scan: new element not checked yet.
            } else {
                scan++;
            }
        }

        if (rank < lt) {
            return selectInPlace(a, left, lt, rank);
        }
        if (rank >= gt) {
            return selectInPlace(a, gt, right, rank);
        }
        return a[rank];
    }

    // Returns rank-th smallest value, preserving caller's array.
    public static int kthSmallest(int[] values, int rank) {
        if (values == null || rank < 0 || rank >= values.length) {
            throw new IllegalArgumentException("Invalid rank or array");
        }
        int[] copy = values.clone();
        return selectInPlace(copy, 0, copy.length, rank);
    }

    static long checked = 0;

    static void verify(int[] input) {
        int[] sorted = input.clone();
        Arrays.sort(sorted);
        for (int rank = 0; rank < input.length; rank++) {
            int[] work = input.clone();
            int actual = selectInPlace(work, 0, work.length, rank);
            if (actual != sorted[rank]) {
                throw new AssertionError(
                    "input=" + Arrays.toString(input)
                    + ", rank=" + rank
                    + ", expected=" + sorted[rank]
                    + ", actual=" + actual
                );
            }
            checked++;
        }
    }

    // Generate all arrays of length n over {-1, 0, 1}.
    static void enumerate(int[] a, int index) {
        if (index == a.length) {
            verify(a);
            return;
        }
        for (int value = -1; value <= 1; value++) {
            a[index] = value;
            enumerate(a, index + 1);
        }
    }

    public static void main(String[] args) {
        int[] sample = {
            12, 3, 5, 7, 4, 19, 26, 6,
            1, 8, 11, 2, 17, 9, 10
        };
        int[] original = sample.clone();

        System.out.println("sample=" + Arrays.toString(sample));
        for (int rank : new int[]{0, 7, 14}) {
            System.out.println(
                "k=" + rank + " value=" + kthSmallest(sample, rank)
            );
        }
        System.out.println(
            "inputPreserved=" + Arrays.equals(original, sample)
        );

        // n=1..6: total 6015 comparisons against Arrays.sort.
        for (int n = 1; n <= 6; n++) {
            enumerate(new int[n], 0);
        }

        // 31-element test: triggers deeper group recursion.
        int[] longer = new int[31];
        for (int i = 0; i < longer.length; i++) {
            longer[i] = (i * 17) % 19 - 9;
        }
        verify(longer);

        System.out.println("checked=" + checked);
    }
}
~~~

Save as **MedianOfMediansDemo.java** and run with JDK 17+:

~~~bash
javac MedianOfMediansDemo.java
java MedianOfMediansDemo
~~~

**Exact output:**

~~~text
sample=[12, 3, 5, 7, 4, 19, 26, 6, 1, 8, 11, 2, 17, 9, 10]
k=0 value=1
k=7 value=8
k=14 value=26
inputPreserved=true
checked=6046
~~~

### Analyzing the 6,046 Verification Checks

For each n from 1 to 6, the program generates **all** `3^n` arrays over the three values −1, 0, 1; for each array, it verifies **all n valid rank indices** by comparing the result against the element at the same position in a sorted copy.

\[
\sum_{n=1}^{6} n3^n=3+18+81+324+1215+4374=6015.
\]

The 31-element array `longer` is checked across all **31 ranks**, so the check count is **6015 + 31 = 6046**. Arrays over −1,0,1 cover already sorted, reversed, all equal, and heavily duplicated cases, while the 31-element array exercises deeper recursive pivot-selection calls.

A technical detail in the code: when packing the median of the `g`-th group into `left+g`, the destination lies inside **already-processed** groups, not the next group starting at `left+5g`. Thus packing does not clobber unprocessed groups. Every step only sorts a group or swaps elements, never adding or removing values.

**Testing limitation:** matching on 6046 small cases is functional testing, **not a substitute for proving worst-case O(n)**. The runtime proof rests on the elimination ratio and time recurrence, while correctness rests on the partition invariant.

## 8. Why Does the Algorithm Return the Exact k-th Element?

The proof separates two concerns:

**Pivot validity:** median of medians picks a **value present in the segment**. The pivot itself need not be the true median for quickselect to be correct; the guaranteed pivot here serves the time bound.

**Partition correctness:** after the DNF loop ends, the array in `[left,right)` consists of three regions: all `< pivot`, all `= pivot`, all `> pivot`. Every swap preserves the multiset of values.

**Branch selection correctness:** since the ordering between the three regions is exact by value, the value at absolute rank `rank` lies in exactly one of the three regions. If it lies in the equal region, the returned value is the pivot; if on one side, values on the other side cannot alter the answer and can be discarded.

**Termination:** if the segment length exceeds 5, the equal group has at least one element because the pivot comes from the segment. Hence the next branch (if any) is strictly smaller than the original segment; the base case sorts and returns directly when ≤5 elements remain. With finitely many elements, the algorithm terminates.

Combining these, `selectInPlace` returns the exact `rank`-th value without sorting the whole array. The crux is **maintaining half-open bounds**, keeping absolute rank, and not breaking the invariant when swapping with the start of the `> pivot` region.

## 9. Space Cost and Impact on Input Data

The core version uses the original array to sort groups of 5, pack medians, and partition, so it **does not allocate an extra n/5-element median array**. With this in-place implementation, each call frame uses a constant number of local variables; the recursion stack has depth **O(log n)** in standard analysis.

However, the **public `kthSmallest` method uses `values.clone()`**, so to preserve the input array it allocates **O(n)** extra space for the copy. This does not change the O(n) time bound, though it increases the auxiliary space of the public API.

| Variant | Mutates input data? | Auxiliary space |
| --- | --- | --- |
| In-place core selection on array | Yes | O(log n) stack, O(1) variables per level |
| Wrapper cloning array before selection | No | O(n) copy, plus stack |
| Sort copy then take k-th element | No | Depends on sort algorithm and copy |

Note: in-place selection is **not stable** for records with equal keys, and does not produce a sorted array. Do not read `a[i]` at other positions afterward assuming they are ordered after selecting one rank.

If the problem wants the **rank of a specific record**, define the comparison key and tie-breaker, e.g., composite key `(score, originalIndex)`. When only returning the **k-th value**, equal-key records need no identity distinction.

## 10. Which Algorithm to Choose in Practice?

| Option | Time | Pivot property | When to consider |
| --- | --- | --- | --- |
| Sort with O(n log n) algorithm then index k | O(n log n) | Uses no selection pivot | Need multiple ranks or whole sorted sequence |
| Quickselect with first/last pivot | O(n²) worst-case | Easily skewed by adversarial data | Learning the mechanism; lacks strong guarantees |
| Randomized-pivot Quickselect | O(n) expected; O(n²) worst-case | Uses randomness | Few queries, practical speed prioritized |
| BFPRT median of medians | **O(n) worst-case** | Discards ~30% at each level | Theoretical worst-case time guarantee needed |
| Min-heap keeping k+1 elements | O(n log(k+1)) | Does not use pivot | Small k; data can be streamed |

If only **min or max** is needed, a single O(n) scan with O(1) space is simpler than median of medians. If k is near the front, a size `k+1` heap may fit well. If many queries target the same data, sorting once and indexing each position in O(1) can be more economical. Do not choose BFPRT solely for its Big-O label while ignoring constants and query counts.

**Introselect** is a hybrid approach: start with fast pivot selection, monitor skewed splits or recursion depth, and fall back to a guaranteed method. To claim an introselect implementation achieves a specific worst-case bound, verify that the **fallback is actually used** and analyze it, rather than relying only on the name.

### Median of Medians and Quicksort

Quicksort processes **both branches** after partitioning, whereas quickselect processes **one branch**. Thus one cannot conclude "quicksort with median-of-medians pivot is O(n)" from BFPRT alone. In the comparison model, general sorting requires Ω(n log n) comparisons in the worst case; a guaranteed pivot avoids extreme skew, but both branches must still be processed along with pivot-selection overhead.

## 11. Edge Cases and Common Pitfalls

### Essential Test Cases

| Input | k | Correct result | Test goal |
| --- | ---: | ---: | --- |
| [5] | 0 | 5 | Single-element base case |
| [2,1] | 0 | 1 | Minimum |
| [2,1] | 1 | 2 | Maximum |
| [4,4,4,4] | 2 | 4 | All elements equal |
| [3,1,3,2] | 2 | 3 | Rank counting duplicates |
| [-7,2,0,-1] | 1 | -1 | Negative numbers |
| [10,9,8,7,6,5] | 3 | 8 | Reversed data |
| [1,2,3,4,5,6] | 3 | 4 | Already ascending data |
| [Integer.MIN_VALUE,0,Integer.MAX_VALUE] | 1 | 0 | Integer extrema |
| [] | 0 | Invalid | No rank exists |

Add cases with n=6,7,11,25,31 to test incomplete trailing groups, one recursive pivot step, and nested levels. Use many duplicates, all-equal arrays, ascending/descending sequences, and k near the start, middle, and end.

### Pitfall 1: Confusing 0-based rank and 1-based order

The **t-th smallest** element in natural language usually corresponds to `rank=t-1`. With `[2,2,5]` and `t=2`, `rank=1` gives `2`; `rank=2` gives `5`, which violates the requirement.

### Pitfall 2: Believing the chosen pivot is the global median

Median of medians only guarantees an **elimination ratio**. It does not directly return the array's global median. Partitioning and recursing into the right branch for k are still required.

### Pitfall 3: Skipping the trailing group of fewer than 5 elements

A 17-element array has three full groups of 5 and one group of 2. The last group must still be processed consistently; skipping it drops values and can make rank selection wrong.

### Pitfall 4: Wrong DNF boundary conditions

After swapping an element from `gt-1` to `scan`, **do not increment scan immediately**. The moved element is unclassified. The right action is decrementing gt, swapping, and re-checking the current scan position.

### Pitfall 5: Omitting the equal-to-pivot region

With many duplicate keys, a simple two-way partition may keep recursing on unnecessarily large segments. Using three regions `<, =, >` lets you return immediately or discard the entire equal-key group.

### Pitfall 6: Recursing on both sides

The problem only asks for **one rank k**. After partitioning, one of the two sides (or the equal group) contains the answer; processing both sides is redundant work and alters the time recurrence.

### Pitfall 7: Ignoring the clone API's memory

In-place partitioning does not need an O(n) auxiliary array for the core, yet `kthSmallest` in the example **does clone**, so the whole API uses O(n) auxiliary space. State accurately which contract is being analyzed.

### Pitfall 8: Proving 30% using < and >

The guaranteed ratio is counted with **≤ pivot** and **≥ pivot**; when all elements are equal, the count of elements `<` or `>` pivot can be 0. Three-way partitioning must be used to discard the equal region accordingly.

### Pitfall 9: Testing a few arrays and treating it as a worst-case proof

Testing catches indexing and implementation bugs; only the group-of-5 counting argument and time recurrence prove O(n) for all valid inputs in the analysis model.

### Pitfall 10: Equating selection with sorting

After returning the k-th value, remaining elements are not necessarily in ascending order. Do not use selection output as if the whole array were sorted.

## 12. Practice Exercises and Answers

**Exercise 1 — Identifying ranks.** Given `[7,2,9,2,5]`, what are the 1st, 3rd, and 5th smallest values (1-based)?

*Answer:* 2, 5, 9; corresponding ranks 0, 2, 4.

**Exercise 2 — Taking group medians.** On the 15 elements in Section 4's example, compute each group-of-5 median and the pivot.

*Answer:* The three medians are 5, 8, 10; pivot is 8. In this example k=7 returns 8.

**Exercise 3 — Proving three elements.** A sorted group is `[1,4,6,8,11]`. If pivot p≤6, at least how many elements in the group are ≥p?

*Answer:* At least 3: 6, 8, 11. This is the building block in the roughly 30% n proof.

**Exercise 4 — Branch after partitioning.** After partitioning, `lt=8`, `gt=12`. Where do `rank=10` and `rank=12` go?

*Answer:* `rank=10` lies in `[8,12)`, return pivot; `rank=12` lies in `[12,right)`, go to the `> pivot` branch.

**Exercise 5 — Comparing recurrences.** Why does `T(n)≤T(n/5)+T(7n/10)+O(n)` give O(n), while `T(n)=T(n−1)+O(n)` can be Θ(n²)?

*Answer:* The two subproblems of the first recurrence have size fractions summing to <1 so work shrinks geometrically across levels; the second keeps n−1 elements, accumulating n+(n−1)+...+1.

**Exercise 6 — Duplicate data.** Given an array of one million 4s, pivot=4. How many elements are `<` and `>` pivot? Does that contradict the O(n) guarantee?

*Answer:* Both are 0, while the `= pivot` group holds one million elements. Three-way partitioning returns immediately for any valid k, so there is no contradiction.

**Exercise 7 — Choosing a method.** A problem only needs the median of potentially adversarial data and requires a linear worst-case time bound. Use fixed first-element pivot, randomized quickselect, or BFPRT?

*Guidance:* BFPRT provides an O(n) worst-case guarantee. Randomized quickselect only guarantees O(n) expected time, though it may be faster in practice. Fixed pivot can hit O(n²).

**Exercise 8 — Preserving data.** Why does the public API use clone, and what changes if clone is removed?

*Answer:* Clone preserves the user's array order at the cost of O(n) space. Removing clone lets the core operate directly on the original array with lower space, but the input elements' order will be altered.

## Conclusion

**Median of medians** chooses a guaranteed pivot by **sorting groups of at most 5, taking group medians, selecting the median of medians, and three-way partitioning**. Counting group medians proves each step can eliminate roughly **3n/10−O(1)** elements from the remaining branch, yielding:

\[
T(n)\le T(n/5)+T(7n/10+O(1))+O(n)=O(n).
\]

This is a **worst-case guarantee** for order-statistic selection, distinct from the **expected linear time** of randomized quickselect. Always keep k-indexing, `[left,right)` range conventions, partition invariants, and duplicate handling consistent. When choosing an implementation in practice, also weigh constant factors, memory usage, and query count rather than relying solely on complexity labels.