# Meet-in-the-middle search splitting and memory tradeoffs

Meet-in-the-middle (MITM), or the search-space splitting technique, is a way to solve certain combinatorial problems by separating choices into two groups, enumerating the results of each group, and then merging the two halves to find a global solution. Instead of inspecting every possible combination, the algorithm processes around \(2^{n/2}\) states in each half when there are n choices and a balanced split. In return, it usually must store an intermediate result set of exponential size.

The *Subset Sum* problem is a classic example. Given n integers and a target T, we must determine whether any subset has sum equal to T. Direct brute force checks \(2^n\) subsets. MITM splits the numbers into two halves, enumerates subset sums of each half, and then finds two sums adding up to T. Under a standard implementation, time is \(O(n2^{n/2})\) and memory is \(O(2^{n/2})\), ignoring arithmetic costs on integers with large bit lengths.

MITM does not turn a problem with an exponential solution space into a polynomial-time problem. It reduces the exponent of brute force by exploiting the ability to merge independent parts, often fitting when n is moderate yet the numeric value range is very large so that sum-based dynamic programming is inefficient. Choosing MITM or another method depends on element count, value range, available memory, output requirements, and the cost of generating/querying intermediate states.

In the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, we analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; we also examine lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement. This lesson belongs to the **Parameters and Data Properties** chapter and focuses on the MITM technique, especially the Subset Sum problem and the trade-off between time and memory.

After this lesson, you can:

- Describe the idea of splitting n choices into two groups and merging intermediate results.
- Construct the MITM algorithm for the Subset Sum problem.
- Prove completeness of merging the two halves.
- Analyze \(O(n2^{n/2})\) time and \(O(2^{n/2})\) memory.
- Use sorting and binary search, two pointers, or a hash table to merge sums.
- Reconstruct a subset, count subsets, or find a sum close to the target.
- Handle negative numbers, duplicate sums, integer overflow, and integer representation costs.
- Compare MITM with brute force, pseudo-polynomial dynamic programming, and parameterized techniques.
- Evaluate memory-reducing variants, parallel processing, and external-memory I/O.
- Choose an appropriate method based on n, value range, memory budget, and output requirements.

## 1. The idea of splitting the search space

Suppose a problem has n binary decisions. Each decision has two possibilities: pick or skip. The total number of configurations is:

\[
2^n
\]

Direct brute force visits every configuration. If each configuration requires O(n) to check, time can be \(O(n2^n)\).

MITM splits the n decisions into two groups A and B of nearly equal size:

\[
n_A=\left\lfloor\frac n2\right\rfloor,\qquad
n_B=\left\lceil\frac n2\right\rceil
\]

Each half has configuration count:

\[
2^{n_A},\qquad 2^{n_B}
\]

The algorithm generates results for each half and then pairs a result from A with a result from B. If the global condition can be checked by combining two summary values, we do not need to naively enumerate every pair.

### 1.1. Why does splitting reduce the number of states?

When n is even, each half has \(n/2\) elements. The total number of intermediate states to generate is:

\[
2^{n/2}+2^{n/2}=2^{n/2+1}
\]

Dropping the constant factor:

\[
O(2^{n/2})
\]

Compared to \(2^n\), the number of states drops sharply. Specifically:

\[
2^n=(2^{n/2})^2
\]

MITM trades inspecting a space whose size is the square of the intermediate array for generating and merging arrays of size around \(2^{n/2}\).

### 1.2. Not every problem can be merged

MITM is useful when the solution condition can be expressed in the form:

\[
F(a,b)=\text{true}
\]

where a is a result from half A, b is a result from half B, and each half can be summarized by a small amount of information.

For Subset Sum, the merge condition is simple:

\[
sum_A+sum_B=T
\]

If a problem has complex dependencies between decisions in the two halves, storing a single summary value may not suffice. In that case, a different decomposition must be found or MITM is unsuitable.

### 1.3. General steps

An MITM solution typically has four phases:

1. Split the decisions into two groups.
2. Enumerate possible states or results of each group.
3. Sort, hash, or index one intermediate result set.
4. Scan the remaining set to find a pair of results satisfying the global condition.

Cost depends on the number of states in each half, the size of each stored record, and the lookup cost during merging.

## 2. Modeling the Subset Sum problem

Given an integer sequence:

\[
a_1,a_2,\ldots,a_n
\]

and a target integer T. The Subset Sum decision problem asks whether there exists an index set \(S\subseteq\{1,\ldots,n\}\) such that:

\[
\sum_{i\in S}a_i=T
\]

or not.

We use indices to distinguish elements with the same value. For example, two elements both equal to 5 are still two separate choices; a subset may choose one, both, or neither.

### 2.1. Direct brute force

Each element has two choices. Hence there are \(2^n\) subsets.

Pseudocode:

    for each subset S of {1, ..., n}:
        total = sum(a[i] for i in S)
        if total == T:
            return YES, S
    return NO

If recomputing the sum from scratch for each subset, time can be \(O(n2^n)\). One can update the sum via Gray-code traversal or recursion to reduce per-state cost, yet the number of states remains \(2^n\).

