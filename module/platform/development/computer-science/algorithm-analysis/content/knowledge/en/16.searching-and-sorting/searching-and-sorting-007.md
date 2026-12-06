# Merge sort: time recurrence and auxiliary space

Merge Sort divides a sequence into two halves, sorts each half, and then merges the two ordered subsequences into one complete sequence. With the standard array implementation, the merge step must process linearly in the total number of elements of the two halves. Therefore, the time recurrence has the form \(T(n)=2T(n/2)+\Theta(n)\), leading to \(\Theta(n\log n)\) time.

Space analysis needs to separate the recursion stack from the buffer used during merging. The recursion depth is \(O(\log n)\), but a shared auxiliary buffer can hold up to \(n\) elements. Consequently, the auxiliary space of Merge Sort on an array is typically \(\Theta(n)\), where the buffer dominates the stack. The allocation strategy and the lifetimes of memory regions determine the actual peak memory.

This lesson belongs to the **Searching and Sorting** chapter of the module on analyzing the correctness, time, and space of algorithms. The module uses asymptotic notation, loop analysis, recurrence relations, amortized and probabilistic analysis, and also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, the learner can:

- Describe the divide, recursion, and merge process of Merge Sort.
- Formulate the time recurrence for power-of-2 sizes and arbitrary sizes.
- Solve the recurrence using recursion trees and the Master theorem.
- Explain why the merge step takes linear time.
- Analyze the recursion stack, merge buffer, and peak auxiliary space.
- Distinguish the auxiliary space of implementations on arrays and linked lists.
- Evaluate the impact of allocation, data copying, execution order, and I/O.

## 1. Idea of Merge Sort

Merge Sort uses the divide-and-conquer strategy:

1. **Divide:** split the sequence into two segments of nearly equal size.
2. **Conquer:** recursively sort each segment.
3. **Combine:** merge the two sorted segments into one ordered segment.

If a segment has at most one element, it is already sorted and serves as the base case.

For example, with the sequence:

\[
[8,3,6,2,7,1,5,4]
\]

we split it into two halves, continue splitting down to single-element segments, and then merge bottom-up:

~~~text
                 [8, 3, 6, 2, 7, 1, 5, 4]
                    /                 \
             [8, 3, 6, 2]          [7, 1, 5, 4]
               /      \              /      \
           [8, 3]   [6, 2]        [7, 1]   [5, 4]
            / \      / \           / \      / \
          [8] [3]  [6] [2]       [7] [1]  [5] [4]
            \ /      \ /           \ /      \ /
           [3, 8]   [2, 6]        [1, 7]   [4, 5]
               \      /              \      /
             [2, 3, 6, 8]          [1, 4, 5, 7]
                    \                 /
                 [1, 2, 3, 4, 5, 6, 7, 8]
~~~

Each merge receives two sorted subsequences. The algorithm compares the first unused element of each sequence, places the smaller element into the result, and advances the corresponding pointer. When one sequence runs out of elements, the remaining elements of the other sequence are copied over.

## 2. Pseudocode and correctness

We use the half-open interval \([lo,hi)\), including index lo but excluding hi. The segment length is \(hi-lo\). This representation makes computing the sizes of the two halves clear and avoids off-by-one errors at the end index.

~~~text
MergeSort(A, temp, lo, hi):
    if hi - lo <= 1:
        return

    mid = lo + floor((hi - lo) / 2)

    MergeSort(A, temp, lo, mid)
    MergeSort(A, temp, mid, hi)
    Merge(A, temp, lo, mid, hi)
~~~

The merge procedure:

~~~text
Merge(A, temp, lo, mid, hi):
    i = lo
    j = mid
    k = lo

    while i < mid and j < hi:
        if A[i] <= A[j]:
            temp[k] = A[i]
            i = i + 1
        else:
            temp[k] = A[j]
            j = j + 1
        k = k + 1

    while i < mid:
        temp[k] = A[i]
        i = i + 1
        k = k + 1

    while j < hi:
        temp[k] = A[j]
        j = j + 1
        k = k + 1

    for p = lo to hi - 1:
        A[p] = temp[p]
~~~

