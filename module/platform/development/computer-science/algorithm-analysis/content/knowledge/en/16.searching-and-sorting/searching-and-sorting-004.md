# Insertion sort and input inversion count

*Chapter: Searching and Sorting*

Insertion sort builds a sorted prefix by taking each next element and inserting it into its proper position in that prefix. A notable property of the algorithm is that its cost depends not only on the number of elements \(n\), but also on the degree of disorder of the input.

This disorder can be measured by the **inversion count**. An inversion is a pair of positions \(i<j\) where the preceding element is greater than the following element. With a standard insertion sort implementation using a strict comparison condition, the total number of right shifts of elements equals the initial inversion count.

If we denote the inversion count by \(I\), the running time of insertion sort on an array is:

\[
\boxed{T(n)=\Theta(n+I).}
\]

This result explains why insertion sort runs in linear time on sorted or nearly sorted inputs, yet takes quadratic time on a reversed input or a typical random permutation.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and space of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized and probabilistic analysis; and also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input size.

## 1. How does insertion sort work?

Suppose we want to sort an array \(A[0\ldots n-1]\) in ascending order. Insertion sort treats the beginning of the array as a sorted segment. In iteration \(i\), the algorithm takes element \(A[i]\), temporarily stores it as **key**, and shifts elements greater than **key** to the right to make an empty slot.

Pseudocode:

~~~text
insertion_sort(A):
    for i = 1 to n - 1:
        key = A[i]
        j = i - 1

        while j >= 0 and A[j] > key:
            A[j + 1] = A[j]
            j = j - 1

        A[j + 1] = key
~~~

After iteration \(i\), the segment \(A[0\ldots i]\) is sorted. When the loop finishes, the entire array is ordered.

For example, with:

\[
A=[5,2,4,6,1,3],
\]

the algorithm successively inserts 2 before 5, inserts 4 between 2 and 5, leaves 6 in place, and then inserts 1 and 3 into their appropriate positions.

## 2. Loop invariant and correctness

The key invariant of insertion sort is:

**Before the start of iteration \(i\), the segment \(A[0\ldots i-1]\) is sorted in ascending order and contains the exact original elements from positions 0 through \(i-1\).**

We prove this in three steps.

### 2.1. Initialization

Before the first iteration, \(i=1\). The segment \(A[0\ldots0]\) has only one element, so it is trivially sorted. The invariant holds.

### 2.2. Maintenance

Assume the segment \(A[0\ldots i-1]\) is sorted. The algorithm saves \(A[i]\) into **key**, then shifts right every element in the prefix whose value is greater than **key**.

Because the prefix is ordered:

- Elements greater than **key** lie contiguously at the end of the prefix.
- When shifting them to the right, their relative order is preserved.
- Position \(j+1\) after the while loop is the first position after all elements not greater than **key**.

Placing **key** into \(A[j+1]\) produces an ordered segment \(A[0\ldots i]\). Each old element is retained once, so the array still contains the exact original elements.

Hence the invariant is maintained for the next iteration.

### 2.3. Termination

The for loop terminates after processing \(i=n-1\). By the invariant, the segment \(A[0\ldots n-1]\) is sorted. The algorithm is correct.

The while loop also always terminates because each iteration decreases \(j\) by one; eventually \(j<0\) or an element not greater than **key** is encountered.

## 3. Definition of inversion count

Given an array \(A\) with \(n\) elements, a pair of indices \((i,j)\) is an inversion if:

\[
0\le i<j<n
\quad\text{and}\quad
A[i]>A[j].
\]

The inversion count of the array is:

\[
\boxed{
I(A)=
\left|\{(i,j):i<j,\ A[i]>A[j]\}\right|.
}
\]

Inversions measure the number of pairs of elements currently out of relative order with respect to ascending order.

### 3.1. Example

Consider:

\[
A=[3,1,2,5,4].
\]

The inversions are:

- \(3>1\), index pair \((0,1)\).
- \(3>2\), index pair \((0,2)\).
- \(5>4\), index pair \((3,4)\).

No other pair satisfies the condition. Therefore:

\[
I(A)=3.
\]

### 3.2. Maximum and minimum bounds

The minimum inversion count is 0, achieved when the array is already non-decreasing:

\[
I_{\min}=0.
\]

For distinct elements, the maximum inversion count is achieved when the array is strictly decreasing:

\[
I_{\max}=\binom n2=\frac{n(n-1)}2.
\]

