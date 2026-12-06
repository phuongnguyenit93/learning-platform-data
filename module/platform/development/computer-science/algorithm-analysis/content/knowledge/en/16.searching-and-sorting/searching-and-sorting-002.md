# Binary search: comparison count and data access requirements

Binary search finds a key in a sorted sequence by repeatedly eliminating half of the interval that can still contain the key. Each iteration only needs to check the middle element of the interval. Because the interval size decreases exponentially, the number of checks grows logarithmically with the number of elements. However, the \(O(\log n)\) conclusion holds only when each access to the middle element and each key comparison has a cost consistent with the model being used.

An algorithm can perform \(O(\log n)\) comparisons and still not run in \(O(\log n)\) time if retrieving the middle element takes a long time, key comparison is expensive, or each access triggers a high-latency disk read. Therefore, analyzing binary search requires separating the number of comparisons, the number of data accesses, and the actual cost of each operation.

This lesson belongs to the **Searching and Sorting** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on comparison-count bounds, correctness invariants, random-access requirements, duplicate data, memory cost, and limitations of binary search across different storage types.

## 1. Prerequisite: the sequence must be sorted

Standard binary search assumes the sequence has a monotonic order. For non-decreasing order:

\[
A[0]\leq A[1]\leq\cdots\leq A[n-1].
\]

For each middle element \(A[mid]\):

- If \(A[mid]=x\), we have found the key \(x\).
- If \(A[mid]<x\), every element at an index less than or equal to \(mid\) is less than \(x\); we only need to search on the right.
- If \(A[mid]>x\), every element at an index greater than or equal to \(mid\) is greater than \(x\); we only need to search on the left.

The half-elimination argument is valid only because of monotonicity. If the sequence is unsorted, the relation between \(A[mid]\) and \(x\) does not tell whether elements on either side can contain \(x\).

For example, the sequence:

~~~text
[2, 5, 8, 12, 16, 23, 38]
~~~

is sorted in ascending order. If searching for \(16\), we can inspect the middle element and then continue only in the appropriate half. If changed to:

~~~text
[2, 23, 8, 12, 16, 5, 38]
~~~

then a comparison at the middle position no longer allows eliminating half of the sequence.

## 2. Binary search algorithm on a closed interval

A common version uses a closed index interval \([left,right]\):

~~~text
BINARY-SEARCH(A, x):
    left = 0
    right = length(A) - 1

    while left <= right:
        mid = left + floor((right - left) / 2)
        value = A[mid]

        if value == x:
            return mid
        else if value < x:
            left = mid + 1
        else:
            right = mid - 1

    return NOT-FOUND
~~~

If found, the algorithm returns an index whose value equals \(x\). If not found, the algorithm returns a result indicating absence.

### 2.1. Why compute mid this way?

The formula:

\[
mid=left+\left\lfloor\frac{right-left}{2}\right\rfloor
\]

avoids the overflow risk that can occur when computing directly:

\[
(left+right)/2.
\]

If left and right are very large integers, their sum can exceed the representable range even though each index is valid. Taking the difference first and then adding it back is generally safer, provided the numeric type can represent the difference.

### 2.2. When does the loop terminate?

If left is greater than right, the search interval is empty. At that point, no valid index can contain the key. The algorithm returns NOT-FOUND.

Each iteration eliminates at least the middle element from the unexamined interval:

- The right branch sets left = mid + 1.
- The left branch sets right = mid - 1.

Therefore, the interval shrinks strictly and eventually becomes empty or finds the key.

## 3. Loop invariant and proof of correctness

When searching for key \(x\), we maintain the invariant:

> If \(x\) is in the array, every position that can contain \(x\) still lies within the unexamined interval \([left,right]\).

A stronger statement for a non-decreasing sequence:

- Every index \(i<left\) has been eliminated because \(A[i]<x\).
- Every index \(i>right\) has been eliminated because \(A[i]>x\).

