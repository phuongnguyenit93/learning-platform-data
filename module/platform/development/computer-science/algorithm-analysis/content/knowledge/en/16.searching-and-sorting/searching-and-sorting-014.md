# Median-of-medians selection and unequal split recurrence

The selection problem asks to find an element of a specified rank in a dataset, such as the \(k\)-th smallest element, the median, or the \(k\)-th largest element. It is not necessary to sort the entire dataset to answer this question. The **median-of-medians** algorithm chooses a pivot by taking the median of small groups and then choosing the median of those medians. This pivot-selection method provides a guarantee on the number of elements eliminated after each partition, giving the algorithm linear time in the worst case.

A notable point is that the algorithm's recurrence has two subproblems of different sizes: one subproblem selects the median among the set of medians, and another subproblem continues selection in one side of the partitioned array. Because the sizes of the two subproblems are not equal, the basic form of the Master Theorem cannot be applied mechanically. We need to use the pivot's size bound and solve the unequal split recurrence by substitution or a more general theorem.

This lesson belongs to the **Searching and Sorting** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on deterministic selection, the guarantee of groups of five, unbalanced recurrences, the proof of \(\Theta(n)\) worst-case time, and the difference between median-of-medians and randomized Quickselect.

## 1. The selection problem

Given an array of \(n\) elements and an integer \(k\), with \(1\leq k\leq n\). We need to find the element at the \(k\)-th position if the array were sorted in non-decreasing order.

The target element is called the **\(k\)-th smallest element**. Some special cases:

- \(k=1\): the smallest element.
- \(k=n\): the largest element.
- \(k=\lceil n/2\rceil\): a common convention for the lower median.
- For even \(n\), the median may be defined as the lower median, upper median, or the average of the two middle elements; a selection algorithm returns an element by rank, so the convention must be stated clearly.

Example:

~~~text
A = [12, 4, 7, 3, 18, 9, 2]
~~~

After sorting:

~~~text
[2, 3, 4, 7, 9, 12, 18]
~~~

The 4th smallest element is \(7\). A selection algorithm only needs to find the element of that rank; it is not required to sort the remaining elements into full order.

## 2. Solution approaches and costs

A direct approach is to sort the entire array and take the element at position \(k\). With an efficient comparison-based sorting algorithm:

\[
T_{\mathrm{sort}}(n)=O(n\log n).
\]

Selection can do better because only a single rank needs to be determined:

- Finding min or max via linear scan: \(\Theta(n)\).
- Quickselect with a random pivot: expected \(\Theta(n)\), but worst-case \(\Theta(n^2)\).
- Median-of-medians: \(\Theta(n)\) in the worst case.

The goal of median-of-medians is to construct a sufficiently good pivot under a mathematical guarantee, independent of whether the input data is favorable or not. In return, the pivot-selection operation is more complex and the time constant is typically larger than randomized Quickselect.

## 3. Idea of partitioning around a pivot

Suppose a pivot \(p\) has been chosen. We partition the array into three regions:

- \(L\): elements smaller than \(p\).
- \(E\): elements equal to \(p\).
- \(G\): elements larger than \(p\).

Denote their sizes respectively as \(|L|\), \(|E|\), \(|G|\). We have:

\[
|L|+|E|+|G|=n.
\]

The rank of the pivot lies in the interval:

\[
[|L|+1,\ |L|+|E|]
\]

under 1-based rank numbering.

Therefore:

1. If \(k\leq |L|\), the \(k\)-th smallest element lies in \(L\).
2. If \(|L|<k\leq |L|+|E|\), the answer equals \(p\).
3. If \(k>|L|+|E|\), the answer lies in \(G\), with new rank \(k-|L|-|E|\).

Three-way partitioning handles duplicate keys cleanly and avoids having the algorithm recurse into a region consisting of many elements equal to the pivot.

## 4. Why is random pivot selection not enough for the worst-case bound?

