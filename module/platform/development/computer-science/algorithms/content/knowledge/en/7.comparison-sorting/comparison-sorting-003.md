# Selection Sort

**Selection sort** is a comparison-based sorting algorithm. Instead of trying to sort all elements at once, the algorithm repeatedly **finds the smallest element in the unsorted part**, then places it at the next position at the front of the array. After each pass, the sorted prefix at the start of the array grows by one element.

Selection sort is easy to trace by hand, easy to prove correct, and has a relatively small number of **swaps**. In return, it always performs a quadratic number of comparisons, even when the input array is already ordered. Thus it is an important algorithm for understanding element selection, loop invariants, and complexity analysis, though rarely the optimal choice for large arrays in practice.

## 1. Problem Specification and Core Idea

**Input:** an array `a` of `n` integers, possibly empty; values can be negative, positive, equal, and at the two extremes of `int`.

**Output:** the same array `a` sorted in **non-decreasing** order:

~~~text
a[0] <= a[1] <= ... <= a[n-1]
~~~

The result must also be **a permutation of the original array**: no value may be added, lost, or have its multiplicity changed. For example, `[3, 1, 3, 2]` must become `[1, 2, 3, 3]`, not `[1, 2, 3]`, because the latter drops one `3`.

In this lesson, the standard version of selection sort:
- Uses **0-based** indexing.
- Sorts in **ascending / non-decreasing** order.
- Operates **directly on the passed-in array** (*in-place*); it does not allocate a new result array.
- Selects the position of the smallest element using **`<`** comparison, without preferring later equal elements.
- Only swaps if the index of the smallest element differs from the current position.

Initially, the unsorted region is the entire range `[0, n)`. In pass `i`, find the smallest element in **the range `[i, n)`** and place it at `a[i]`. Thus `[0, i]` becomes the correctly sorted prefix after pass `i`.

**Important distinction:** "selecting the smallest element on each pass" in selection sort is a specific strategy to **sort the entire array**. It is not the same as the *selection problem* (finding the k-th smallest element) or the quickselect algorithm, where the goal is usually only to determine a single order statistic.

## 2. Step-by-Step Procedure and Pseudocode

The algorithm uses two nested loops:

1. For `i` running from `0` to `n − 2`, treat `i` as the next position to finalize.
2. Set `minIndex = i`, assuming `a[i]` is currently the smallest in the unsorted part.
3. Scan `j` from `i + 1` to `n − 1`. If `a[j] < a[minIndex]`, update `minIndex = j`.
4. After scanning completes, `a[minIndex]` is genuinely the smallest value in `[i, n)`.
5. If `minIndex` differs from `i`, swap `a[i]` and `a[minIndex]`.
6. Advance to `i + 1`. No separate pass is needed for the last element: once the first `n − 1` elements are in place, the remaining one must also be in place.

Pseudocode:

~~~text
selectionSort(a):
    n = length(a)

    for i = 0 .. n - 2:
        minIndex = i

        for j = i + 1 .. n - 1:
            if a[j] < a[minIndex]:
                minIndex = j

        if minIndex != i:
            temp = a[i]
            a[i] = a[minIndex]
            a[minIndex] = temp
~~~

The loop bounds here are inclusive when valid; for `n = 0` or `n = 1`, the outer loop does not execute. Do not swap immediately upon seeing a smaller element: you must **scan the entire unsorted region** first to know which element is truly the smallest.

### Why Only One Swap per Pass?

Once `minIndex` is known, a single swap puts the smallest value into its proper position `i`. The old element at `i` moves to `minIndex`, still inside the unsorted region; it will be handled in subsequent passes. There is no need to continuously shift elements as in some insertion sort implementations.

When `minIndex = i`, `a[i]` is already the smallest element in the remaining range. Unless a "self-swap" is needed for demonstration, unnecessary swaps should be skipped.

## 3. Detailed Walkthrough: Tracing the Full Array

Consider the array:

~~~text
[64, 25, 12, 22, 11]
~~~

The goal is ascending order. Each pass finds the minimum in the unsorted segment and moves it to the front of that segment.

