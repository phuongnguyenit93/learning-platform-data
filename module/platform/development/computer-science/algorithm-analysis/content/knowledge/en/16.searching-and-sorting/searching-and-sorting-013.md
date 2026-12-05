# Quickselect: recursing only into the branch containing the target rank

*Chapter: Searching and Sorting*

Many problems do not require sorting the entire data. We may only need the \(k\)-th smallest element, the \(k\)-th largest element, the median, or a percentile. Sorting the entire array and taking the element at the target position solves the problem, but often does more work than necessary.

**Quickselect** uses a partitioning operation similar to Quicksort. After choosing a pivot and partitioning the array, we know what rank the pivot stands at in ascending order. If the pivot has the exact target rank, the algorithm terminates. If not, we only continue on the one side that can contain that rank. The remaining side is excluded from the search.

With a random pivot, Quickselect has expected time \(O(n)\), while the worst case remains \(O(n^2)\). What differentiates it from Quicksort is that Quickselect only recurses or iterates on **one branch containing the target rank**, instead of processing both branches.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. Quickselect is a classic example of using input structure and output requirements to avoid sorting unnecessary parts of the data.

## 1. The rank-based element selection problem

Given an array of \(n\) comparable elements. The selection problem asks to find the element at rank \(k\) in ascending order.

We need to distinguish two conventions:

- **1-based rank:** the 1st smallest element has rank \(1\), the \(n\)-th smallest element has rank \(n\).
- **0-based index:** the smallest element is at index \(0\), the largest element is at index \(n-1\) after sorting.

In this lesson, the formulas and Python code use index \(k\) under the 0-based convention, meaning:

\[
0\le k<n.
\]

If the problem asks for the \(r\)-th smallest element in 1-based rank, we pass \(k=r-1\).

Example:

\[
A=[9,2,7,4,5].
\]

When sorted, we get:

\[
[2,4,5,7,9].
\]

The third smallest element is 5, corresponding to index 2 under the 0-based convention.

## 2. Why is full sorting unnecessary?

A general comparison-based sorting algorithm typically requires \(O(n\log n)\) time in the best or typical average case, and comparison-based sorting algorithms have a lower bound of \(\Omega(n\log n)\) for outputting the full order.

However, if we only need a single rank, we do not need to know the exact order among all elements on the same side of the answer. We only need to determine:

- Those elements definitely smaller than the target element.
- The element or group of elements containing the target rank.
- Those elements definitely larger than the target element.

Quickselect produces this partition information step by step. Each step eliminates one side from the search range and continues only on the remaining side.

For example, if after partitioning a pivot has 40 elements smaller than it, then the pivot is at 1-based rank 41 when keys are distinct. If we need rank 10, only the left side can possibly contain the answer. There is no need to sort the 59 elements on the right side.

## 3. Partitioning around a pivot

Choose an element as the **pivot**. Partitioning rearranges the elements so that:

- Elements smaller than the pivot lie on the left.
- The pivot or the region equal to the pivot lies in the middle.
- Elements larger than the pivot lie on the right.

Partitioning does not need to sort elements inside each region. It only needs to guarantee the relationship between the regions.

With distinct elements, a two-way partition can produce:

~~~text
        nhỏ hơn pivot | pivot | lớn hơn pivot
        --------------+-------+---------------
          A[lo .. q-1]   A[q]    A[q+1 .. hi]
~~~

Then, the number of elements on the left is \(q-lo\). If using a global 0-based index, the pivot at index \(q\) is the \((q+1)\)-th smallest element in the current array and also has the corresponding rank in the original array if the elements eliminated in previous steps are accounted for according to the partition invariant.

With duplicate elements, the region equal to the pivot needs to be handled more explicitly. The next section presents three-way partitioning to avoid useless iterations over equal values.

## 4. Quickselect keeps only the branch containing the target rank

After partitioning around the pivot, there are three possibilities:

1. The target rank lies in the pivot region: return the pivot value.
2. The target rank is smaller than the pivot region: continue only in the left region.
3. The target rank is larger than the pivot region: continue only in the right region.