**Initialization:** initially left = 0, right = n - 1; the entire array lies within the unexamined interval, so no position has been wrongly eliminated.

**Maintenance:** place mid in the middle of the interval.

- If \(A[mid]<x\), since the array is non-decreasing, every \(i\leq mid\) has \(A[i]\leq A[mid]<x\). We can set left = mid + 1.
- If \(A[mid]>x\), every \(i\geq mid\) has \(A[i]\geq A[mid]>x\). We can set right = mid - 1.
- If equal to \(x\), returning mid is correct.

**Termination:** if the loop stops because left > right, the unexamined interval is empty. By the invariant, no position can still contain \(x\), so concluding not found is correct.

This proof relies on the sequence being sorted. If the input condition is not guaranteed, the invariant is not established and the algorithm has no correctness guarantee.

## 4. Number of iterations and number of comparisons

Let \(n\) be the initial number of elements. Each iteration retains at most about half of the remaining elements. If \(N_k\) is the maximum size of the interval after \(k\) iterations:

\[
N_k\leq\left\lfloor\frac{n}{2^k}\right\rfloor
\]

by a simple floor bound. After about \(\log_2 n\) iterations, the interval contains at most one element; at most one additional iteration handles it or terminates.

With an exact count of the maximum number of iterations for the closed-interval algorithm above:

\[
\boxed{h(n)=\lfloor\log_2 n\rfloor+1
=\lceil\log_2(n+1)\rceil,\quad n\geq1.}
\]

If \(n=0\), there are no iterations and the number of comparisons is 0.

Examples:

| Number of elements \(n\) | Maximum iterations |
|---:|---:|
| 1 | 1 |
| 2 | 2 |
| 3 | 2 |
| 4 | 3 |
| 7 | 3 |
| 8 | 4 |
| 15 | 4 |
| 16 | 5 |

Each iteration has one access to the middle element. Therefore, the number of element reads in the algorithm does not exceed \(h(n)\), if the value at the middle position is read once and stored in a local variable.

### 4.1. Counting key comparisons

The counting model must be stated clearly.

**Three-way comparison model:** a single comparison returns one of three outcomes: less than, equal to, or greater than. Then each iteration needs only one key comparison:

\[
C_{\mathrm{3-way}}(n)\leq h(n).
\]

**Binary comparison model:** the pseudocode checks using two separate expressions:

~~~text
if A[mid] == x:
    ...
else if A[mid] < x:
    ...
~~~

An iteration may perform one comparison if the equality check is true, or two comparisons if the equality check is false and then the less-than check is performed. Hence:

\[
C_{\mathrm{primitive}}(n)\leq2h(n).
\]

This is the number of relational comparisons at the language level. A data type may implement its comparison operator using multiple machine operations or multiple memory reads; actual cost also depends on the key type.

### 4.2. Best case and worst case

- Best case: the middle element on the very first iteration equals \(x\), requiring one access and one three-way comparison.
- Worst case: the algorithm reaches the maximum depth of the decision tree, requiring \(\Theta(\log n)\) iterations when \(n\) is large.
- Not found: the algorithm still reaches an empty interval; the number of iterations can reach the worst-case bound.

Therefore, for \(n\geq1\):

\[
T_{\mathrm{comparisons}}(n)=\Theta(\log n)
\]

in the worst case. The notation \(O(\log n)\) describes an upper bound; \(\Omega(\log n)\) describes a lower bound for comparison-based search in the worst case.

## 5. Step-by-step check-counting example

Given:

~~~text
A = [3, 7, 11, 15, 19, 23, 27, 31]
~~~

Search for \(23\):

| Step | left | right | mid | A[mid] | Action |
|---:|---:|---:|---:|---:|---|
| 1 | 0 | 7 | 3 | 15 | \(15<23\), move right |
| 2 | 4 | 7 | 5 | 23 | Found |

The algorithm performs two middle-element accesses and stops after two iterations.

Search for \(20\):