In this invocation, temp is a buffer large enough for the entire array and is reused across recursion levels.

### 2.1. Why is the merge operation correct?

Assume the two input segments:

- \(A[lo\ldots mid)\) is sorted.
- \(A[mid\ldots hi)\) is sorted.

During the main loop, the invariant is:

- The segment temp[lo..k) contains exactly the \(k-lo\) smallest elements from the two input segments.
- The elements in the result segment are sorted.
- i and j point to the smallest unpicked element of each remaining segment.

Each step selects the smaller of the two first unused elements, so the element placed into the result is the smallest remaining element in the union of the two segments. When one segment is exhausted, the remainder of the other segment is already ordered and can be copied intact. Therefore, the result segment contains exactly all input elements and is sorted.

### 2.2. Correctness proof by induction

- **Base case:** a segment with 0 or 1 element is always sorted.
- **Inductive step:** assume Merge Sort correctly sorts every segment shorter than the current segment. The two recursive calls correctly sort the two halves. By the correctness of the merge operation, the combined result is a sorted permutation of all elements in the original segment.

Therefore, Merge Sort correctly sorts the entire array. This proof also confirms that each recursive call operates on a smaller segment, so the recursion reaches the base case.

## 3. Cost of a single merge

Suppose the two sorted segments have lengths \(a\) and \(b\). The total number of elements is \(s=a+b\).

During the merge:

- Each element is placed into the buffer exactly once.
- Each element is copied back into the array exactly once in the pseudocode above.
- Each loop iteration increments at least one of the two indices i or j.
- When one segment is exhausted, the remainder of the other segment is copied linearly.

The number of comparisons between two elements does not exceed \(a+b-1\) when both segments are nonempty. However, even when one segment runs out early and fewer comparisons occur, the algorithm must still copy the remaining elements to produce the complete result.

Thus, with the standard merge implementation:

\[
T_{\text{merge}}(a,b)=\Theta(a+b)
\]

In particular, when merging two halves of a segment of size \(n\), the cost is \(\Theta(n)\).

If only the number of comparisons is counted, the best-case bound of a single merge can be lower than \(a+b\) when the values of the two segments are well separated. However, the pseudocode still writes all elements to the buffer and copies them back, so the total time of the merge step remains linear in the segment size.

## 4. Formulating the time recurrence

For \(n\) a power of 2 and \(n>1\), Merge Sort creates two subproblems of size \(n/2\), then merges in linear time. Let \(T(n)\) be the running time:

\[
T(n)=2T(n/2)+cn
\]

where \(c>0\) is a constant representing the merge cost per element. Base case:

\[
T(1)=d
\]

where \(d>0\) is the cost of processing a single-element segment.

This is an important point: the cn term comes from the merge step. If we omit this cost and write \(T(n)=2T(n/2)+O(1)\), we have misdescribed the algorithm.

### 4.1. Arbitrary sizes

If \(n\) is not a power of 2, the two segments have sizes:

\[
\left\lfloor\frac n2\right\rfloor
\quad\text{and}\quad
\left\lceil\frac n2\right\rceil
\]

Then:

\[
T(n)=
T\left(\left\lfloor\frac n2\right\rfloor\right)
+T\left(\left\lceil\frac n2\right\rceil\right)
+cn
\]

with \(T(0)\) or \(T(1)\) as the base case depending on how an empty segment is defined. Rounding does not change the asymptotic order: the tree depth remains \(O(\log n)\), and the total merge work at each level remains \(O(n)\).

## 5. Solving the recurrence with a recursion tree

For \(n=2^k\), we have:

\[
T(n)=2T(n/2)+cn
\]

At the root level, one problem of size \(n\) has merge cost \(cn\).

At the next level, there are two problems of size \(n/2\). Each problem takes \(c(n/2)\) for merging, so the total cost of the level is:

\[
2\cdot c\frac n2=cn
\]

At the second level, there are four problems of size \(n/4\), with total cost:

\[
4\cdot c\frac n4=cn
\]

Similarly, at every non-leaf level, the total size of the segments is \(n\), so the total merge cost at that level is \(\Theta(n)\).

The number of halvings to reach segments of size 1 is:

\[
\log_2 n
\]

Therefore, the total cost across the merge levels is:

\[
\Theta(n)\cdot\log_2 n
=\Theta(n\log n)
\]

At the leaf level there are \(n\) segments of size 1. The total base-case cost is \(\Theta(n)\), which is of lower order than \(n\log n\). Hence:

\[
\boxed{T(n)=\Theta(n\log n)}
\]

### 5.1. Computing the exact solution in a simple model

If we use the recurrence:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d
\]

and \(n=2^k\), expanding across levels gives:

\[
T(n)=cn\log_2 n+dn
\]

The term \(cn\log_2n\) is the total merge cost; \(dn\) is the total cost at the \(n\) leaves. Dropping the constants and taking the growth order:

\[
T(n)=\Theta(n\log n)
\]

## 6. Solving with the Master theorem

The Master theorem considers the recurrence:

\[
T(n)=aT(n/b)+f(n)
\]

For Merge Sort:

\[
a=2,\qquad b=2,\qquad f(n)=\Theta(n)
\]

We compute:

\[
n^{\log_b a}=n^{\log_2 2}=n
\]

Since \(f(n)=\Theta(n^{\log_b a})\), this is the balanced case of the Master theorem. Result:

\[
T(n)=\Theta(n\log n)
\]

The Master theorem gives the result quickly, whereas the recursion tree helps clarify the origin of each component: each merge level takes linear time, and the number of levels is logarithmic.

## 7. Best-case, average-case, and worst-case time

With standard Merge Sort always splitting into two halves and performing the full merge, the subproblem sizes do not depend on the initial ordering of the data. Each level processes a total of \(n\) elements and there are \(\Theta(\log n)\) levels.

Therefore:

| Case | Time |
|---|---|
| Best | \(\Theta(n\log n)\) |
| Average | \(\Theta(n\log n)\) |
| Worst | \(\Theta(n\log n)\) |

This conclusion applies to the standard implementation that does not skip the merge step when two segments are already ordered consecutively. A variant that checks the boundary before merging can avoid some merges on nearly or fully sorted data; in that case, the best case must be re-analyzed according to the specific pseudocode.

## 8. What components make up auxiliary space?

When analyzing space, we must separate:

1. **Input:** the original array of \(n\) elements. Many analyses do not count this toward auxiliary space.
2. **Merge buffer:** a temporary array for writing the result when combining two halves.
3. **Recursion stack:** call frames waiting on child calls.
4. **Local variables:** indices such as lo, mid, hi, i, j, k.

With an implementation using a single buffer temp of size \(n\):

\[
M_{\text{buffer}}(n)=\Theta(n)
\]

Each recursion frame holds a constant number of variables and control information, so the cost of one frame is \(O(1)\). The recursion depth is \(O(\log n)\), hence:

\[
M_{\text{stack}}(n)=O(\log n)
\]

Total auxiliary space:

\[
M_{\text{aux}}(n)
=M_{\text{buffer}}(n)+M_{\text{stack}}(n)
=\Theta(n)+O(\log n)
=\boxed{\Theta(n)}
\]

The buffer dominates total auxiliary space.

## 9. Why is the stack only logarithmic?

Each call splits the current segment into two segments of roughly half the size. The recursion depth h(n) satisfies:

\[
h(n)=h(\lceil n/2\rceil)+1
\]

with \(h(1)=0\). After \(k\) splits, the segment size does not exceed roughly \(n/2^k\). To reach size 1, we need:

\[
\frac{n}{2^k}\leq1
\quad\Longrightarrow\quad
k\geq\log_2n
\]

Therefore:

\[
h(n)=\Theta(\log n)
\]

Each call frame only holds a constant number of variables and indices, so the stack is \(O(\log n)\).

The two child calls are executed sequentially in the pseudocode. While the left call is running, the parent frame remains live; after the left branch returns, the right branch is then called. All \(n\) calls are not active at the same time.

## 10. Merge buffer and memory lifetime

An efficient implementation allocates the buffer once at the start of the algorithm:

~~~text
MergeSortMain(A):
    temp = new array of length length(A)
    MergeSort(A, temp, 0, length(A))