### 2.2. Dynamic programming by sum

If all \(a_i\) are nonnegative and the target sum or total sum of all elements S is small enough, dynamic programming can be used:

\[
dp[s]=\text{whether sum }s\text{ can be formed from the considered elements}
\]

For each element x, update sums in descending order so the same element is not reused multiple times:

    dp[0] = true

    for x in a:
        for s from S down to x:
            dp[s] = dp[s] OR dp[s - x]

Time is \(O(nS)\), and memory can be O(S), where S is the sum bound to consider.

This method depends on the numeric value S. If numbers are binary-encoded and S is very large relative to input representation length, \(O(nS)\) may be infeasible. MITM depends mainly on n, not linearly on T or the sum of numbers, aside from arithmetic costs.

### 2.3. When is MITM worth considering?

MITM is typically worth considering when:

- n is small enough that \(2^{n/2}\) states can be stored or processed.
- Numeric values can be very large.
- Dynamic programming by sum has too wide a state space.
- \(2^n\) brute force is too large.
- The solution condition can be split into two intermediate results and merged.

MITM is still an exponential algorithm in n. It is useful in the moderate-size regime, not a general polynomial solution for Subset Sum.

## 3. Splitting the sequence into two halves

We split the sequence into:

\[
A=(a_1,\ldots,a_{n_A})
\]

and:

\[
B=(a_{n_A+1},\ldots,a_n)
\]

Every subset S of the full sequence can be uniquely represented as a pair:

\[
S=S_A\cup S_B
\]

where \(S_A\subseteq A\), \(S_B\subseteq B\), and the two index sets from the two halves are disjoint.

The sum of S is:

\[
sum(S)=sum(S_A)+sum(S_B)
\]

Thus, the Subset Sum condition becomes:

\[
sum(S_A)+sum(S_B)=T
\]

### 3.1. Enumerating sums of half A

Set:

\[
L_A=\{sum(X):X\subseteq A\}
\]

There are \(2^{n_A}\) subsets, so the list has exact size \(2^{n_A}\) records if duplicate sums are kept.

### 3.2. Enumerating sums of half B

Similarly:

\[
L_B=\{sum(Y):Y\subseteq B\}
\]

The list has \(2^{n_B}\) records.

### 3.3. Why keep duplicate sums?

If only checking existence, some duplicate-sum records can be dropped if subset reconstruction is not needed. However, if needed to:

- Count subsets.
- Reconstruct a subset by indices.
- Count ways to form a sum.
- Distinguish choices of elements with equal values.

then occurrence count information or an appropriate representative must be kept.

For example, A = [2,2]. Two distinct subsets {first element} and {second element} both have sum 2. If only one value 2 is stored without count, solutions will be undercounted.

## 4. Enumerating subset sums

There are many ways to generate all subset sums. A recursive approach is usually easy to understand and needs only stack depth O(k) when the half under consideration has k elements.

### 4.1. Pick-or-skip recursion

For each element, we have two branches:

- Skip the element: keep current sum unchanged.
- Pick the element: add value to sum and add index to selection mask.

Pseudocode:

    function enumerate(i, current_sum, mask):
        if i == k:
            output (current_sum, mask)
            return

        enumerate(i + 1, current_sum, mask)

        enumerate(
            i + 1,
            current_sum + values[i],
            mask with bit i set
        )

    enumerate(0, 0, empty_mask)

Each leaf corresponds to one subset. The recursion tree has \(2^k\) leaves and \(O(2^k)\) nodes, so enumeration time is \(O(2^k)\) additions/record writes in a model where each arithmetic operation and record write costs O(1).

The recursion stack has depth O(k). If storing all results, output memory is O(2^k).

### 4.2. Enumerating without storing masks

If only existence checking is needed and returning the subset is unnecessary, each record can store only the sum. When a matching sum pair is found, we know a solution exists, yet cannot reconstruct indices without a way to rebuild them.

One can rerun the enumeration to find the matching subset, or store masks from the start. Omitting masks reduces record size yet complicates reconstruction.

### 4.3. Bitmask traversal

A subset of k elements can be represented by a k-bit integer. Bit i equals 1 if element i is selected.

For bitmask mask, the sum is:

\[
sum(mask)=\sum_{i:\ bit_i(mask)=1}a_i
\]

One can compute the sum from a previous mask by clearing the lowest set bit:

\[
sum(mask)=sum(mask\setminus\{i\})+a_i
\]

where i is the cleared bit position.

If storing a sum table for all masks, O(2^k) memory is needed. If merely iterating in Gray-code order, each consecutive mask changes only one bit, so the sum can be updated with a single addition or subtraction. One must ensure the changed bit index is identified correctly.

### 4.4. Masks have width limits

If using a fixed-width integer type to store masks, the bit count of that type limits how many elements can be represented. For a half larger than word width, multi-word types, bitsets, or index lists must be used.

One must not assume an arbitrary n-bit mask always fits in one O(1) machine integer.

## 5. Decision algorithm via sorting and binary search