Quickselect typically picks an element as pivot, partitions the array, and recurses only into the side containing the target rank. If the pivot splits the array relatively evenly, the problem shrinks quickly. However, if the pivot is repeatedly the smallest or largest element, the recursive part's size may shrink by only one element.

Then, the worst-case recurrence has the form:

\[
T(n)=T(n-1)+cn,
\]

where \(cn\) is the partitioning cost. Expanding:

\[
T(n)=c(n+(n-1)+\cdots+1)=\Theta(n^2).
\]

Choosing a random pivot makes the worst case low-probability and gives linear expected time, but does not eliminate the worst-case possibility. Median-of-medians builds a pivot from the data itself to guarantee that each partition eliminates a sufficiently large portion.

## 5. Building median-of-medians using groups of five

The algorithm divides the array into groups of at most five elements. For each group:

1. Sort the small group; since there are at most five elements, the cost is constant.
2. Take the middle element of the group as the group median.
3. Collect the group medians into an array \(M\).
4. Select the median of \(M\) using the selection algorithm itself.
5. Use that median as the pivot to partition the original array.

For a full group of five elements:

~~~text
[a1, a2, a3, a4, a5]  ->  sắp xếp  ->  [b1, b2, b3, b4, b5]
                                      trung vị = b3
~~~

In each full group:

- There are at least three elements no larger than the group median.
- There are at least three elements no smaller than the group median.

It is this three-element property on each side that creates the guarantee for the final pivot.

The last group may have fewer than five elements. We still sort that group and take the middle element according to a fixed convention. Because at most four elements belong to the incomplete group, the effect of this group is absorbed into the constant in the bound.

## 6. Pseudocode of median-of-medians

We use 1-based rank \(k\). The partition function returns two boundaries \(lt\) and \(gt\), such that:

- Elements before \(lt\) are smaller than the pivot.
- Elements from \(lt\) to \(gt\) equal the pivot.
- Elements after \(gt\) are larger than the pivot.

Pseudocode:

~~~text
SELECT(A, k):
    n = length(A)

    if n <= 5:
        sort A
        return A[k - 1]

    M = empty list

    divide A into groups of at most 5
    for each group:
        sort group
        append its middle element to M

    pivot_rank = ceil(length(M) / 2)
    pivot = SELECT(M, pivot_rank)

    (lt, gt) = PARTITION-THREE-WAY(A, pivot)

    left_size = lt
    equal_size = gt - lt + 1

    if k <= left_size:
        return SELECT(A[0 .. lt - 1], k)

    if k <= left_size + equal_size:
        return pivot

    return SELECT(
        A[gt + 1 .. n - 1],
        k - left_size - equal_size
    )
~~~

In the pseudocode, \(A\) may be modified in place by the partitioning step. If the original array needs to be preserved, a copy must be made or a non-destructive partitioning method used; the memory and time cost of copying must be accounted for separately.

For very small arrays, we stop recursing and sort directly. The threshold 5 is illustrative; practical implementations may choose a different threshold to reduce function-call overhead.

## 7. Why use the median of medians?

Choosing the median of \(M\) means the pivot is placed in the middle of the group medians in order. Therefore, roughly half of the group medians are no larger than the pivot and half are no smaller than the pivot.

Consider the full groups whose medians are no smaller than the pivot. Each such group has at least three elements no smaller than the group median, so they are also no smaller than the pivot.

Similarly, each full group whose median is no larger than the pivot contributes at least three elements no larger than the pivot.

We do not need to know exactly where the elements are located in the original array. It suffices to know that there are enough elements on both sides to bound the size of the recursive region after partitioning.

## 8. Guarantee on the number of elements on both sides

Let:

\[
g=\left\lceil\frac n5\right\rceil
\]

be the number of groups. Choose the pivot to be a median of the \(g\) group medians. Ignoring a few boundary groups and the group containing the pivot, there are at least:

\[
\left\lfloor\frac g2\right\rfloor-2
\]

full groups on each side of the pivot in the ordering of group medians.

