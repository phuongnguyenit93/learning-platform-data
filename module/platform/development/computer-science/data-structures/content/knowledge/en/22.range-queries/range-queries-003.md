# Prefix Sums and Sum Queries on Immutable Data

Suppose an application stores daily revenue and needs to answer thousands of questions like "what is the total revenue from day 12 to day 40?". If every query adds up each element in the range, a single query can take time proportional to the range length. When the data **does not change after building the index**, we can precompute a **prefix sum array** to answer every sum query in constant time.

The idea is to store the sum from the beginning of the array up to each position. The sum over any range is obtained as the difference of two prefix sums, as the elements preceding the range cancel out. We pay a one-time O(n) build cost and use O(n) extra memory in exchange for O(1) per query.

This lesson belongs to the **Range Queries** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/space complexity to choose suitable structures. This lesson focuses on **prefix sums and sum queries on static arrays**, index conventions, formula proofs, and when to switch to a structure that supports updates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define prefix sums and construct a prefix sum array from an input array.
2. Consistently use the half-open convention [l, r) to represent ranges.
3. Compute a range sum in O(1) via the difference of two prefix sums.
4. Accurately convert between half-open ranges and closed ranges [l, r].
5. Handle empty ranges, array prefixes, array suffixes, and negative elements.
6. Analyze the total cost of q queries on a static array.
7. Explain why updating one element changes many prefix sums.
8. Choose among prefix sums, Fenwick trees, or segment trees based on workload.
9. Identify integer overflow and floating-point precision risks.
10. Extend the idea to prefix XOR and two-dimensional prefix sums.

## 2. The Static Array Sum Query Problem

Given the array:

```text
A = [4, -2, 7, 1, -3, 5]
```

The application needs to answer queries:

- Sum of elements from position 1 to before position 5.
- Sum of the first three elements.
- Sum of the entire array.
- Sum of a range containing no elements.

If each range is summed directly, a query of length k takes O(k). With q queries, total time can reach O(qn) when ranges have length near n.

**Static array** in this lesson means the values are not modified throughout the lifetime of the prefix sum index. We can read and query repeatedly, but if an element changes, the old prefix sum array is no longer valid.

## 3. Definition of the Prefix Sum Array

For an array A with n elements, define:

\[
P[0]=0
\]

and:

\[
\boxed{P[i+1]=P[i]+A[i]\quad (0\le i<n).}
\]

Equivalently:

\[
P[k]=\sum_{i=0}^{k-1}A[i].
\]

Thus P[k] is the sum of the first k elements, i.e., A[0] through A[k-1]. Array P has n+1 elements:

```text
A:  index    0    1    2    3    4    5
    value    4   -2    7    1   -3    5

P:  index    0    1    2    3    4    5    6
    value    0    4    2    9   10    7   12
```

Each value is computed sequentially:

- P[0] = 0.
- P[1] = 0 + 4 = 4.
- P[2] = 4 + (-2) = 2.
- P[3] = 2 + 7 = 9.
- P[4] = 9 + 1 = 10.
- P[5] = 10 + (-3) = 7.
- P[6] = 7 + 5 = 12.

P[0] = 0 is a crucial anchor: it allows representing sums starting from the beginning of the array without a separate special case.

## 4. Why Does a Range Query Use the Difference of Two Prefix Sums?

We use the half-open range convention [l, r): include elements with indices from l to r-1, excluding A[r].

By definition:

\[
P[r]=A[0]+A[1]+\cdots+A[l-1]+A[l]+\cdots+A[r-1]
\]

and:

\[
P[l]=A[0]+A[1]+\cdots+A[l-1].
\]

Taking the difference, the sum before l cancels out:

\[
P[r]-P[l]=A[l]+A[l+1]+\cdots+A[r-1].
\]

Therefore:

\[
\boxed{\operatorname{sum}(l,r)=P[r]-P[l].}
\]

Only two array reads and one subtraction are needed, so a query takes O(1) time.

### Example

With:

```text
A = [4, -2, 7, 1, -3, 5]
P = [0,  4,  2, 9, 10, 7, 12]
```

The sum of range [1, 5) is:

\[
A[1]+A[2]+A[3]+A[4]=-2+7+1-3=3.
\]

Using prefix sums:

\[
P[5]-P[1]=7-4=\boxed{3}.
\]

There is no need to iterate over the four elements in the range.

## 5. Half-Open Convention [l, r) Helps Avoid Off-by-One Errors

A half-open range consists of indices:

\[
l,l+1,\ldots,r-1.
\]