Every pair of positions is then an inversion.

If there are duplicate elements and the strict definition \(A[i]>A[j]\) is used, two equal elements do not form an inversion. Thus the inversion count does not exceed \(\binom n2\), and this bound is achieved when the values are strictly decreasing.

## 4. Why does each shift correspond to one inversion?

In the iteration processing the original element \(A[i]\), the algorithm takes that element as **key**. The prefix before it is already sorted.

The while loop shifts right every element preceding **key** that is greater than **key**. Each element shifted past **key** forms a pair:

\[
(j,i)\quad\text{with}\quad j<i,\ A[j]>A[i].
\]

That is precisely an inversion of the original input.

Because the prefix is sorted, all elements greater than **key** lie contiguously at the end of the prefix. Each such element is shifted once in this iteration. Elements not greater than **key** are not shifted past it.

When processing all \(i=1,\ldots,n-1\), each inversion is counted once, during the iteration processing the rightmost element of that pair.

Therefore:

\[
\boxed{\text{Total number of shifts}=I(A).}
\]

This is the main identity of the lesson.

## 5. Tracing an example from start to finish

Consider the array:

\[
A=[3,1,2,5,4].
\]

| Iteration \(i\) | Key | Shifted elements | Array after iteration | Shifts in iteration |
|---:|---:|---|---|---:|
| 1 | 1 | 3 | [1, 3, 2, 5, 4] | 1 |
| 2 | 2 | 3 | [1, 2, 3, 5, 4] | 1 |
| 3 | 5 | None | [1, 2, 3, 5, 4] | 0 |
| 4 | 4 | 5 | [1, 2, 3, 4, 5] | 1 |

Total number of shifts:

\[
1+1+0+1=3.
\]

The initial inversion count is also 3. The result matches the identity just proved.

Note: in the table, one shift is the assignment of an element in the previous slot to the next slot. Placing **key** into the empty slot is counted separately, not as a shift of an old element.

## 6. Complexity in terms of inversion count

In iteration \(i\), let \(c_i\) be the number of elements in the prefix currently greater than **key**. The algorithm shifts \(c_i\) elements.

By the definition of inversions:

\[
I(A)=\sum_{i=1}^{n-1}c_i.
\]

Each iteration also does a constant amount of work: reading **key**, initializing the index, ending the while loop, and placing **key** into its final position.

Hence total time has the upper bound:

\[
T(n)=O\left(n+\sum_{i=1}^{n-1}c_i\right)
=O(n+I).
\]

On the other hand, the algorithm always executes \(n-1\) outer iterations, giving a lower bound of \(\Omega(n)\). It also performs \(I\) shifts, giving a lower bound of \(\Omega(I)\). Combining both bounds:

\[
T(n)=\Omega(n+I).
\]

It follows that:

\[
\boxed{T(n)=\Theta(n+I).}
\]

This formula assumes each element comparison, shift, and assignment has constant cost in the model under consideration.

## 7. Does the number of comparisons equal the inversion count?

Not entirely. With the standard implementation, each time the condition \(A[j]>key\) holds, a shift follows. Thus the number of successful comparisons equals \(I\).

After the successful comparisons, the while loop can perform at most one additional failed value comparison per iteration, if it stops upon encountering an element not greater than **key**. If the while loop stops because \(j<0\), the value comparison is not executed due to short-circuit evaluation.

Let \(b\) be the number of iterations in which **key** is inserted at the front of the prefix, i.e., the while loop terminates because \(j<0\). There are \(n-1\) iterations, so the number of comparisons between two element values is:

\[
C_{\mathrm{key}}=I+(n-1-b).
\]

Since \(0\le b\le n-1\):

\[
I\le C_{\mathrm{key}}\le I+n-1.
\]

Thus the number of comparisons and the number of shifts have the same order when inversions dominate, though they are not always equal. For instance, an already ascending array has \(I=0\), yet still needs \(n-1\) comparisons to confirm every element is already in place.

If boundary checks \(j\ge0\) are also counted, the number of while-condition evaluations is likewise \(O(n+I)\).

## 8. Best case

The best case is an array already sorted in non-decreasing order:

\[
A[0]\le A[1]\le\cdots\le A[n-1].
\]

Then:

\[
I=0.
\]

In every iteration, the condition \(A[j]>key\) is false on the very first check. No old elements have to shift.

Total time:

\[
T(n)=\Theta(n+0)=\boxed{\Theta(n)}.
\]

If elements are equal and the strict condition \(>\) is used, the algorithm also does not shift equal elements past each other; a non-decreasing array still has \(I=0\).

## 9. Worst case

The worst case is a strictly decreasing array:

\[
A[0]>A[1]>\cdots>A[n-1].
\]

Every pair of positions \(i<j\) is an inversion, so:

\[
I=\binom n2=\frac{n(n-1)}2.
\]

In iteration \(i\), **key** is smaller than all \(i\) preceding elements, so the algorithm must shift \(i\) elements.

Total number of shifts:

\[
\sum_{i=1}^{n-1}i
=\frac{n(n-1)}2
=\Theta(n^2).
\]

Therefore:

\[
T(n)=\boxed{\Theta(n^2)}.
\]

## 10. Average case on a random permutation

Suppose the elements are distinct and the input order is a uniformly random permutation. For each pair of indices \(i<j\), the two elements are equally likely to appear in either order. Therefore:

\[
\Pr(A[i]>A[j])=\frac12.
\]

Define the indicator variable:

\[
X_{ij}=
\begin{cases}
1,&A[i]>A[j],\\
0,&A[i]<A[j].
\end{cases}
\]

The inversion count is:

\[
I=\sum_{0\le i<j<n}X_{ij}.
\]

Using linearity of expectation:

\[
\begin{aligned}
\mathbb E[I]
&=\sum_{i<j}\mathbb E[X_{ij}]\\
&=\binom n2\cdot\frac12\\
&=\boxed{\frac{n(n-1)}4}.
\end{aligned}
\]

Because the number of shifts equals \(I\), the expected number of shifts is also \(n(n-1)/4\). This term is of order \(\Theta(n^2)\), so the average running time of insertion sort on a random permutation is:

\[
\mathbb E[T(n)]=\Theta(n^2).
\]

This is the result for a random permutation of distinct elements. If the input distribution has many duplicates or is already nearly ordered, the expected inversion count can be substantially smaller.

## 11. Nearly sorted inputs

Inversion count is a measure of closeness to ascending order. If an array has \(n\) elements but only \(I=O(n)\) inversions, insertion sort runs in:

\[
T(n)=\Theta(n+I)=O(n).
\]

For example:

\[
A=[1,2,4,3,5,7,6,8]
\]

has only two inversions: \((4,3)\) and \((7,6)\). Insertion sort needs two shifts of old elements, plus linear work across the elements.

If a system regularly receives nearly sorted data, insertion sort can be very efficient despite its quadratic worst-case bound. This is an example of an adaptive algorithm: its running time reflects a structural characteristic of the input, not merely the input size.

## 12. Inversion count and minimum adjacent swaps

With respect to ascending order, each swap of two adjacent elements changes the inversion count by 1:

- Swapping an adjacent pair that is out of order decreases the inversion count by 1.
- Swapping an adjacent pair that is in order increases the inversion count by 1.

Other pairs of elements do not change relative order because the two swapped positions are adjacent.

Therefore, to transform a permutation into ascending order using adjacent swaps, at least \(I\) swaps are required. One can always pick an adjacent inversion and swap it to reduce the inversion count by 1; repeat until \(I=0\). Thus the minimum number of adjacent swaps is \(I\).

Insertion sort need not be implemented by swapping adjacent pairs one by one, yet the number of shifts of an element past larger elements also equals \(I\). This is another way to understand why the inversion count reflects the amount of work needed to restore order.

## 13. Duplicate elements and stability

In the standard implementation, the shifting condition is:

\[
A[j]>key.
\]

If \(A[j]=key\), the while loop stops and the new element is placed after elements equal to it in the prefix. Thus the original relative order of equal elements is preserved.

Insertion sort with the strict condition \(>\) is **stable**.

This also aligns with the strict inversion definition:

\[
i<j,\quad A[i]>A[j].
\]

Two equal elements do not form an inversion and are not shifted past each other.

If the condition is changed to \(A[j]\ge key\), the algorithm can shift equal elements to the right, altering their relative order. That version is no longer stable, and the shift count would also include equal pairs whose order was reversed.

## 14. Python implementation counting shifts

The function below sorts the passed-in list in place and returns the number of shifts of old elements:

~~~python
def insertion_sort_and_count_shifts(a):
    shifts = 0

    for i in range(1, len(a)):
        key = a[i]
        j = i - 1

        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]
            shifts += 1
            j -= 1

        a[j + 1] = key

    return shifts