Each full group contributes at least three elements on the corresponding side. Therefore, both the number of elements no smaller than the pivot and the number of elements no larger than the pivot are at least:

\[
3\left(\left\lfloor\frac g2\right\rfloor-1\right).
\]

Since \(g=\lceil n/5\rceil\), this expression has the form:

\[
\frac{3n}{10}-O(1).
\]

In other words, there are at least roughly \(3n/10\) elements no smaller than the pivot and at least roughly \(3n/10\) elements no larger than the pivot, differing by a constant due to rounding, the incomplete group, and the group containing the pivot.

After three-way partitioning:

- The region smaller than the pivot has size not exceeding \(7n/10+O(1)\).
- The region larger than the pivot has size not exceeding \(7n/10+O(1)\).

If the target rank lies in one of the two strict regions, the algorithm recurses only into that region. If it lies in the region equal to the pivot, the algorithm terminates immediately.

This is the key guarantee: the size of the recursive problem after partitioning does not exceed roughly 70% of the original size, plus a constant.

## 9. Handling duplicate elements

If the data has many elements equal to the pivot, simple two-way partitioning (less than, and greater than or equal to) may leave one region containing very many elements equal to the pivot. The algorithm risks not shrinking the size enough.

Three-way partitioning solves the issue:

\[
A=L\cup E\cup G.
\]

If \(k\) lies within the rank interval of \(E\), we return the pivot. There is no need to recurse into the region equal to the pivot.

If \(k\) is smaller than the rank interval of \(E\), we only consider \(L\). Regions \(G\) and \(E\) have been eliminated. If \(k\) is larger than that interval, we only consider \(G\), while adjusting the rank.

When all elements are equal, \(L\) and \(G\) are empty, while \(E\) has size \(n\). The algorithm terminates after one partition instead of continuing to recurse.

## 10. Unequal split recurrence

One call to SELECT on \(n\) elements performs the following work:

1. Dividing into groups and sorting the small groups: total \(O(n)\).
2. Selecting the median of roughly \(n/5\) group medians: \(T(\lceil n/5\rceil)\).
3. Partitioning the array around the pivot: \(O(n)\).
4. Continuing selection in at most one side of size \(7n/10+O(1)\): at most \(T(7n/10+O(1))\).

Therefore, the worst-case recurrence has the form:

\[
\boxed{
T(n)\leq
T\left(\left\lceil\frac n5\right\rceil\right)
+T\left(\frac{7n}{10}+O(1)\right)
+cn
}
\]

where \(c>0\) is a constant.

The two recursive calls do not have the same size. One call processes the set of group medians, roughly \(n/5\); the remaining call processes one side of the partition, of size at most roughly \(7n/10\).

The sum of the two main size ratios is:

\[
\frac15+\frac7{10}=\frac9{10}<1.
\]

This is why the recurrence still has a linear solution despite having two recursive calls.

## 11. Why doesn't the basic Master Theorem apply directly?

The commonly encountered basic form of the Master Theorem is:

\[
T(n)=aT(n/b)+f(n),
\]

in which there are \(a\) subproblems of the same size \(n/b\). Median-of-medians has two subproblems with different contraction factors:

\[
T(n/5)+T(7n/10)+O(n).
\]

There does not exist a pair of constants \(a,b\) in the basic form to accurately describe both subproblem sizes as equal.

One can use the Akra-Bazzi theorem, a generalization that handles recurrences with multiple different subproblem sizes. However, for this recurrence, direct substitution suffices to prove the linear bound and makes the role of the sum of size ratios clear.

One should not arbitrarily assign \(a=2\), \(b=2\) and conclude via the Master Theorem. Doing so alters the problem structure and can yield an incorrect bound.

## 12. Solving the recurrence by substitution

Consider the simplified form:

\[
T(n)\leq T(n/5)+T(7n/10)+cn.
\]

We want to prove:

\[
T(n)=O(n).
\]

