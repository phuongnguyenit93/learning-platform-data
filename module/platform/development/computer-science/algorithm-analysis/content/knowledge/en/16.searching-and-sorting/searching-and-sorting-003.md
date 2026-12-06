# Inserting into a sorted array and element shifting cost

A sorted array makes it efficient to locate the position of a key and read elements by index in constant time. However, when inserting an element into the middle of the array, the elements after the insertion position must shift right to create an empty slot. Therefore, the cost of insertion depends not only on finding the position, but also on the number of elements that must be moved.

If we use binary search, we can find the position in \(O(\log n)\) comparisons. However, with a contiguously stored array, making room at an arbitrary position can still require \(O(n)\) shifts. This is a classic example of an operation having multiple distinct cost components: searching, moving data, and updating the size or storage capacity.

This lesson analyzes how to insert into an ascending array, how to choose the position when duplicate keys exist, the exact number of shifts, best and worst cases, the impact of dynamic arrays, and the cost of multiple insertions. From this, we can evaluate when a sorted array is a suitable choice and when another data structure is needed.

## 1. Learning objectives

After this lesson, you can:

- Describe the condition for an array to remain sorted after an insertion.
- Determine the insertion position in an ascending array using linear search or binary search.
- Distinguish between inserting before equal keys and inserting after equal keys.
- Write an element-shifting algorithm in a safe order so that data is not overwritten.
- Compute the exact number of elements that must shift when inserting at a given position.
- Analyze the number of comparisons and the number of element writes or moves separately.
- Explain why binary search does not make middle-of-array insertion \(O(\log n)\).
- Evaluate best-case, worst-case, and expected costs by insertion position.
- Analyze multiple insertions and connect them to insertion sort.
- Compare array insertion with data structures that support frequent updates.

## 2. Sorted arrays and insertion position

Consider the ascending array:

\[
A=[2,5,8,12,17].
\]

We want to insert the key \(10\). For the array to remain ascending, the new element must lie after 8 and before 12.

The 0-based insertion position is:

\[
p=3.
\]

Before writing 10 at position 3, we must create an empty slot by shifting the elements from position 3 onward to the right:

\[
[2,5,8,12,17]
\]

\[
\Downarrow
\]

\[
[2,5,8,\_,12,17]
\]

\[
\Downarrow
\]

\[
[2,5,8,10,12,17].
\]

The resulting array remains ascending.

### 2.1. Definition of insertion position

Given an array \(A\) with \(n\) elements and a new key \(x\), we find a position \(p\) satisfying:

\[
0\le p\le n.
\]

Every element before \(p\) must precede \(x\) according to the ordering rule; every element from \(p\) onward must follow \(x\).

There are two common conventions when the array contains elements equal to \(x\):

- **lower bound:** the first position with a value greater than or equal to \(x\). Inserting here places the new element before elements equal to it.
- **upper bound:** the first position with a value greater than \(x\). Inserting here places the new element after all elements equal to it.

If equal elements need to preserve first-come order, upper bound is usually appropriate: the new element is placed after existing elements with the same key.

### 2.2. Example with duplicate keys

Given:

\[
A=[1,3,3,3,7].
\]

If we insert \(3\):

- lower bound returns \(p=1\), meaning inserting before all three 3s.
- upper bound returns \(p=4\), meaning inserting after all three 3s.

Both results keep the array non-decreasing. The difference lies in the relative order of elements with the same key.

If elements carry additional information such as arrival timestamp or task ID, choosing the position before or after equal keys can affect application stability.

## 3. Two cost components of an insertion operation

An insertion into a sorted array typically consists of two phases:

1. Find the appropriate position \(p\).
2. Shift elements from the end of the array down to position \(p\), then write \(x\) into the empty slot.

Let:

- \(n\): number of elements before insertion.
- \(p\): insertion position, with \(0\le p\le n\).
- \(C_{\text{search}}(n)\): cost of finding the position.
- \(C_{\text{shift}}(n,p)\): cost of shifting.

