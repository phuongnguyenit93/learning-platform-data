# Bubble sort with and without early termination

Bubble sort is a sorting algorithm based on comparing adjacent pairs of elements and swapping them when they are out of order. After each left-to-right pass, the largest element in the unsorted region bubbles up to the end of that region. Repeating this process brings the entire sequence into ascending order.

Two common implementations differ in their termination condition. The basic version always performs the full scheduled number of passes, even if the sequence is already ordered. The early-termination version tracks during each pass whether any swap occurred; if no adjacent pair needed to be swapped, the algorithm concludes that the sequence is already sorted and stops. This difference does not change the worst case, but significantly improves the case where the input is already ordered.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, evaluating an algorithm requires relating the comparison count, swap count, pass count, auxiliary space, and correctness to the input size. This lesson describes both versions of bubble sort, proves the invariant of each pass, counts operations, analyzes the best/average/worst cases, explains stability and in-place execution, and shows when the early-termination condition is beneficial.

## 1. The idea of bubble sort

Consider a sequence to be sorted in ascending order:

\[
A[0],A[1],\ldots,A[n-1].
\]

We compare each adjacent pair:

\[
(A[0],A[1]),(A[1],A[2]),\ldots,(A[n-2],A[n-1]).
\]

If the left element is greater than the right element, we swap them. While scanning from left to right, larger elements are gradually pushed toward the end of the sequence. After the first pass, the largest element sits at the last position. After the second pass, the two largest elements sit in the last two positions in proper order, and so on.

For example, with the sequence:

\[
[5,1,4,2,8]
\]

the first pass can proceed as follows:

~~~text
[5, 1, 4, 2, 8]
 5 > 1  -> [1, 5, 4, 2, 8]
 5 > 4  -> [1, 4, 5, 2, 8]
 5 > 2  -> [1, 4, 2, 5, 8]
 5 < 8  -> [1, 4, 2, 5, 8]
~~~

After the first pass, the largest element, 8, is already at the end. The next pass only needs to examine the remaining part before that final position.

## 2. Basic version without early termination

The basic version performs \(n-1\) passes. In pass \(i\), counting from 0, the largest element in the unsorted region is moved to position \(n-1-i\). Therefore, subsequent passes do not need to re-compare the already ordered tail.

~~~text
bubbleSort(A):
    n = length(A)
    for i = 0 to n - 2:
        for j = 0 to n - i - 2:
            if A[j] > A[j + 1]:
                swap(A[j], A[j + 1])
~~~

The outer loop has \(n-1\) passes. The number of comparisons in each pass is respectively:

\[
(n-1),(n-2),\ldots,2,1.
\]

Therefore, the total number of comparisons is:

\[
C(n)=\sum_{k=1}^{n-1}k
=\frac{n(n-1)}{2}.
\]

This comparison count does not depend on the initial sequence. Even when the sequence is already ascending, the non-early-exit version still runs through all loops and performs the exact comparison count above.

## 3. Version with early termination condition

We add a Boolean variable, such as **swapped**, to record whether the current pass swapped any elements:

~~~text
bubbleSortEarlyExit(A):
    n = length(A)

    for end = n - 1 down to 1:
        swapped = false

        for j = 0 to end - 1:
            if A[j] > A[j + 1]:
                swap(A[j], A[j + 1])
                swapped = true

        if swapped == false:
            break
~~~

If a pass performs no swaps, every adjacent pair already satisfies \(A[j]\le A[j+1]\). Then the entire sequence is ascending and no further passes are needed.

If the initial sequence is already ascending, the algorithm performs one pass of \(n-1\) comparisons, makes no swaps, and stops. The best-case time drops from \(\Theta(n^2)\) to \(\Theta(n)\).

The early-termination condition does not reduce the number of passes required in all cases. If the sequence is reversed, the algorithm still needs \(n-1\) passes and has the same \(O(n^2)\) time complexity as the basic version.

## 4. Tracing an example over multiple passes

Consider the sequence:

\[
[4,3,2,1].
\]

With the early-termination version:

| Pass | Sequence after pass | Comparisons | Swaps | Unfixed region |
|---:|---|---:|---:|---|
| 1 | [3, 2, 1, 4] | 3 | 3 | [0,2] |
| 2 | [2, 1, 3, 4] | 2 | 2 | [0,1] |
| 3 | [1, 2, 3, 4] | 1 | 1 | [0,0] |

Each pass moves the largest element of the unfixed region to the end of that region. After the last pass, only one element remains in the region, so no further comparisons are needed; the algorithm has executed three passes and finishes.

With an already ascending sequence:

\[
[1,2,3,4],
\]

the early-termination version scans only one pass, performs three comparisons, and makes no swaps. The basic version still performs three passes with a total of \(3+2+1=6\) comparisons.

## 5. Invariant of a single pass

To prove bubble sort correct, we examine a single left-to-right pass over the unsorted region.

During a pass, after processing the pair ending at index \(j\), the element at position \(j+1\) is the largest element in the scanned segment from the start of the region through \(j+1\).

Reason:

- Initially, the first element of the region is the largest element of the single-element segment.
- When examining the pair \(A[j]\) and \(A[j+1]\), if \(A[j]>A[j+1]\), swap them so the larger element moves to the right.
- If \(A[j]\le A[j+1]\), the element on the right is already no smaller than the element on the left.
- Therefore, after the comparison, the largest element of the examined segment sits at position \(j+1\).

When the pass finishes, the largest element of the entire unsorted region sits at the end of the region. We can exclude that position from subsequent passes.

## 6. Proving correctness by induction on the number of passes

We prove that after \(i\) completed passes, the \(i\) largest elements of the array sit in the last \(i\) positions and are sorted in ascending order.

**Base case:** Before the first pass, no elements are fixed at the end; the statement holds vacuously.

**Inductive step:** Assume that after \(i\) passes, the \(i\) largest elements are already correctly placed at the end. The next pass only examines the region preceding this tail. By the pass invariant, the largest element in the remaining region is moved to the end of that region. This new position is immediately before the fixed tail, and the element there is no smaller than the remaining elements. Thus, after the new pass, the \(i+1\) largest elements are correctly placed at the end.

After at most \(n-1\) passes, only one unfixed element remains. That element must be the smallest and sits at the start of the sequence. Hence, the entire sequence is sorted in ascending order.

The early-termination condition also preserves correctness. If a pass has no swaps, every adjacent pair is in non-decreasing order. This relation extends across the entire sequence, so the sequence is already sorted and the algorithm can terminate.

## 7. Why is the early-termination condition safe?

The variable **swapped** is reset to **false** at the start of each pass. It is only changed to **true** when the algorithm detects an out-of-order adjacent pair and performs a swap.

If at the end of the pass **swapped** is still **false**, no pair satisfies:

\[
A[j]>A[j+1].
\]

Therefore, for all \(j\) from 0 to \(n-2\):

\[
A[j]\le A[j+1].
\]

This is precisely the definition of a non-decreasing sequence. Every element is already in its proper relative order, so subsequent passes cannot produce any needed changes.

The termination condition must be checked after completing the pass. Stopping mid-pass merely because no swap occurred in an initial segment could leave elements in the remaining segment unchecked.

## 8. Comparison count analysis of the basic version

For \(n\ge1\), the first pass compares \(n-1\) pairs, the second pass compares \(n-2\) pairs, and the final pass compares one pair. Total:

\[
C_{\mathrm{basic}}(n)
=(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}{2}.
\]

Expanding:

\[
C_{\mathrm{basic}}(n)
=\frac{n^2-n}{2}.
\]

As \(n\) grows, the quadratic term dominates, so:

\[
C_{\mathrm{basic}}(n)=\Theta(n^2).
\]

This result holds for every initial ordering of the elements, because the basic version does not check whether the sequence has finished early.