This is the core decision of Quickselect. Quicksort must sort both the left and right regions; Quickselect only processes the region that can contain the answer.

If the pivot has exactly \(L\) elements smaller than it and no other elements equal to it, the pivot has rank \(L+1\). For a 1-based rank \(r\):

- If \(r=L+1\), found.
- If \(r\le L\), search in the left region.
- If \(r>L+1\), search in the right region with the new rank \(r-(L+1)\).

Adjusting the rank on the right branch is very important. Elements in the left region and the pivot have been determined to be smaller than the answer, so they are no longer in the subproblem.

## 5. Three-way partitioning to handle duplicate elements

If the data has many duplicate values, a simple two-way partition may continue processing a large region containing elements equal to the pivot. We use three-way partitioning:

\[
A[lo\ldots lt-1]<p,
\]

\[
A[lt\ldots gt-1]=p,
\]

\[
A[gt\ldots hi-1]>p.
\]

Here \(p\) is the pivot, and the index range is written in half-open form \([lo,hi)\).

After partitioning:

- If \(k<lt\), the target rank lies in the region smaller than the pivot.
- If \(lt\le k<gt\), the element at rank \(k\) equals the pivot; return the pivot.
- If \(k\ge gt\), the target rank lies in the region larger than the pivot.

For the right branch, we can keep the global index \(k\) unchanged if we continue using the original array and the range \([lo,hi)\). If switching to a new subarray, we must subtract the number of elements in the smaller region and the region equal to the pivot.

Three-way partitioning is especially useful when there are many identical elements, such as data with a small value domain or many records sharing the same key.

## 6. Three-way partitioning algorithm

We maintain three indices:

- \(lt\): the first position of the region equal to the pivot.
- \(i\): the current element to be classified.
- \(gt\): the starting position of the region larger than the pivot.

Initially:

\[
lt=i=lo,\qquad gt=hi.
\]

While \(i<gt\):

- If \(A[i]<p\), swap \(A[i]\) with \(A[lt]\), then increment both \(lt\) and \(i\).
- If \(A[i]>p\), decrement \(gt\), swap \(A[i]\) with \(A[gt]\), but do not increment \(i\), because the element just swapped into position \(i\) has not been inspected yet.
- If \(A[i]=p\), only increment \(i\).

Pseudocode:

~~~text
partition_three_way(A, lo, hi, pivot):
    lt = lo
    i = lo
    gt = hi

    while i < gt:
        if A[i] < pivot:
            swap(A[lt], A[i])
            lt = lt + 1
            i = i + 1
        else if A[i] > pivot:
            gt = gt - 1
            swap(A[i], A[gt])
        else:
            i = i + 1

    return (lt, gt)
~~~

### 6.1. Partitioning invariant

Throughout the loop, we maintain:

- \(A[lo\ldots lt-1]\) contains elements smaller than the pivot.
- \(A[lt\ldots i-1]\) contains elements equal to the pivot.
- \(A[i\ldots gt-1]\) is not yet classified.
- \(A[gt\ldots hi-1]\) contains elements larger than the pivot.

Each step shrinks the unclassified region by at least one element:

- The less-than branch increments \(i\).
- The equal branch increments \(i\).
- The greater-than branch decrements \(gt\).

Therefore, the loop terminates when \(i=gt\). Upon termination, the unclassified region is empty and the three regions have the desired properties.

Each element is inspected a constant number of times, so partitioning takes:

\[
T_{\mathrm{partition}}(m)=\Theta(m),
\]

where \(m=hi-lo\) is the size of the segment under consideration.

## 7. Iterative Quickselect implementation with a random pivot

The following Python code finds the \((k+1)\)-th smallest element, where \(k\) is a 0-based index. The function modifies the order of elements in the input list.

~~~python
import random