A standard implementation stores all subset sums of B, sorts them, and then for each sum x of A checks whether \(T-x\) appears.

### 5.1. Pseudocode

    right_sums = enumerate_all_subset_sums(B)
    sort(right_sums)

    for left_sum in enumerate_all_subset_sums(A):
        needed = T - left_sum

        if binary_search(right_sums, needed):
            return YES

    return NO

If subset reconstruction is needed, each element of right_sums stores both the sum and corresponding mask; side A must also retain or regenerate its mask when a match is found.

### 5.2. Why is binary search correct?

After sorting \(L_B\), binary search checks whether the required value \(T-x\) is in the list.

If y is found, we have:

\[
x+y=T
\]

Because x is the sum of a subset of A and y is the sum of a subset of B, the union of the two subsets is a subset of the entire sequence with sum equal to T.

Conversely, suppose there exists a subset S with sum T. Partition S into \(S_A\) and \(S_B\). Set \(x=sum(S_A)\), \(y=sum(S_B)\). Then:

\[
x+y=T\Rightarrow y=T-x
\]

x is generated while traversing A and y is in list \(L_B\). Binary search will find y. Thus the algorithm misses no solutions.

### 5.3. Pseudocode with solution reconstruction

    right_records = enumerate (sum, mask) for every subset of B
    sort right_records by sum

    for each (left_sum, left_mask) from subsets of A:
        needed = T - left_sum
        pos = lower_bound(right_records, needed)

        if pos exists and right_records[pos].sum == needed:
            right_mask = right_records[pos].mask
            return YES, combine(left_mask, right_mask)

    return NO

When combining masks, bit positions of half B must be shifted so they do not collide with indices of half A. If storing index lists instead of masks, concatenating the two index lists suffices.

## 6. Time and memory analysis

Set:

\[
m_A=2^{n_A},\qquad m_B=2^{n_B}
\]

Enumerating A's sums takes O(m_A). Enumerating B's sums takes O(m_B). Sorting list B takes:

\[
O(m_B\log m_B)
\]

For each sum of A, binary searching in B takes \(O(\log m_B)\), so total query cost is:

\[
O(m_A\log m_B)
\]

Total time:

\[
\boxed{
O(m_A+m_B\log m_B+m_A\log m_B)
}
\]

With a balanced split, \(n_A,n_B\approx n/2\), we have:

\[
m_A,m_B=\Theta(2^{n/2})
\]

and:

\[
\log m_B=\Theta(n)
\]

Therefore:

\[
\boxed{T(n)=O(n2^{n/2})}
\]

Memory to store list B is:

\[
\boxed{S(n)=O(2^{n/2})}
\]

if each record has O(1) machine-word size and only one half is stored in the sorted table.

### 6.1. Why is there a factor of n?

The number of states is \(2^{n/2}\), yet each state may need a binary search taking O(log \(2^{n/2}\)) comparisons. Since this logarithm is O(n), time is O(n \(2^{n/2}\)).

In notation commonly used for exponential algorithms, one may write:

\[
O^*(2^{n/2})
\]

The \(O^*\) notation hides polynomial factors in n. It does not mean exact running time is \(2^{n/2}\).

### 6.2. Comparison with brute force

| Method | Typical time | Auxiliary memory |
|---|---:|---:|
| Direct brute force | \(O(2^n)\) to \(O(n2^n)\), depending on update and check | O(n) or O(1) besides state |
| MITM, sort + binary search | \(O(n2^{n/2})\) | \(O(2^{n/2})\) |
| DP by sum | \(O(nS)\) | O(S) |
| Bitset DP | Depends on bits representing sum and bit-shift ops | Depends on S |

No method is always best. MITM reduces time compared to brute force yet uses exponential memory; DP by sum can be good if S is small.

### 6.3. Arithmetic cost

The analysis above assumes sums and addition/subtraction cost O(1). If numbers have B bits or intermediate sums have many bits, large-integer arithmetic is no longer constant.

Let C(B) be the cost of a B-bit addition/subtraction. Then enumeration cost can increase by C(B), and comparison/sorting also depend on the bit length of sums.

In the bit model, one must count:
- Bit length of each \(a_i\).
- Maximum bit length of subset sums.
- Cost of integer addition, subtraction, and comparison.
- Byte capacity of each record.

## 7. Merging with two pointers

If both sum lists are stored and sorted, sum pairs can be found using two pointers.

Sort \(L_A\) and \(L_B\) in ascending order. Place i at the start of A and j at the end of B.

- If \(L_A[i]+L_B[j]=T\), a solution is found.
- If the sum is less than T, increment i to try a larger A sum.
- If the sum is greater than T, decrement j to try a smaller B sum.

Pseudocode:

    sort(left_sums)
    sort(right_sums)

    i = 0
    j = len(right_sums) - 1

    while i < len(left_sums) and j >= 0:
        total = left_sums[i].sum + right_sums[j].sum

        if total == T:
            return YES, combine(left_sums[i], right_sums[j])

        if total < T:
            i = i + 1
        else:
            j = j - 1

    return NO

