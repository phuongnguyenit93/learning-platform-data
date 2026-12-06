# Selection sort and order-insensitive comparison count

Selection sort incrementally builds a sorted prefix. In each pass, the algorithm finds the smallest element in the unsorted part and moves it to the beginning of the unprocessed segment. A notable property of the algorithm is that the number of key comparisons is determined by the input size: for the standard version, it always performs exactly \(n(n-1)/2\) comparisons, whether the initial array is already ascending, descending, or shuffled.

This property helps us distinguish the comparison count from other costs. Selection sort's comparison count does not adapt to the input order. The number of swaps, the number of element writes, and the actual running time can vary depending on the data, implementation, and cost of each comparison. The algorithm can be useful when we want to limit the number of writes or swaps, but it is generally unsuitable for large data because its running time still grows quadratically even on already sorted inputs.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also examining lower bounds, complexity, parallel algorithms, I/O costs, and empirical measurement. This lesson belongs to the **Searching and Sorting** chapter and focuses on selection sort, proving correctness, counting the exact number of comparisons, analyzing the number of swaps, and identifying the algorithm's limitations.

After this lesson, you can:

- Describe how selection sort puts the smallest element of the unsorted suffix into its proper position.
- Write pseudocode and trace each pass of the algorithm.
- Prove correctness using a loop invariant.
- Count the exact number of key comparisons as \(n(n-1)/2\).
- Explain why the comparison count does not depend on the initial order of the elements.
- Distinguish the comparison count from the swap count, write count, and actual running time.
- Analyze time and space complexity in the best, average, and worst cases.
- Recognize the instability of the standard swap-based version and how to create a stable variant.
- Choose selection sort when write costs are high or inputs are small, while recognizing when another algorithm should be used.

## 1. The idea of selection sort

Given an array of n elements:

\[
A[0],A[1],\ldots,A[n-1]
\]

We divide the array into two regions:

- **Sorted prefix:** positions from 0 to \(i-1\).
- **Unsorted suffix:** positions from i to \(n-1\).

In pass i, the algorithm finds the smallest element in the unsorted suffix and swaps it with the element at position i. After this pass, position i holds the smallest remaining element and the sorted prefix grows by one element.

Once the first n-1 elements have been placed correctly, the last element is automatically in its proper position because it is the largest remaining element.

### 1.1. Intuitive example

Consider the array:

\[
[29,\ 10,\ 14,\ 37,\ 13]
\]

In the first pass, the unsorted part is the entire array. The smallest element is 10, so swap 10 with the first element:

\[
[10,\ 29,\ 14,\ 37,\ 13]
\]

In the next pass, skip the first position which is already correct. In the remaining segment, the smallest element is 13:

\[
[10,\ 13,\ 14,\ 37,\ 29]
\]

The third pass finds 14; it is already at the start of the unsorted segment, so no swap is needed:

\[
[10,\ 13,\ 14,\ 37,\ 29]
\]

The fourth pass finds 29 and moves it to the fourth position:

\[
[10,\ 13,\ 14,\ 29,\ 37]
\]

The array is now sorted.

### 1.2. Each pass places one position correctly

After pass i, the element at position i is the smallest among all elements not previously placed. Since every element in the prefix is already less than or equal to this element, the extended prefix remains sorted.

The algorithm does not need to re-sort the prefix. Elements in the suffix may change order due to swap operations, but this does not affect correctness: in the next pass, the algorithm again finds the smallest element across the entire current suffix.

## 2. Standard pseudocode

The common version sorts in ascending order by finding the index of the smallest element in the unsorted segment:

    function selection_sort(A):
        n = length(A)

        for i = 0 to n - 2:
            min_index = i

            for j = i + 1 to n - 1:
                if A[j] < A[min_index]:
                    min_index = j

            if min_index != i:
                swap(A[i], A[min_index])

        return A

The outer loop runs from 0 to n-2. The inner loop scans every position after i to find the smallest element. Once found, the algorithm needs at most one swap for that pass.

The condition **min_index != i** skips swapping an element with itself. If this condition is omitted and **swap** is always called, the sorted result is still correct, but the number of calls to swap will always be n-1; the number of actual swaps still depends on the data.

### 2.1. Role of the comparison

The condition:

    if A[j] < A[min_index]:

compares the key of the element under consideration with the smallest key found so far. If the new element is smaller, update the minimum position.

Using **<** means that if two elements are equal, the algorithm keeps the one that appears earlier in the scanned segment as the minimum candidate. This is not enough to make the swap-based algorithm stable, but it clearly defines how ties are chosen when keys are equal.

To sort in descending order, the comparison can be replaced with **>** to find the largest element. The number of passes and the number of comparisons do not change.

### 2.2. Handling arrays with few elements

- For \(n=0\), the outer loop does not run.
- For \(n=1\), the outer loop does not run.
- For \(n=2\), there is only one pass and one comparison.

Therefore, the algorithm naturally handles empty and single-element arrays. No special branch is needed to sort them.

## 3. Counting the exact number of comparisons

This is the most important property of standard selection sort.

In pass i, the inner loop starts at \(j=i+1\) and ends at \(n-1\). The number of times the key comparison condition is checked is:

\[
(n-1)-(i+1)+1=n-i-1
\]

Therefore:

- Pass 0 performs \(n-1\) comparisons.
- Pass 1 performs \(n-2\) comparisons.
- Pass 2 performs \(n-3\) comparisons.
- ...
- Pass n-2 performs 1 comparison.

The total number of key comparisons is:

\[
\begin{aligned}
C(n)
&=(n-1)+(n-2)+\cdots+2+1\\
&=\sum_{i=0}^{n-2}(n-i-1)\\
&=\sum_{k=1}^{n-1}k\\
&=\frac{n(n-1)}2
\end{aligned}
\]

Hence:

\[
\boxed{C(n)=\frac{n(n-1)}2}
\]

This is the exact comparison count of the standard version, not merely an asymptotic bound.

### 3.1. Why does the input order not change the comparison count?

The inner loop always scans the entire unsorted suffix. The algorithm does not stop early when it sees that an element is already the smallest at the start of the segment, because it still must check all remaining elements to confirm that no smaller element exists.

The array values only determine whether the variable **min_index** is updated. They do not change how many times the inner loop executes.

Therefore, for the same n, all of the following inputs have a comparison count equal to \(n(n-1)/2\):

- An already ascending array.
- An already descending array.
- A randomly shuffled array.
- An array with many duplicate elements.
- An array where the smallest element of every suffix is always right at the start of the suffix.

This is why selection sort's comparison count is said to be independent of the initial order.

### 3.2. Example with n = 5

With 5 elements:

\[
C(5)=\frac{5\cdot4}{2}=10
\]

The distribution across passes is:

| Pass | Length of suffix to scan | Comparisons |
|---:|---:|---:|
| 0 | 5 | 4 |
| 1 | 4 | 3 |
| 2 | 3 | 2 |
| 3 | 2 | 1 |
| Total |  | 10 |

The result 10 does not change if the input array is already sorted or reversed.

### 3.3. Comparing two inputs with different orders

Consider two arrays with the same 5 elements:

\[
A_1=[1,2,3,4,5]
\]

\[
A_2=[5,4,3,2,1]
\]

For both arrays, the algorithm still scans suffixes of lengths 5, 4, 3, and 2 in turn. The number of comparisons is:

\[
4+3+2+1=10
\]

In \(A_1\), the smallest element of each suffix is already at the start of the suffix, so no swaps are needed. In \(A_2\), some passes require swaps. The number of comparisons remains equal.

## 4. Recurrence and asymptotic analysis

We can express the number of comparisons with a recurrence:

\[
C(0)=C(1)=0
\]

and for \(n\geq2\):

\[
C(n)=C(n-1)+(n-1)
\]

The reason is that after the first pass, the algorithm still has to sort a segment of n-1 elements, while the first pass needs n-1 comparisons to find the smallest element.

Expanding:

\[
\begin{aligned}
C(n)
&=(n-1)+C(n-1)\\
&=(n-1)+(n-2)+C(n-2)\\
&=\cdots\\
&=(n-1)+(n-2)+\cdots+1
\end{aligned}
\]

This yields:

\[
C(n)=\frac{n(n-1)}2
\]

When n is sufficiently large:

\[
C(n)=\frac12n^2-\frac12n
\]

The quadratic term dominates the growth rate, so:

\[
\boxed{C(n)=\Theta(n^2)}
\]