| Pass i | Fixed Prefix Before Pass | Search Range | minIndex, min | Array After Pass |
| --- | --- | --- | --- | --- |
| 0 | Empty | [64,25,12,22,11] | 4, 11 | [11,25,12,22,64] |
| 1 | [11] | [25,12,22,64] | 2, 12 | [11,12,25,22,64] |
| 2 | [11,12] | [25,22,64] | 3, 22 | [11,12,22,25,64] |
| 3 | [11,12,22] | [25,64] | 3, 25 | [11,12,22,25,64] |

**Pass 0:** across the whole array, the smallest number is 11 at index 4. Swap `a[0] = 64` and `a[4] = 11`. Result: `[11, 25, 12, 22, 64]`. Value 11 is never touched again from here on.

**Pass 1:** inspect only indices `1..4`; the smallest number is 12 at index 2. Swap 25 and 12. Array becomes `[11, 12, 25, 22, 64]`.

**Pass 2:** in `[25, 22, 64]`, the smallest is 22 at index 3. Swap 25 and 22. Array becomes `[11, 12, 22, 25, 64]`.

**Pass 3:** the remaining segment `[25, 64]` already has its minimum at the front. No swap needed. The final element 64 is also in place.

Final result:

~~~text
[11, 12, 22, 25, 64]
~~~

There are **4 outer passes**, **10 comparisons `a[j] < a[minIndex]`**, and **3 actual swaps**. The comparison count is 4 + 3 + 2 + 1 = 10. This number does not depend on the initial ordering of values, as long as we run the two loops of the algorithm above.

### How to Trace by Hand Without Mistakes

At the start of each pass, draw a line after the fixed prefix. When finding the min, **scan only to the right of the line**. Record `minIndex` after scanning the rest, and only then perform at most one swap. If you swap immediately whenever you see a smaller number, the program may still sort the array differently, but it is no longer the standard selection sort analyzed here.

## 4. Loop Invariant: Why Is Selection Sort Correct?

An algorithm cannot be considered correct just because it passes a few examples. We prove it using a **loop invariant**.

**Invariant before pass `i` of the outer loop:**
1. The segment `a[0 .. i−1]` is sorted in non-decreasing order.
2. The elements in that segment are **the `i` smallest elements of the entire array**, counting multiplicities; therefore every element in the fixed segment is no greater than any element in the unsorted region.
3. The entire array still has the same multiset of values as the initial array.

**Initialization:** before pass `i = 0`, the prefix is empty, trivially sorted, and contains 0 smallest elements. No data has changed, so the multiset is preserved.

**Maintenance:** during pass `i`, the inner loop inspects all positions from `i` to `n−1` and tracks the index of the smallest value. After the inner loop finishes, swapping puts the remaining smallest value into `a[i]`. This value is no smaller than the previously fixed values (since those were already the smallest values in the whole array), so `a[0 .. i]` remains non-decreasing and contains the `i+1` smallest values. Swapping only permutes values without changing the multiset. The invariant holds for the next pass.

**Termination:** the outer loop finishes after fixing the first `n−1` positions (when `n≥2`). By the invariant, these positions hold the `n−1` smallest values in proper order; the remaining last element is the largest remaining value, so the entire array is non-decreasing. For `n = 0` or `n = 1`, the array is already sorted from the start.

**Termination guarantee:** the outer loop increments `i` by 1 each pass, and the inner loop increments `j` from `i+1` to `n−1`. Both iterate over finite index sets; no branch moves the loop variables backward. The algorithm terminates for every valid finite array.

The proof structure **initialization → maintenance → termination** applies to many other algorithms such as insertion sort, binary search, greedy algorithms, and sequence-processing loops.

## 5. Time Analysis and Swap Count

### 5.1. Exact Comparison Count

In pass `i`, the inner loop compares `n−i−1` times. Total comparisons:

\[
C(n)=(n-1)+(n-2)+\cdots+1+0=\frac{n(n-1)}{2}.
\]

In Big-O and Theta notation, the number of comparisons is **Θ(n²)** as `n` grows. There is no comparison advantage when the input is already sorted, because the algorithm still scans the entire unsorted region to verify the smallest element.

| Elements n | Comparisons n(n−1)/2 | Outer Loop Passes (if n≥1) |
| ---: | ---: | ---: |
| 0 | 0 | 0 |
| 1 | 0 | 0 |
| 2 | 1 | 1 |
| 5 | 10 | 4 |
| 10 | 45 | 9 |
| 100 | 4.950 | 99 |
| 1.000 | 499.500 | 999 |
| 10.000 | 49.995.000 | 9.999 |