### 7.1. Why do two pointers not miss any solution?

Both lists are sorted.

If the current sum is less than T, keeping the current A element and decreasing index j can only yield B sums smaller than or equal to the current one. Pairs with B at position j or beyond can no longer reach T with the current A in the direction of increasing sums; we must try a larger A, so increment i.

If the current sum is greater than T, keeping the current B and increasing i can only make the sum larger. We must try a smaller B, so decrement j.

Each step eliminates at least one row or column of the sum-pair matrix without eliminating any unexamined solution pair. Thus, the algorithm terminates in O(m_A+m_B) steps and finds a pair if one exists.

### 7.2. Memory trade-off

Two pointers reduce merging cost from \(O(m_A\log m_B)\) down to O(m_A+m_B), yet both lists must be stored and sorted.

With two balanced halves, memory remains O(\(2^{n/2}\)), though the constant factor can be substantially larger than storing only one list.

### 7.3. Is storing masks necessary?

If solution reconstruction is needed, each sum should carry a mask or index list. If only a YES/NO decision is needed, storing only sums can save space.

If multiple subsets share the same sum, two pointers still find one sum pair. To count all solutions, groups of equal values and their occurrence counts must be handled, rather than simply advancing pointers one by one.

## 8. Using a hash table to merge sums

Another approach is storing sums of B in a hash table. For each sum x of A, look up key \(T-x\).

Pseudocode:

    right_set = hash_set()

    for each subset of B:
        right_set.insert(subset_sum)

    for each subset of A:
        needed = T - subset_sum
        if right_set.contains(needed):
            return YES

    return NO

### 8.1. Expected complexity

If the hash table behaves well and lookup/insert take O(1) expected time, expected running time is:

\[
O(2^{n_A}+2^{n_B})
\]

with O(\(2^{n_B}\)) memory.

This is an expected bound under the hashing model and assumptions on hash-function distribution/behavior. It should not be presented as a worst-case bound for every hash-table implementation.

### 8.2. Worst case

If many keys collide or the hash table degrades severely, lookup time can increase. A sorted structure with binary search usually gives a clearer worst-case bound, albeit with an added logarithmic factor.

The choice depends on:
- Whether worst-case guarantees are needed or expected time is acceptable.
- Cost of hashing large integers.
- Record capacity.
- Memory and collision-handling method.
- Reproducibility requirements.

### 8.3. Counting subsets

If counting subsets with sum T is needed, the hash table can store frequencies:

\[
freq_B[y]=
\#\{Y\subseteq B:sum(Y)=y\}
\]

For each subset X of A, add:

\[
freq_B[T-sum(X)]
\]

to the answer. This correctly counts distinct subsets sharing the same sum.

Use a sufficiently wide integer type for the answer since the number of subsets can be up to \(2^n\).

## 9. Reconstructing a solution

If the problem only asks whether a subset exists, YES/NO can be returned. If a list of elements summing to T is needed, enough information must be retained to reconstruct both halves.

### 9.1. Storing masks alongside sums

Each record of half B has the form:

\[
(sum_B,mask_B)
\]

While traversing half A, we keep:

\[
(sum_A,mask_A)
\]

When finding:

\[
sum_A+sum_B=T
\]

we combine the two masks.

### 9.2. Converting masks to global indices

If A contains indices 0 to \(n_A-1\) and B contains indices \(n_A\) to n-1, bit i of mask_B corresponds to global index \(n_A+i\).

We can:
- Left-shift mask_B by \(n_A\) bits and OR with mask_A, if the bit type supports sufficient width.
- Or iterate over each bit and build an index list.
- Or store the two masks separately in the result.

### 9.3. Proving the reconstructed solution is valid

When a matching record pair is found, each mask represents a valid subset of the corresponding half. The two halves are disjoint in indices. The sum of the union equals the sum of the two records, namely T.

Therefore, the returned result is a valid subset.

### 9.4. Reconstructing without storing masks

One can store less information and rerun the enumeration algorithm to find the mask having the recorded sum. However, this increases time and requires accurately identifying which record was chosen.

Another option is saving checkpoints or predecessor structures. Any memory-saving approach that discards information can increase reconstruction cost; that must be included in total time.

## 10. Optimization variants using MITM

Once the two sum lists exist, many different problems can be solved by changing the merge operation.

### 10.1. Finding the largest sum not exceeding T

The problem asks for:

\[
\max\{sum(S):sum(S)\leq T\}
\]

For each sum x from A, we need the largest sum y in B such that:

\[
y\leq T-x
\]

If B is sorted, use binary search to find the largest element not exceeding threshold \(T-x\). Update the answer with x+y.

This is a predecessor query on a sorted list.

### 10.2. Finding the sum closest to T

If the goal is finding the sum closest to T, for each x of A, find the element y in B closest to \(T-x\). Use lower_bound to find the first element not smaller than \(T-x\), then check both that element and the element immediately before it.

Update:

\[
best=\min(best,|x+y-T|)
\]

If returning the subset is needed, retain the mask for the chosen record.

### 10.3. Partition problem