Suppose that for all sizes smaller than \(n\), we have the inductive hypothesis:

\[
T(m)\leq am
\]

for a sufficiently large constant \(a>0\).

Substituting into the recurrence:

\[
\begin{aligned}
T(n)
&\leq a\frac n5+a\frac{7n}{10}+cn\\
&=a\left(\frac15+\frac7{10}\right)n+cn\\
&=\frac9{10}an+cn.
\end{aligned}
\]

Choose \(a\) such that:

\[
\frac9{10}a+c\leq a.
\]

This is equivalent to:

\[
c\leq\frac a{10},
\]

so it suffices to choose \(a\geq10c\).

Then:

\[
T(n)\leq an.
\]

The inductive hypothesis is maintained, implying \(T(n)=O(n)\).

In the exact recurrence with rounding and a constant term:

\[
T(n)\leq T(\lceil n/5\rceil)
+T(7n/10+d)+cn
\]

where \(d\) is a constant. The additive \(O(1)\) parts are absorbed by choosing a sufficiently large base threshold and increasing the constant \(a\). The total coefficient \(0.9\) leaves a linear slack, so constant differences do not change the conclusion.

## 13. Lower bound for the tight result \(\Theta(n)\)

The substitution proof gives us the upper bound:

\[
T(n)=O(n).
\]

In the general selection model, the algorithm must inspect information from the input elements. If an element is completely uninspected, we could change its value to alter the target rank without changing any prior observations. Therefore, in the worst case at least a linear number of reads or comparisons is required to accurately determine the element by rank.

Thus there is a lower bound:

\[
T(n)=\Omega(n).
\]

Combining the two bounds:

\[
\boxed{T(n)=\Theta(n).}
\]

This is the worst-case time of median-of-medians in the comparison model with constant cost per operation on elements.

## 14. Recursion tree intuition

At each node of the recursion tree, the non-recursive work is \(O(s)\), where \(s\) is the problem size at the node. The two subproblems have a total size of roughly at most \(0.9s\).

If rounding terms are ignored at the asymptotic level, the total problem size at depth \(j\) is bounded by:

\[
n\left(\frac9{10}\right)^j.
\]

Therefore, the total work across levels has the form:

\[
cn+c(0.9n)+c(0.9^2n)+\cdots.
\]

This is a convergent geometric series:

\[
\sum_{j\geq0}cn(0.9)^j
=\frac{cn}{1-0.9}
=10cn.
\]

This intuition explains why the total work is linear. When handling the formal proof, the substitution in the previous section directly handles the recurrence and boundary constants.

Not every recursion tree with two branches is linear. What matters is that the sum of subproblem sizes decreases by a ratio smaller than 1, while the work at each node is linear in the node size.

## 15. Estimation example with \(n=1000\)

Suppose there are 1000 elements:

- Divide into roughly 200 groups, each with at most 5 elements.
- Sort each group and take roughly 200 medians.
- Select the median of the 200 medians to serve as the pivot.
- Partition the 1000 elements into three regions.

The theoretical guarantee states that there are roughly at least 300 elements on each side no smaller than and no larger than the pivot, differing by a constant number due to boundary groups and rounding.

Therefore, if recursion must continue in the region smaller than or larger than the pivot, that region has size not exceeding roughly 700 elements plus a small constant.

Illustrative recurrence:

\[
T(1000)\leq T(200)+T(700+O(1))+O(1000).
\]

The two subproblems have a combined size of about 900, smaller than 1000. At subsequent levels, the combined size continues to shrink by the same mechanism. We do not need the pivot to split exactly in half; we only need to guarantee enough elements are eliminated.

## 16. Comparison with Quickselect

Quickselect also partitions around a pivot and recurses into only one side. The main difference is how the pivot is chosen:

| Property | Randomized Quickselect | Median-of-medians |
|---|---|---|
| Pivot selection | Chosen randomly | Chosen from group medians |
| Expected time | \(O(n)\) | \(O(n)\) |
| Worst-case time | \(O(n^2)\) | \(O(n)\) |
| Recursive side size guarantee | Probabilistic | Deterministic bound \(7n/10+O(1)\) |
| Practical constant | Usually small | Usually larger |
| Determinism | Depends on random source | Deterministic if tie-breaking rule is fixed |

Randomized Quickselect is usually chosen in practice when average performance is good and worst-case risk is acceptable. Median-of-medians is suitable when linear worst-case time must be guaranteed, such as in systems with strict time limits.

## 17. Group sizes other than five

Groups of five are the classic choice because they produce a sufficiently good contraction factor with low small-group processing cost.

For groups of odd size \(s\), a group median has at least \((s+1)/2\) elements on each side including the group median. Roughly half of the group medians lie on each side of the median of medians. Ignoring boundary groups, the number of elements eliminated on each side has a ratio of approximately:

\[
\frac{s+1}{4s}n.
\]

Therefore, one remaining side has size approximately:

\[
\left(1-\frac{s+1}{4s}\right)n
=\frac{3s-1}{4s}n.
\]

The recurrence has the form:

\[
T(n)\leq T(n/s)
+T\left(\frac{3s-1}{4s}n\right)
+O(n).
\]

The sum of the size coefficients of the two subproblems is approximately:

\[
\frac1s+\frac{3s-1}{4s}
=\frac34+\frac{3}{4s}.
\]

With \(s=5\), the sum equals \(0.9\), smaller than 1. With \(s=3\), the sum equals 1, so the simple substitution argument no longer leaves a linear slack; the standard recurrence for groups of three does not give the same linear guarantee under this analysis.

Larger groups can improve the theoretical contraction factor, but sorting each group and the implementation constants increase. Thus groups of five are typically a balanced choice between proof and performance.

## 18. In-place three-way partitioning

A three-way partition can be performed using three indices:

~~~text
PARTITION-THREE-WAY(A, pivot):
    lt = 0
    i = 0
    gt = length(A) - 1

    while i <= gt:
        if A[i] < pivot:
            swap(A[lt], A[i])
            lt = lt + 1
            i = i + 1
        else if A[i] > pivot:
            swap(A[i], A[gt])
            gt = gt - 1
        else:
            i = i + 1

    return (lt, gt)
~~~

Loop invariant:

- \(A[0..lt-1]\) is smaller than the pivot.
- \(A[lt..i-1]\) equals the pivot.
- \(A[i..gt]\) is not yet classified.
- \(A[gt+1..n-1]\) is larger than the pivot.

Each iteration processes at least one unclassified element or shrinks the right boundary. Therefore, the loop terminates after \(O(n)\) steps.

When the greater-than-pivot branch swaps with \(A[gt]\), do not increment \(i\), because the element just moved from the end to position \(i\) has not been classified yet. This is an important detail so no element is skipped.

## 19. Memory and implementation approaches

If partitioning in place, most of the data is rearranged directly within the input array. The group medians array has size about \(n/5\), so \(O(n)\) memory is needed if all medians are stored.

The recursion depth can be analyzed along the two branches:

- The group-median selection branch reduces size by a factor of \(1/5\).
- The one-side selection branch reduces size by a factor of at most roughly \(7/10\).

The longest recursion path shrinks by at least a constant factor smaller than 1 at every sufficiently large step, so the depth is \(O(\log n)\). If subarrays are created by copying instead of in-place index partitioning, total auxiliary memory may increase and needs to be accounted for separately.

An implementation can use index ranges instead of creating subarrays:

~~~text
SELECT(A, left, right, k):
    # k là thứ hạng tương đối trong A[left .. right]
    # phân hoạch và gọi đệ quy với các khoảng chỉ số mới
~~~

This approach avoids allocating and copying subarrays on each call. However, \(k\) must be adjusted accurately when moving to the right region.

## 20. Implementation by index and rank

There are two common conventions:

- 1-based rank \(k\): the smallest element has rank 1.
- 0-based index \(k\): the smallest element has index 0.