~~~

All recursive calls reuse the same buffer for their own segment. Calls do not write to the same buffer concurrently in sequential execution; the parent call only merges after both child calls have completed.

This approach has the following characteristics:

- Allocates a single buffer of size \(n\): \(O(n)\) space.
- Avoids allocating a new temporary array on every merge.
- Each element is written and read in the buffer at different levels.
- The buffer persists throughout the run and is reused.

If a new buffer is allocated for each merge, the number of allocations grows with the number of nodes in the recursion tree, but the buffers do not necessarily coexist. In the standard call structure, a call only performs the merge step after its child calls have returned. If a child call's buffer is freed upon completion, peak memory can still be \(O(n)\), because the largest buffer is used at the root call.

Conversely, if the program retains all intermediate arrays of every node in the recursion tree, the total size of arrays kept across multiple levels can reach \(\Theta(n\log n)\). That is a different way of managing results from standard Merge Sort using a reusable buffer.

## 11. Do we have to sum the space of every call?

No. Peak memory is the total size of memory regions live simultaneously at one point in time, not the sum of all memory ever allocated across the entire run.

With sequential recursive calls:

- The parent frame remains live while a child call runs.
- The child call's frame is freed when it returns.
- The second child call only starts after the first child call completes.
- The shared buffer remains in existence, but is not multiplied by the number of nodes in the recursion tree.

If each call creates a temporary region proportional in size to the current segment and keeps it during the child calls, the live regions along one recursion path have total size roughly:

\[
n+\frac n2+\frac n4+\cdots<2n
\]

This geometric sum is still \(O(n)\). However, the way allocations and references are held can increase the space constant and the number of allocations. An accurate analysis must be based on the lifetime of each region.

## 12. Space when using two separate subarrays

Another implementation creates new subarrays for the two halves and returns the merged array:

~~~text
MergeSortCopy(A):
    if length(A) <= 1:
        return A

    left = copy first half of A
    right = copy second half of A
    sortedLeft = MergeSortCopy(left)
    sortedRight = MergeSortCopy(right)
    return MergeIntoNewArray(sortedLeft, sortedRight)
~~~

This formulation is easy to express but creates many objects and copies data. When computing peak memory, we must track:

- Whether the parent subarray is still retained.
- Whether the left branch result must be kept while computing the right branch.
- Whether the right branch result still exists when creating the combined array.
- Whether old arrays are freed or unreferenced after combining.

If intermediate arrays are no longer referenced after combining, the total live size along an execution path can typically still be bounded by a geometric series \(n+n/2+n/4+\cdots=O(n)\), plus the result array during the combining phase. Still, the number of allocations and copies is larger than in the single-buffer implementation.

If all intermediate results are stored in a table or list for reuse, memory can grow according to the total size across all levels, namely \(\Theta(n\log n)\). Therefore, one must distinguish live memory from the total size of intentionally retained results.

## 13. Bottom-up Merge Sort

Merge Sort can also be implemented iteratively, without recursion. Starting with sorted segments of length 1, it then merges pairs of segments to form segments of lengths 2, 4, 8, ...

~~~text
BottomUpMergeSort(A):
    n = length(A)
    temp = new array of length n
    source = A
    destination = temp
    width = 1

    while width < n:
        start = 0
        while start < n:
            mid = min(start + width, n)
            end = min(start + 2 * width, n)
            MergeInto(source, destination, start, mid, end)
            start = start + 2 * width

        swap(source, destination)
        width = 2 * width

    if source is not A:
        copy source[0..n) to A
~~~

In each outer loop iteration, the total length of the merged segments does not exceed \(n\). The number of outer iterations is \(O(\log n)\), so the time is:

\[
T(n)=\Theta(n\log n)
\]

The iterative approach needs no recursion stack, so the control state uses only \(O(1)\) space. The MergeInto procedure reads from the source array and writes to the destination array; after each pass, the two roles are swapped. If it finishes in the auxiliary array, the result is copied back to the original array. The buffer still requires \(O(n)\) space:

\[
M_{\text{aux}}(n)=\Theta(n)
\]