| Step | left | right | mid | A[mid] | Action |
|---:|---:|---:|---:|---:|---|
| 1 | 0 | 7 | 3 | 15 | Move right |
| 2 | 4 | 7 | 5 | 23 | Move left |
| 3 | 4 | 4 | 4 | 19 | Move right |

After the third step, left = 5, right = 4; the search interval is empty. The algorithm concludes \(20\) is not in the array.

The example shows that a successful search can stop early, while a failed search still needs checks to determine the position where the key would have appeared.

## 6. Lower bound: why is it impossible to do better than logarithmic in the comparison model?

Suppose the array has \(n\) distinct keys and the algorithm can search only by comparing the target key with keys in the array. A search outcome must distinguish:

- \(n\) found cases at each position.
- \(n+1\) intervals where the key may lie between two consecutive elements or at either end.

In the binary-search model using comparisons against a key at a node, a comparison can terminate if equal or branch to one of the two sides. A decision tree of height \(h\) contains at most:

\[
1+2+4+\cdots+2^{h-1}=2^h-1
\]

keys placed at comparison nodes. To accommodate \(n\) keys:

\[
n\leq2^h-1
\quad\Longrightarrow\quad
h\geq\lceil\log_2(n+1)\rceil.
\]

Hence, \(\Omega(\log n)\) comparisons are required in the worst case. Binary search achieves the \(O(\log n)\) bound, so it is asymptotically optimal in this comparison model.

The optimality conclusion does not say binary search is always fastest on all hardware. It says the worst-case order cannot be improved under the assumptions of the comparison model.

## 7. Finding the first position not less than the key (lower_bound)

When the array has duplicate elements, closed-interval binary search may return any position containing \(x\). Many problems need the first position with a value not less than \(x\).

Definition:

\[
lower\_bound(x)=\min\{i\mid A[i]\geq x\},
\]

or \(n\) if no index satisfies the condition.

We use the half-open interval \([left,right)\):

~~~text
LOWER-BOUND(A, x):
    left = 0
    right = length(A)

    while left < right:
        mid = left + floor((right - left) / 2)

        if A[mid] < x:
            left = mid + 1
        else:
            right = mid

    return left
~~~

When the loop terminates, left is the first position where the element is not less than \(x\). If the result equals \(n\), every element is less than \(x\).

### 7.1. Invariant of lower_bound

Throughout the algorithm:

- Every index \(i<left\) has \(A[i]<x\).
- Every index \(i\geq right\) has \(A[i]\geq x\).

If \(A[mid]<x\), since the sequence is increasing, every index not exceeding mid is less than \(x\), so increase left to mid + 1.

If \(A[mid]\geq x\), mid may be the answer or an earlier answer may exist to the left, so reduce right to mid.

When left = right, the two regions cover the entire array and the boundary is precisely the first position with value at least \(x\).

### 7.2. Number of iterations

The half-open interval has length:

\[
N=right-left.
\]

Each iteration reduces the length by at least half as an upper bound. The maximum number of iterations is still:

\[
\lceil\log_2(n+1)\rceil.
\]

After the loop, if it is necessary to confirm whether the key was found, check further:

~~~text
i = LOWER-BOUND(A, x)
found = (i < n and A[i] == x)
~~~

The final check requires at most one access and one equality comparison. Therefore, the number of boundary-finding iterations and the final comparison must be reported separately when counting precisely.

## 8. upper_bound and the interval containing duplicate keys

Definition:

\[
upper\_bound(x)=\min\{i\mid A[i]>x\},
\]

or \(n\) if there is no element greater than \(x\).

The algorithm is very similar to lower_bound, only changing the condition:

~~~text
UPPER-BOUND(A, x):
    left = 0
    right = length(A)

    while left < right:
        mid = left + floor((right - left) / 2)

        if A[mid] <= x:
            left = mid + 1
        else:
            right = mid

    return left
~~~

If there are keys equal to \(x\), their indices of occurrence lie in the half-open interval:

\[
[lower\_bound(x),upper\_bound(x)).
\]

Number of occurrences:

\[
count(x)=upper\_bound(x)-lower\_bound(x).
\]

Both boundary searches require \(O(\log n)\) comparisons and element accesses in the random-access array model.

Example:

~~~text
A = [1, 2, 2, 2, 4, 6, 6, 9]
~~~

For \(x=2\):

- lower_bound returns index 1.
- upper_bound returns index 4.
- The elements equal to 2 lie in [1, 4).
- The number of occurrences is \(4-1=3\).

## 9. Random-access requirements

The \(O(\log n)\) time analysis of binary search on an array relies on two main assumptions:

1. An element at an arbitrary index can be retrieved in \(O(1)\) time.
2. Comparing two keys has \(O(1)\) cost.

Arrays in the RAM model usually satisfy the first condition: the address of \(A[i]\) is computed from the base address plus offset \(i\) times element size. There is no need to traverse preceding elements.

If each retrieval of the middle element takes \(O(1)\), and there are \(O(\log n)\) retrievals:

\[
T(n)=O(\log n).
\]

If the cost of accessing the middle position is \(A(n)\), and the cost of comparing keys is \(C(n)\), a more general model is:

\[
T(n)=O(\log n\cdot(A(n)+C(n))).
\]

This is a simple bound when each access and comparison shares the same upper bound in terms of input size. If costs vary by position or by level, one must sum the cost per step:

\[
T(n)=\sum_{j=1}^{h(n)}
\bigl(A_j+C_j\bigr).
\]

A logarithmic number of comparisons does not automatically imply logarithmic running time.

## 10. Random-access arrays and linked lists

With an array:

- A[mid] can be accessed directly in \(O(1)\).
- The number of accesses is \(O(\log n)\).
- Total search time is \(O(\log n)\), if key comparison is also \(O(1)\).

With a linked list:

- To reach the middle node, one must follow pointers from a known node.
- There is no direct address calculation by index.
- Finding the middle node can take time linear in the length of the segment.

If each iteration scans from the start of the current segment to the middle of the segment, the number of traversal steps has the form:

\[
\frac n2+\frac n4+\frac n8+\cdots=O(n).
\]

Therefore, even though the number of comparisons is still \(O(\log n)\), total access time on a linked list can be \(O(n)\). If each step restarts from the head of the list to find the middle position, the cost can be even higher.

Linked lists are not suitable for taking advantage of binary search the way arrays do. If a key needs to be found in a list without an auxiliary index, sequential search is usually simpler and takes \(O(n)\) time.

## 11. Binary search trees and pointer-based access

In a binary search tree, each comparison at the current node indicates whether to go to the left or right subtree. There is no need to access a middle index in an array; we follow the child pointer of the node.

If the tree has height \(h\), search takes \(O(h+1)\) time. For a balanced tree, \(h=O(\log n)\); for a degenerate tree, \(h=O(n)\).

Therefore, one must distinguish:

- **Binary search on an array:** requires random access by index.
- **Search in a BST:** follows node links, with cost depending on tree height.

Both algorithms use the ordering property, yet have different data access models.

## 12. Key comparison cost is not always constant

If keys are fixed-width integers, comparison is usually treated as \(O(1)\) in the RAM model.

However, keys can be:

- Long character strings.
- Variable-length byte arrays or binary keys.
- Large integers requiring multiple machine words.
- Records requiring comparison across multiple fields.
- Objects with a custom comparison function.

If comparing two strings of length at most \(k\) characters, one comparison can take \(O(k)\) in the worst case, when having to read up to the last character before detecting a difference or confirming equality.

In that case:

\[
T(n,k)=O(k\log n)
\]

for binary search on an array with \(O(1)\) access, if each comparison takes \(O(k)\).

If key length varies across comparisons, it should be expressed as:

\[
T(n)=\sum_{j=1}^{h(n)}C_j
\]