def quickselect(a, k):
    if not 0 <= k < len(a):
        raise IndexError("k nằm ngoài phạm vi")

    lo, hi = 0, len(a)

    while True:
        pivot = a[random.randrange(lo, hi)]
        lt = lo
        i = lo
        gt = hi

        while i < gt:
            if a[i] < pivot:
                a[lt], a[i] = a[i], a[lt]
                lt += 1
                i += 1
            elif a[i] > pivot:
                gt -= 1
                a[i], a[gt] = a[gt], a[i]
            else:
                i += 1

        if k < lt:
            hi = lt
        elif k >= gt:
            lo = gt
        else:
            return pivot
~~~

In this implementation:

- The range under consideration is always \([lo,hi)\).
- \(k\) is the index in the original array, unchanged when narrowing the range.
- Three-way partitioning also handles duplicate keys.
- Each loop iteration keeps only either the left or the right region.
- If \(k\) lies in the region equal to the pivot, the target value has been determined.

Because it uses a loop, the implementation does not create a recursion stack. Besides the input array, it only requires a few index variables and the pivot, so the auxiliary memory is \(O(1)\).

## 8. Quickselect execution example

Consider:

\[
A=[9,2,7,4,5,2,8],\qquad k=3.
\]

We need the fourth smallest element in ascending order. The sorted array would be:

\[
[2,2,4,5,7,8,9],
\]

so the answer is 5.

Suppose the first chosen pivot is 7. After three-way partitioning:

- The region smaller than 7 contains \([2,4,5,2]\), with 4 elements.
- The region equal to 7 contains \([7]\).
- The region larger than 7 contains \([9,8]\).

The smaller region occupies indices 0 to 3. Since \(k=3\), the target rank still lies in this region. We eliminate the equal region and the larger region from the search range.

In the remaining segment, suppose the next pivot is 4. Partitioning yields the smaller region \([2,2]\), the equal region \([4]\), and the larger region \([5]\). Index \(k=3\) lies in the larger region, so the answer belongs to the region containing 5. The segment under consideration now has only one element left, and Quickselect returns 5.

The elements in the smaller or larger regions do not need to be completely sorted yet. The algorithm only produces enough information to determine the region containing the target rank.

## 9. Proof of correctness of Quickselect

We consider the implementation using three-way partitioning and global index \(k\).

**Invariant before each outer loop iteration:** the element of rank \(k\) in the entire array lies in the current segment \(A[lo\ldots hi-1]\). Every element eliminated on the left is smaller than every element in the remaining segment; every element eliminated on the right is larger than every element in the remaining segment, according to the partition relationships established in previous iterations.

### 9.1. Initialization

Initially \(lo=0\), \(hi=n\), so the current segment contains the entire array. The element with order index \(k\) certainly lies in that segment. The invariant holds.

### 9.2. Maintenance

Partition the current segment into three regions:

\[
L=\{x:x<p\},\quad E=\{x:x=p\},\quad G=\{x:x>p\}.
\]

Let \(lt\) and \(gt\) be the two boundaries of the equal region.

- If \(k<lt\), there are at least \(lt-lo\) elements smaller than the pivot. Rank \(k\) must lie in the left region; eliminating the other two regions cannot eliminate the answer.
- If \(lt\le k<gt\), there are exactly \(lt-lo\) elements smaller than the pivot and the equal region occupies ranks from \(lt\) to \(gt-1\). Therefore, the element at rank \(k\) equals the pivot.
- If \(k\ge gt\), all elements in the left region and the equal region are no larger than the pivot and total \(gt-lo\) elements. Rank \(k\) must lie in the right region.

In the two cases where the answer has not yet been found, the algorithm updates \([lo,hi)\) to the exact region containing rank \(k\). The invariant is maintained.

### 9.3. Termination

In each partition, if not yet returned, the segment under consideration decreases in size by at least one element because the pivot appears in the segment and the entire region equal to the pivot is eliminated. The size is a non-negative integer, so the algorithm eventually stops.

When \(k\) lies in the region equal to the pivot, the returned value equals the element at the target rank. Therefore, Quickselect is correct.

## 10. Time recurrence of Quickselect