Given nonnegative numbers, divide them into two groups to minimize the absolute difference between the two group sums. Let the total sum of all numbers be W. If one group has sum s, the difference is:

\[
|W-2s|
\]

We need s closest to W/2, either bounded above or on either side. MITM can generate subset sums of both halves and then search for a sum closest to W/2.

This problem is directly related to Subset Sum and is a common application of search-space splitting.

### 10.4. Counting subsets with sum T

Use sum frequencies in half B. For each subset A with sum x, add the count of subsets B with sum \(T-x\).

If duplicate sums exist, frequencies must be kept. One must not deduplicate the list into a unique set if the goal is counting ways.

### 10.5. Constraint on number of selected elements

If exactly k elements must be chosen, each record can additionally store the count of selected elements:

\[
(sum,count,mask)
\]

When merging, combine only records satisfying:

\[
count_A+count_B=k
\]

Lists can be grouped by count to reduce pairs to inspect. Cost depends on the number of groups and lookup method within each group.

## 11. Handling negative numbers, zeros, and duplicate sums

MITM for Subset Sum does not require numbers to be nonnegative if using only sum enumeration and searching for \(T-x\).

### 11.1. Negative numbers

If negative numbers exist, subset sums can be negative. Sorting and binary search still work because integer ordering remains well-defined.

Do not use sum-indexed DP from 0 to S without shifting the state range for negative sums. MITM avoids needing a state array over the entire sum range.

### 11.2. Zeros

An element equal to 0 creates two distinct choices contributing 0 to the sum: pick or skip.

If only checking existence, this does not affect correctness. If counting subsets, each 0 can double the number of ways when no other constraints exist.

### 11.3. Duplicate sums

Different subsets can yield the same sum. Three ways to handle depending on requirements:

- Keep all sum and mask records.
- Merge by sum while keeping frequencies.
- Merge by sum and keep one representative mask if only one solution is needed.

Do not pick a merging strategy before determining what the output requires.

### 11.4. Integer overflow

Subset sums can exceed the limits of the integer type used for storage. Overflow corrupts comparisons and binary search, leading to wrong conclusions.

Estimate a sum bound:

\[
\left|\sum_{i\in S}a_i\right|
\leq\sum_{i=1}^{n}|a_i|
\]

Choose a sufficiently wide integer type or arbitrary-precision integers. If using big integers, include bit-operation costs in the analysis.

## 12. Choosing how to split the two halves

A balanced split typically minimizes the maximum state count:

\[
\max(2^{n_A},2^{n_B})
\]

which is minimized when \(n_A\) and \(n_B\) are nearly equal.

### 12.1. Why split evenly?

If n = 2k, the two halves have k elements, each generating \(2^k\) states.

If split into k-1 and k+1, the maximum state count is \(2^{k+1}\), double that of a balanced split. Memory to store the larger half also doubles.

Therefore, when per-element and per-state costs are comparable, a balanced split is the natural choice.

### 12.2. When the two halves have different costs

Cases may arise where:
- One half has elements with larger representations.
- One half has states easier to compress.
- One side can be generated online.
- One side can use an existing index.
- One side has higher state-evaluation cost.

In such cases, splitting element count evenly is not necessarily optimal. Optimize based on record size, generation time, and storage capacity, not element count alone.

### 12.3. Which half to store?

If using the strategy of storing one list and scanning the other half, the stored list determines memory. To reduce memory, store the smaller half. Yet if the halves are very skewed, the number of queries from the larger half can increase running time.

Overall balancing is a trade-off among:
- Number of stored records.
- Number of queries.
- Sorting cost.
- Size per record.

## 13. Time and memory trade-offs

Classical MITM has complexity of the form:

\[
T=O^*(2^{n/2}),\qquad S=O^*(2^{n/2})
\]

where \(O^*\) hides polynomial factors. This is one point on the time-memory trade-off curve.

### 13.1. Storing only one side

Store B's sums, sort, then generate each sum of A and look up. This avoids holding all of list A.

Memory remains around \(2^{n/2}\), yet constants and record count can drop by nearly half compared to storing both lists.

### 13.2. Storing both sides

Storing both lists enables two pointers after sorting. Merge time is linear in record count after sorting, yet memory increases.

### 13.3. Hash table

A hash table can reduce expected merge cost, yet carries overhead for buckets, pointers, metadata, and allocation. A record in a hash map can be larger than a plain integer in a contiguous array.

### 13.4. Compressing records

Memory can be reduced by:
- Storing only sums if solution reconstruction is unnecessary.
- Using the narrowest safe integer type.
- Storing masks as bitsets.
- Sorting a contiguous integer array instead of multi-field objects.
- Merging duplicate sums and keeping frequencies when appropriate.

Every compression technique must retain enough information for output requirements.

### 13.5. Advanced memory-reduction techniques

Some advanced Subset Sum algorithms organize pair sums in sorted order using heaps and generate them on demand rather than storing the full list. The Schroeppel–Shamir family of algorithms is a well-known example: it achieves \(O^*(2^{n/2})\) time with \(O^*(2^{n/4})\) memory in the corresponding Subset Sum model.