Because the comparison count is the same in all cases, the best-case, average-case, and worst-case bounds on the number of comparisons are all \(\Theta(n^2)\).

### 4.1. Running time in the unit-cost model

If each key comparison, index update, and loop operation has constant cost, the total running time is:

\[
T(n)=\Theta(n^2)
\]

Operations outside the inner loop, such as initializing **min_index** and swapping, occur O(n) times in total, so they do not change the order of growth of the running time.

| Case | Comparisons | Time |
|---|---:|---:|
| Best | \(n(n-1)/2\) | \(\Theta(n^2)\) |
| Average | \(n(n-1)/2\) | \(\Theta(n^2)\) |
| Worst | \(n(n-1)/2\) | \(\Theta(n^2)\) |

This table refers to the standard version and the model where each comparison has constant cost. If comparing a key has a cost that varies with the data, the actual running time also depends on the cost of each comparison, even though the comparison count remains fixed.

### 4.2. Comparisons are not the entire running time

A program also executes:

- Initializing the minimum index.
- Checking loop conditions.
- Updating indices.
- Reading and writing elements.
- Swapping data.
- Generating keys or calling a user-provided comparison function.

In asymptotic analysis, typical loop and update costs are of the same O(n²) order or lower. If each comparison is a complex operation, such as comparing long strings, the key length must also be taken into account.

## 5. Proving correctness using a loop invariant

We prove ascending selection sort correct using an invariant for the outer loop.

**Invariant:** before pass i begins, the prefix \(A[0..i-1]\):

1. Is sorted in ascending order.
2. Contains the i smallest elements of the original array.
3. Each element in the prefix is no greater than any element in the suffix \(A[i..n-1]\).

### 5.1. Initialization

Before the first pass, i = 0. The prefix \(A[0..-1]\) is an empty segment.

An empty segment is already sorted and contains the 0 smallest elements. The condition that no element in the prefix is greater than any element in the suffix holds vacuously.

Therefore, the invariant holds before the first pass.

### 5.2. Maintenance

Assume the invariant holds before pass i.

The inner loop scans the entire suffix \(A[i..n-1]\) and finds the index **min_index** of the smallest element in this segment.

After swapping \(A[i]\) with \(A[min\_index]\), the smallest element of the suffix is placed at position i.

By the inductive hypothesis, every element in the old prefix is no greater than any element in the suffix. Because the newly chosen element is the smallest in the suffix, the new prefix \(A[0..i]\):

- Remains sorted in ascending order.
- Contains the i+1 smallest elements of the array.
- Has no suffix element smaller than the last element of the new prefix.

Thus, the invariant is maintained for the next pass.

### 5.3. Termination

The outer loop terminates after pass \(n-2\). At that point, the prefix \(A[0..n-2]\) contains the n-1 smallest elements and is sorted.

Only one element remains at position n-1. This element must be the largest remaining element, so the entire array is sorted in ascending order.

Because the algorithm only swaps elements, it also preserves the multiset of input elements. Therefore, the output is a permutation of the input in ascending order.

## 6. Number of swaps and number of writes

The comparison count is always fixed, but the number of swaps depends on the position of the smallest element in each pass.

With the pseudocode having the condition:

    if min_index != i:
        swap(A[i], A[min_index])

each pass performs at most one actual swap. There are n-1 passes, so:

\[
0\leq S(n)\leq n-1
\]

Where S(n) is the number of actual swaps.

- If the array is already ascending and keys are compared in the usual order, no swaps occur.
- For some other permutations, many passes must swap.
- The number of swaps need not equal the number of comparisons and is usually much smaller.

### 6.1. Example needing no swaps

For:

\[
[1,2,3,4,5]
\]

In every pass, the smallest element of the suffix is already at the start of the suffix. **min_index** is always equal to i. Thus, the number of actual swaps is 0, while the comparison count is still 10.

### 6.2. Example needing n-1 swaps

Consider:

\[
[2,3,4,1]
\]

- Pass 0 finds 1 and swaps it with 2: \([1,3,4,2]\).
- Pass 1 finds 2 and swaps it with 3: \([1,2,4,3]\).
- Pass 2 finds 3 and swaps it with 4: \([1,2,3,4]\).

There are 3 swaps, exactly equal to n-1. The comparison count is still:

\[
3+2+1=6
\]