The range length is r-l. This convention provides several benefits:

- An empty range is naturally represented by [k, k).
- An array prefix is [0, r).
- The full array is [0, n).
- A suffix starting at l is [l, n).
- The formula is always P[r] - P[l].

Validity conditions:

\[
0\le l\le r\le n.
\]

Examples:

| Range | Included elements | Sum |
|---|---|---:|
| [0, 0) | No elements | 0 |
| [0, 3) | 4, -2, 7 | 9 |
| [2, 5) | 7, 1, -3 | 5 |
| [0, 6) | Full array | 12 |
| [5, 6) | 5 | 5 |
| [6, 6) | No elements | 0 |

In particular, P[r] always exists because the prefix array has n+1 elements, even when r=n.

## 6. Converting from Closed Ranges [l, r]

Some problem statements use closed ranges, meaning both endpoints are included:

\[
A[l]+A[l+1]+\cdots+A[r].
\]

To use the half-open formula, convert:

\[
[l,r]\quad\longrightarrow\quad[l,r+1).
\]

Hence:

\[
\boxed{\operatorname{sumClosed}(l,r)=P[r+1]-P[l].}
\]

For example, the sum of closed range [1, 4]:

\[
P[5]-P[1]=7-4=3.
\]

When an API accepts left and right, document clearly whether right is inclusive or exclusive. Do not mix both conventions in the same codebase.

## 7. Building Prefix Sums in O(n)

We only need a single loop:

```text
BUILD-PREFIX(A):
    n = length(A)
    P = array of n+1 zeros

    for i from 0 to n-1:
        P[i+1] = P[i] + A[i]

    return P
```

Each element is read and added exactly once:

- Build time: O(n).
- Auxiliary space: O(n) for array P.
- Sum query: O(1).

No sorting or tree construction is needed. Element order is preserved.

## 8. Python Implementation with a PrefixSum Class

A small class can encapsulate the prefix data and validate index boundaries:

```python
class PrefixSum:
    def __init__(self, values):
        self.n = len(values)
        self.prefix = [0] * (self.n + 1)

        for i, value in enumerate(values):
            self.prefix[i + 1] = self.prefix[i] + value

    def sum_range(self, left, right):
        """Return sum(values[left:right]) using a half-open range."""
        if not (0 <= left <= right <= self.n):
            raise IndexError("invalid range")
        return self.prefix[right] - self.prefix[left]

    def sum_closed(self, left, right):
        """Return sum(values[left:right+1]) using inclusive endpoints."""
        if not (0 <= left <= right < self.n):
            raise IndexError("invalid closed range")
        return self.sum_range(left, right + 1)

    def total(self):
        return self.prefix[self.n]
```

Example:

```python
values = [4, -2, 7, 1, -3, 5]
ps = PrefixSum(values)

print(ps.sum_range(1, 5))   # 3
print(ps.sum_range(0, 3))   # 9
print(ps.sum_closed(1, 4))  # 3
print(ps.sum_range(2, 2))   # 0: empty range
print(ps.total())           # 12
```

The class does not keep a copy of values because after construction, queries only need the prefix array. This also means PrefixSum represents a **snapshot at initialization time**. If the input list changes later, results in ps do not update automatically.

## 9. Handling Negative Elements

Prefix sums do not require all elements to be non-negative. Prefix sums can rise or fall:

```text
A = [5, -8, 4, -1]
P = [0, 5, -3, 1, 0]
```

Sum of range [1, 4):

\[
P[4]-P[1]=0-5=-5.
\]

Matches:

\[
-8+4-1=-5.
\]

This is an important distinction from certain sliding-window techniques that rely on non-negativity to expand or shrink a window monotonically by sum. Prefix sums still compute range sums when negative numbers are present.

Do not assume P is always increasing. If negative numbers exist, consecutive prefix sums can decrease.

## 10. Empty Ranges and Edge Cases

Under the half-open convention, range [k,k) has sum:

\[
P[k]-P[k]=0.
\]

This is the natural behavior of addition: the sum of an empty set is the identity element 0.

Cases to test:

1. Empty array: n=0, prefix is [0], total sum is 0.
2. Empty range at start: [0,0).
3. Empty range in middle: [k,k).
4. Empty range at end: [n,n).
5. Single element: [i,i+1).
6. Full array: [0,n).
7. Range with negative or zero sum.
8. Invalid boundaries such as l<0, r>n, or l>r.

An API can raise an error, use assertions, or return an appropriate result type on invalid boundaries. Maintain a consistent contract; do not silently clamp boundaries, as that hides caller bugs.

