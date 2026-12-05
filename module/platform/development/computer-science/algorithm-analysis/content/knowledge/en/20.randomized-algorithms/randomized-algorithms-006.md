# Randomized Quickselect and expected progress analysis

## Learning objectives

After this lesson, you can:

- State the problem of selecting the element of rank \(k\) and distinguish selection from sorting.
- Describe Quickselect with a pivot chosen uniformly at random in the current subarray.
- Prove correctness using the partition invariant, independent of random choices.
- Analyze why a pivot in the middle region reduces the subproblem size by a constant factor.
- Derive expected time \(O(n)\) by grouping partitions into progress phases.
- Distinguish linear expected time from worst-case \(O(n^2)\).
- Handle duplicate keys using three-way partitioning.
- Evaluate auxiliary memory, stack depth, and the effect of the random number generator.
- Choose Quickselect when only a single order statistic is needed instead of sorting the entire data.

## 1. The selection problem

Given an array of \(n\) elements and a target rank. The selection problem asks to return the element that would stand at that position if the array were sorted, without requiring sorting the entire array.

Using 0-based indexing, the element of rank \(k\) is the \((k+1)\)-th smallest element, with:

\[
0\leq k<n.
\]

For example, with:

\[
A=[8,2,9,4,7,1,6],
\]

the element with rank index \(k=3\) is 6, because when sorted:

\[
[1,2,4,6,7,8,9].
\]

A direct way to solve this is to sort the entire array and take \(A[k]\), costing \(O(n\log n)\) with an efficient comparison-based algorithm. Quickselect exploits the same partitioning idea as Quicksort, but only continues on the side containing the target rank. Therefore, it typically achieves expected time \(O(n)\).

Applications of selection include:

- Finding the median to describe data.
- Finding the 90th or 95th percentile.
- Choosing a threshold to filter out outliers.
- Finding the \(k\)-th smallest element in a list of scores.
- Obtaining the top-\(k\) by partitioning first and then sorting only the part to be displayed.

## 2. Idea of Quickselect

Quickselect chooses a pivot, partitions the array into regions around the pivot, and then determines the region containing the element of the target rank.

For distinct keys, after partitioning:

- Every element to the left of the pivot is smaller than the pivot.
- The pivot is in its final position in ascending order.
- Every element to the right of the pivot is larger than the pivot.

Let \(p\) be the final position of the pivot:

- If \(k=p\), the pivot itself is the answer.
- If \(k<p\), only search in the left region.
- If \(k>p\), only search in the right region and adjust the relative index.

Unlike Quicksort, Quickselect only recurses or loops on one side. The other side has already been determined not to contain the answer.

## 3. Choosing a random pivot

In randomized Quickselect, at each step, choose an index uniformly at random in the current subarray:

\[
r\sim Uniform(\{lo,lo+1,\ldots,hi\}).
\]

The value at that position is used as the pivot. Uniform selection gives every element in the current range the same probability of becoming the pivot.

After partitioning, the range continues to be narrowed according to the position of the target rank. In the next iteration, the pivot is again chosen randomly in the new range.

Points to distinguish:

- The input can be fixed before the algorithm runs.
- Pivot choices are random and conditionally independent given the current range.
- Expected analysis averages over the pivot choices, for a fixed input.
- An unfavorable sequence of pivot choices can still occur; therefore, the worst-case does not disappear.

Randomization helps avoid dependence on the initial order of the array. A sorted or nearly sorted array does not automatically force Quickselect to pick a bad pivot if the pivot is chosen uniformly.

## 4. Basic Quickselect pseudocode

The version below assumes distinct keys and uses an absolute index \(k\) in the array:

~~~text
randomizedQuickselect(A, k):
    lo = 0
    hi = length(A) - 1

    while lo <= hi:
        r = randomInteger(lo, hi)
        swap(A[r], A[hi])

        p = partition(A, lo, hi)

        if k == p:
            return A[p]
        else if k < p:
            hi = p - 1
        else:
            lo = p + 1
~~~

This pseudocode uses a Lomuto-style partition contract: the function returns the final index of the pivot after the pivot is already in its sorted position. Hoare partitioning usually returns a split boundary rather than necessarily returning the final position of the pivot; if Hoare is used, the range-update rule must be replaced according to that function's exact contract, and one cannot use the pivot-position comparison branches above directly.