Time complexity in **best case, average case, and worst case** for the standard version is **Θ(n²)**: even if some swaps are skipped, the comparisons remain unchanged.

### 5.2. Swap Count

Each pass `i` performs **at most one swap**. There are `n−1` passes if `n≥1`, so:

~~~text
0 <= number of swaps <= max(0, n - 1)
~~~

- Already sorted array: if self-swaps are skipped, **0 swaps**.
- Array `[64,25,12,22,11]`: **3 swaps**.
- Array `[2,3,4,5,1]`: **4 swaps** for `n=5` — hitting the `n−1` bound.
- A reversed array does not necessarily hit `n−1` swaps; for example, `[5,4,3,2,1]` needs only 2 swaps in this version.

Notably, selection sort performs O(n) **swap writes** while making Θ(n²) comparisons. A typical swap takes a few assignments. Thus if data writes are expensive while comparisons are relatively cheap, the low swap count can matter in special scenarios. However, **fewer swaps does not mean faster overall**: CPU cache behavior, comparison cost, data size, and algorithm choice also matter.

### 5.3. Memory and Adaptivity

The in-place version only needs variables `i`, `j`, `minIndex`, `temp`, and a few counters: **O(1) auxiliary memory** (excluding the input array). It is an **in-place** algorithm; it does not require allocating an O(n) array to store results.

Standard selection sort is **non-adaptive** with respect to how ordered the array already is: both sorted and reversed arrays perform the same number of comparisons. The algorithm also requires no recursion.

## 6. Stability: An Easily Overlooked Drawback

A sorting algorithm is **stable** if elements with **equal comparison keys** preserve their relative order from the input.

For plain integers, the issue often goes unnoticed because two 2s look alike. However, when sorting `(name, score)` records, two people with the same score carry different identities; their order may matter.

**Direct swap-based selection sort is generally unstable.** Counterexample:

~~~text
Input:   [(2,A), (2,B), (1,C)]
          key=2  key=2  key=1

Select min (1,C), swap with (2,A):

After pass 0: [(1,C), (2,B), (2,A)]
End:          [(1,C), (2,B), (2,A)]
~~~

The two records with key 2 were originally ordered **A then B**, yet the result becomes **B then A**. This is a valid counterexample against stability.

Note carefully: even though the inner loop uses **`<`** comparison (picking the first occurrence of the minimum on ties), swapping can still push one equal-key record past another equal-key record. Therefore, changing the comparison operator or picking the first tie **does not automatically make swap-based selection sort stable**.

### Can Selection Sort Be Made Stable?

Yes. A **stable selection sort** variant works as follows:
1. Find the position `minIndex` of the smallest element in `[i, n)`.
2. Save that element in a variable `temp`.
3. **Shift right** each element in `[i, minIndex−1]` by one position.
4. Place `temp` into `a[i]`, instead of swapping two distant positions.

Because shifting preserves the relative order of the displaced elements, and selecting the **first occurrence** of the smallest key keeps ties ordered, this variant can be stable. It still takes **Θ(n²) comparisons** and **O(1) auxiliary memory** with in-place shifting, yet shifts/writes can reach **Θ(n²)**, trading away the low-swap advantage of the standard version.

Another option is sorting by a composite key `(primary key, original position)`, though in that case the comparison criterion itself has been altered to preserve order, and the original index of each record must be stored. Do not claim standard selection sort is stable by default.

## 7. Runnable Java 17: Algorithm, Pass Tracing, and Testing

The following program provides a `selectionSort` method that takes an `int[]` array, mutates it directly, and returns statistics on comparisons and swaps. The `trace` mode prints the state after each pass. The test section runs several small cases and compares outputs against `Arrays.sort` to catch discrepancies.

~~~java
import java.util.Arrays;

public class SelectionSortDemo {
    record Stats(long comparisons, int swaps) {}