Suppose the current segment has \(m\) elements. One partition takes \(\Theta(m)\). After partitioning, the algorithm only continues on one side of size \(m'\):

\[
T(m)=T(m')+\Theta(m).
\]

Unlike Quicksort:

\[
T_{\mathrm{quickselect}}(m)
\]

has only one subcall, whereas Quicksort has two subcalls that must be summed.

If the pivot splits the segment near the middle, the kept side has size not exceeding roughly \(m/2\), leading to:

\[
T(m)=T(m/2)+\Theta(m)=\Theta(m).
\]

If the pivot is always at one end and the kept side has \(m-1\) elements:

\[
T(m)=T(m-1)+\Theta(m)=\Theta(m^2).
\]

Therefore, the quality of the pivot directly affects the number of remaining elements after each partition.

## 11. Best case

The best case occurs when the pivot is at the exact target rank right in the first partition. The algorithm only needs to scan the current segment to partition and then return:

\[
T_{\mathrm{best}}(n)=\Theta(n).
\]

Even in this case, the algorithm still has to inspect the elements to determine their relation to the pivot. Therefore, the time cannot be \(O(1)\) for the general selection problem on inputs without prior order information.

If the pivot is not at the exact rank but splits the array evenly, the number of remaining elements decreases by a fixed ratio. The total cost is also linear:

\[
n+\frac n2+\frac n4+\cdots=O(n).
\]

## 12. Worst case

Suppose the elements are distinct and the pivot each time is the smallest or largest element of the current segment, while the target rank lies on the remaining side. Then each step eliminates only one element.

Recurrence:

\[
T(n)=T(n-1)+cn
\]

with \(c>0\). Expanding:

\[
\begin{aligned}
T(n)
&=cn+c(n-1)+c(n-2)+\cdots+c\\
&=c\sum_{i=1}^{n}i\\
&=\Theta(n^2).
\end{aligned}
\]

Therefore:

\[
\boxed{T_{\mathrm{worst}}(n)=\Theta(n^2).}
\]

A pivot fixed at the beginning or end of the array can encounter this case on already ordered data. Choosing a random pivot reduces the risk of encountering a sequence of bad choices, but does not eliminate the worst-case bound over all random outcomes.

## 13. Random pivot and linear expected time

Randomized Quickselect picks an index uniformly in the current segment and uses the element there as the pivot. For any fixed input, the rank of the chosen pivot is uniform over the positions of the current segment.

We can prove linear expected time by dividing the partitions into phases.

Let the current segment have \(m\) elements. A pivot is considered **good** if its rank lies in the middle range, for instance from roughly \(m/4\) to \(3m/4\). Then, regardless of which side the target rank lies on, the kept branch has at most roughly \(3m/4\) elements.

With a uniformly chosen pivot, the probability of choosing a rank in this middle half is bounded below by a positive constant, approximately \(1/2\) when \(m\) is sufficiently large. Differences due to rounding only affect a few small sizes and can be handled as base cases.

### 13.1. Cost to get a good pivot

Before encountering a good pivot, there may be several bad pivots. However, each partition on a segment of size at most \(m\) takes at most \(cm\) for some constant \(c\).

If the probability of success per trial is bounded below by \(p_0>0\), the expected number of trials before encountering a good pivot does not exceed a constant:

\[
\mathbb E[\text{number of trials}]\le\frac1{p_0}=O(1).
\]

Therefore, the expected cost within one phase, up to the first good pivot, is \(O(m)\).

### 13.2. Summing across phases

After a good pivot, the remaining problem size does not exceed roughly \(3m/4\). The next phase therefore has expected cost \(O(3m/4)\), the phase after that is \(O((3/4)^2m)\), and so on.

The total expectation is bounded by:

\[
\begin{aligned}
\mathbb E[T(n)]
&\le cn+c\frac{3n}{4}
+c\left(\frac34\right)^2n+\cdots\\
&=cn\sum_{j=0}^{\infty}\left(\frac34\right)^j\\
&=4cn\\
&=O(n).
\end{aligned}
\]

On the other hand, the general selection problem needs to read/inspect a linear number of elements in the comparison model, so it has a lower bound of \(\Omega(n)\). Therefore:

\[
\boxed{\mathbb E[T(n)]=\Theta(n).}
\]

The expectation here is taken over the random pivot choices, for an arbitrary fixed input. This is an expected guarantee, not a guarantee that every run is linear.

## 14. Distinguishing expected and worst-case bounds

For randomized Quickselect:

| Measure | Time |
|---|---:|
| Best | \(\Theta(n)\) |
| Expected over random pivot | \(\Theta(n)\) |
| Worst on a sequence of pivots | \(\Theta(n^2)\) |

One should not simply write “Quickselect always runs in \(O(n)\)” without stating that this is an expected bound. A sequence of consecutively extreme pivots can still cause the algorithm to reduce the size very slowly.

If linear time must be guaranteed in the worst case, one can use a deterministic pivot selection algorithm such as median-of-medians, at the trade-off of more complex implementation and typically larger time constants.

## 15. Median-of-medians: a guaranteed pivot

Median-of-medians is a deterministic pivot selection method that guarantees each partition eliminates a sufficiently large fraction of the current segment.

Basic idea:

1. Divide the \(n\) elements into small groups, typically 5 elements per group.
2. Sort each group and take the median of each group.
3. Recursively find the median of the set of medians; that is the pivot.
4. Partition the entire segment around the pivot.
5. Recurse only on the side containing the target rank.

Sorting each group of 5 elements has constant cost per group, so the total cost of this step is \(O(n)\).

### 15.1. Why is the pivot close enough to the median?

Let \(g\approx n/5\) be the number of groups. The pivot is the median of the group medians. Roughly half of the group medians are no smaller than the pivot and half are no larger than the pivot.

In each 5-element group whose median is no smaller than the pivot, at least 3 elements of the group are no smaller than the pivot. Similarly, in each group whose median is no larger than the pivot, at least 3 elements are no larger than the pivot.

Therefore, ignoring a few odd groups and incomplete groups of fewer than 5 elements, there are at least roughly \(3n/10-O(1)\) elements on each side under the no-smaller-than or no-larger-than relation with the pivot.

After three-way partitioning, the side that may need to continue has size not exceeding:

\[
\frac{7n}{10}+O(1).
\]

### 15.2. Time recurrence

To find the pivot, we recurse on roughly \(n/5\) medians. After linear partitioning, we recurse further on one side of size at most roughly \(7n/10\):

\[
T(n)\le T(n/5)+T(7n/10+O(1))+cn.
\]

The two main recursive sizes add up to:

\[
\frac n5+\frac{7n}{10}=\frac{9n}{10}<n.
\]

Because the sum of the sizes of the two subproblems is smaller than \(n\) by a fixed ratio, the linear term \(cn\) is enough to dominate the sum across levels. It can be proven by substitution that:

\[
\boxed{T(n)=O(n).}
\]

Combined with the \(\Omega(n)\) lower bound, median-of-medians solves selection in:

\[
\boxed{T(n)=\Theta(n)\text{ in the worst case}.}
\]

The hidden constants of this method are typically larger than randomized Quickselect, so in practice randomized Quickselect is usually faster on typical data.

## 16. Comparing pivot selection strategies

| Strategy | Advantages | Limitations and guarantees |
|---|---|---|
| First/last element | Simple, minimal pivot-selection overhead | Can degenerate into \(\Theta(n^2)\) on adversely structured inputs |
| Middle element by index | Easy to implement | Does not guarantee the pivot is near the median by value |
| Median-of-three | Often avoids some simple bad cases | Does not guarantee worst-case linear time |
| Uniformly random | Expected \(\Theta(n)\), little dependence on input order | Worst-case is still \(\Theta(n^2)\) |
| Median-of-medians | Worst-case \(\Theta(n)\) | Complex implementation, typically high constants |

Median-of-three chooses the median of three sampled elements, such as first, middle, and last. This is a useful heuristic but does not replace a proof of a worst-case bound.

## 17. Memory analysis

Quickselect partitions in place on the array, so the partitioning step itself only needs a few temporary variables:

\[
S_{\mathrm{partition}}=O(1).
\]

If using the iterative version as in the code above, there is no recursion stack:

\[
S_{\mathrm{aux}}=O(1).
\]

If implemented recursively, each call only continues on one branch. The depth depends on pivot quality:

- With relatively balanced splits, the depth is typically \(O(\log n)\).
- The worst case can be \(O(n)\).

If the function makes a copy of the array to preserve the input data, an additional \(O(n)\) memory is needed. The \(O(1)\) bound only refers to the auxiliary memory of the in-place partitioning algorithm, excluding copies created by the API.

## 18. How do Quickselect and Quicksort differ?

The two algorithms use the same partitioning idea, but have different goals:

| Characteristic | Quickselect | Quicksort |
|---|---|---|
| Goal | Find one rank | Sort everything |
| After partition | Choose one region to continue | Process both regions |
| Number of recursive branches | One branch | Two branches (in standard implementations) |
| Expected time | \(\Theta(n)\) with a random pivot | \(\Theta(n\log n)\) with a suitable pivot |
| Classical worst-case | \(\Theta(n^2)\) | \(\Theta(n^2)\) |
| Output | One element at the right rank; both sides are only partitioned | Entire array is ordered |

After Quickselect, one must not assume the left region is sorted or the right region is sorted. We only know that every element in the left region is no larger than elements in the equal region and the right region, according to the partition relation.

## 19. Handling duplicate keys and rank in a multiset

If the array has duplicate values, rank is counted on a **multiset**: each occurrence of a value occupies a position in the sorted order.

Example:

\[
A=[4,2,4,1,4,3].
\]

The ascending order is:

\[
[1,2,3,4,4,4].
\]

Ranks 4, 5, and 6 all have value 4. Three-way partitioning groups all values equal to the pivot into one region, so if \(k\) lies in that region, Quickselect returns immediately without needing to select a specific copy.

If only two-way partitioning without explicit equal-pivot handling is used, data with many duplicate keys can cause the algorithm to keep iterating on a very large region. Three-way partitioning helps eliminate the entire equal-pivot block in one pass.

## 20. Selecting the k-th largest element

To find the \(r\)-th largest element in 1-based rank, one can:

- Sort in descending order and take position \(r-1\).
- Use Quickselect in ascending order with index:

\[
k=n-r.
\]

For example, the 1st largest element is the \(n\)-th smallest element, which has index \(n-1\) in ascending order. The \(r\)-th largest element corresponds to index \(n-r\).

When the data has duplicate elements, the rank rule still counts each occurrence. If the problem wants the \(r\)-th distinct value, that is a different problem and requires deduplicating or clearly defining distinct ordering.

## 21. Applications of Quickselect

Quickselect is useful when only one order statistic is needed:

- **Median:** for odd \(n\), choose \(k=\lfloor n/2\rfloor\); for even \(n\), one can select the two middle ranks and combine them according to the median definition.
- **Percentile:** select the element at the rank corresponding to the desired ratio.
- **Top-k:** find the threshold of the \(k\)-th largest element, then take the elements belonging to the appropriate side.
- **Data cutoff thresholds:** find quantile values to split data into groups.
- **Robust statistics:** the median is usually less sensitive to outliers than the arithmetic mean.

If the entire top-k needs to be output in order, after Quickselect identifies the boundary we still need to sort the \(k\) selected elements, with an additional cost typically of \(O(k\log k)\). If only an unordered top-k set is needed, the extra sorting step may not be necessary.

## 22. Lower bound of the selection problem

In the comparison model, finding the smallest element requires at least \(n-1\) comparisons in the worst case: every element other than the smallest must be proven to lose to at least one opponent.

The general selection problem also has a linear lower bound \(\Omega(n)\) in the comparison model. The intuition is that the algorithm must gather enough information from a linear fraction of the input to rule out the possibility that an uninspected element changes the target rank.

Since randomized Quickselect has expected time \(O(n)\), it achieves the optimal growth rate in expectation:

\[
\mathbb E[T(n)]=\Theta(n).
\]

Median-of-medians also achieves the linear bound in the worst case. No general selection algorithm can have \(o(n)\) time in the comparison model for all inputs.

## 23. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Calling Quickselect a sorting algorithm | Both sides after partitioning are not sorted | State clearly that the algorithm only finds one rank |
| Recursing on both sides | Turns Quickselect into nearly Quicksort's amount of work | Keep only the branch containing the target rank |
| Forgetting to adjust rank when creating a new subarray | The rank in the subarray differs from the global rank | Subtract the number of elements eliminated on the left |
| Confusing 0-based index with 1-based rank | Can return an element off by one position | Convert \(k=r-1\) or \(k=n-r\) explicitly |
| Not handling the region equal to the pivot | Many duplicate keys can make partitioning inefficient | Use three-way partitioning |
| Claiming Quickselect is always \(O(n)\) | That is the expected bound with a random pivot, not worst-case | State expected and worst-case separately |
| Thinking median-of-three guarantees linear worst-case | It is only a pivot-selection heuristic | Use median-of-medians if a guarantee is needed |
| Assuming a random pivot makes every run linear | Sequences of bad pivot choices still exist | Distinguish expectation from individual runs |
| Ignoring input-copying cost | A copy requires \(O(n)\) memory | State clearly whether the API modifies in place or makes a copy |

## 24. Self-check exercises

### Exercise 1

Given the array \([8,3,6,1,5]\). What is the third smallest element in 1-based rank?

**Answer:** The ascending order is \([1,3,5,6,8]\), so the third smallest element is 5.

### Exercise 2

A three-way partition returns \(lt=4\), \(gt=7\). With target index \(k=5\), what does Quickselect do?

**Answer:** Because \(4\le5<7\), \(k\) lies in the region equal to the pivot. Return the pivot immediately.

### Exercise 3

With the same partition result \(lt=4\), \(gt=7\), if \(k=2\), which region is kept?

**Answer:** Keep the left region and set \(hi=lt=4\).

### Exercise 4

If \(k=8\) and \(gt=7\), which region is kept in the implementation using a global index?

**Answer:** Keep the right region and set \(lo=gt=7\); the index \(k\) stays unchanged.

### Exercise 5

If the pivot is always the smallest element and the target rank is the largest element, what form does the time recurrence take?

**Answer:** \(T(n)=T(n-1)+\Theta(n)\), so the time is \(\Theta(n^2)\).

### Exercise 6

Why does randomized Quickselect have expected time \(O(n)\) even though the worst case is \(O(n^2)\)?

**Answer:** With constant probability, the pivot lies in the middle region and shrinks the kept branch by a fixed ratio. The expected number of trials to encounter a good pivot is constant; the total cost across phases forms a geometric series \(O(n)\).

### Exercise 7

Median-of-medians divides into groups of 5 and chooses the median of the medians. Why does the recurrence have two main sizes \(n/5\) and \(7n/10\)?

**Answer:** It needs to recurse on roughly \(n/5\) group medians to choose the pivot; the pivot is guaranteed to eliminate roughly \(3n/10-O(1)\) elements on each side, so the remaining selection branch has size at most \(7n/10+O(1)\).

## 25. Conclusion

Quickselect solves the problem of finding the element at rank \(k\) by partitioning around a pivot and then continuing only on the side that can contain the target rank. With three-way partitioning, the algorithm correctly handles cases with many duplicate keys and can terminate immediately when the target rank lies in the region equal to the pivot.

Each partition takes linear time in the size of the current segment. A random pivot gives expected time \(\Theta(n)\), but a bad sequence of pivots can still lead to \(\Theta(n^2)\). If linear time must be guaranteed in the worst case, median-of-medians chooses a pivot with proven quality and achieves \(\Theta(n)\). Always distinguish rank from index, keep only one branch, handle the equal-to-pivot region, and state clearly what type of time guarantee is being used.