This is a more complex technique than basic MITM. The idea is splitting into four small groups, generating pair sums in order, and using a priority structure to iterate over combined sums without storing all of them simultaneously. When citing this bound, state the exact problem variant, arithmetic model, and polynomial factors hidden in \(O^*\).

### 13.6. Practical memory can become the bottleneck before time

A list of \(2^{n/2}\) integers does not occupy only the space of its values. If each record is a runtime object, there are headers, pointers, alignment, and allocator overhead.

Therefore, estimate:

\[
Memory\approx
N_{\text{records}}\times
Bytes_{\text{per record}}
\]

and add sorting memory, temporary copies, stack, input, and output.

## 14. MITM vs. dynamic programming and input parameters

Choosing MITM or DP depends on two different quantities:

- n: number of elements or decisions.
- S or U: sum/value range to consider.

### 14.1. When the sum range is small

If all numbers are nonnegative and S is small, sum-based DP takes O(nS) time and O(S) memory. When S is much smaller than \(2^{n/2}\), DP usually wins.

### 14.2. When the sum range is very large

If numbers have very large values while n is moderate, sum-based DP may be infeasible because states up to S are needed. MITM does not need to build an S-sized array; it creates only \(2^{n/2}\) sums.

### 14.3. When n is large

If n is large, even \(2^{n/2}\) can exceed time or memory limits. Then examine:
- Is there another small parameter?
- Is there special structure in the data?
- Can approximations or heuristics be used?
- Can the sum range be reduced via gcd or normalization?
- Is there a better specialized algorithm for the input case?

MITM is a tool, not the default solution for every Subset Sum instance.

### 14.4. Preliminary decision table

| Input characteristics | Direction usually worth trying |
|---|---|
| Small n, large sum range | MITM or pruned brute force |
| Moderate n, \(2^{n/2}\) fits in memory | MITM |
| Small S, nonnegative numbers | DP by sum or bitset DP |
| Large n, special structure | Exploit structure or parameterization |
| Error tolerated | Approximation or randomized algorithm |
| Very tight memory | Time-space trade-off variant or external-memory algorithm |

These are initial selection guidelines. Measure and analyze according to the specific application constraints.

## 15. Parameterized analysis

MITM is usually viewed as an exponential algorithm in element count n, yet it can be useful when n is a small parameter of the application.

If time is:

\[
T(n)=O(n2^{n/2})
\]

then reducing n by a small amount can reduce time dramatically. However, the algorithm is still not polynomial in n.

### 15.1. Parameterization

In parameterized analysis, we can view n as a parameter k and express time as:

\[
T(N,k)=f(k)\cdot N^c
\]

MITM for Subset Sum has exponential time in the number of split elements. If n itself is the entire input size, it remains an exponential algorithm. If the problem also has another size N and n is a small parameter, the parameterized view can help evaluate feasibility.

### 15.2. Bit size of data

An input with n integers, each B bits, has representation length roughly nB bits. MITM creates \(2^{n/2}\) sums. If B is large, each sum may need O(B+log n) bits.

Therefore, bit memory can be:

\[
O(2^{n/2}(B+\log n))
\]

and arithmetic cost can depend on B. One should not report only record count while ignoring the size of each sum.

### 15.3. Inputs with equal elements or repeated structure

If many elements are equal, there can be many duplicate sums. Merging by sum and keeping frequencies can reduce practical table size.

However, the worst case can still have \(2^{n/2}\) distinct sums. Do not replace the worst-case bound with the post-merge size observed on a single dataset.

## 16. Parallelizing MITM

The two halves can be enumerated independently, so MITM has natural parallelization opportunities.

### 16.1. Parallel enumeration

Partition the mask space of A and B into segments. Each worker generates sums for one segment. Then merge or sort the lists.

Total work of the enumeration step remains:

\[
O(2^{n_A}+2^{n_B})
\]

With enough processors, wall-clock time can drop, though coordination, data writing, and merging costs must be counted.

### 16.2. Parallel sorting

Sum lists can be sorted in parallel. Work and span of parallel sorting depend on the specific model and algorithm.

Do not conclude time is O(log n) merely because there are many workers. Account for processor count, total work, and span.

### 16.3. Parallel querying

Once list B is sorted, queries \(T-x\) from subsets of A can be processed independently. Queries can be batched across multiple workers.

If only finding one solution is needed, workers can stop early when one worker succeeds, though result synchronization and cancelling remaining workers must be handled. If counting all solutions, all results must be aggregated.

### 16.4. Parallel memory

If each worker builds its own list region, total memory remains the sum of list sizes. Adding workers does not reduce the number of states to generate, and can increase memory overhead due to per-worker buffers.

If data is large, consider batching, writing intermediate results to disk, and stream merging.

## 17. I/O cost and large intermediate data

MITM generates an intermediate result set that can be very large. When this set does not fit in RAM, read/write costs can dominate.

### 17.1. Writing sum lists to disk