In a practical implementation, one must ensure each pass writes the segments properly into the destination region and swaps the source/destination roles or copies back correctly. The pseudocode above emphasizes the structure of the merge passes; managing the two buffers must be consistent to avoid reading overwritten data.

## 14. Merge Sort on linked lists

Merge Sort can be applied to a linked list by finding the midpoint, splitting the list, and merging by changing node links.

When merging two sorted lists, we attach the next smaller node to the result list. If we do not create node copies and only change pointers, the merge step can use \(O(1)\) auxiliary space aside from pointer variables.

For the recursive version:

- Time remains \(\Theta(n\log n)\).
- The recursion stack is \(O(\log n)\) if the list is split evenly.
- Auxiliary space for merging can be \(O(1)\) if nodes are only relinked.

With the iterative bottom-up version, even the recursion stack can be eliminated, using only a constant number of control variables if the list splitting and merging operations are organized appropriately.

Therefore, the statement "Merge Sort always requires \(O(n)\) auxiliary space" is not true for every representation. The \(O(n)\) conclusion applies to the standard array implementation that needs a buffer; linked lists can merge by relinking nodes.

## 15. Stability and impact on cost

Standard Merge Sort can be a stable sorting algorithm: elements with equal keys preserve their relative order as in the input. In the pseudocode, the condition choosing the left element when two keys are equal preserves relative order:

~~~text
if left.key <= right.key:
    take left
else:
    take right
~~~

Because the left half contains elements that appeared earlier in the initial sequence, this rule preserves relative order. Stability does not change the time or space order of the standard implementation. However, it can affect application requirements, especially when sorting records by multiple keys or when the result of a previous sort needs to be preserved.

If the rule is changed to take the right element first on ties, the algorithm can lose stability even though it still has \(\Theta(n\log n)\) time.

## 16. Lower bound for comparison-based sorting

In the model of sorting using only key comparisons, there are \(n!\) distinct input orderings to distinguish. A correct algorithm must have enough leaf outcomes in its decision tree to determine the ordering of every permutation.

A binary decision tree of height \(h\) has at most \(2^h\) leaves. Since at least \(n!\) leaves are needed:

\[
2^h\geq n!
\]

which implies:

\[
h\geq\log_2(n!)=\Omega(n\log n)
\]

Therefore, every comparison-based sorting algorithm has a worst-case lower bound of \(\Omega(n\log n)\). Merge Sort achieves \(\Theta(n\log n)\), so it is asymptotically optimal in this model.

The lower bound does not apply directly to sorting algorithms not based solely on comparisons, such as counting sort or radix sort, which exploit specific key domains and data representations.

## 17. I/O cost and external sorting

If the entire array does not fit in RAM, block read/write cost can dominate running time. Merge Sort is well suited for external sorting because merge passes can sequentially read multiple sorted sequences.

A typical approach:

1. Read a chunk of data that fits in RAM.
2. Sort that chunk in memory and write it out as a sorted run.
3. Merge multiple runs by keeping one read buffer per run and one write buffer.
4. Repeat until a single run remains.

If each I/O block holds \(B\) elements and memory can hold \(M\) elements, the number of merge passes and the number of block reads/writes depend on the initial number of runs and the number of runs that can be merged simultaneously. In the I/O model, the goal is to reduce the number of block transfers between external storage and RAM, not just CPU comparisons.

A sequential scan of \(n\) elements requires \(\Theta(n/B)\) block I/Os. External sorting often has multiple sequential read/write passes, so the number of merge passes is an important quantity. This analysis complements the CPU time recurrence and RAM auxiliary space.

## 18. Parallelizing Merge Sort

The two recursive calls sort two independent halves and can run in parallel. If enough processors are available, the completion time of the two branches can approach the time of the larger branch rather than the sum of the two branches' times. However, the merge step still needs coordination and can become a sequential bottleneck or require a parallel merge algorithm.

When running both branches concurrently, peak memory can increase because:

- Both branches have active call stacks simultaneously.
- Both branches may share a buffer for different subsegments.
- The scheduler needs to store task states and work queues.
- The merge step may create additional buffers or partitions.

If the branches share a single buffer, one must ensure that the write index ranges do not overlap when running concurrently. One cannot directly reuse the space analysis of the sequential version without considering concurrency and memory ownership.