If an implementation does not shrink the right boundary and always compares all \(n-1\) pairs in every pass, the number of comparisons is \((n-1)^2\). That approach is still \(\Theta(n^2)\), but performs more redundant comparisons than the version that shrinks the region.

## 9. Analysis of the early-termination version

Let \(p\) be the number of passes actually executed. In each pass, the number of comparisons decreases. Therefore:

\[
C_{\mathrm{early}}(n,p)
=\sum_{i=1}^{p}(n-i).
\]

Simplifying:

\[
C_{\mathrm{early}}(n,p)
=pn-\frac{p(p+1)}{2}.
\]

For an already ascending sequence, \(p=1\), so:

\[
C_{\mathrm{early}}(n,1)=n-1=\Theta(n).
\]

In the worst case, \(p=n-1\), so:

\[
C_{\mathrm{early}}(n,n-1)
=\frac{n(n-1)}{2}=\Theta(n^2).
\]

Therefore:

| Case | Basic version | Early-exit version |
|---|---:|---:|
| Best | \(\Theta(n^2)\) | \(\Theta(n)\) |
| Average | \(\Theta(n^2)\) | \(\Theta(n^2)\) |
| Worst | \(\Theta(n^2)\) | \(\Theta(n^2)\) |

The early-termination version improves the best case but does not change the asymptotic order of the average and worst cases.

## 10. Swap count and inversion count

An inversion is a pair of indices \(i<j\) such that:

\[
A[i]>A[j].
\]

The inversion count of the sequence is:

\[
I(A)=|\{(i,j):i<j,\ A[i]>A[j]\}|.
\]

Bubble sort only swaps two adjacent elements when the left element is greater than the right element. Each such swap reduces the inversion count by exactly one:

- The swapped pair is an inversion and is eliminated.
- Relationships with other elements do not change the total inversion count when only two adjacent elements are swapped.

When the sequence is sorted, the inversion count is 0. Hence, the total number of swaps performed by bubble sort equals the initial inversion count exactly:

\[
S(A)=I(A).
\]

The maximum number of inversions in a sequence of \(n\) distinct elements is:

\[
I_{\max}=\binom{n}{2}=\frac{n(n-1)}{2},
\]

achieved when the sequence is completely reversed. Therefore, the worst-case number of swaps is \(\Theta(n^2)\).

## 11. Average swap count on a random permutation

Assume the elements are distinct and every permutation is equally likely. For each pair of positions \(i<j\), the probability that the element at position \(i\) is greater than the element at position \(j\) is \(1/2\).

There are \(\binom{n}{2}\) pairs of positions. By linearity of expectation:

\[
\mathbb{E}[I(A)]
=\binom{n}{2}\cdot\frac12
=\frac{n(n-1)}{4}.
\]

Since the number of swaps equals the number of inversions, the expected number of swaps is also:

\[
\mathbb{E}[S(A)]=\frac{n(n-1)}{4}
=\Theta(n^2).
\]

This explains why bubble sort typically must perform many swaps on random data. The early-termination condition does not turn the average running time into linear time: random permutations still typically require a quadratic number of passes and comparisons.

## 12. Number of passes is not identical to inversion count

The number of swaps equals the number of inversions, but the number of passes does not equal the number of inversions. A single pass can fix many inversions; conversely, a small element located far to the right can move left by only one position per pass.

For example:

\[
[2,3,4,5,1].
\]

The element 1 needs to travel from the end to the start. Because each left-to-right pass only lets this element move left by at most one position, the algorithm needs multiple passes even though the inversion count is only 4.

Therefore, one cannot deduce the running time of early-exit bubble sort solely from the inversion count via the formula \(O(n+I)\). The number of swaps may be \(I\), but the number of comparisons also depends on the number of passes and the length of the region scanned in each pass.

The early-termination condition helps most when the sequence is already ascending or when the algorithm discovers early that no out-of-order adjacent pairs remain. A nearly ordered sequence can still require many passes.

## 13. Best, average, and worst-case analysis

### 13.1. Best case