where \(C_j\) is the comparison cost at the \(j\)-th step.

## 13. Binary search on external memory

When an array is too large to fit in RAM, accessing the middle index can trigger reading a data block from SSD or disk. The number of comparisons is still \(O(\log n)\), but the number of block reads and I/O latency must be analyzed separately.

If each probe of a middle position triggers a block read not yet in the buffer, binary search on a file may require \(O(\log n)\) block accesses. The latency of one I/O operation is usually much larger than a comparison in RAM.

Some structures specialized for external memory, such as B-trees, store many keys in a single node that fits into one block. Each downward step can eliminate a large fraction of the key space:

\[
T_{\mathrm{I/O}}=O(\log_B n),
\]

where \(B\) represents the number of items or keys that can be handled in one block under the appropriate model.

B-trees reduce the number of levels that must be read from disk compared to binary trees. This is why databases typically use B-trees or their variants to index large data.

## 14. Cache and access locality

In RAM, array access by index is considered \(O(1)\), yet actual cost also depends on CPU cache:

- Contiguous arrays have good spatial locality during sequential scans.
- Binary search jumps across distant positions, which can cause cache misses.
- When the array fits in cache, access cost is usually low.
- When the array is larger than cache, middle probes may wait on main memory.

Therefore, binary search has fewer comparisons than sequential search, yet is not necessarily always faster on very small arrays. Linear scanning can make better use of vectorization, prefetching, and cache.

Some variants such as branchless binary search or search on tiered/hierarchical layouts can reduce branch-prediction or cache-miss costs in certain environments. When choosing a variant, one needs to measure on actual data and hardware.

## 15. Cost of preparing sorted data

Binary search requires ordered data. If the data is initially unsorted, the sorting cost must be included:

\[
T_{\mathrm{prepare}}(n)=O(n\log n)
\]

for a typical efficient comparison-based sorting algorithm.

Afterward, each search query costs \(O(\log n)\). For \(q\) queries:

\[
T_{\mathrm{total}}(n,q)
=O(n\log n+q\log n).
\]

If only a few queries are performed, sequential scanning on unsorted data can be cheaper:

\[
O(qn).
\]

If the data is queried many times and changes rarely, the initial sorting cost can be amortized over many queries. If the data undergoes frequent insertions or deletions, maintaining order also has a cost and must be included in the model.

### 15.1. Estimating the break-even point

Compare the two strategies at the bound level:

\[
T_{\mathrm{sort+search}}\approx n\log n+q\log n,
\]

\[
T_{\mathrm{scan}}\approx qn.
\]

When \(n\) is large, sorting then searching can be advantageous if the number of queries is large enough to offset the preparation cost. This is only an asymptotic estimate; constants, query distribution, update cost, and cache can make the actual break-even point different.

## 16. Binary search on a monotonic condition

One does not necessarily have to search for a key present in an array. Binary search also finds the boundary of a monotonic condition.

Suppose a Boolean function \(P(i)\) has the pattern:

~~~text
false false false false true true true true
~~~

We want to find the first index where \(P(i)\) is true. The same lower_bound technique can be used:

~~~text
FIRST-TRUE(left, right):
    while left < right:
        mid = left + floor((right - left) / 2)

        if P(mid):
            right = mid
        else:
            left = mid + 1

    return left
~~~

The crucial condition is monotonicity: once \(P(i)\) is true, every larger index must also be true within the search domain. If the condition switches back and forth between true and false, one cannot safely eliminate half.

For example, in the problem of finding the minimum processing speed sufficient to finish jobs within a deadline, if increasing speed preserves the condition of finishing on time, we can find the first satisfying boundary using binary search on the answer.

## 17. Binary search on the answer

An optimization problem can be transformed into a feasibility check:

> For a candidate value \(k\), does there exist a solution satisfying the condition?

If monotonic with respect to \(k\), we can find the minimum or maximum value satisfying the condition using binary search.