### 6.3. Number of data writes

A typical swap can require three assignments:

    temp = A[i]
    A[i] = A[min_index]
    A[min_index] = temp

If swaps are performed only when the two indices differ, the number of data writes caused by swap is proportional to the number of actual swaps. Because there are at most n-1 swaps, the number of writes due to swaps is O(n).

This is a notable difference compared to some other sorting algorithms that can perform O(n²) element shifts or writes in the worst case.

However, a low number of writes does not mean the algorithm is faster in every environment. If comparisons are cheap and memory can be written quickly, the cost of n² comparisons remains the bottleneck.

## 7. Is selection sort adaptive to the input?

A sorting algorithm is called *adaptive* when it can take advantage of existing structure in the input, such as already ordered runs, to reduce work.

Standard selection sort is not adaptive to the input order in terms of comparison count. Even when the array is already ascending, the algorithm still scans the entire suffix in every pass.

### 7.1. Why can't it stop early within a pass?

Suppose the first element of the current suffix is smaller than all elements seen so far. The algorithm still cannot conclude that it is the smallest because an element at the end of the suffix might still be smaller.

To confirm the smallest element of a set of k elements in general, all remaining elements must be checked. With pairwise comparisons, finding the minimum requires at least k-1 comparisons in the general case.

Selection sort performs the exact number of comparisons needed to find the minimum of each suffix. It does not have a simple check at the start of a pass to prove that the entire suffix is already ordered and skip that pass.

### 7.2. Comparison with insertion sort

*Insertion sort* can run in nearly linear time on an already ascending array, because each element only needs to be compared with the element immediately before it and requires no shifting.

Selection sort still performs:

\[
\frac{n(n-1)}2
\]

comparisons on an already ascending array.

| Property | Selection sort | Insertion sort |
|---|---|---|
| Comparisons on ascending input | \(\Theta(n^2)\) | \(\Theta(n)\) |
| Worst-case time | \(\Theta(n^2)\) | \(\Theta(n^2)\) |
| Writes / moves | At most O(n) swaps in the standard version | Can be O(n²) shifts |
| Adaptive to nearly ordered data | Negligible | Yes |
| Stable in the standard version | No | Can be stable |

Insertion sort can be a better choice when the input is small or nearly ordered. Selection sort can be suitable when memory writes need to be limited.

## 8. Stability

A stable sorting algorithm preserves the relative order of elements with equal keys.

The standard swap-based version of selection sort can be unstable.

### 8.1. Example that changes the order of equal elements

Consider elements with keys and labels:

\[
[(4,a),(4,b),(3,c)]
\]

The first two elements share the same key 4, with a appearing before b.

In the first pass, the algorithm finds the smallest element \((3,c)\) and swaps it with the first element:

\[
[(3,c),(4,b),(4,a)]
\]

The order of the two elements with key 4 has been reversed. Therefore, the standard swap-based version does not guarantee stability.

### 8.2. Stable variant via shifting

A stable variant can be created by finding the smallest element, taking it out, shifting the elements before it one position to the right, and inserting the smallest element at position i.

Pseudocode:

    function stable_selection_sort(A):
        n = length(A)

        for i = 0 to n - 2:
            min_index = i

            for j = i + 1 to n - 1:
                if A[j] < A[min_index]:
                    min_index = j

            min_value = A[min_index]

            while min_index > i:
                A[min_index] = A[min_index - 1]
                min_index = min_index - 1

            A[i] = min_value

        return A

This variant does not swap the smallest element with the first element. It temporarily holds the smallest element, shifts the intervening segment to the right, and inserts the element at the start of the segment.

If the comparison only updates min when the new key is **strictly smaller**, the first element in the segment with the smallest key is chosen. Equal-key elements before it preserve their order when shifted, so stability is preserved.

### 8.3. Trade-off of the stable variant

The number of key comparisons is still:

\[
\frac{n(n-1)}2
\]

because each pass still scans the entire suffix to find the minimum.

However, the number of shifts can reach O(n²). Therefore:

- The standard swap-based version has at most n-1 actual swaps.
- The stable version can shift many elements in each pass.
- Both still have \(\Theta(n^2)\) running time under the unit-cost operation model.
- Both can use O(1) auxiliary space if elements are moved in place and the temporary variable has constant size.