For the basic version, an already ascending sequence still runs all \(n-1\) passes. Thus:

\[
T_{\mathrm{basic,best}}(n)=\Theta(n^2).
\]

For the early-exit version, an already ascending sequence needs only one pass of \(n-1\) comparisons:

\[
T_{\mathrm{early,best}}(n)=\Theta(n).
\]

### 13.2. Worst case

A reversed sequence requires many passes and many swaps. Both versions have:

\[
T_{\mathrm{worst}}(n)=\Theta(n^2).
\]

### 13.3. Average case

With randomly ordered data, the expected inversion count is \(\Theta(n^2)\), so the expected swap count is \(\Theta(n^2)\). The comparison count of bubble sort is also \(\Theta(n^2)\) in the average case. The early-termination condition does not change this order of growth.

## 14. Cost summary table

Assume the algorithm sorts in ascending order, the unsorted region shrinks by one element after each pass, and comparisons/swaps have constant cost:

| Property | Without early termination | With early termination |
|---|---:|---:|
| Maximum passes | \(n-1\) | \(n-1\) |
| Best-case comparisons | \(\frac{n(n-1)}{2}\) | \(n-1\) |
| Worst-case comparisons | \(\frac{n(n-1)}{2}\) | \(\frac{n(n-1)}{2}\) |
| Best-case time | \(\Theta(n^2)\) | \(\Theta(n)\) |
| Average-case time | \(\Theta(n^2)\) | \(\Theta(n^2)\) |
| Worst-case time | \(\Theta(n^2)\) | \(\Theta(n^2)\) |
| Auxiliary space | \(O(1)\) | \(O(1)\) |
| In-place | Yes | Yes |
| Stable if swapping only on \(>\) | Yes | Yes |

The **swapped** variable requires only a constant amount of memory, so it does not change the space complexity.

## 15. Stability of bubble sort

A stable sorting algorithm preserves the relative order of elements with equal keys.

Suppose two records have the same key but different labels:

\[
[(3,a),(2,x),(3,b)].
\]

When sorting by key in ascending order, a stable algorithm must keep record \((3,a)\) before \((3,b)\).

Bubble sort is stable if it swaps only when the left key is **greater than** the right key:

~~~text
if key(A[j]) > key(A[j + 1]):
    swap(A[j], A[j + 1])
~~~

Two elements with equal keys are never directly swapped. Because the algorithm only swaps adjacent elements when they are strictly out of order, the relative order of equal-key elements is preserved.

If the condition is replaced by greater-than-or-equal-to, equal-key elements can be swapped and stability is no longer guaranteed.

## 16. In-place sorting property

Bubble sort sorts directly on the input array. When swapping two elements, the algorithm needs only one temporary variable:

~~~text
temp = A[j]
A[j] = A[j + 1]
A[j + 1] = temp
~~~

No additional array of size proportional to \(n\) needs to be created. Hence, the auxiliary space is:

\[
S(n)=O(1).
\]

If the input array itself is included, the data still occupies \(O(n)\) cells; the term “in-place” refers to auxiliary memory beyond the initial data.

## 17. What can the early-termination optimization save?

For an already ordered sequence, the early-termination version only needs to confirm that no out-of-order adjacent pairs exist. It performs \(n-1\) comparisons and no swaps.

For an unsorted sequence, each pass still needs to scan the unfixed region. If a swap is detected, the algorithm proceeds to the next pass. Thus, this optimization helps:

- Finish quickly when the sequence is already ascending.
- Avoid remaining passes once a full pass detects no changes.
- Keep the implementation simple and the memory cost \(O(1)\).

This optimization does not eliminate multiple scans on reversed sequences or random data. Nor does it guarantee linear time merely because the inversion count is small, as seen in the example of a small element at the end of the sequence.

## 18. Variant stopping by last swap position

A variant can record the index of the last swap in a pass. After that pass, all elements to the right of this index are already in proper order and need not be re-examined in subsequent passes.