In this pseudocode, the pivot is moved to the end of the subarray before partitioning. After `partition`, the position \(p\) of the pivot is its true position in the sorted order. Therefore, comparing \(k\) with \(p\) tells us which side to keep.

If the array has duplicate elements, the two-way partition version needs to be defined carefully. The three-way partition in the next section handles duplicate keys more clearly.

## 5. Three-way partitioning

For data with duplicate keys, three-way partitioning around a pivot \(x\) should be used:

- The first region contains elements smaller than \(x\).
- The middle region contains elements equal to \(x\).
- The last region contains elements larger than \(x\).

After partitioning, we have two indices \(lt\) and \(gt\):

\[
A[lo\ldots lt-1]<x,
\]

\[
A[lt\ldots gt]=x,
\]

\[
A[gt+1\ldots hi]>x.
\]

If \(k<lt\), the answer is in the smaller region. If \(lt\leq k\leq gt\), every position in the equal-to-pivot region has the same key and the answer is \(x\). If \(k>gt\), the answer is in the larger region.

Pseudocode:

~~~text
partitionThreeWay(A, lo, hi, pivot):
    lt = lo
    i = lo
    gt = hi

    while i <= gt:
        if A[i] < pivot:
            swap(A[lt], A[i])
            lt += 1
            i += 1
        else if A[i] > pivot:
            swap(A[i], A[gt])
            gt -= 1
        else:
            i += 1

    return lt, gt

randomizedQuickselect3(A, k):
    lo = 0
    hi = length(A) - 1

    while lo <= hi:
        r = randomInteger(lo, hi)
        pivot = A[r]

        lt, gt = partitionThreeWay(A, lo, hi, pivot)

        if k < lt:
            hi = lt - 1
        else if k > gt:
            lo = gt + 1
        else:
            return pivot
~~~

In the branch \(A[i]>pivot\), do not increment \(i\) after swapping with \(A[gt]\), because the element just moved into position \(i\) has not yet been classified. Each loop iteration reduces the number of unclassified elements, so partitioning terminates in \(O(hi-lo+1)\) steps.

## 6. Correctness does not depend on randomness

Randomness only decides which pivot is tried first. For any valid pivot, if partitioning is correct and the algorithm chooses the right region containing rank \(k\), Quickselect still returns the exact result.

### Partition invariant

After three-way partitioning:

1. Every element in the left region is smaller than the pivot.
2. Every element in the middle region is equal to the pivot.
3. Every element in the right region is larger than the pivot.
4. The three regions are disjoint and contain all elements of the current range.

Let \(L=lt-lo\) be the number of elements smaller than the pivot and \(E=gt-lt+1\) be the number of elements equal to the pivot.

- If \(k<lo+L\), the target element lies in the left region.
- If \(lo+L\leq k\leq lo+L+E-1\), the target element has value equal to the pivot.
- If \(k>lo+L+E-1\), the target element lies in the right region.

When moving to the right region, the relative rank index decreases by the number of elements eliminated from the range:

\[
k'=k-(gt+1).
\]