If the function uses 1-based rank while the array uses 0-based indexing, in the base case it must return the sorted element at index \(k-1\).

When moving to the right region, if the left region has \(l\) elements and the region equal to the pivot has \(e\) elements, the new rank is:

\[
k'=k-l-e.
\]

When moving to the left region, the rank does not change because the eliminated elements are all greater than or equal to the pivot and lie after all elements in the left region.

An off-by-one discrepancy in the rank convention is a common error. One should clearly document the invariant of \(k\) in each call: \(k\) is always the rank of the answer within the very region currently under consideration.

## 21. Proof of correctness of selection

We prove that the algorithm returns the \(k\)-th smallest element by induction on the region size.

**Base case:** if the region has at most five elements, the algorithm sorts the entire region and returns the element at position \(k-1\). The result is correct by the definition of rank.

**Inductive step:** assume recursive calls on smaller regions all return the correct element according to the required rank.

After partitioning around pivot \(p\), the three regions \(L,E,G\) satisfy the ordering:

\[
\text{every element of }L
\leq p
\leq\text{every element of }G,
\]

and the elements in \(E\) equal \(p\). Specifically, every element of \(L\) is smaller than \(p\), and every element of \(G\) is larger than \(p\).

- If \(k\leq|L|\), the answer is the \(k\)-th smallest element in \(L\). By the inductive hypothesis, the recursive call returns that exact element.
- If \(|L|<k\leq|L|+|E|\), the answer lies in the region equal to the pivot, so returning \(p\) is correct.
- If \(k>|L|+|E|\), the answer is the \((k-|L|-|E|)\)-th smallest element in \(G\). By the inductive hypothesis, the recursive call returns the exact element.

The three cases cover all valid values of \(k\), so the algorithm is correct.

## 22. Analysis of the number of comparisons

In each call of size \(n\):

- Sorting groups of at most five elements: each group takes a constant number of comparisons, there are \(O(n)\) groups, so \(O(n)\) in total.
- Recursively calling selection on roughly \(n/5\) medians.
- Three-way partitioning: each element is classified a constant number of times, so \(O(n)\) comparisons.
- Recursively calling selection on at most one region of size \(7n/10+O(1)\).

Therefore:

\[
T(n)\leq T(n/5)+T(7n/10+O(1))+cn.
\]

The substitution in the previous section gives the bound \(O(n)\). The linear lower bound of selection yields:

\[
T(n)=\Theta(n).
\]

This is the worst-case bound. If key comparison has cost \(C\) instead of constant, the total comparison time can be expressed as \(O(nC)\) in the simple model with uniform comparison cost.

## 23. Lower bound of the selection problem

Finding the smallest element already requires at least \(n-1\) comparisons: every element other than the smallest must be proven to lose to another element in a chain of comparisons.

Finding an element by a general rank also has a linear lower bound in the comparison model. The intuition is that every element can affect the rank; the algorithm cannot arbitrarily ignore an element that has not yet been distinguished from other elements.

Therefore, a selection algorithm with \(O(n)\) worst-case time achieves asymptotic optimality:

\[
\Theta(n).
\]

This does not mean every specific selection problem needs the same number of comparisons. Selecting min, max, median, and near-boundary ranks can have different constants and exact bounds; the conclusion here is the general growth rate.

## 24. When should median-of-medians be chosen?

Median-of-medians is suitable when:

- Linear worst-case time must be guaranteed.
- Input data may be controlled by an external party and have an adversarial order.
- A very long run could violate time or service limits.
- An upstream algorithm requires a pivot with a deterministic guarantee.

Randomized Quickselect is usually suitable when:

- Expected time is the main criterion.
- Small constants and practical speed matter.
- The probability of hitting the worst case is acceptable.
- There is a time-limit mechanism or fallback to another algorithm.