~~~text
bubbleSortLastSwap(A):
    n = length(A)
    end = n - 1

    while end > 0:
        last = 0

        for j = 0 to end - 1:
            if A[j] > A[j + 1]:
                swap(A[j], A[j + 1])
                last = j

        end = last
~~~

If no swaps occur, **last** remains 0 and the outer loop terminates. If the last swap occurs early, the region to examine in the next pass shrinks much more sharply than when **end** is decreased by only one.

This variant still has \(O(n^2)\) worst-case time, \(O(1)\) auxiliary space, and stability if the swap condition is left key greater than right key. It does not change the fundamental nature of bubble sort; it only reduces comparisons on the already stabilized tail.

## 19. Practical costs beyond comparison counts

The basic model treats a comparison and a swap as having \(O(1)\) cost. In actual programs, costs depend on element types:

- Comparing integers is usually cheap.
- Comparing strings may require reading many characters before finding the differing position.
- Swapping a large record may require copying many fields.
- If elements are objects with expensive comparison or move functions, local operations are no longer small constants.

This can be modeled as:

\[
T(n)=C(n)\cdot c_{\mathrm{compare}}
+S(n)\cdot c_{\mathrm{swap}},
\]

where \(C(n)\) is the comparison count and \(S(n)\) is the swap count. With fixed-size elements and constant-cost operations, we obtain the asymptotic orders stated earlier. If comparison cost depends on key length \(L\), such as string comparison, a factor of \(L\) or an analysis in terms of total characters actually read may be needed.

## 20. Comparing bubble sort against input-scale requirements

Bubble sort has worst-case time \(\Theta(n^2)\). When \(n\) doubles, the quadratic comparison count increases by roughly a factor of four. Examples of comparison counts for the basic version:

| \(n\) | \(n(n-1)/2\) |
|---:|---:|
| 10 | 45 |
| 100 | 4,950 |
| 1,000 | 499,500 |
| 10,000 | 49,995,000 |

The table shows that cost rises rapidly as input size grows. The early-termination version can handle already ordered sequences quickly, but does not improve the worst case.

In practical applications:

- For very small sequences, bubble sort can be useful for illustrating adjacent-swap operations.
- For sorted or nearly ordered sequences, the early-termination condition avoids useless passes once no out-of-order pairs remain.
- For large data or when consistent performance is needed, algorithms such as merge sort, heap sort, or quicksort with an appropriate strategy are usually more suitable.
- If a language library provides an already optimized sorting algorithm with a clear contract, that library function should usually be preferred.

One should not choose an algorithm based solely on its best case. Data distribution, maximum size, stability requirements, memory, and time limits must all be considered.

## 21. Counting operations with an example

For \(n=5\), the basic version has a comparison count of:

\[
4+3+2+1=10.
\]

If the input is already ascending, the swap count is 0, yet the comparison count is still 10.

With the early-termination version on the same input:

- Pass 1: 4 comparisons.
- No swaps.
- The algorithm stops immediately.

Total is 4 comparisons and 0 swaps.

For a reversed input:

\[
[5,4,3,2,1],
\]

both versions need passes with 4, 3, 2, and 1 comparisons, totaling 10. The swap count is also 10 because the initial inversion count is at its maximum.

This small example clearly shows that the early-termination condition changes cost depending on input data, without reducing the worst-case bound.

## 22. Edge cases to handle

- **Empty array:** no elements to sort; return immediately.
- **Single-element array:** already ordered; no comparisons needed.
- **All elements equal:** with the strict swap condition \(>\), the first pass makes no swaps and the early-exit version finishes after \(n-1\) comparisons.
- **Ascending sequence:** the early-exit version stops after the first pass; the basic version still runs all passes.
- **Descending sequence:** usually the worst case for inversion count and swap count.
- **Duplicate keys:** use the \(>\) condition to preserve stability.

In an implementation, the outer loop should naturally skip the \(n<2\) case, or handle it explicitly before starting. The ending index of the unsorted region must decrease by exactly one after each pass.