When the array has sufficient capacity, the total time has the form:

\[
T_{\text{insert}}(n,p)
=
C_{\text{search}}(n)
+
C_{\text{shift}}(n,p)
+
O(1).
\]

The number of elements from \(p\) to \(n-1\) is:

\[
n-p.
\]

All of those elements must shift one position to the right. Therefore:

\[
\boxed{\text{Number of elements to shift}=n-p}
\]

if moving one element has constant cost. For \(p<n\), the time of the shift loop is \(\Theta(n-p)\); if \(p=n\), the shift loop executes zero times.

The number of writes due to shifting is \(n-p\), followed by one write of the new key at position \(p\). The total number of element writes is:

\[
(n-p)+1.
\]

### 3.1. End-insertion case

If \(p=n\), there are no elements after it:

\[
n-p=0.
\]

We only need to write the new element at the end. The shifting cost is \(O(1)\), not counting the cost of finding the position and potential array resizing.

### 3.2. Front-insertion case

If \(p=0\), all \(n\) existing elements must shift right:

\[
n-p=n.
\]

The shifting cost is:

\[
\Theta(n).
\]

This is the case requiring the most moves for a single insertion into an array of \(n\) elements.

### 3.3. Middle-insertion case

If \(p\approx n/2\), the number of elements to shift is approximately:

\[
n-\frac n2=\frac n2.
\]

Therefore the cost is still:

\[
\Theta(n).
\]

A smaller constant factor in front of \(n\) does not change the asymptotic order.

## 4. Finding the position using linear search

With an ascending array, we can scan from left to right until we encounter an element that is no longer smaller than the new key.

To insert after equal keys, we find the upper bound:

~~~text
upper_bound_linear(A, x):
    i = 0

    while i < length(A) and A[i] <= x:
        i = i + 1

    return i
~~~

If we need to insert before equal keys, replace the condition \(A[i]\le x\) with \(A[i]<x\). Then the algorithm finds the lower bound.

### 4.1. Cost of linear search

If the insertion position is \(p\), the algorithm typically has to inspect about \(p+1\) elements when \(p<n\), or \(n\) elements if \(p=n\).

Therefore:

\[
C_{\text{search-linear}}(n,p)=O(p+1)
\]

and the worst-case bound is:

\[
O(n).
\]

If the new key is smaller than the first element, we can stop after the first comparison. If the new key is greater than or equal to every element, we must traverse the entire array.

### 4.2. Total cost when using linear search

When inserting at \(p\), the shifting phase requires \(\Theta(n-p)\) writes. The search phase requires at most \(O(p+1)\) comparisons.

With a left-to-right scan:

\[
T(n,p)=O(p+1+n-p+1)=O(n+1).
\]

In the typical case where we must find the position by scanning and shift in the array, the total time is \(O(n)\). Even when inserting at the front and only one comparison is needed, we still must shift \(n\) elements.

Linear search is simple and requires no assumption about random access beyond sequential reading, but it can use more comparisons than binary search.

## 5. Finding the position using binary search

Because the array is sorted, we can use binary search to find the lower bound or upper bound in:

\[
O(\log n)
\]

comparisons.

Upper bound version:

~~~text
upper_bound(A, n, x):
    lo = 0
    hi = n

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if A[mid] <= x:
            lo = mid + 1
        else:
            hi = mid

    return lo
~~~

After the loop, lo is the first position with a value greater than \(x\), or equal to \(n\) if all elements are no greater than \(x\).

The lower bound version differs only in the condition:

~~~text
lower_bound(A, n, x):
    lo = 0
    hi = n

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if A[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo
~~~

### 5.1. Why does binary search not eliminate the shifting cost?

Binary search determines the position \(p\) without scanning every element sequentially. However, the array still stores elements contiguously by index.

If \(p=2\) and \(n=1000\), the elements at positions 2 through 999 must move to the next position to create an empty slot. Finding the position quickly does not eliminate the requirement to preserve ordering and array contiguity.

Therefore:

\[
T(n,p)=O(\log n+n-p+1).
\]

In the worst case \(p=0\):

\[
T(n,0)=O(\log n)+\Theta(n)=\Theta(n).
\]

Thus, inserting at an arbitrary position in a sorted array still takes linear worst-case time, even when binary search is used.

### 5.2. When binary search is useful

Binary search is useful when:

- The number of comparisons is a significant cost.
- Keys are large objects or comparisons take a long time.
- Elements are usually inserted near the end, so the number of shifts is small.
- Many positions in the array must be located without necessarily shifting after each lookup.
- One wants to separate the positioning cost from the update cost.

If data-movement cost dominates, reducing the number of comparisons from \(O(n)\) to \(O(\log n)\) may not change the overall asymptotic order.

## 6. Complete insertion algorithm

Suppose the array is ascending, has capacity at least \(n+1\), and we want to insert after equal keys to preserve arrival order.

~~~text
insert_sorted(A, n, capacity, x):
    if n == capacity:
        report no free capacity

    p = upper_bound(A, n, x)

    for j = n down to p + 1:
        A[j] = A[j - 1]

    A[p] = x
    n = n + 1

    return n
~~~

In the pseudocode, upper_bound(A, n, x) searches over the range of n elements currently in use, i.e., the half-open interval [0, n); if n is 0, the function returns 0. capacity is the number of storable slots. If the array is full, a larger array must be allocated or inability to insert must be reported according to the structure's contract.

### 6.1. Why shift from right to left?

Suppose we want to open a slot at position \(p\). If we shift from left to right, when writing \(A[p+1]=A[p]\), the old element at \(p+1\) could be overwritten before it is copied.

Shifting from the end toward the front avoids that problem:

\[
A[n]\leftarrow A[n-1],
\]

\[
A[n-1]\leftarrow A[n-2],
\]

and continuing until:

\[
A[p+1]\leftarrow A[p].
\]

After shifting finishes, position \(p\) receives the new key.

A library function such as memmove can safely shift overlapping memory regions. memcpy must not be used for two overlapping regions if its contract does not permit it.

### 6.2. Invariant of the shift loop

When shifting from right to left, before each step at index \(j\):

- Elements with index greater than \(j\) have already been moved one position to the right.
- Elements at index less than or equal to \(j\) have not yet been overwritten.
- The original element at \(j-1\) is still intact to be copied to \(j\).

When the loop ends, all old elements in the range \([p,n-1]\) have been preserved in the range \([p+1,n]\). Position \(p\) is free and can receive \(x\).

## 7. Analyzing comparisons and shifts

One should not lump every operation into a single number without specifying the type of cost. With binary search and an array of sufficient capacity, we can separate:

| Component | Operation count by order |
|---|---:|
| Finding position via binary search | \(O(\log n)\) comparisons |
| Shifting the suffix | \(n-p\) moves |
| Writing the new element | 1 write |
| Updating the size | \(O(1)\) |

Total time:

\[
T(n,p)=O(\log n+n-p+1).
\]

If counting element data writes separately:

\[
W(n,p)=n-p+1.
\]

If linear search from the front is used, the number of comparisons depends on the position and has worst-case bound \(O(n)\). Even so, the number of shifts is still exactly \(n-p\).

### 7.1. Quantitative example

An array has \(n=8\) elements, and we insert at position \(p=3\).

The elements at indices 3, 4, 5, 6, 7 must shift right:

\[
n-p=8-3=5.
\]

There are 5 moves and one write of the new key. If the position is found with binary search, the search part needs only \(O(\log 8)\) comparisons.

### 7.2. Cost by position

| Insertion position | Elements shifted | Shifting cost |
|---|---:|---:|
| Front, \(p=0\) | \(n\) | \(\Theta(n)\) |
| About one quarter, \(p\approx n/4\) | \(\approx 3n/4\) | \(\Theta(n)\) |
| Middle, \(p\approx n/2\) | \(\approx n/2\) | \(\Theta(n)\) |
| End, \(p=n\) | 0 | No shift loop |

What determines the cost is the length of the suffix that must shift, not the index \(p\) in isolation.

## 8. Best, worst, and average cases

### 8.1. Best case

If the new key is greater than or equal to all existing keys and the convention is to insert after equal keys, the insertion position is:

\[
p=n.
\]

No elements need to be shifted. If we only need to check the last element to confirm we can append, the operation can take \(O(1)\) time when the array has spare capacity.

If binary search is still used to find the upper bound, the search part is \(O(\log n)\), even though the number of shifts is 0.

### 8.2. Worst case

If the new key is smaller than every element, the insertion position is \(p=0\). We must shift all \(n\) elements:

\[
T_{\text{shift}}(n)=\Theta(n).
\]

Binary search takes only \(O(\log n)\), so the total is still:

\[
T_{\text{worst}}(n)=\Theta(n).
\]

### 8.3. Expected case under uniform position

Suppose the insertion position \(p\) is uniformly distributed over the values \(0,1,\ldots,n\). The expected number of shifted elements is:

\[
\begin{aligned}
\mathbb E[n-p]
&=\frac{1}{n+1}\sum_{p=0}^{n}(n-p)\\
&=\frac{1}{n+1}\sum_{r=0}^{n}r\\
&=\frac{n}{2}.
\end{aligned}
\]

Therefore the expected number of shifts is:

\[
\Theta(n).
\]

If the new key has a uniform rank in a set of distinct keys and the insertion position can fall in any interval with equal probability, this result describes the average shifting cost under that model.

One should not assume every application has uniformly distributed insertion positions. If data typically arrives in ascending order, new elements may often be appended at the end. If data typically arrives in descending order, the front position may occur repeatedly.

## 9. Multiple insertions into the same array

The cost of a single insertion can be small or large depending on the position. When performing multiple insertions, the total number of shifts is the sum of the suffix lengths.

Suppose initially there are \(n_0\) elements. At the \(t\)-th insertion, the array currently has \(n_t\) elements and the insertion position is \(p_t\). The number of shifts is:

\[
M_t=n_t-p_t.
\]

After \(k\) insertions, the total number of shifts is:

\[
\boxed{M=\sum_{t=1}^{k}(n_t-p_t)}.
\]

This formula allows analysis according to the actual position distribution instead of assuming every insertion has the same cost.

### 9.1. Always inserting at the end

If new keys arrive in non-decreasing order and we insert after equal keys, each new element can be appended to the end.

Then:

\[
p_t=n_t,\qquad M_t=0.
\]

The total number of shifts is 0. If checking the last element to confirm ordering, each insertion needs only a constant number of comparisons. If always locating the position via binary search, the search part remains \(O(\log n_t)\).

### 9.2. Always inserting at the front

If every new key is smaller than all existing keys, the first insertion shifts \(n_0\) elements, the second shifts \(n_0+1\), and so on.

After \(k\) insertions:

\[
\begin{aligned}
M
&=n_0+(n_0+1)+\cdots+(n_0+k-1)\\
&=kn_0+\frac{k(k-1)}2.
\end{aligned}
\]

If \(k=\Theta(n_0)\), the total shifts are:

\[
\Theta(n_0^2).
\]

This is one of the situations that makes repeated front insertion into an array expensive.

### 9.3. Inserting at random positions

If the insertion position each time is nearly uniformly distributed in the current array, the expected number of shifts at step \(t\) is approximately \(n_t/2\).

With \(k\) insertions:

\[
\mathbb E[M]
\approx
\frac12\sum_{t=0}^{k-1}(n_0+t)
=
\frac{kn_0}{2}+\frac{k(k-1)}4.
\]

If \(k\) is of the same order as \(n_0\), the expected total shifts are \(\Theta(n_0^2)\).

This result depends on the nearly uniform position assumption. An application with a skewed key distribution can have substantially different cost.

## 10. Connection to insertion sort

Insertion sort maintains a sorted prefix at the front of the array. Each iteration takes the next element, finds its position in the sorted prefix, shifts larger elements to the right, and inserts the element into the empty slot.

This is precisely the operation of inserting into a sorted array repeated multiple times.

~~~text
insertion_sort(A):
    for i = 1 to length(A) - 1:
        x = A[i]
        j = i - 1

        while j >= 0 and A[j] > x:
            A[j + 1] = A[j]
            j = j - 1

        A[j + 1] = x
~~~

### 10.1. Already ascending array

If the input is already ascending, the while loop shifts no elements. Each iteration needs only one comparison to detect that the preceding element is not greater than the new key.

Total time:

\[
\Theta(n).
\]

### 10.2. Descending array

If the input is descending, each new element must go to the front of the sorted prefix. In iteration \(i\), up to \(i\) elements may be shifted.

Total number of shifts:

\[
1+2+\cdots+(n-1)
=
\frac{n(n-1)}2
=
\Theta(n^2).
\]

Therefore insertion sort has worst-case time \(\Theta(n^2)\).

### 10.3. Using binary search in insertion sort

Binary search can be used to find the insertion position in the sorted prefix. Then the number of comparisons drops to:

\[
O(n\log n)
\]

for the entire positioning process.

However, elements still must be shifted. In the worst case, the total number of shifts is still:

\[
\Theta(n^2).
\]

Therefore binary insertion sort can reduce the number of comparisons, but does not reduce the asymptotic order of the array shifting cost.

## 11. Array capacity and reallocation cost

A sorted array needs an empty slot in order to insert. If the array has capacity larger than the current number of elements \(n\), we can shift within the already allocated memory.

If:

\[
n=\text{capacity},
\]

the array has no room left. A larger memory block must be allocated, existing elements copied over, and then the insertion performed.

### 11.1. Cost of a single expansion

If a new array must be allocated and \(n\) elements copied, the expansion cost is:

\[
\Theta(n).
\]

Afterward, if inserting at position \(p\), another \(n-p\) elements must be shifted in the new array. The total is still \(O(n)\).

### 11.2. Dynamic arrays and amortized cost

Dynamic arrays typically grow capacity by a constant factor, such as doubling, when full. A single insertion that triggers expansion can take \(\Theta(n)\), but expansions in a long sequence of operations are sparse.

With a geometric growth strategy, the cost of appending at the end can be \(O(1)\) amortized per append.

However, two types of cost must be distinguished:

- **Capacity expansion:** copying cost caused by running out of space.
- **Shifting for middle insertion:** cost caused by needing to create a gap at position \(p\).

Amortizing expansion cost does not eliminate suffix shifting cost. If inserting at the front or middle of the array, the number of elements to shift is still \(n-p\).

## 12. Arrays and other data structures

Sorted arrays have the advantage of fast search and \(O(1)\) indexed access, but inserting in the middle takes linear time.

Choosing a data structure should be based on the operation mix:

| Structure | Search | Insertion | Indexed access |
|---|---:|---:|---:|
| Sorted array | \(O(\log n)\) | \(O(n)\) due to shifting | \(O(1)\) |
| Sorted linked list | \(O(n)\) | \(O(1)\) after finding position | \(O(n)\) |
| Balanced search tree | \(O(\log n)\) | \(O(\log n)\) | Typically not \(O(1)\) |
| Hash table | \(O(1)\) expected for key lookup | \(O(1)\) expected | Does not maintain order |

The bounds in the table are typical models and depend on the implementation.

### 12.1. When a sorted array is suitable

A sorted array is suitable when:

- The number of searches is much larger than the number of insertions or deletions.
- Data is typically built once and read many times.
- Indexed access and memory contiguity are important.
- New elements are usually added at the end.
- Multiple changes can be batched and applied together.

### 12.2. When to use another structure

If insertions and deletions at arbitrary positions are needed frequently, a balanced search tree may be more suitable because it maintains order without shifting an entire suffix.

A linked list has \(O(1)\) local linking or insertion once a pointer to the position is available, but finding the position is still \(O(n)\), and indexed access is slow.

No single structure wins on every operation type. Analyze the total workload of searches, insertions, deletions, traversals, and memory requirements.

## 13. Batch insertion of multiple elements

If many elements need to be added to a sorted array, inserting one element at a time can repeat shifting many times.

Suppose we have a sorted array of size \(n\) and a new batch of \(k\) elements.

If inserted one by one, the shifting cost can reach:

\[
O(kn+k^2)
\]

in the worst case, depending on the order of the new keys and the insertion positions.

If the new batch is also already sorted, we can build the resulting array by merging the two sequences:

~~~text
merge_sorted(A, B):
    i = 0
    j = 0
    C = empty array

    while i < length(A) and j < length(B):
        if A[i] <= B[j]:
            append A[i] to C
            i = i + 1
        else:
            append B[j] to C
            j = j + 1

    append remaining elements of A to C
    append remaining elements of B to C

    return C
~~~

Each element of both arrays is placed into the result once. Therefore:

\[
T_{\text{merge}}(n,k)=\Theta(n+k).
\]

Merging requires an additional result array of size \(n+k\), but avoids repeated shifting. If the new batch is not yet sorted, the batch can be sorted first and then merged; the cost of sorting the batch must be added.

## 14. Lower bound for insertion into a contiguous array

Under a contiguous array representation, if an element is inserted at position \(p\), every old element from \(p\) to \(n-1\) must appear at a new position greater by one to preserve order and avoid overwriting data.

There are \(n-p\) elements in this segment. If the cost model counts per-element writes, at least:

\[
\Omega(n-p)
\]

writes or moves are required.

The suffix-shifting algorithm performs exactly \(n-p\) moves, so it achieves a tight bound:

\[
\boxed{\text{Number of writes from shifting}=n-p}.
\]

For \(p<n\), the shifting cost is \(\Theta(n-p)\); at \(p=n\), no elements must shift. At the front position, the cost is \(\Theta(n)\). Binary search optimizes only the positioning component; it cannot remove the lower bound imposed by the contiguous representation.

This lower bound assumes we must maintain a contiguous array in order and count individual element moves. If the representation is changed to use gaps, trees, or segmented structures, the problem and cost model differ.

## 15. Procedure for analyzing an insertion operation

When analyzing an insertion into a sorted array, proceed in order:

1. **Identify the array order.** Ascending, descending, or a custom comparison rule?
2. **Identify the duplicate-key convention.** Insert before or after equal elements?
3. **Find the position \(p\).** Use linear search or binary search?
4. **Compute the suffix to shift.** The number of elements is \(n-p\).
5. **Determine the shifting method.** Shift from right to left or use a safe overlapping-region copy operation.
6. **Check capacity.** Does the array have a free slot or does it require reallocation?
7. **Separate cost types.** Comparisons, reads, writes, allocations, and copies.
8. **Examine best and worst positions.** End insertion may shift nothing; front insertion shifts everything.
9. **If there are multiple insertions, sum costs by each position.** Do not multiply by an arbitrary average cost if the position distribution is unspecified.
10. **Evaluate the data structure.** If middle insertions occur frequently, consider a structure that does not shift the entire suffix.

## 16. Common mistakes

- **Analyzing only the position-finding cost.** Insertion must also make space in the array.
- **Assuming binary search makes insertion \(O(\log n)\).** Shifting can still be \(O(n)\).
- **Failing to state the equal-element convention.** lower bound and upper bound produce different relative orders.
- **Shifting from left to right.** Can overwrite data that has not yet been copied.
- **Forgetting to check capacity.** A full array cannot accept another element without expanding.
- **Conflating reallocation with shifting.** These are two distinct cost sources; amortizing allocation does not eliminate shifting cost.
- **Using \(O(n)\) for every position without stating the number of shifted elements.** The more exact expression is \(n-p\).
- **Using the best-case bound to describe all insertions.** End insertion and front insertion have very different costs.
- **Assuming linked-list insertion is always fast.** Only insertion at an already-known position is \(O(1)\); finding the position can still be \(O(n)\).
- **Ignoring the total cost of multiple insertions.** Repeated front insertions can produce quadratic total shifting.
- **Not accounting for candidate or complex comparison cost.** If keys are long or comparisons are expensive, comparison counts should be evaluated separately.
- **Inserting elements one by one from an already-sorted batch.** Merging two sequences can reduce total work to linear in the input sizes.

## 17. Self-check exercises

### Exercise 1: Number of shifts

An array has 12 elements. Insert a new element at position \(p=5\). How many elements must shift?

**Solution.**

\[
n-p=12-5=7.
\]

7 elements shift one position to the right.

### Exercise 2: Inserting at the front and end

For an array with \(n\) elements, how many shifts occur when inserting at the front and at the end?

**Solution.**

- Front: \(p=0\), so \(n\) elements shift.
- End: \(p=n\), so 0 elements shift.

### Exercise 3: lower bound and upper bound

Given:

\[
A=[1,3,3,3,6].
\]

Find the lower bound and upper bound positions of key 3.

**Solution.** The lower bound is index 1, the first position with value at least 3. The upper bound is index 4, the first position with value greater than 3.

### Exercise 4: Is binary search enough?

An array has \(n\) elements. We use binary search to find the insertion position at the front of the array. What is the total complexity?

**Solution.** Finding the position takes \(O(\log n)\), but \(n\) elements must be shifted. Total:

\[
O(\log n)+\Theta(n)=\Theta(n).
\]

### Exercise 5: Total shifts under consecutive front insertions

Initially there are \(n\) elements. We insert \(n\) more keys, each new key smaller than every current key. What is the total number of shifts in asymptotic order?

**Solution.**

\[
M=n+(n+1)+\cdots+(2n-1).
\]

This is an arithmetic progression with \(n\) terms, so:

\[
M=\Theta(n^2).
\]

### Exercise 6: Expectation under uniform position

An insertion has position \(p\) uniformly distributed from 0 to \(n\). What is the expected number of shifted elements?

**Solution.**

\[
\mathbb E[n-p]
=
\frac{1}{n+1}\sum_{p=0}^{n}(n-p)
=
\frac n2.
\]

Therefore the expected shifting cost is \(\Theta(n)\).

### Exercise 7: Batch merging

A sorted array has \(n\) elements and a new sorted batch has \(k\) elements. Using the merge algorithm, what is the time?

**Solution.** Each element of both sequences is read and placed into the result once:

\[
T(n,k)=\Theta(n+k).
\]

This approach avoids inserting elements one by one and shifting suffixes repeatedly.

## 18. Conclusion

Inserting into a sorted array involves two cost components: finding the position and creating an empty slot. Binary search can reduce the number of comparisons to \(O(\log n)\), but when inserting at position \(p\), \(n-p\) elements must still be shifted in a contiguous array. Thus inserting at the front or middle can take \(\Theta(n)\), whereas inserting at the end requires no shifting.

When duplicate keys exist, lower bound places the new element before equal keys, while upper bound places it after them; this choice affects stability. For multiple insertions, the total cost must be computed as the sum of the lengths of the shifted suffixes. If new data is already sorted and added in batches, merging the two sequences can take only \(\Theta(n+k)\). When insertions and deletions at arbitrary positions occur frequently, another data structure better suited to the operation pattern should be considered.