## 19. Summary of recurrence and space

For standard Merge Sort on an array:

| Component | Analysis | Bound |
|---|---|---|
| Two child calls | \(2T(n/2)\) | Two problems of size \(n/2\) |
| Merge | \(\Theta(n)\) | Each element is processed linearly |
| Number of levels | \(\log_2 n\) | Halving down to size 1 |
| Total time | \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) |
| Recursion stack | One deepest call path | \(O(\log n)\) |
| Buffer | One shared temporary array | \(O(n)\) |
| Total auxiliary space | \(O(n)+O(\log n)\) | \(\Theta(n)\) |

For Merge Sort on a linked list using node relinking, an element buffer may not be needed; auxiliary space is mainly the \(O(\log n)\) stack in the recursive version.

## 20. Common mistakes

- **Omitting the merge cost from the recurrence.** Each level must process a total of \(n\) elements, so there is a \(\Theta(n)\) term.
- **Assuming the number of calls equals concurrent memory.** The two branches are called sequentially in the standard version; the entire call tree is not on the stack at once.
- **Counting only the stack and forgetting the buffer.** The \(O(\log n)\) stack does not reflect the \(O(n)\) temporary array.
- **Summing every allocation instead of live memory.** One must examine the lifetime and deallocation time of the buffers.
- **Claiming every Merge Sort variant needs \(O(n)\) auxiliary space.** On a linked list, merging by relinking nodes can use \(O(1)\) merge space.
- **Asserting every merge has the same number of comparisons.** The number of comparisons varies with the data, even though standard pseudocode still has linear overall cost per level.
- **Ignoring rounding when \(n\) is odd.** The two subproblems have floor and ceiling sizes; the asymptotic result remains unchanged.
- **Confusing input space with auxiliary space.** The original array is usually not counted toward auxiliary space.
- **Ignoring allocation and copy overhead.** Many subarrays can increase the memory constant factor and actual running time.
- **Applying sequential analysis to the parallel version.** Multiple concurrently active branches can increase peak memory.

## 21. Practice exercises

**Exercise 1.** For \(n=16\), how many merge levels does standard Merge Sort have before reaching single-element segments? What is the order of the total merge cost at each level?

**Answer hint:** There are \(\log_2 16=4\) merge levels: segments of sizes 16, 8, 4, and 2. At each level, the total length of the merged segments is 16, so the cost per level is \(\Theta(16)\). The total time is \(\Theta(16\log_2 16)\).

**Exercise 2.** Solve the recurrence:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d
\]

where \(n\) is a power of 2.

**Answer hint:** The recursion tree has \(\log_2 n\) merge levels, each costing \(cn\), and \(n\) leaves with total cost \(dn\). Therefore:

\[
T(n)=cn\log_2n+dn=\Theta(n\log n)
\]

**Exercise 3.** An implementation uses one temporary array of size \(n\) and halving recursion. If each call frame only holds \(O(1)\) variables, what is the auxiliary space?

**Answer hint:** The stack has depth \(O(\log n)\), and the buffer is \(O(n)\). The total is \(O(n+\log n)=\Theta(n)\).

**Exercise 4.** Why can a merge perform multiple operations in one step, yet the total cost of a merge pass remains linear?

**Answer hint:** Each element is read and written only a constant number of times; the indices advance monotonically and do not revisit already processed elements. The total number of operations across both segments is therefore bounded by a constant times \(a+b\), so it is \(\Theta(a+b)\).

## Conclusion

Merge Sort divides a problem into two halves and merges the two results in linear time. The recurrence \(T(n)=2T(n/2)+\Theta(n)\) has solution \(\Theta(n\log n)\), and the recursion tree shows each level contributes linear total work. On arrays, the recursion stack needs \(O(\log n)\) but the merge buffer needs \(O(n)\), so total auxiliary space is \(\Theta(n)\). One must analyze according to the actual implementation: shared buffer, newly allocated subarrays, node relinking in linked lists, and parallel execution have different memory lifetimes. When data exceeds RAM, sequential merge passes must also be evaluated by the number of block I/Os.