The pseudocode uses an absolute \(k\) so it only needs to set \(lo=gt+1\); if using a relative index, \(k'\) must be updated.

### Termination argument

At each partition, the algorithm:

- Returns immediately if the rank lies in the equal-to-pivot region; or
- Eliminates at least the pivot region and the side not containing the answer.

The active range therefore decreases strictly. When the range has only one element left, that element must be the answer. The algorithm terminates in a finite number of steps.

This argument holds for every pivot sequence, including the worst-case sequence. Therefore, Quickselect is a Las Vegas algorithm: the result is always correct, while the running time is a random quantity.

## 7. Cost of a single partition

Suppose the current range has \(m\) elements. Three-way partitioning scans each element a constant number of times:

- Comparing the key with the pivot.
- Swapping when needed.
- Advancing one of the pointers \(lt\), \(i\), \(gt\).

Therefore:

\[
P(m)=\Theta(m).
\]

After partitioning, the algorithm only continues on a single subregion containing the target rank. Let the size of that subregion be \(m'\); we have:

\[
0\leq m'<m
\]

if the algorithm has not terminated yet.

The total time of a run has the form:

\[
T(n)=\Theta(n)+\Theta(m_1)+\Theta(m_2)+\cdots
\]

where \(m_j\) is the range size at the \(j\)-th partition.

The expected analysis problem is to determine the sum of these range sizes when the pivot is chosen uniformly at random.

## 8. Good pivots and proportional progress

Let the pivot have rank \(r\) in a range of \(m\) elements, with ranks starting from 0.

When keys may be duplicated, we can break ties using the initial index to assign a unique rank to each chosen element. Three-way partitioning still gathers keys equal to the pivot; if the target rank lies in the equal region then the algorithm stops, and if it lies outside that region then the size of the kept side is no larger than the corresponding bound from the tie-broken rank.

Consider a pivot lying in the middle region:

\[
\frac m4\leq r\leq\frac{3m}{4}.
\]

If the pivot belongs to this region:

- The left region has at most \(3m/4\) elements.
- The right region also has at most \(3m/4\) elements.

Quickselect continues on only one side, so the next range size satisfies:

\[
m'\leq\frac{3m}{4}.
\]

We call this a **good pivot** for the progress analysis. A pivot outside the middle region is called a non-good pivot in this argument. A non-good pivot can still shrink the range substantially; the name only indicates that we cannot use the \(3/4\)-factor shrinking guarantee.

For \(m\geq2\), a constant fraction of ranks lie in the middle region. For instance, the number of good ranks is at least a constant times \(m\), so the probability of choosing a good pivot is bounded below by a positive constant. We can use a simple bound:

The number of integer ranks in this region is:

\[
\left\lfloor\frac{3m}{4}\right\rfloor
-\left\lceil\frac{m}{4}\right\rceil+1,
\]

and for \(m\geq2\), that count is at least \(2m/5\).

\[
Pr(\text{good pivot})\geq\frac{2}{5}
\]

for sizes \(m\geq2\) under the middle-region choice stated above; very small ranges can be handled directly in a constant number of operations.

Because the pivot is chosen uniformly, this probability does not depend on the rank \(k\) that we are searching for.

## 9. Number of trials before encountering a good pivot

In a range of size \(m\), each pivot choice has probability at least \(2/5\) of being a good pivot. If a choice is not good, the algorithm still continues on a range no larger than \(m\).

The number of trials until encountering a good pivot is bounded by a geometric random variable with success probability at least \(2/5\). The expected number of trials does not exceed:

\[
E[X]\leq\frac{1}{2/5}=\frac52.
\]

Each partition before encountering a good pivot costs at most \(cm\) for some constant \(c\), because the range size does not increase. Therefore, the expected cost of a phase before achieving a good shrink is:

\[
E[C_{\text{phase}}]\leq\frac52 cm=O(m).
\]

After encountering a good pivot, the remaining range size does not exceed \(3m/4\). Therefore, we can analyze the algorithm in terms of size-shrinking phases.

## 10. Proving linear expected time

Suppose the initial range size is \(n\). After each phase that has a good pivot, the range size shrinks by at least a factor of \(3/4\).

The phase-starting sizes are bounded by:

\[
n,\quad \frac34n,\quad
\left(\frac34\right)^2n,\quad
\left(\frac34\right)^3n,\ldots
\]

The expected cost of each phase is proportional to the phase-starting size. The total expected cost is bounded by:

\[
\begin{aligned}
E[T(n)]
&\leq c'n\left(
1+\frac34+\left(\frac34\right)^2+\cdots
\right)\\
&=c'n\frac{1}{1-\frac34}\\
&=4c'n\\
&=O(n).
\end{aligned}
\]

Here \(c'\) includes the expected cost of pivot trials before encountering a good pivot.

The geometric series converges because the common ratio \(3/4\) is less than 1. Therefore, the sum of the partitioned range sizes has expectation linear in \(n\).

Result:

\[
\boxed{E[T(n)]=O(n)}
\]

with pivots chosen uniformly at random and each partition having cost linear in the range size.

The proof does not require the pivot to always split the array into two equal halves. It suffices that the probability of encountering a pivot that produces a constant-factor shrink is bounded below by a positive constant.

## 11. Example of progress by range size

Suppose an array has 64 elements. If each phase chooses a good pivot, the next range size does not exceed \(3/4\) of the previous size:

| Phase | Maximum size after a good pivot |
|---:|---:|
| Initial | 64 |
| 1 | 48 |
| 2 | 36 |
| 3 | 27 |
| 4 | 20.25 |
| 5 | 15.19 |
| 6 | 11.39 |
| 7 | 8.54 |
| 8 | 6.41 |

Actual sizes are integers and so are rounded down by partitioning. The table only illustrates the maximum shrink bound, not the exact element count in each run.

Not every partition has a good pivot. Several non-good pivots may appear between two good shrinks. The expected analysis already accounts for these trials through the geometric number of trials with expectation at most \(5/2\).

## 12. Worst-case is still quadratic

If each time the pivot is the smallest or largest element in the current range, Quickselect eliminates only one element and continues with \(m-1\) elements.

Then:

\[
T(n)=T(n-1)+\Theta(n).
\]

Expanding:

\[
T(n)=\Theta(n+(n-1)+\cdots+1)
=\Theta(n^2).
\]

Therefore:

| Case | Time |
|---|---:|
| Expected with uniform random pivot | \(O(n)\) |
| Worst-case | \(O(n^2)\) |
| Best case when the pivot immediately puts the target rank in the equal region | \(O(n)\) for the first partition |
| Each partition | \(\Theta(m)\) for current range of size \(m\) |

Randomized Quickselect does not eliminate the worst-case. It makes pivot sequences causing the worst-case have low probability under the uniform pivot selection model.

## 13. Distinguishing expectation from worst-case guarantees

Suppose a fixed input has an ordering that causes trouble for a deterministic pivot strategy, such as always choosing the first element. With that deterministic Quickselect, the input can produce a sequence of repeatedly skewed partitions.

If the pivot is chosen uniformly at random, every element in the current range has the same probability of being chosen. For a fixed input, the expected analysis averages over the random choices, so it does not depend on whether the input creator arranged the data in a specific pattern.

However, expected \(O(n)\) should not be interpreted as:

- Every run is linear.
- No quadratic run can occur.
- Running time always stays below a fixed threshold.
- Any random number generator satisfies the uniform distribution assumption.

If hard latency bounds are required, one needs an algorithm with an appropriate worst-case guarantee, such as median-of-medians for worst-case linear selection, or a hybrid design with a clearly analyzed fallback.

## 14. Duplicate keys and the equal-to-pivot region

With many duplicate keys, two-way partitioning may fail to shrink the range effectively if elements equal to the pivot are repeatedly placed on the same side.

Three-way partitioning gathers all keys equal to the pivot into one contiguous segment. If this segment contains rank \(k\), the algorithm terminates immediately.

Example:

\[
A=[4,2,4,1,4,3,4,5,4].
\]

If the pivot equals 4, partitioning produces:

- Smaller region: \([2,1,3]\).
- Equal region: \([4,4,4,4,4]\).
- Larger region: \([5]\).

Every rank lying in the position interval of the five 4s has value 4. The algorithm does not need to keep partitioning equal elements.

Three-way partitioning also preserves the progress argument: if the rank lies outside the equal region, the kept side is no larger than the corresponding side of a pivot ordered with tie-breaking. If the equal region contains the rank, the algorithm stops.

## 15. Rank selection and indexing conventions

The API must be consistent on how it accepts ranks:

- 0-based index: the \((k+1)\)-th smallest element has index \(k\).
- 1-based rank: the \(r\)-th smallest element has internal index \(r-1\).
- Percentile: must define how a percentile maps to an integer rank.

For example, with \(n=10\), the median element can be defined as the 5th or 6th smallest element, or the average of the two middle elements. These are different contracts.

Quickselect returns an element by integer rank. If the median of an even number of elements is needed under the definition of the average of the two middle values, one can run selection for the two middle ranks and then take the average. One can optimize by finding one element and then finding the next element in the remaining region, while preserving the contract.

One should not generically call every quantile result a median without stating the convention.

## 16. Quickselect for finding the median

With \(n\) elements:

- If \(n\) is odd, the median under the middle-rank convention has index \(k=\lfloor n/2\rfloor\).
- If \(n\) is even, the two middle indices are \(n/2-1\) and \(n/2\).

For an even-sized array and the definition of median as the average of the two middle elements, one can find both ranks and take the average. One Quickselect run can leave the array partitioned so that the element at the middle position is already in place; the largest element of the left half or smallest element of the right half can be found by a linear scan in the appropriate region.

Finding the median using Quickselect takes expected time \(O(n)\), whereas sorting the entire array costs \(O(n\log n)\). If the entire dataset is subsequently needed in sorted order, sorting remains the more suitable choice.

## 17. Memory and stack depth

Quickselect can be implemented iteratively:

- Store only \(lo\), \(hi\), \(k\), `pivot`, and a few partition indices.
- Partition in place.
- Create no new subarrays.

Then, the auxiliary memory of the algorithm outside the input array is \(O(1)\), not counting the state of the random number generator.

If a recursive version is used, each call only continues on one side. Recursion depth:

- Worst-case \(O(n)\) if repeatedly eliminating very few elements.
- Expected \(O(\log n)\) by the size-shrinking phases argument.

In stack-constrained environments, the iterative version is easier to control. In-place partitioning modifies the order of the input array; if the original data must be preserved, the input must be copied beforehand, incurring an extra \(O(n)\) memory.

## 18. Effect of the random number generator

Expected analysis assumes the pivot index is chosen uniformly in the current range. Implementations must avoid mistakes such as:

- Using modulo directly on a random number whose range is not divisible by the pivot range size, causing distribution bias.
- Using a fixed seed in all runs outside of experiment reproducibility purposes.
- Reusing a pivot value or an old index after the range has changed.
- Using a weak generator or one whose state is exposed in an adversarial environment.
- Choosing randomly from the entire array instead of the current range.

Many libraries provide a function to choose a uniform integer in a closed interval. If implementing manually, rejection sampling or an equivalent technique must be used to avoid modulo bias.

For algorithm performance purposes, a pseudorandom generator of appropriate quality is usually sufficient in an empirical model. For security systems or inputs actively controlled by an adversary, one must evaluate seed predictability and choose an appropriate source of randomness.

## 19. Randomization does not replace input validation

If an adversary knows the entire pivot sequence before choosing the input, they can construct an adaptive input to cause bad behavior. Standard analysis usually assumes a fixed input independent of the pivot choices, or that the random generator cannot be predicted.

In typical data-processing systems, the input is usually generated before Quickselect begins. In that case, random pivot selection helps reduce dependence on input order.

If an adversary can observe random choices and send additional adaptive data, the adversary must be modeled explicitly. An expected bound under a fixed-input model does not automatically apply to every interactive model.

## 20. Quickselect compared to Quicksort and median-of-medians

| Algorithm | Goal | Time |
|---|---|---|
| Randomized Quickselect | Find a single rank | \(O(n)\) expected, \(O(n^2)\) worst-case |
| Randomized Quicksort | Sort the entire array | \(O(n\log n)\) expected, \(O(n^2)\) worst-case |
| Median-of-medians | Selection with guaranteed sufficiently balanced pivot | \(O(n)\) worst-case |

Quicksort must process both sides of the partition. Quickselect only processes the side containing the target rank, so the total expected work is lower.

Median-of-medians chooses the pivot by dividing into groups, taking group medians, and recursively selecting the median of medians. This approach incurs more work at each step but guarantees the pivot eliminates a linear fraction of the range, leading to \(O(n)\) worst-case.

The choice depends on requirements:

- Need simplicity and good practical performance: randomized Quickselect.
- Need a linear worst-case guarantee: median-of-medians or a selection algorithm with an equivalent guarantee.
- Need full ordering: Quicksort, mergesort, or an appropriate sorting algorithm.

## 21. Top-\(k\) and threshold selection

Quickselect can find the split threshold to retrieve the \(k\) smallest or largest elements:

1. Select rank \(k-1\) to determine the threshold.
2. Partition the array around the element at that rank.
3. Take the region containing the \(k\) smallest elements.
4. If order within the selected group is needed, sort that group separately.

The expected cost has the form:

\[
O(n)+O(k\log k)
\]

if sorting the \(k\) selected elements separately with an efficient comparison-based algorithm.

If only an unordered top-\(k\) set is needed, one can stop after partitioning and take the corresponding region. Attention must be paid to duplicate keys at the threshold: the equal-to-pivot region can cause the number of selected elements to exceed or fall short of \(k\) if the API requires a specific tie-handling rule.

## 22. Empirical analysis

To measure Quickselect, separate the quantities:

- Number of elements partitioned in each iteration.
- Total number of elements inspected across all partitions.
- Number of pivot selections.
- Number of swaps.
- Number of key comparisons.
- Recursion depth if using the recursive version.
- Time of the random number generator.
- Partitioning time separately from total time.

Test multiple input types:

- Random array.
- Already ascending array.
- Already descending array.
- Array consisting entirely of equal keys.
- Array with few distinct values.
- Array with many clusters of values.
- Ranks near the beginning, middle, and end.
- Sizes growing exponentially.

Each experiment should run multiple seeds. Report the mean, median, and high percentiles of running time, while stating clearly that these are empirical measurements rather than a worst-case proof.

To verify correctness, one can compare Quickselect's result with the element at the same rank after sorting a copy of the array. The copy serves as a verification oracle, not part of the benchmarked algorithm.

## 23. Common mistakes

- **Sorting the entire array and calling it Quickselect.** Quickselect only processes one side of the partition.
- **Updating the range wrongly after partition.** Can lose the element containing the target rank.
- **Confusing 0-based index with 1-based rank.** Easily returns an element off by one position.
- **Using a random pivot from the entire array.** The pivot must belong to the current range.
- **Using a partition that does not handle duplicate keys clearly.** Can shrink the range very slowly or violate tie conventions.
- **Incrementing the scan index after swapping with the last element in three-way partition.** The newly moved-in element has not been classified yet.
- **Claiming every run is \(O(n)\).** The linear bound is expected; the worst-case is still \(O(n^2)\).
- **Using the good-pivot probability without counting non-good trials.** The cost of these partitions must be included in the proof.
- **Assuming a good pivot must be the exact median.** It only needs to lie in a middle region of constant proportional width.
- **Ignoring the cost of the random number generator.** This is a practical part of the cost of each iteration.
- **Forgetting the input array is mutated.** In-place partitioning scrambles the order of elements.
- **Using an expected result as a worst-case SLA.** If a hard bound is needed, an algorithm with a worst-case guarantee must be chosen.

## 24. Workflow for analyzing a Quickselect implementation

When reading or designing Quickselect, follow these steps:

1. Identify the rank convention and index range.
2. Determine whether the pivot is chosen uniformly from the current range or by another strategy.
3. Check the contract of the `partition` function.
4. Write the three-way invariant or pivot-position invariant.
5. Prove the kept branch always contains the target rank.
6. Establish that the cost of each partition is linear in the current range.
7. Define a good pivot using a concrete middle region.
8. Compute a constant lower bound on the probability of a good pivot.
9. Bound the number of trials before a good pivot by a geometric expectation.
10. Sum the phase costs using a geometric series.
11. State expected and worst-case separately.
12. Check duplicate keys, memory, seed, and input properties.
13. Measure across multiple ranks and multiple data distributions.
14. Compare with sorting or median-of-medians according to the contract to be satisfied.

## 25. Self-check

### Question 1

How does Quickselect differ from Quicksort?

**Answer:** Quicksort continues processing both sides to sort the entire array. Quickselect only continues on the side containing the target rank, so expected time can be \(O(n)\).

### Question 2

Why is randomized Quickselect always correct even though the pivot is chosen randomly?

**Answer:** After partitioning, the relative order between regions accurately determines the region containing rank \(k\). Each step only eliminates regions guaranteed not to contain the answer. Randomness only affects the size of the remaining region and the running time.

### Question 3

If the pivot lies between one-quarter and three-quarters of the ranks of the current range, what is the maximum size of the next range?

**Answer:** At most \(3m/4\), because both the left region and the right region have size at most three-quarters of the current range.

### Question 4

Why is the expected time \(O(n)\)?

**Answer:** The probability of encountering a good pivot on each trial is bounded below by a constant, so the expected number of trials before a good pivot is a constant. Each phase has expected cost proportional to the current size; after a good pivot, the size shrinks by a factor of \(3/4\). The total cost is bounded by a geometric series with sum \(O(n)\).

### Question 5

What is the worst-case of Quickselect if the smallest or largest pivot is repeatedly chosen?

**Answer:** \(O(n^2)\), because each time only one element is eliminated and the sum of range sizes is \(n+(n-1)+\cdots+1\).

### Question 6

Why is three-way partitioning useful when there are many duplicate keys?

**Answer:** It gathers all elements equal to the pivot into one region. If the target rank lies in that region, the algorithm returns the result immediately without continuing to process tied elements.

## Conclusion

Randomized Quickselect finds the element at rank \(k\) by choosing a pivot uniformly at random, partitioning the current range, and continuing only on the side containing the answer. Correctness comes from the partition invariant and does not depend on luck. With the good-pivot probability bounded below by a constant, the number of trials before the range shrinks by a factor of \(3/4\) has constant expectation; the total cost of the phases forms an \(O(n)\) geometric series. The result is linear expected time, while the worst-case remains \(O(n^2)\). Three-way partitioning handles duplicate keys effectively, and an iterative in-place version can use \(O(1)\) auxiliary memory. When applying it, clearly state the rank convention, random model, partitioning method, and the type of time guarantee the system actually needs.