    static Stats selectionSort(int[] a, boolean trace) {
        long comparisons = 0;
        int swaps = 0;

        for (int i = 0; i < a.length - 1; i++) {
            int minIndex = i;

            for (int j = i + 1; j < a.length; j++) {
                comparisons++;
                if (a[j] < a[minIndex]) {
                    minIndex = j;
                }
            }

            boolean moved = (minIndex != i);
            if (moved) {
                int temp = a[i];
                a[i] = a[minIndex];
                a[minIndex] = temp;
                swaps++;
            }

            if (trace) {
                System.out.println("pass " + (i + 1)
                        + ": " + Arrays.toString(a)
                        + " min=" + a[i]
                        + " swap=" + moved);
            }
        }

        return new Stats(comparisons, swaps);
    }

    static void verify(int[] input) {
        int[] expected = input.clone();
        int[] actual = input.clone();

        Arrays.sort(expected);
        selectionSort(actual, false);

        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError(
                    "input=" + Arrays.toString(input)
                    + ", expected=" + Arrays.toString(expected)
                    + ", actual=" + Arrays.toString(actual));
        }
    }

    public static void main(String[] args) {
        int[] values = {64, 25, 12, 22, 11};

        System.out.println("initial=" + Arrays.toString(values));
        Stats stats = selectionSort(values, true);
        System.out.println("sorted=" + Arrays.toString(values));
        System.out.println("comparisons=" + stats.comparisons()
                + " swaps=" + stats.swaps());

        int[][] cases = {
            {},
            {5},
            {2, 2, 1},
            {0, -2, 3, -2},
            {Integer.MAX_VALUE, -1, Integer.MIN_VALUE}
        };

        for (int[] testCase : cases) {
            verify(testCase);
        }
        System.out.println("verified=" + cases.length);
    }
}
~~~

Save as **SelectionSortDemo.java**. With **JDK 17 or later**, run:

~~~bash
javac SelectionSortDemo.java
java SelectionSortDemo
~~~

Exact output:

~~~text
initial=[64, 25, 12, 22, 11]
pass 1: [11, 25, 12, 22, 64] min=11 swap=true
pass 2: [11, 12, 25, 22, 64] min=12 swap=true
pass 3: [11, 12, 22, 25, 64] min=22 swap=true
pass 4: [11, 12, 22, 25, 64] min=25 swap=false
sorted=[11, 12, 22, 25, 64]
comparisons=10 swaps=3
verified=5
~~~

**Explanation of decisions in the code:**

- The outer loop uses `i < a.length - 1` so it does not iterate on an empty or single-element array.
- `minIndex = i` holds the smallest position found so far; the inner loop updates only when encountering a **smaller** value, not on equality.
- `moved` records beforehand whether a swap is needed, so passes without swaps are traced accurately.
- `Stats` is a Java 17 **record** holding `long comparisons` and `int swaps`; `long` is used for the comparison counter to avoid `int` overflow when `n` is large.
- `verify` operates on two clones because the sort function intentionally mutates its input parameter. `Arrays.sort` serves as a test oracle rather than replacing the correctness proof in Section 4.
- Test cases cover empty arrays, single-element arrays, duplicates, negative numbers, and the extreme values `Integer.MIN_VALUE`/`Integer.MAX_VALUE`.
- Integers are compared directly with `<`, avoiding subtraction such as `a[j] - a[minIndex]`; such subtraction can overflow `int` and invert order when writing comparators.

The program does not handle `null` arguments: the contract here expects a **non-null int array**, possibly of length 0. If a real API needs to support `null`, add preconditions or specify separate behavior.

## 8. Edge Cases and Essential Test Cases

A quality test suite does not only test multi-element "scrambled" arrays. It should test minimal sizes and configurations prone to exposing indexing, comparison, or swap bugs.

| Input | Correct Output | Test Focus |
| --- | --- | --- |
| `[]` | `[]` | Outer loop does not access data when n = 0 |
| `[5]` | `[5]` | n = 1, no scan or swap needed |
| `[1, 2, 3]` | `[1, 2, 3]` | Already ordered, should avoid self-swap |
| `[3, 2, 1]` | `[1, 2, 3]` | Reversed, must pick minimum at the end |
| `[2, 2, 2]` | `[2, 2, 2]` | All equal, no swap when using `<` |
| `[3, 1, 3, 2]` | `[1, 2, 3, 3]` | Preserves element multiplicities |
| `[-2, 0, -2, 3]` | `[-2, -2, 0, 3]` | Negative numbers and duplicates |
| `[Integer.MAX_VALUE, Integer.MIN_VALUE]` | `[Integer.MIN_VALUE, Integer.MAX_VALUE]` | Extreme values, no comparison via subtraction |
| `[2, 3, 4, 5, 1]` | `[1, 2, 3, 4, 5]` | Can hit n−1 swaps |