One can:
1. Generate sums in batches.
2. Write batches to files.
3. Sort each batch in RAM.
4. Use external merge sort to merge.
5. Perform queries on the sorted list or merge two streams.

This reduces RAM requirements yet increases I/O operations and implementation complexity.

### 17.2. External merge

If M records fit in RAM and there are m records in total, sorted runs can be created and merged block by block. The number of read/write passes depends on run count, block size, and buffer memory.

Do not report only O(m log m) comparisons while ignoring data-transfer cost if lists reside outside RAM.

### 17.3. Querying on sorted streams

If both sum lists are sorted on disk, streaming two pointers can be used. Each record is read sequentially, avoiding random access.

If using binary search on a huge file, each query can cause multiple random I/Os. Sequential stream merging can be more efficient even when comparison counts are similar.

### 17.4. Record format

A record can contain sum and mask. Choose a fixed representation or one that serializes efficiently. Storing only sums shrinks data yet may require an extra computation pass to reconstruct solutions.

The cost of writing and reading all records is part of the algorithm's total cost.

## 18. Implementation bugs and correctness

MITM often looks simple yet is prone to bugs at split boundaries, masks, and duplicate sums.

### 18.1. Missing the empty subset

The empty subset has sum 0. If the problem allows selecting zero elements, sum 0 must be included in both lists.

If T = 0, the empty subset may be a valid solution. If a non-empty subset is required, add a condition to exclude the empty solution.

### 18.2. Index mismatch between the two halves

Masks of half B usually start from local bit 0. During reconstruction, bit i must be mapped to global index \(n_A+i\).

Without index shifting, wrong elements may be returned even though the computed sum is right.

### 18.3. Wrong binary search condition

For binary search, define clearly whether searching for:
- Exact equality.
- First element not smaller than x.
- Last element not larger than x.

These variants differ at boundaries. For optimization problems, finding predecessor or successor often requires checking adjacent elements around the lower_bound position.

### 18.4. Improperly deduplicating sums

If only one solution is needed, one representative mask per sum may be kept. If counting solutions, frequencies must be kept. If all solutions are needed, all masks or a structure capable of generating them must be kept.

### 18.5. Not checking for integer overflow

If sums overflow, sorted order may no longer reflect true arithmetic order. Binary search then becomes unreliable.

### 18.6. Mis-analyzing sorting cost

Sorting m records takes O(m log m) comparisons, not O(m). Because \(\log m=\Theta(n)\) when \(m=2^{n/2}\), keep the factor of n unless using \(O^*\).

## 19. Empirical measurement of MITM

A useful benchmark should separate each phase rather than measuring only total time.

Record:
- Data-splitting time.
- Number of states generated in each half.
- Sum-enumeration time.
- Sorting time.
- Merging/querying time.
- Number of times a solution is found.
- Peak memory.
- Bytes written/read if using disk.
- Bit width of the largest sum.
- Solution reconstruction and output time.

### 19.1. Stepping n incrementally

Since state count grows as \(2^{n/2}\), increasing n by 2 doubles the number of states in each half under a balanced split.

Measuring across multiple n helps identify growth rate and memory thresholds. Do not extrapolate from a few small points while ignoring the point where the system begins swapping or hitting I/O.

### 19.2. Test datasets

Include:
- Random positive numbers.
- Mixed negative and positive numbers.
- Many zeros.
- Many duplicate elements.
- Very large value ranges.
- Inputs with and without solutions.
- Solutions appearing early or discovered only at the end.

If the algorithm stops immediately upon finding a solution, traversal order can affect actual runtime. For fair comparisons, state traversal rules and data-generation seeds clearly.

### 19.3. Measuring actual memory

Measure bytes of the sum arrays, not just element counts. In object-oriented languages, per-record overhead can be substantial. Compare:
- Contiguous integer arrays.
- Record arrays (sum, mask).
- Hash maps.
- Compressed records.
- Intermediate lists on disk.

### 19.4. Independent correctness checks

For small inputs, cross-check MITM against brute force to verify:
- A solution is found when one exists.
- YES is not reported when none exists.
- The reconstructed subset sums to exact T.
- Solution count is accurate.
- Cases with negative numbers, zeros, and duplicate sums.

Cross-checking on small sets tests the implementation, not the complexity proof. Correctness proofs require the two-half partition argument from earlier sections.

## 20. Workflow for designing a meet-in-the-middle solution

When applying MITM, perform:

1. **Identify the choice space.** There are n decisions; how many states per decision?
2. **Find a decomposition.** Can decisions be split into two groups and each group summarized?
3. **Choose stored info.** Sum, mask, count, cost, or other attributes?
4. **Split evenly.** Minimize the largest list size, unless memory or other costs dictate otherwise.
5. **Enumerate states.** Ensure every subset is generated exactly once.
6. **Choose merge structure.** Sort + binary search, two pointers, hash map, or another structure.
7. **Prove completeness.** Every global solution must correspond to a pair of examined states.
8. **Prove soundness.** Every accepted pair must produce a valid solution.
9. **Compute time.** Sum enumeration, sorting, querying, reconstruction, and I/O.
10. **Compute memory.** Count records, byte sizes, temporary copies, and peak memory.
11. **Check data types.** Ensure sums and masks do not overflow.
12. **Compare alternatives.** Place MITM alongside sum DP, brute force, and approximation algorithms.
13. **Measure empirically.** Record per-phase time and actual memory.
14. **Report limits.** State the maximum n handleable under the current resource budget.