~~~

Example:

~~~python
values = [3, 1, 2, 5, 4]
count = insertion_sort_and_count_shifts(values)

print(values)  # [1, 2, 3, 4, 5]
print(count)   # 3
~~~

The **shifts** variable increments by one for each shift. Hence the returned value equals the inversion count of the array before sorting.

The function modifies the input list in place. If the original data must be preserved, the caller can make a copy before calling; that input copying costs \(O(n)\) time and \(O(n)\) extra space.

## 15. Memory and implementation properties

Insertion sort on an array typically has the following properties:

- **In-place:** needs only the temporary variable **key**, index \(j\), and a counter, so auxiliary space is \(O(1)\).
- **Stable:** when using the strict shift condition \(>\).
- **Adaptive:** time is \(\Theta(n+I)\), making it fast when \(I\) is small.
- **Online by prefix:** after each iteration, the processed prefix is sorted; the next element can be inserted as it arrives.
- **Easy to implement:** short loops and no complex auxiliary structures required.

In a contiguous array, elements shift across adjacent slots, giving good memory locality. However, when the input is reversed, the number of writes can be quadratic.

## 16. Inversion count and number of writes

In each iteration:

1. Read the element to be inserted into a temporary variable.
2. For each element greater than it, write that element into the slot to the right.
3. Write **key** into its final position.

The number of writes from shifting old elements equals \(I\). In addition, there are at most \(n-1\) placements of **key** into the array. Thus the number of element writes satisfies:

\[
I\le W\le I+n-1
\]

if each shift assignment and each placement of **key** counts as one write.

An implementation can avoid the final assignment when **key** has not shifted at all, by checking its initial position. That can reduce writes on already ordered data, though it does not change the \(\Theta(n+I)\) time bound.

The number of logical writes is also not identical to bytes written to RAM: the processor, cache, and compiler can coalesce or reorder accesses. Algorithm analysis usually counts assignments at an abstract level; hardware measurement requires appropriate counters.

## 17. Counting inversions without insertion sort

If the goal is solely to compute \(I\) on a large input, running insertion sort can take \(\Theta(n+I)\), and in the worst case \(\Theta(n^2)\). Faster counting methods exist:

- **Merge sort:** when merging two sorted halves, if an element from the right half is taken before an element from the left half, it forms inversions with every remaining element in the left half. Those counts can be summed in \(O(n\log n)\).
- **Fenwick tree or segment tree:** coordinate-compress, then count how many already-seen elements are greater than the current element in \(O(\log n)\) per element; total \(O(n\log n)\).

These methods are useful when the inversion count of a large array is needed without sorting via insertion sort. They have different memory structures and costs; the choice of method depends on whether the goal is adaptive sorting or merely measuring disorder.

## 18. Reading time bounds from I

Since:

\[
0\le I\le\frac{n(n-1)}2,
\]

we can deduce:

| Input structure | Inversion count | Insertion sort time |
|---|---:|---:|
| Already non-decreasing | \(0\) | \(\Theta(n)\) |
| Nearly ordered with \(I=O(n)\) | \(O(n)\) | \(O(n)\) |
| \(I=\Theta(n\log n)\) | \(\Theta(n\log n)\) | \(\Theta(n\log n)\) |
| Typical random permutation | Expected \(\Theta(n^2)\) | Expected \(\Theta(n^2)\) |
| Strictly decreasing | \(n(n-1)/2\) | \(\Theta(n^2)\) |

The milestone \(I=\Theta(n\log n)\) shows that not every unsorted input forces insertion sort to run in quadratic time. One must examine the actual inversion count or a bound on it.

## 19. Limitations of the inversion count model

Inversion count is a useful measure, but it does not capture every cost of every sorting algorithm.

- For insertion sort on an array with shift condition \(>\), the number of shifts equals \(I\).
- The number of comparisons also includes up to one terminating comparison per iteration.
- For other sorting algorithms, the inversion count does not necessarily equal the number of swaps or writes.
- If the cost of comparing two keys is not constant, such as when keys are long strings, the comparison count must be multiplied by the key-comparison cost.
- If shifting an element has cost varying with element size, the \(O(1)\) per-shift model must be adjusted.

Therefore, the formula \(\Theta(n+I)\) applies to the standard model in which element operations have constant cost. When changing the cost model, keep the operation counts and per-operation costs as two separate components.