## 11. Multiple Queries: When Are Prefix Sums Worth It?

Comparing two approaches for q queries:

| Approach | Preprocessing | Per query | Total time |
|---|---:|---:|---:|
| Direct scan per range | O(1) | O(k) for range length k, up to O(n) | Up to O(qn) |
| Prefix sum | O(n) | O(1) | O(n+q) |

If there is only a single short query, building prefix sums may not pay off. When there are many queries on the same static array, the preprocessing cost is amortized.

For example, n=1,000,000 and q=100,000:

- Direct scanning per query can require roughly 10^11 additions when ranges have length near n.
- Prefix sums need roughly 10^6 additions to build, followed by roughly 10^5 subtractions for the queries.

This is the benefit of **trading preprocessing time and memory for fast queries**.

## 12. Prefix Sums Are a Snapshot: What Happens When Data Changes?

Suppose:

```text
A = [4, -2, 7, 1]
P = [0,  4,  2, 9, 10]
```

If we update A[1] from -2 to 3, every prefix ending after position 1 changes:

```text
new A = [4, 3, 7, 1]
new P = [0, 4, 7, 14, 15]
```

Specifically:

- P[0] and P[1] are unchanged.
- P[2], P[3], P[4] all increase by 5.

An update at index i changes every P[k] with k>i. Hence:

- Updating a single element directly in the prefix array: O(n) worst case.
- Rebuilding the entire prefix: O(n).
- If updates occur frequently, static prefix sums are no longer suitable.

Do not modify A and keep using the old P as if they were still in sync.

## 13. Choosing Prefix Sum, Fenwick Tree, or Segment Tree?

Three structures suit different workloads:

| Structure | Build | Range sum query | Single-element update | When suitable |
|---|---:|---:|---:|---|
| Prefix sum | O(n) | O(1) | O(n) if updating prefix index | Immutable data, many queries |
| Fenwick tree (BIT) | O(n) or O(n log n) depending on build | O(log n) | O(log n) | Point updates and prefix/range sum queries |
| Segment tree | O(n) | O(log n) | O(log n) | Updates and flexible range queries |

If the array is immutable, prefix sums are usually the simplest and fastest choice for sum queries. If values change frequently, a Fenwick tree or segment tree allows updates without rebuilding the entire sum array.

You do not need a segment tree simply because a problem involves "range queries." Consider whether the data changes and which operations must be supported.

## 14. Prefix Sums and Cancellation

The formula P[r]-P[l] works because addition has an inverse operation, subtraction:

\[
(a_0+\cdots+a_{r-1})-(a_0+\cdots+a_{l-1})
=a_l+\cdots+a_{r-1}.
\]

More generally, subtracting two prefixes works for associative combine operations that have a suitable inverse (a group), such as:

- Integer sum: inverse is negation/subtraction.
- Sum modulo M: additive inverse is subtraction modulo M.
- Bitwise XOR: XORing a prefix with an earlier prefix cancels out bits appearing twice.

Two plain prefixes cannot simply be "subtracted" to get range minimum or range maximum. min and max lack a corresponding inverse to strip away the prefix before l.

This is why prefix sums solve **range sum** well, but do not automatically solve every type of range query.

## 15. Prefix XOR: A Close Variant

Definition:

\[
X[0]=0,\qquad X[i+1]=X[i]\oplus A[i].
\]

Then:

\[
\boxed{\operatorname{xor}(l,r)=X[r]\oplus X[l].}
\]

Since a XOR a = 0 and a XOR 0 = a, the shared prefix cancels out.

Example:

```text
A = [3, 5, 6]
X = [0, 3, 6, 0]

Range XOR [1, 3):
X[3] XOR X[1] = 0 XOR 3 = 3
5 XOR 6 = 3
```

Prefix XOR is often used in range XOR and maximum subarray XOR problems. Distinguish XOR from arithmetic sum; you cannot swap addition for XOR in part of a formula without changing its meaning.

## 16. Application: Range Average and Length Normalization

Once we have the range sum, the average of a non-empty range [l,r) is:

\[
\operatorname{avg}(l,r)=\frac{P[r]-P[l]}{r-l}.
\]

Condition r>l prevents division by zero.

For example, revenue across days [2,5) has sum 5 and spans 3 days, so the average is 5/3.

Prefix sums also support:

- Total visits within a time interval.
- Total exam points across a range of questions.
- Total inbound/outbound inventory across an index interval.
- Quickly computing sums for multiple windows of varying lengths.