### Common Mistakes

**1. Failing to reset minIndex = i at the start of each pass.** When the previous step ends, `minIndex` belongs to the old range. Reusing it can pull an element from the fixed segment or skip the start of the new range.

**2. Scanning into the already sorted prefix.** In pass `i`, you must search for the minimum only in `[i, n)`. Scanning the whole array can pull fixed elements out of place.

**3. Forgetting to include the last element.** The inner loop must check up to `j = n - 1`, i.e., `j < n`. Using `j < n - 1` misses the last candidate, such as 11 in `[64,25,12,22,11]` on the first pass.

**4. Confusing index with minimum value.** `minIndex` is a position, not a value. Assigning `a[i] = minIndex` fabricates new data and breaks the permutation property.

**5. Swapping mid-scan before finishing the range.** Standard selection sort swaps only after determining the minimum of the entire unsorted region. Repeatedly swapping inside the inner loop increases writes and changes the algorithm analysis.

**6. Forgetting the condition minIndex != i.** Swapping with itself usually leaves values unchanged yet performs redundant writes. When measuring actual swaps, clarify whether self-swaps are counted; here they are **not counted**.

**7. Assuming the algorithm is stable just because it uses `<`.** The record counterexample `[(2,A),(2,B),(1,C)]` shows long-distance swaps can still invert equal-key order.

**8. Checking only that the output array is ascending.** A buggy function that drops duplicate elements can still produce a non-decreasing sequence. You must also verify **multiset preservation**; on small samples you can compare against `Arrays.sort` on a clone.

**9. Concluding nearly sorted arrays run in O(n).** Selection sort still makes Θ(n²) comparisons in the standard version; fewer swaps do not reduce scans.

**10. Mixing up ascending and descending.** For descending order, each pass must select the **largest value** in the unsorted region instead of the smallest; invariants and postconditions must change accordingly. Do not flip a single comparison operator carelessly without checking the specification.

## 9. Comparison with Other Sorting Algorithms

| Algorithm | Typical Time of Common Version | Auxiliary Space | Stable? | When to Consider |
| --- | --- | --- | --- | --- |
| Swap selection sort | Θ(n²) both best and worst | O(1) | No | Learning invariants; small n; reducing swaps |
| Insertion sort | Best Θ(n) when sorted, worst Θ(n²) | O(1) | Yes if implemented properly | Small/nearly sorted data |
| Bubble sort with stop flag | Best Θ(n), worst Θ(n²) | O(1) | Yes if swapping only on `>` | Illustrating adjacent swaps |
| Array merge sort | Θ(n log n) | O(n) common | Yes if merged properly | Need consistent performance for large n |
| Heap sort | Θ(n log n) | O(1) with in-place heap | No in common version | Need good worst-case bound, low auxiliary space |
| Quick sort | Average Θ(n log n), worst Θ(n²) | O(log n) expected stack in some implementations | Typically no | Efficient in-place sorting in many scenarios |

This table compares **common versions of algorithms**, not guarantees for every implementation. For example, insertion sort is only stable when not shifting past equal keys; merge sort is only stable when choosing from the left half on equal keys.

In practical Java code, prefer `Arrays.sort` or standard sorting APIs unless there is a special academic requirement. Library APIs are well-optimized and extensively tested; choosing selection sort for large datasets generally degrades performance substantially.

### When Selection Sort Makes Sense

- **Teaching:** very easy to observe the fixed prefix growing pass by pass.
- **Very small arrays:** quadratic cost may still be acceptable; however, optimization should be measured rather than assumed.
- **Write-expensive environments:** at most `n−1` swaps is a notable property if writes cost more than comparisons.
- **Algorithm proof exercises:** the invariant "prefix holds the `i` smallest elements" is very clear.

Conversely, if `n` reaches 100,000, the number of comparisons is 100,000×99,999/2 = **4,999,950,000** — usually exceeding programming time limits. For large `n`, look to O(n log n) algorithms and stability requirements.

## 10. Variants and Related Extensions

### 10.1. Descending Selection Sort