## 20. Procedure for analyzing insertion sort on a specific input

When evaluating insertion sort, follow these steps:

1. **Identify the target order.** Ascending or descending?
2. **Identify the rule for equal elements.** Use \(>\) or \(\ge\), and is the algorithm stable?
3. **Count the initial inversions.** Use the definition matching the target order.
4. **Relate inversions to shifts.** With the standard implementation, each inversion produces one shift.
5. **Add the linear work.** There are \(n-1\) outer iterations, even when there are no inversions.
6. **Derive the running time.** Use \(T(n)=\Theta(n+I)\) in the constant-cost operation model.
7. **Examine memory.** The array is modified in place, with \(O(1)\) auxiliary space.
8. **Examine the input distribution.** Sorted, nearly sorted, random, or reversed?
9. **Check the metrics.** Distinguish comparison counts, shifts, writes, and actual runtime.
10. **Choose a suitable algorithm.** For small \(I\), insertion sort is advantageous; for large data where \(I\) can be large, consider an \(O(n\log n)\) algorithm.

## 21. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Concluding insertion sort is always \(O(n^2)\) | Ignores that the number of shifts depends on \(I\) | Use \(T(n)=\Theta(n+I)\) |
| Assuming comparisons always equal inversions | Each iteration may add one terminating comparison | Distinguish successful comparisons from terminating comparisons |
| Counting an inversion multiple times | A pair is processed when inserting the rightmost element | Associate each pair with the iteration for the right element |
| Counting equal pairs as inversions | The standard definition uses \(>\) | Use strict inversions and shift condition \(>\) |
| Assuming changing the condition to \(\ge\) has no effect | Equal elements can pass each other | Check stability and redefine the count of shifted pairs |
| Counting only shifts, forgetting outer iterations | When \(I=0\), the algorithm still needs \(\Theta(n)\) work | Add the \(n\) component |
| Inferring the cost of all sorting algorithms from \(I\) | The one-to-one relation is specific to standard insertion sort | Identify the counted operation of the algorithm under analysis |
| Ignoring key-comparison cost | Keys can be strings or complex objects | Use an appropriate comparison-cost model |

## 22. Self-check exercises

### Exercise 1

Compute the inversion count of:

\[
A=[4,1,3,2].
\]

**Answer:** The inversions are \((4,1)\), \((4,3)\), \((4,2)\), \((3,2)\). Therefore \(I=4\).

### Exercise 2

For \(A=[3,1,2,5,4]\), how many old elements does insertion sort shift?

**Answer:** There are 3 inversions, so there are 3 shifts.

### Exercise 3

An array has \(n=100\) elements and \(I=80\). What is the time bound of insertion sort?

**Answer:** \(T(n)=\Theta(100+80)=\Theta(n+I)\). With \(I=80=O(n)\), the time in \(n\) is linear.

### Exercise 4

For a uniformly random permutation of \(n\) distinct elements, what is the expected inversion count?

**Answer:** \(\mathbb E[I]=\binom n2/2=n(n-1)/4\).

### Exercise 5

Why does an ascending array have inversion count 0, yet insertion sort still does not run in \(O(1)\)?

**Answer:** The algorithm still must traverse \(n-1\) elements and check the position of each element. The linear \(n\) component still exists.

### Exercise 6

The shift condition is \(A[j]\ge key\). Can two equal elements have their relative order changed?

**Answer:** Yes. An earlier equal element can be shifted right past the new element, so this version is not stable.

### Exercise 7

If an input has \(I=\Theta(n\log n)\), what is the insertion sort time?

**Answer:** \(T(n)=\Theta(n+I)=\Theta(n\log n)\).

## 23. Conclusion

Insertion sort maintains a sorted prefix and inserts each new element into its proper position by shifting larger elements to the right. With the strict shift condition \(>\), the algorithm is stable and each shift corresponds to one inversion of the initial input.

If \(I\) is the inversion count, the total number of shifts is \(I\), while the outer iterations contribute \(\Theta(n)\) work. Therefore:

\[
T(n)=\Theta(n+I).
\]

A sorted input gives \(I=0\) and linear time; a strictly decreasing input has \(I=n(n-1)/2\) and quadratic time; a random permutation has expected \(I=n(n-1)/4\), so average time is also quadratic. Inversion count is thus a direct measure for evaluating how well insertion sort adapts to input structure.