A hybrid strategy can be used: run Quickselect in most cases, monitor partition progress, and switch to median-of-medians if consecutive partitions are too skewed. When analyzing, one must prove the switching condition guarantees the total worst-case time of the hybrid strategy.

## 25. Variants and output requirements

A selection algorithm can return:

- The value of the \(k\)-th smallest element.
- The index of an element with that value.
- Both the element and the original index.
- An array partitioned so that the \(k\)-th smallest element is in the right position, while elements on both sides only need to satisfy the order relation.

If there are duplicate elements and the original index needs to be returned, a rule for choosing one of the copies must be defined. One can treat the effective key as the pair \((value,index)\) to create a stable total order by index.

Median-of-medians does not guarantee that the array is completely sorted. After completion, elements to the left of the \(k\)-th position are no larger than the selected element and elements to the right are no smaller than it, but the internal order within each side can be arbitrary.

If the application needs a fully ordered list, additional sorting is still required. Selection results must not be treated as sorting results.

## 26. Memory and I/O cost

With an in-place implementation:

- The input array is partitioned in place.
- The group medians array has size \(O(n/5)=O(n)\).
- The recursion stack has depth \(O(\log n)\).

If copies are created for the subregions in each recursive call, data may be copied multiple times. Copying cost and temporary memory must be added to the analysis.

When data is larger than RAM, reading groups of five and partitioning can cause random I/O. The \(O(n)\) bound in the RAM model counts operations on elements, which does not automatically equate to optimal \(O(n/B)\) block reads. If I/O cost is important, external-memory selection algorithms and block-based data layouts should be considered.

In some applications, keys are large records. Partitioning can be done by moving indices or pointers to records to reduce data copying; in that case, access cost and key comparison cost must be accounted for separately.

## 27. Empirical measurement and constant factors

Although median-of-medians has a linear worst-case bound, it often performs significant extra work:

- Dividing into groups.
- Sorting each small group.
- Creating the array of medians.
- Recursing to choose the pivot.
- Three-way partitioning.

Randomized Quickselect usually has a shorter code path on typical data. Therefore, to choose an implementation, one should measure:

- Total number of comparisons.
- Number of swaps or element moves.
- Number of partitions.
- Sizes of the recursive regions.
- Average time and maximum time on the test suite.
- Auxiliary memory and number of allocations.

Test random data, ascending sorted, descending sorted, many duplicate elements, and sequences designed to cause Quickselect to partition unevenly. Use the same comparison rule and the same output requirement when comparing the two algorithms.

Empirical measurement helps choose the stopping threshold, small-group sorting method, and hybrid strategy. It does not replace the proof that the recursive side's size is bounded by \(7n/10+O(1)\).

## 28. Procedure for solving a selection problem

When designing a selection algorithm:

1. **Define rank:** use 0-based indexing or 1-based rank; specify the median convention when \(n\) is even.
2. **Handle duplicate data:** decide whether to return the value, the index, or a copy according to a specific rule.
3. **Choose the algorithm:** Quickselect if expected performance is acceptable; median-of-medians if a linear worst-case bound is needed.
4. **Divide into groups:** for standard median-of-medians, use groups of at most five elements.
5. **Choose pivot:** recursively select the median of the group medians.
6. **Three-way partition:** form regions smaller than, equal to, and larger than the pivot.
7. **Adjust rank:** when moving to the right region, subtract the sizes of the two eliminated regions.
8. **Bound recursive size:** prove each side has at most \(7n/10+O(1)\) elements.
9. **Set up recurrence:** \(T(n)\leq T(n/5)+T(7n/10+O(1))+O(n)\).
10. **Solve recurrence:** use substitution to prove \(O(n)\), then combine with the \(\Omega(n)\) lower bound.
11. **Account for memory:** distinguish the medians array, temporary regions, stack, and data copies.
12. **Measure empirically:** compare constants with Quickselect and test adversarial data.

## 29. Common mistakes