Replace "find smallest" with "find largest" in the unsorted region. After each pass, the prefix holds the `i+1` **largest** elements in non-increasing order. Comparison counts and swap limits remain unchanged. This is still selection sort with the opposite criterion.

### 10.2. Selecting the Last Value First

You can pick the **largest value** in the unsorted region and place it at the **end** of that region, shrinking the unsorted interval from right to left. The invariant becomes "the sorted suffix contains the largest elements." Loops must be written consistently with left/right bounds; do not just reverse the `i` loop while keeping right-hand minimum selection.

### 10.3. Stable Selection Sort

As in Section 6: find the remaining minimum, then **shift elements preceding the minimum to the right** instead of swapping two distant positions. On equal keys, select the first occurrence in the unsorted part to preserve arrival order. The trade-off is potentially Θ(n²) shifts.

### 10.4. Selecting Both Extrema Simultaneously

One variant finds **both min and max** in the remaining segment, fixing one at the front and one at the end each pass. Because two placements occur, special care is needed when the max's position is moved by the min's swap or when min and max coincide. This variant does not automatically retain the standard version's comparison count or stability behavior; it requires separate analysis.

### 10.5. Comparison with Finding the k-th Smallest Element

If you only want the k-th smallest element, sorting the entire array with selection sort works at Θ(n²) cost. Order-statistic selection algorithms such as quickselect generally solve this faster in expectation without sorting the whole array. Having "selection" in both names does not make them the same algorithm.

## 11. Practice Questions

**Exercise 1 — Trace by hand.** Given `a = [9, 4, 6, 2]`, write the array after each pass of ascending selection sort.

*Sample answer:* pass 0 picks 2 at the end → `[2,4,6,9]`; pass 1 already has 4 smallest → `[2,4,6,9]`; pass 2 already has 6 smallest → `[2,4,6,9]`. Total 6 comparisons and 1 swap.

**Exercise 2 — Comparison count.** For `n = 8`, how many comparisons does the standard algorithm perform? Does the result change if the array is already sorted?

*Answer:* 8×7/2 = **28**; unchanged, because the inner loop still inspects every remaining element.

**Exercise 3 — Proof.** State the outer loop invariant and explain why after pass `i`, position `i` never needs adjustment again.

*Guidance:* before pass `i`, the prefix holds the `i` smallest elements and is sorted. Moving the suffix's minimum to position `i` gives a prefix of the `i+1` smallest elements in sorted order. Subsequent passes operate only on the remaining segment and do not touch the prefix.

**Exercise 4 — Stability.** Given three records `[(2,A), (2,B), (1,C)]`, does direct selection sort preserve `A` before `B`?

*Answer:* No: swapping `(1,C)` with `(2,A)` produces `[(1,C), (2,B), (2,A)]`, reversing `B` and `A`. For stability, consider the shift variant instead of long-distance swaps.

**Exercise 5 — Swap bound.** With 5 elements, what is the maximum number of actual swap passes? Give an input achieving that maximum.

*Answer:* At most **4**, because there are only 4 outer passes. The array `[2,3,4,5,1]` requires all 4 swaps in selection sort that skips self-swaps.

**Exercise 6 — Algorithm choice.** If 100,000 integers must be sorted quickly, is selection sort suitable?

*Answer:* Usually not. It must perform roughly **4,999,950,000 comparisons**. Choose an O(n log n) algorithm or a library sort suited to the data type and stability requirements.

## 12. Key Takeaways

1. **Selection sort** iterates through positions `i` and **selects the smallest element** from the unsorted range `[i, n)` to place at `a[i]`.
2. **Main invariant:** before pass `i`, prefix `[0, i)` is sorted and contains the `i` smallest elements of the array.
3. **Time:** comparison count is always **n(n−1)/2**, hence Θ(n²) in best/average/worst cases.
4. **Auxiliary space:** O(1) for the direct-swap version. **Swaps:** at most `n−1` (skipping self-swaps).
5. **Stability:** the standard swap version is **unstable**; it can be made stable by selecting the min and shifting, at the cost of more writes.
6. **Usage:** good for learning algorithms and when `n` is small or swap cost matters; not suitable by default for large data.
7. **Result verification:** beyond non-decreasing order, preserve array size and value multiset, testing empty, singleton, duplicate, negative, extreme, and sorted cases.