## 23. Common mistakes

- **Forgetting to reset the swapped flag at the start of each pass.** If the flag keeps the value true from the previous pass, the algorithm cannot stop early properly.
- **Setting the flag to true even without swapping.** The termination condition no longer reflects whether the sequence changed.
- **Checking for termination before finishing the full pass.** Part of the sequence may remain unchecked.
- **Scanning beyond the unsorted region.** Trailing elements have already been fixed after each pass and need not be compared again.
- **Using greater-than-or-equal-to.** Equal-key elements may be swapped, breaking stability.
- **Claiming the early-exit version has an \(O(n)\) worst case.** A reversed sequence still requires \(\Theta(n^2)\) comparisons and swaps.
- **Equating swap count with comparison count.** These are two different quantities; swaps equal inversions, while comparisons depend on the number of passes and scanned region lengths.
- **Deducing \(O(n+I)\) solely from inversion count.** The number of passes can still be large even when the inversion count is not very large.
- **Calling bubble sort \(O(n)\) space.** The algorithm needs only a constant number of auxiliary variables; the input array is not counted as auxiliary space.
- **Evaluating only on sorted sequences.** Average, worst-case, and real workloads must also be considered.

## 24. Procedure for analyzing a bubble sort implementation

When reading or writing a bubble sort version, check:

1. Identify the sequence of \(n\) elements and the desired sorting order.
2. Determine the maximum number of passes executed by the outer loop.
3. Determine the index range compared in each pass.
4. Sum the comparisons across passes to find the time bound.
5. Check whether a variable tracks whether a swap occurred.
6. If early termination is present, prove that a swap-free pass implies the sequence is ordered.
7. Count swaps via the inversion count if write operations need to be analyzed.
8. Check the comparison condition to determine stability.
9. Count auxiliary variables and allocated memory to determine space complexity.
10. Analyze best, average, and worst cases separately; do not generalize from a single case.

## 25. Self-check

**Question 1.** After one left-to-right pass of bubble sort, which element is guaranteed to be in its proper position at the end of the unsorted region?

**Answer:** The largest element in that region. Each adjacent comparison moves the larger element to the right, so the largest element ultimately reaches the end of the region.

**Question 2.** What is the best-case running time of the version without early termination?

**Answer:** \(\Theta(n^2)\), because it still executes all \(n-1\) passes and performs a total of \(n(n-1)/2\) comparisons, even when the input is already ordered.

**Question 3.** Why does the early-termination version run in \(\Theta(n)\) on an already ascending sequence?

**Answer:** It executes one pass of \(n-1\) comparisons, makes no swaps, and stops when the swapped flag remains false.

**Question 4.** How does bubble sort's swap count relate to the inversion count?

**Answer:** Each swap of two out-of-order adjacent elements decreases the inversion count by exactly one. When the sequence is sorted, the inversion count is 0, so the total number of swaps equals the initial inversion count.

**Question 5.** Why does using the condition left key greater than right key keep bubble sort stable?

**Answer:** Elements with equal keys are never directly swapped. Because only strictly out-of-order pairs are swapped, the relative order of equal-key elements is preserved.

**Question 6.** Does the early-termination condition reduce the worst case to linear time?

**Answer:** No. A reversed sequence still requires \(n-1\) passes, \(\Theta(n^2)\) comparisons, and up to \(n(n-1)/2\) swaps.

---

Bubble sort moves the largest element of the unsorted region to the end after each pass. The basic version always runs all passes and therefore takes \(\Theta(n^2)\) time even on an already ordered sequence. The version with a swap flag stops after a single pass that makes no data changes, thereby achieving \(\Theta(n)\) in the best case while still having a \(\Theta(n^2)\) worst case. The algorithm uses \(O(1)\) auxiliary space and is stable if it swaps only when the left key is greater than the right key. When evaluating, separate the comparison count from the swap count, use inversions to understand swap costs, and consider the input distribution rather than relying solely on the best case.