- **Thinking median-of-medians sorts the entire array:** the algorithm only identifies the element by rank and partitions the regions.
- **Choosing group medians without choosing the median of medians:** the pivot then has no guarantee of eliminating the necessary elements.
- **Ignoring the incomplete group:** the last group has fewer than five elements, which must be handled and its effect absorbed into the constant.
- **Not using three-way partitioning when there are duplicate keys:** the equal-to-pivot region can prevent recursion from shrinking sufficiently.
- **Claiming each side retains exactly half:** the pivot is not necessarily the true median of the entire array; the guarantee is that each side retains at most roughly \(7n/10\), plus a constant.
- **Writing the recurrence as two equal subproblems:** the actual sizes are roughly \(n/5\) and \(7n/10\).
- **Applying the basic Master Theorem directly:** the two subproblems do not have the same size; substitution or Akra-Bazzi is required.
- **Proving only the upper bound:** concluding \(\Theta(n)\) also requires a linear lower bound.
- **Confusing Quickselect's expected bound with its worst-case bound:** a random pivot does not eliminate the \(\Theta(n^2)\) case.
- **Forgetting to adjust rank when going right:** the number of eliminated elements smaller than and equal to the pivot must be subtracted.
- **Undercounting copy cost:** in-place partitioning and subarray copying have different memory models.
- **Using the selection result as a sorted array:** the two sides of the selected position are not internally sorted.

## 30. Self-check

**Question 1.** What does the selection problem ask to find?

**Answer:** The element of a specified rank in a sequence, such as the \(k\)-th smallest element, without needing to sort the entire sequence.

**Question 2.** Why does median-of-medians typically divide data into groups of five?

**Answer:** The median of a group of five guarantees at least three elements no larger than and three elements no smaller than the group median. Combining with the median of medians creates an elimination bound strong enough for a linear recurrence.

**Question 3.** Why is it necessary to choose the median of the group medians?

**Answer:** It guarantees roughly half of the group medians lie on each side, so at least roughly \(3n/10\) elements of the array lie on each corresponding side of the pivot.

**Question 4.** What is the maximum size of the side chosen for recursion after partitioning?

**Answer:** Not exceeding \(7n/10+O(1)\) with groups of five, since there are at least roughly \(3n/10\) elements no smaller than and no larger than the pivot.

**Question 5.** What form does the worst-case recurrence of median-of-medians take?

**Answer:** \(T(n)\leq T(n/5)+T(7n/10+O(1))+O(n)\).

**Question 6.** Why does this recurrence have an \(O(n)\) solution?

**Answer:** The sum of the size ratios of the two subproblems is \(1/5+7/10=9/10<1\). Substitution gives \(T(n)\leq an\) closing properly when a sufficiently large constant \(a\) is chosen.

**Question 7.** Why cannot the basic Master Theorem be applied directly?

**Answer:** The basic Master Theorem describes subproblems of equal size \(n/b\), whereas this recurrence has two different sizes. Substitution or the Akra-Bazzi theorem can be used.

**Question 8.** How does median-of-medians differ from randomized Quickselect in terms of guarantees?

**Answer:** Median-of-medians guarantees \(\Theta(n)\) worst-case time; randomized Quickselect has \(\Theta(n)\) expected time, but its worst-case time can be \(\Theta(n^2)\).

## Conclusion

Median-of-medians solves the selection problem by dividing data into groups of five, taking each group's median, and choosing the median of medians as the pivot. The group guarantee shows each side of the pivot has at least roughly \(3n/10\) elements, so the side chosen for recursion has size at most \(7n/10+O(1)\). The resulting recurrence is \(T(n)\leq T(n/5)+T(7n/10+O(1))+O(n)\). The sum of the size ratios of the two subproblems equals \(0.9<1\), so substitution proves the \(O(n)\) upper bound; the selection lower bound is \(\Omega(n)\), giving \(\Theta(n)\) in the worst case. One must distinguish this guarantee from Quickselect's expected time, handle duplicate keys with three-way partitioning, and separately account for the memory, copying, and I/O costs of the implementation.