If a weighted average is needed, store a prefix of weights and a prefix of value × weight, then divide the weighted sum by the range weight sum (when the denominator is non-zero).

## 17. Application: Finding Subarrays with Sum Equal to K

Prefix sums are also the foundation for finding subarrays with sum K.

If the subarray from l to before r has sum K:

\[
P[r]-P[l]=K
\quad\Longleftrightarrow\quad
P[l]=P[r]-K.
\]

While scanning each prefix P[r], we can use a hash map to count how many prior prefixes equal P[r]-K. This handles negative elements as well, whereas sliding windows based on monotonic sums are generally unsuitable when negative numbers exist.

Pseudocode:

```text
count = 0
frequency = {0: 1}
prefix = 0

for x in A:
    prefix += x
    count += frequency.get(prefix - K, 0)
    frequency[prefix] = frequency.get(prefix, 0) + 1
```

This application combines **prefix sums and a hash map**; the prefix array itself remains the direct tool for answering static range sums.

## 18. Extension: Two-Dimensional Prefix Sums

For a matrix A with n rows and m columns, we can build a 2D prefix sum:

\[
P[i+1][j+1]
=A[i][j]+P[i][j+1]+P[i+1][j]-P[i][j].
\]

P[i][j] is the sum of the rectangle from the top-left corner down to before row i and column j.

Sum of the half-open rectangle [r1,r2) × [c1,c2):

\[
\boxed{
\begin{aligned}
S={}&P[r2][c2]-P[r1][c2]\\
&-P[r2][c1]+P[r1][c1].
\end{aligned}
}
\]

The top-left intersection is subtracted twice, so it must be added back once. This is the inclusion-exclusion principle.

Building takes O(nm) time and space; each rectangle query takes O(1). This is a direct extension of 1D prefix sums, keeping the same principle of "precompute to query using boundaries."

## 19. Numeric Types, Overflow, and Floating-Point Precision

Prefix sums can be much larger than individual elements. For instance, one million elements equal to 10^9 have sum 10^15.

During implementation, check:

- Does the numeric type have enough range for the largest prefix sum?
- Could intermediate additions overflow before being assigned to a wider type?
- If using floating-point numbers, is accumulated error acceptable?

### Integers

In Python, int has arbitrary precision so it does not overflow standard 32/64-bit limits. In C/C++/Java or fixed-width integer languages, pick a sufficiently wide type (such as int64_t/long when appropriate) and check data bounds.

### Floating-Point Numbers

With floating-point numbers, two large nearby prefixes can be subtracted to produce a small range sum. Catastrophic cancellation can lose relative precision. When financial accuracy is required, consider integers in the smallest currency unit (e.g., cents/dong), decimal types, or appropriate numerical techniques.

Prefix sums are algebraically exact; machine number representation can introduce its own errors.

## 20. Testing and Result Verification

A simple check is comparing prefix sum queries against direct summation across many ranges:

```python
def build_prefix(values):
    prefix = [0]
    for value in values:
        prefix.append(prefix[-1] + value)
    return prefix


def range_sum(prefix, left, right):
    return prefix[right] - prefix[left]


values = [4, -2, 7, 1, -3, 5]
prefix = build_prefix(values)

for left in range(len(values) + 1):
    for right in range(left, len(values) + 1):
        fast = range_sum(prefix, left, right)
        direct = sum(values[left:right])
        assert fast == direct
```

Useful properties to verify:

1. P[0] == 0.
2. P[i+1] - P[i] == A[i].
3. sum(l,r) == sum(A[l:r]) for all valid boundaries.
4. sum(l,l) == 0.
5. sum(0,n) == P[n].
6. For l≤m≤r, sum(l,r) = sum(l,m) + sum(m,r).

Randomized testing on arrays with negative and positive numbers helps catch off-by-one boundary errors.

## 21. Common Mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Creating P with only n elements | Cannot conveniently express full-array sum | Use n+1 elements and P[0]=0 |
| Defining P[i] as sum up to A[i] while using half-open formula | Off by one index | Use P[k]=sum(A[0:k]) |
| Using P[r]-P[l] for closed range [l,r] | Misses A[r] | Use P[r+1]-P[l] |
| Forgetting P[0]=0 | Must special-case ranges starting at index 0 | Add sentinel prefix equal to 0 |
| Assuming prefix always increases | Fails when array has negative numbers | Rely only on the difference formula |
| Using stale prefix after modifying A | Returns outdated sums | Rebuild or use a dynamic structure |
| Thinking every range query uses prefix sums | Cannot compute min/max via subtraction | Choose structure by combine operation |
| Not checking l≤r and boundary n | Out-of-bounds access or nonsense results | Validate the index contract |
| Dividing average by zero-length range | Division by zero | Require r>l |
| Ignoring overflow | Sum corrupts despite correct formula | Pick a sufficiently wide numeric type |
| Using float when exact precision is required | Representation and cancellation errors | Use appropriate integers or decimals |
| Building prefix sum for a single small query | Preprocessing may not pay off | Compare total workload before choosing |