For example, find the minimum capacity \(C\) to partition a sequence of jobs in order into at most \(m\) groups. If a capacity \(C\) is feasible, every larger capacity is also feasible. We find the smallest \(C\) by:

1. Determining a lower bound and an upper bound.
2. Checking the middle value.
3. If feasible, trying to decrease the upper bound.
4. If infeasible, increasing the lower bound.
5. Stopping at the boundary.

If the feasibility check costs \(F(n)\), total time is:

\[
O(F(n)\log R),
\]

where \(R\) is the width of the answer domain. One must not write only \(O(\log R)\) while omitting the cost of the checking procedure.

## 18. Binary search and multiple independent queries

A sequential binary search query has dependencies between iterations: the next middle position is determined only after knowing the current comparison result. Therefore, a single query has dependency depth \(\Theta(\log n)\).

If there are multiple independent queries, we can process them in parallel:

- Each processor searches for one key in the same sorted array.
- For \(q\) queries, total work is \(O(q\log n)\).
- If there are enough processors and shared data is accessed efficiently, queries can run concurrently.

However, concurrent accesses can cause cache or memory bandwidth contention. If the array resides outside main memory, many random queries can create heavy I/O load. Parallelism does not eliminate data access costs.

## 19. Boundary bugs and data types

A correct implementation must handle:

- Empty array.
- Single element only.
- Key smaller than all elements.
- Key greater than all elements.
- Key at the beginning or end.
- Multiple duplicate elements.
- Large index values risking overflow.

For a closed interval, the condition left <= right and update right = mid - 1 must be consistent. For a half-open interval, the condition left < right and update right = mid must be consistent. Mixing the two conventions often leads to skipped elements or infinite loops.

If floating-point numbers are used as keys, a consistent comparison order must be established. NaN values in many floating-point standards do not obey the usual ordering relation; if allowed, a total order must be defined or they must be excluded from the search data.

## 20. Comparing number of comparisons with number of accesses

In a RAM array with integer keys:

| Quantity | Worst-case bound |
|---|---:|
| Iterations | \(O(\log n)\) |
| Middle-element accesses | \(O(\log n)\) |
| Three-way key comparisons | \(O(\log n)\) |
| Primitive relational comparisons in two-branch code | \(O(\log n)\), at most about two per iteration |
| Auxiliary memory of iterative version | \(O(1)\) |

If each element read has cost \(A\), each comparison has cost \(C\), and the maximum number of iterations is \(h(n)\), a simple total bound is:

\[
T(n)=O(h(n)(A+C)).
\]

If keys are strings of length \(k\), \(C\) can be \(O(k)\). If data resides on disk, \(A\) must be measured in block reads or I/O time, and cannot be assumed by default to be \(O(1)\).

## 21. Empirical measurement

To evaluate binary search, one can measure separately:

- Number of iterations.
- Number of key comparisons.
- Number of middle-element reads.
- Average and high-percentile query times.
- Number of cache misses or block reads if tools allow.
- Effect of integer, short-string, and long-string keys.

One should compare at least three approaches on the same dataset:

1. Sequential search.
2. Binary search on a sorted array.
3. An appropriate index structure if the data is large or frequently updated.

Test data sizes from small to large, successful and failed queries, keys near the beginning/end, and uniformly distributed keys. If sorting beforehand is required, measure both preparation time and query time.

Empirical results reflect specific hardware, cache, compiler, and data types. Asymptotic analysis remains necessary to understand trends as \(n\) grows.

## 22. Workflow for analyzing a binary search problem

When encountering a problem, perform:

1. **Check monotonicity:** is the sequence sorted or is the test condition monotonic?
2. **Define the output:** need to find any position equal to the key, the first position not less than, the first position greater than, or a feasibility boundary?
3. **Choose the index interval:** use closed or half-open interval and stay consistent.
4. **Write the invariant:** precisely describe the eliminated region and the region that can still contain the answer.
5. **Prove progress:** each iteration must shrink the interval.
6. **Count iterations:** use interval length to deduce \(O(\log n)\).
7. **State the comparison model:** one three-way comparison or multiple relational comparisons in code.
8. **State the access model:** random-access array, linked list, RAM, or external memory.
9. **Account for key cost:** constant comparison or dependent on key length.
10. **Add preparation cost:** if sorting or index construction is required, include that cost in the total.
11. **Check edge cases:** empty array, duplicates, beginning/end, and index types.
12. **Measure when needed:** separate comparison count from cache misses and I/O.

## 23. Common mistakes

- **Using binary search on unsorted data:** middle comparison does not allow eliminating half of the sequence.
- **Assuming \(O(\log n)\) comparisons always means \(O(\log n)\) time:** access cost and key comparison cost must also be considered.
- **Applying it to a linked list as if random access existed:** getting the middle element requires traversing nodes.
- **Counting one iteration as always having only one primitive comparison:** code checking equality first and then less-than can perform two operations.
- **Confusing finding any occurrence with finding the first position:** with duplicate keys, lower_bound or upper_bound is needed.
- **Mixing closed and half-open intervals:** loop condition and boundary updates must follow the same convention.
- **Computing the midpoint via the sum of two indices that may overflow:** use the difference-first form.
- **Omitting sorting cost:** unordered data must pay preparation cost before searching many times.
- **Confusing amortized or expected bounds with worst-case bounds:** the comparison count of a query must be analyzed along the longest path.
- **Ignoring cache and I/O:** the number of logical accesses does not always equal the number of RAM or disk reads.

## 24. Self-check

**Question 1.** What is the most important condition to eliminate half of the interval after each comparison?

**Answer:** The sequence must be sorted in an appropriate order or the test condition must be monotonic over the search domain.

**Question 2.** For \(n\geq1\), what is the maximum number of iterations of closed-interval binary search?

**Answer:** \(\lfloor\log_2 n\rfloor+1=\lceil\log_2(n+1)\rceil\) iterations.

**Question 3.** Why can code checking A[mid] == x and then A[mid] < x perform two comparisons in one iteration?

**Answer:** If the equality check is false, the program must perform an additional less-than check to choose the direction.

**Question 4.** Which position does lower_bound return?

**Answer:** The first index with a value not less than the target key, or \(n\) if no such element exists.

**Question 5.** Why can binary search on an array be \(O(\log n)\), while on a linked list it has no such guarantee?

**Answer:** Arrays support \(O(1)\) random access by index; linked lists must traverse nodes to reach the middle of the interval, which can make total access cost linear.

**Question 6.** If comparing two string keys of length at most \(k\) characters, what can the time bound be?

**Answer:** \(O(k\log n)\) in the worst case, if each comparison requires \(O(k)\) and there are \(O(\log n)\) comparisons.

**Question 7.** Why are B-trees useful when data resides on disk?

**Answer:** Each node holds many keys fitting into a single block, so each block read eliminates a large portion of the search space; the number of I/O levels can drop to \(O(\log_B n)\).

**Question 8.** If data is unsorted and there is only one query, should one always sort and then binary search?

**Answer:** No. The \(O(n\log n)\) sorting cost can be larger than a single \(O(n)\) linear scan. One must consider the number of queries and data update costs.

## Conclusion

Binary search shrinks the search interval exponentially and requires at most \(\lceil\log_2(n+1)\rceil\) iterations for \(n\geq1\). On a sorted array with \(O(1)\) random access and \(O(1)\) key comparison, the number of comparisons, number of element accesses, and running time are all \(O(\log n)\). When duplicate keys exist, lower_bound and upper_bound determine the start and end boundaries of the region matching the key. If accessing the middle is costly, keys have variable length, or data resides outside RAM, actual cost must sum each read and comparison separately. Therefore, a complete analysis always states the sorting condition, access model, comparison model, data preparation cost, and output requirements.