## 21. Self-check exercises

### Exercise 1: State count

A problem has 20 binary decisions. If split evenly into two halves, how many subsets does each half have?

**Reference answer:**

\[
2^{10}=1024
\]

Each half has 1,024 subsets; in total 2,048 records are generated before merging.

### Exercise 2: Uneven split

For n = 20, split into 8 and 12 elements. What is the maximum state count and how does it compare to an even split?

**Reference answer:** The larger half has \(2^{12}=4096\) states; an even split needs only \(2^{10}=1024\) states in each half. The largest list grows fourfold.

### Exercise 3: Merge condition

For Subset Sum with target T, if half A's sum is x, what sum must be searched in half B?

**Reference answer:**

\[
T-x
\]

because \(x+y=T\).

### Exercise 4: Completeness

Why does MITM not miss a solution subset?

**Reference answer:** Every global subset splits uniquely into a part in A and a part in B. The two corresponding sums appear in the two lists and satisfy \(sum_A+sum_B=T\), so lookup will find that pair.

### Exercise 5: Complexity

For even n, each half's list has \(m=2^{n/2}\) elements. How much time does sorting one list and binary searching for every element of the other half take?

**Reference answer:**

\[
O(m\log m)=O(n2^{n/2})
\]

plus enumeration cost of the same or lower order.

### Exercise 6: Memory

If only half B's sum list is stored and half A is scanned online, what is the main auxiliary memory?

**Reference answer:** O(\(2^{n/2}\)) records under a balanced split, plus O(n) for stack and auxiliary data.

### Exercise 7: Duplicate sums

A = [2,2]. How many subsets form sum 2?

**Reference answer:** Two distinct subsets: picking the first element or picking the second element. If merging sums, keep frequency 2 to count accurately.

### Exercise 8: Negative numbers

Does MITM using sorting and searching for \(T-x\) require all numbers to be nonnegative?

**Reference answer:** No. Sums can be negative; integer order and binary search remain valid if arithmetic does not overflow and the list is sorted in arithmetic order.

### Exercise 9: Optimizing sum not exceeding T

For each sum x of A, which element must be found in the sorted list B?

**Reference answer:** The largest element not exceeding \(T-x\), i.e., the predecessor of that threshold.

### Exercise 10: DP or MITM

If n = 30 while sum S is only a few thousand, which method is worth considering?

**Reference answer:** DP by sum is usually worth considering because O(nS) can be small. MITM is another option, yet generates around \(2^{15}\) states per half.

### Exercise 11: Counting solutions

Why can one not store only unique sums in a hash set when counting subsets with sum T?

**Reference answer:** Many distinct subsets can produce the same sum. Frequencies of each sum must be stored to multiply and add the corresponding counts.

### Exercise 12: Two-pointer trade-off

Two pointers after sorting both lists reduce merge cost to O(m_A+m_B). At what cost?

**Reference answer:** Both lists must be stored and sorted, so memory and sorting cost can be larger than storing one side and using binary search.

### Exercise 13: Big-integer cost

If each sum has B bits, why can addition not always be treated as O(1)?

**Reference answer:** Multi-bit integer addition has cost depending on B in the bit model. Arithmetic cost and bytes per record must be counted.

### Exercise 14: External-memory data

If the sum list does not fit in internal memory, what must be added to the analysis?

**Reference answer:** Batch write/read cost, external sort, block transfer count, and sequential/random access. Counting only RAM comparisons is not enough.

## 22. Key takeaways

Meet-in-the-middle splits n decisions into two groups, enumerates results for each group, and merges them to satisfy a global condition. For Subset Sum, every subset splits uniquely into two parts and the global sum equals the sum of the two component sums. We can sort one list and binary search in O(n \(2^{n/2}\)) time and O(\(2^{n/2}\)) memory; or sort both lists and use two pointers for linear merging after sorting.

MITM reduces the exponent compared to \(2^n\) brute force, yet remains an exponential algorithm requiring substantial memory. DP by sum can be better if the sum range is small; MITM is often useful when n is moderate and numeric values are large. Choosing an algorithm should be based on both element count and value-range size.

When implementing, determine whether solution reconstruction or counting all solutions is required so you decide whether to store masks, frequencies, or sums only. Handle empty subsets, negative numbers, zeros, duplicate sums, overflow, and mask limits properly. If memory is insufficient, consider batched generation, external-memory I/O, or memory-reduced variants; if multiple processors exist, account separately for work, span, and total memory.

A complete analysis must include enumeration, sorting, merging, reconstruction, big-integer arithmetic, and I/O. MITM is a deliberate trade-off: trading memory to reduce search time, then selecting data structures and partitioning suited to the practical budget.