## 22. Practice Exercises

**Exercise 1 — Build.** Given A = [2, 5, -1, 4], write out array P.

**Hint:** P = [0, 2, 7, 6, 10].

**Exercise 2 — Half-open query.** Compute the sum of [1,4) using the prefix sum from Exercise 1.

**Hint:** P[4]-P[1] = 10-2 = 8.

**Exercise 3 — Closed query.** Compute the sum of closed range [1,3].

**Hint:** Convert to [1,4), then use P[4]-P[1] = 8.

**Exercise 4 — Empty range.** Why does [2,2) always have sum 0?

**Hint:** P[2]-P[2]=0; this is the sum of the empty set.

**Exercise 5 — Negative numbers.** Given A=[5,-8,4,-1], what is the sum of [1,4)?

**Hint:** -8+4-1=-5; prefixes do not need to be monotonic.

**Exercise 6 — Complexity.** There are n elements and q range sum queries. Compare direct summation against prefix sums.

**Hint:** Direct is up to O(qn); prefix is O(n+q) time and O(n) memory.

**Exercise 7 — Update.** If A[i] changes by delta, which prefixes need to change?

**Hint:** All P[k] with k>i increase by delta; direct updating takes O(n) worst case.

**Exercise 8 — Choosing a structure.** Data has one million elements and is updated continuously. Are static prefix sums still suitable?

**Hint:** Not if efficient updates are needed; consider a Fenwick tree or segment tree.

**Exercise 9 — Cancellation.** Why does P[r]-P[l] eliminate elements before l?

**Hint:** Both prefixes contain the same sum of A[0] through A[l-1]; subtraction cancels out the shared part.

**Exercise 10 — Prefix XOR.** What is the XOR formula for range [l,r)?

**Hint:** X[r] XOR X[l].

**Exercise 11 — Two dimensions.** Why must the rectangle sum formula add back P[r1][c1]?

**Hint:** The top-left region is subtracted twice across the two subtractions, so it must be added back once.

**Exercise 12 — Arithmetic.** Why can a prefix sum overflow even when every element fits within the data type?

**Hint:** The cumulative sum can be up to n times the element magnitude; a wider type is needed for the sum.

## 23. Checklist for Designing Static Sum Queries

Before using prefix sums, verify:

1. **Data:** Is the array immutable throughout the index's lifetime?
2. **Indices:** Does the API use [l,r) or [l,r]?
3. **Sentinel:** Is there P[0]=0 and n+1 elements?
4. **Formula:** Do queries use P[r]-P[l] consistently with the convention?
5. **Boundaries:** Are empty ranges, array start, and array end valid?
6. **Values:** Are negative elements handled?
7. **Updates:** If data changes, is the prefix rebuilt or switched to another structure?
8. **Numeric types:** Could cumulative sums overflow or lose precision?
9. **Workload:** Are there enough queries for preprocessing to pay off?
10. **Operation:** Is there an inverse to cancel out the shared prefix?
11. **Extensions:** Are prefix XOR or 2D prefix sums needed?
12. **Testing:** Are fast results compared against direct summation across ranges?

## 24. Summary

**A prefix sum array stores cumulative sums from the start of the array to turn range sum queries into the difference of two precomputed values.** With P[0]=0 and P[i+1]=P[i]+A[i], the sum over half-open range [l,r) is:

\[
\boxed{\operatorname{sum}(l,r)=P[r]-P[l].}
\]

Building takes O(n), using O(n) space and answering each query in O(1). The half-open convention lets empty ranges, array prefixes, and the full array share the same formula. Negative numbers pose no issue because prefix sums do not need to be monotonic.

Prefix sums are an index for a **data snapshot**. Updating one element alters all subsequent prefixes, so workloads with frequent updates fit a Fenwick tree or segment tree better. Verify index conventions, numeric types, and update frequency before choosing a structure; when data is truly static and many sum queries are needed, prefix sums offer a simple solution with very fast queries.