Stability can be important when sorting by multiple criteria across multiple passes or when the original order of equal-key elements carries meaning.

## 9. Auxiliary space

Standard selection sort works directly on the input array. It only needs a few variables:

- Pass index i.
- Scan index j.
- Index of the smallest element.
- Temporary variable during swapping.

The number of variables does not depend on n, so the auxiliary space is:

\[
\boxed{M_{\text{aux}}(n)=O(1)}
\]

This is an *in-place* sorting algorithm under the standard auxiliary-space model.

### 9.1. Distinguishing auxiliary space and input space

When reporting space complexity, it should be stated clearly whether the input array is included.

- Space storing the input array: O(n).
- Auxiliary space of the algorithm: O(1).
- If a temporary variable is used whose size depends on element size, the cost of storing the temporary element must be accounted for according to the data model.

In sorting algorithm analysis, we usually report auxiliary space to compare the extra allocation required by different algorithms.

## 10. Lower bound and meaning of the comparison count

For comparison-based sorting algorithms, a fundamental result states that in the worst case, at least:

\[
\Omega(n\log n)
\]

comparisons are needed to sort n distinct elements in the general comparison model.

Selection sort uses:

\[
\Theta(n^2)
\]

comparisons. Therefore, it does not achieve the asymptotically optimal bound for general comparison sorting as n grows large.

This does not make the algorithm useless. The \(\Omega(n\log n)\) lower bound speaks to the minimum requirement in the general model; it does not claim that every specific algorithm must achieve that bound. A simple quadratic algorithm can still be suitable for small n, special data, or environments with high write costs.

### 10.1. Why doesn't selection sort violate the lower bound?

Selection sort does not run faster than the lower bound. It uses more comparisons than necessary when n is large.

For example, when n = 1,000:

\[
C(1000)=\frac{1000\cdot999}{2}=499\,500
\]

Whereas \(n\log_2 n\) has a much smaller order of growth. This gap widens as n increases.

### 10.2. When keys have special structure

The \(\Omega(n\log n)\) lower bound applies to the general comparison sorting model with distinct keys and no additional assumptions about the value domain.

If keys are integers in a small range or have special structure, algorithms not based solely on comparisons—such as counting sort or radix sort—can achieve different running times. Therefore, the comparison-model lower bound should not be applied to every sorting algorithm.

## 11. Cost when comparisons are expensive

Selection sort's comparison count is fixed, but its running time can depend heavily on the cost of each comparison.

For example, if each element is a long string or a record requiring multiple fields to be compared, a comparison might not be O(1).

Let \(c_{\text{cmp}}(i,j)\) be the cost of comparing keys at the (i,j)-th comparison. The total comparison cost is the sum of these costs over the exact \(n(n-1)/2\) calls to the comparator.

If each comparison has cost at most L, we have the bound:

\[
T_{\text{compare}}(n)=O(n^2L)
\]

If string comparisons usually stop at the first differing character, the average cost may be lower than the maximum string length; however, the number of comparator calls remains fixed.

### 11.1. Separating keys from records

A practical approach is to extract compact keys before sorting. For example, instead of comparing an entire record, one can compare a numeric field or a normalized key.

However, extracting keys also has a cost and may require auxiliary memory. When evaluating, account for:

- The cost of key generation.
- The cost of key comparison.
- The cost of moving records.
- The cost of storing the mapping between keys and records.

Selection sort limits the number of swaps, yet still performs many comparisons.

## 12. When is selection sort useful?

Selection sort has several advantages:

- Short and easy-to-understand pseudocode.
- Easy to prove correctness.
- O(1) auxiliary space.
- At most n-1 actual swaps in the standard version.
- Exact and predictable comparison count.
- No need to allocate a large auxiliary array.

It can be suitable:

- When n is very small.
- When the cost of writing or moving elements is significantly higher than the cost of reading and comparing.
- When a simple, easy-to-verify algorithm is needed.
- When data resides on a device with limited write endurance, provided quadratic reads/comparisons are still acceptable.
- When the instructional goal is to illustrate loop invariants and operation counting.

### 12.1. When not to choose selection sort

It should not be used as the default choice for large data because:

- Time is always \(\Theta(n^2)\) under the unit-comparison model.
- It cannot take advantage of nearly ordered input.
- It is unstable in the standard swap-based version.
- Its comparison count is larger than efficient comparison-based sorting algorithms when n is large.

More common alternatives include:

- Merge sort: \(\Theta(n\log n)\), stable, typically requires O(n) auxiliary space for arrays.
- Heapsort: \(\Theta(n\log n)\) in the worst case, O(1) auxiliary space when implemented in place, unstable.
- Quicksort: \(\Theta(n\log n)\) on average, though the basic version can be \(\Theta(n^2)\) in the worst case; many variants reduce this risk.
- Insertion sort: \(\Theta(n)\) on already ascending input and \(\Theta(n^2)\) in the worst case; stable and useful for small or nearly ordered arrays.

Choosing an algorithm requires weighing time, space, stability, write count, and input structure.

## 13. Simulation and verification with counters

When learning or testing an implementation, counters for the number of comparisons and number of swaps can be added.

    function selection_sort_count(A):
        n = length(A)
        comparisons = 0
        swaps = 0

        for i = 0 to n - 2:
            min_index = i

            for j = i + 1 to n - 1:
                comparisons = comparisons + 1

                if A[j] < A[min_index]:
                    min_index = j

            if min_index != i:
                swap(A[i], A[min_index])
                swaps = swaps + 1

        return A, comparisons, swaps

For any array of n elements, the **comparisons** counter must equal:

\[
\frac{n(n-1)}2
\]

The **swaps** counter can vary depending on the input and lies in the range from 0 to n-1.

### 13.1. Test table

With n = 5, the following inputs can be tested:

| Input | Expected comparisons | Actual swaps |
|---|---:|---:|
| **[1, 2, 3, 4, 5]** | 10 | 0 |
| **[5, 4, 3, 2, 1]** | 10 | Depends on passes; at most 4 |
| **[3, 1, 5, 2, 4]** | 10 | Depends on data; at most 4 |
| **[2, 2, 1, 1, 2]** | 10 | Depends on tie-breaking for equal elements; at most 4 |

If the comparison count differs from 10, recheck the loop bounds or the starting position of the inner loop.

### 13.2. Measuring actual running time

When measuring time, multiple sizes n and multiple input shapes should be tested:

- Already ascending.
- Already descending.
- Random.
- Many duplicate keys.
- Records with long keys or expensive comparators.

The theoretical prediction is that the comparison count grows as \(n^2\), independent of order. Actual running time may fluctuate due to CPU cache, allocation patterns, comparator behavior, background system activity, and compiler optimizations.

Measuring multiple runs and using the same environment helps avoid drawing conclusions from a single run.

## 14. Variants and implementation details

### 14.1. Finding the largest element and placing it at the end

A symmetric version can be built: each pass finds the largest element in the unsorted segment and moves it to the end of that segment.

If each pass eliminates one element, the number of comparisons is still:

\[
(n-1)+(n-2)+\cdots+1
\]

so the result is unchanged.

### 14.2. Skipping the swap when the element is already in place

The condition **min_index != i** avoids writing data when the smallest element is already at the start of the unsorted segment. It reduces the number of writes and avoids a useless swap operation.

This condition does not reduce the number of comparisons because the inner loop still scans the entire suffix.

### 14.3. Duplicate elements

If multiple elements share the same minimum value, using **<** keeps the first one encountered as the minimum. If **<=** is used, the minimum index may shift to an equal element further back.

Both approaches still sort key values correctly and have the same number of comparisons. However, choosing among equal elements can affect the swap count and stability.

### 14.4. Comparator and valid ordering

A sorting algorithm requires the comparison to define a consistent order, typically a total order or strict weak ordering according to the language's contract.

If the comparator is inconsistent—for instance, a is less than b and b is less than c, yet c is also less than a—there is no valid ascending order for the algorithm to guarantee.

For floating-point numbers with NaN or custom data types, the sorting rules must be clearly defined. The analysis of comparator call counts still holds according to the loops, but result correctness depends on the comparison contract.

## 15. Procedure for analyzing selection sort

When evaluating a selection sort implementation, follow this sequence:

1. **Determine the sorting direction.** Ascending or descending, and whether the comparator defines a consistent order.
2. **Identify the unsorted region.** In pass i, the segment to scan is \(A[i..n-1]\).
3. **Count comparisons per pass.** Pass i has \(n-i-1\) key comparisons.
4. **Sum across passes.** The total is \(n(n-1)/2\).
5. **Prove the invariant.** The sorted prefix contains the smallest elements.
6. **Separate cost types.** Comparisons, index updates, swaps, data writes, and allocations.
7. **Analyze all cases.** Comparison count is always quadratic; swap count is data-dependent.
8. **Check stability.** The standard swap-based version is unstable; the shift-based variant can be stable.
9. **Specify the memory model.** Standard auxiliary space is O(1).
10. **Compare with practical requirements.** Consider input size, comparator cost, write cost, and ability to exploit existing order.

## 16. Self-check exercises

### Exercise 1: Counting comparisons

An array has 8 elements. How many key comparisons does standard selection sort perform?

**Reference answer:**

\[
C(8)=\frac{8\cdot7}{2}=28
\]

### Exercise 2: Sorted input

If the array is already ascending, can selection sort skip all passes?

**Reference answer:** No. Each pass must still scan the entire suffix to confirm the smallest element. The comparison count is still \(n(n-1)/2\). The minimum index usually does not change, so swaps may not be needed.

### Exercise 3: Recurrence for comparison count

Set up the recurrence for the comparison count C(n) of selection sort.

**Reference answer:**

\[
C(0)=C(1)=0,\qquad C(n)=C(n-1)+(n-1)
\]

Solving gives \(C(n)=n(n-1)/2\).

### Exercise 4: Comparisons and swaps

With n = 6, the comparison count is 15. Must the swap count equal 15?

**Reference answer:** No. The standard version performs at most one actual swap in each pass, so the swap count does not exceed 5. It depends on the position of the smallest element in each suffix.

### Exercise 5: Complexity

State the best-case, average-case, and worst-case running time of standard selection sort under the constant-cost comparison model.

**Reference answer:** All three are \(\Theta(n^2)\), because the exact comparison count is always \(n(n-1)/2\).

### Exercise 6: Space

Why does selection sort have O(1) auxiliary space?

**Reference answer:** The algorithm sorts directly in place on the array and keeps only a few index variables plus a temporary variable for swapping, without needing auxiliary structures that grow with n.

### Exercise 7: Stability

Given the elements \((4,a),(4,b),(3,c)\), trace the first pass and state how the order of the two elements with key 4 changes.

**Reference answer:** The algorithm swaps \((3,c)\) with \((4,a)\), producing \((3,c),(4,b),(4,a)\). The order of a and b is reversed, so the standard swap-based version is unstable.

### Exercise 8: Stable variant

Why can taking out the smallest element and shifting the elements before it to the right preserve stability?

**Reference answer:** Shifting preserves the relative order of the elements between the starting position and the minimum position. If the minimum is only updated when the new key is strictly smaller, the first element in the smallest-key group is selected. Thus, elements with equal keys do not have their relative order changed.

### Exercise 9: Choosing an algorithm

A large array is usually nearly ascending. Why is selection sort generally not a good choice?

**Reference answer:** The comparison count is still \(\Theta(n^2)\), failing to exploit the existing order. Insertion sort can take only \(\Theta(n)\) time on ascending or nearly ascending inputs.

### Exercise 10: Write cost

A device has high data write costs but cheap reads and comparisons. Which property of selection sort can be helpful?

**Reference answer:** The standard swap-based version performs at most n-1 actual swaps, i.e., O(n) swaps, even though it still performs \(\Theta(n^2)\) comparisons. The total cost of reads, comparisons, and writes in the specific environment must be weighed.

## 17. Key takeaways

Selection sort divides the array into a sorted prefix and an unsorted suffix. In each pass, the algorithm finds the smallest element in the suffix and moves it to the start of the suffix. The loop invariant shows that after each pass, the prefix holds one more smallest element in its proper position; when only one element remains, the whole array is sorted.

In pass i, the algorithm performs \(n-i-1\) comparisons. The exact total number of comparisons is:

\[
C(n)=\frac{n(n-1)}2=\Theta(n^2)
\]

This number is the same for ascending, descending, random, or duplicate-containing inputs. The standard swap-based version requires at most n-1 actual swaps and O(1) auxiliary space, but is unstable and does not adapt to nearly ordered inputs. Separate the comparison count, write count, swap count, and actual running time when evaluating the algorithm or deciding whether to use it.
