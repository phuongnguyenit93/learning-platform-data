# Difference Arrays and Whole-Range Updates

When you need to add a value to many ranges of an array, updating each element directly can take O(n) per operation. If there are q updates on an n-element array, total cost can reach O(nq). A **difference array** turns each range update into at most two writes by storing the differences between adjacent elements instead of storing the current values directly.

The idea is to represent array A using array D so that A is reconstructed as the prefix sum of D. When adding x to the closed range [l,r], only two boundaries of the difference array change: the increase starts at l and ends at r+1. After processing multiple updates, a single prefix sum pass reconstructs the entire array.

This lesson belongs to the **Range Queries** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the emphasis is on **invariants, operations, and time/space complexity**. This lesson covers how to build a difference array, proves range updates via two boundaries, handles multiple updates, reconstructs the array, covers edge cases, and explains when to switch to a Fenwick tree or segment tree.

## 1. The Whole-Range Update Problem

Given an array A with n elements, indexed from 0 to n-1. A range update operation has the form:

\[
add(l,r,x):\quad A[i]\leftarrow A[i]+x
\quad\text{for all }l\le i\le r.
\]

This lesson uses **closed** ranges [l,r], meaning both endpoints are included. Validity condition:

\[
0\le l\le r<n.
\]

Example:

~~~text
A = [2, 5, 1, 4, 7, 3]

add(1, 4, 3)

A = [2, 8, 4, 7, 10, 3]
~~~

Direct updating must modify four elements, A[1] through A[4]. If there are thousands or millions of updates on a large array, looping over every element in each range can be too expensive.

A difference array is suitable when we need to perform many range updates first, and only read or output the resulting array afterward. It can also answer point queries via a prefix sum, though each point query on a static difference array takes O(n) in the worst case without a supporting structure.

## 2. Definition of the Difference Array

For an array A with n elements, define D as follows:

\[
D[0]=A[0],
\]

and for \(1\le i<n\):

\[
D[i]=A[i]-A[i-1].
\]

In other words, D stores the change when moving from the previous element to the current element.

Example:

~~~text
A = [2, 5, 1, 4, 7, 3]

D = [2, 3, -4, 3, 3, -4]
~~~

Verification:

- D[0] = 2.
- D[1] = 5 - 2 = 3.
- D[2] = 1 - 5 = -4.
- D[3] = 4 - 1 = 3.
- D[4] = 7 - 4 = 3.
- D[5] = 3 - 7 = -4.

A difference array has the same number of elements as A if only internal differences are needed. In this lesson, we will use one extra sentinel cell at the end to handle range updates touching the last element more cleanly.

## 3. Reconstructing the Array via Prefix Sums

From the definition of D:

\[
A[i]=\sum_{j=0}^{i}D[j].
\]

Because consecutive differences telescope:

\[
\begin{aligned}
D[0]+D[1]+\cdots+D[i]
&=A[0]\\
&\quad +(A[1]-A[0])\\
&\quad +(A[2]-A[1])+\cdots\\
&\quad +(A[i]-A[i-1])\\
&=A[i].
\end{aligned}
\]

Therefore, reconstructing A takes just one left-to-right pass keeping a running sum:

~~~python
def materialize(diff, n):
    result = [0] * n
    running = 0

    for i in range(n):
        running += diff[i]
        result[i] = running

    return result
~~~

Reconstruction time is O(n), space O(n) if creating a new result array. If overwriting or streaming sequentially is allowed, auxiliary space can be reduced to O(1).

### 3.1. Reconstruction Invariant

Before writing result[i], the variable running equals the sum of D[0] through D[i-1]. After adding D[i], running equals the sum of D[0] through D[i], which is A[i]. Thus every element is reconstructed accurately.

## 4. Why Does a Range Update Only Change Two Positions?

Consider adding x to the range [l,r]:

\[
A'[i]=
\begin{cases}
A[i]+x & l\le i\le r,\\
A[i] & \text{outside the range}.
\end{cases}
\]

The difference array is the difference between two adjacent elements. When adding the same x to every element inside the range:

- At position l, A[l] increases by x while A[l-1] is unchanged, so D[l] increases by x.
- For l < i <= r, both A[i] and A[i-1] increase by x, so D[i] does not change.
- At position r+1, A[r+1] is unchanged while A[r] increased by x, so D[r+1] decreases by x.
- All other positions are unchanged.

Hence we only need:

\[
D[l]\mathrel{+}=x,\qquad D[r+1]\mathrel{-}=x.
\]

If r = n-1, position r+1 equals n, which lies outside a difference array of length n. We can either bounds-check before writing, or allocate D of length n+1 so a sentinel cell is always present.

### 4.1. Step-Level Intuition

A difference array describes the upward/downward steps between consecutive positions. Adding x to a range is like raising the entire segment inside the range by x:

- At the start of the range there is a step up of x.
- Inside the range there is no change in relative height.
- At the end of the range there is a step down of x.

These two steps suffice to represent the entire update.

## 5. Using a Sentinel to Handle Ranges Ending at the Array End

For n elements, create a difference array with n+1 elements:

- D[0..n-1] holds the differences of the initial array.
- D[n] is the sentinel cell, initially 0.
- Every update [l,r] writes D[l] += x and D[r+1] -= x; since r < n, r+1 <= n.

Example with n = 6, update add(2,5,4):

~~~text
Index:   0  1  2  3  4  5  6
D:       .  . +4  .  .  . -4
                  sentinel at index 6
~~~

When reconstructing, read only D[0] through D[n-1]. The value at D[n] does not create a new element; it indicates that the increment ends right after the last element.

The sentinel cell is especially useful when processing many updates because no `r+1 < n` branch check is needed inside the loop.

## 6. Building a Difference Array from an Initial Array

If A already exists, build D in O(n):

~~~python
def build_difference_array(values):
    n = len(values)
    diff = [0] * (n + 1)

    if n == 0:
        return diff

    diff[0] = values[0]

    for i in range(1, n):
        diff[i] = values[i] - values[i - 1]

    # diff[n] is the sentinel, initialized to 0.
    return diff
~~~

Example:

~~~python
values = [2, 5, 1, 4, 7, 3]
diff = build_difference_array(values)

assert diff == [2, 3, -4, 3, 3, -4, 0]
assert materialize(diff, len(values)) == values
~~~

If updates are only applied to an initially all-zero array, there is no need to build from values: simply create D = [0] * (n+1) and apply each update.

## 7. Performing Multiple Range Updates

Each update performs two writes, independent of range length:

~~~python
def range_add(diff, n, left, right, delta):
    if not (0 <= left <= right < n):
        raise IndexError("invalid update range")

    diff[left] += delta
    diff[right + 1] -= delta
~~~

After q updates, reconstruct the array with a prefix sum:

~~~python
def apply_range_updates(values, updates):
    n = len(values)
    diff = build_difference_array(values)

    for left, right, delta in updates:
        range_add(diff, n, left, right, delta)

    return materialize(diff, n)
~~~

Example:

~~~python
values = [2, 5, 1, 4, 7, 3]
updates = [
    (1, 4, 3),
    (0, 2, -2),
    (3, 5, 5),
]

result = apply_range_updates(values, updates)

assert result == [0, 6, 2, 12, 15, 8]
~~~

We can verify directly:

1. After add(1,4,3): [2,8,4,7,10,3].
2. After add(0,2,-2): [0,6,2,7,10,3].
3. After add(3,5,5): [0,6,2,12,15,8].

Each update modifies only two cells in D. Updates can overlap, be disjoint, or have negative or zero delta; accumulating in D still produces the exact result.

## 8. Implementing the DifferenceArray Class

Operations can be encapsulated in a class to keep size and state consistent:

~~~python
class DifferenceArray:
    def __init__(self, values_or_size):
        if isinstance(values_or_size, int) and not isinstance(values_or_size, bool):
            if values_or_size < 0:
                raise ValueError("size must be non-negative")
            self.n = values_or_size
            self.diff = [0] * (self.n + 1)
        else:
            values = list(values_or_size)
            self.n = len(values)
            self.diff = build_difference_array(values)

    def range_add(self, left, right, delta):
        if not (0 <= left <= right < self.n):
            raise IndexError("invalid update range")

        self.diff[left] += delta
        self.diff[right + 1] -= delta

    def materialize(self):
        return materialize(self.diff, self.n)

    def point_value(self, index):
        if not 0 <= index < self.n:
            raise IndexError("index out of array bounds")

        running = 0
        for i in range(index + 1):
            running += self.diff[i]
        return running
~~~

Initializing with an integer n creates an all-zero initial array; initializing with an iterable builds differences from the initial values.

point_value(i) computes the prefix sum up to i, so it is O(i), worst-case O(n). If many point queries are interleaved with range updates, use a Fenwick tree over the difference array to reduce the cost to O(log n).

## 9. Complexity Analysis

Let n be the number of elements and q be the number of range updates:

| Task | Direct approach | Difference array |
| --- | --- | --- |
| Build from initial array | O(1) if used directly | O(n) |
| Single update [l,r] | O(r-l+1) | O(1) |
| q updates | O(nq) worst-case | O(q) |
| Reconstruct full array | Already available | O(n) |
| Single point query | O(1) | O(n) with direct prefix |
| Auxiliary space | O(1) | O(n) |

Total time when an initial array is given and the array must be output after q updates:

\[
O(n)+O(q)+O(n)=O(n+q).
\]

If the initial array is all zeros, skip building differences from values; total time is still O(n+q) because D must be initialized and the result materialized.

A difference array reduces range update cost from depending on range length down to O(1), at the trade-off that reading an individual value from a static D requires computing a prefix sum.

## 10. Correctness Proof After Multiple Updates

We prove correctness by induction on the number of operations.

**Base case:** Before any updates, D is built by the difference definition. The prefix sum of D equals A.

**Inductive step:** Assume the current prefix sum accurately reconstructs array A. Perform add(l,r,x) by incrementing D[l] and decrementing D[r+1].

- For i < l, prefix D[0..i] contains neither modified position, so A'[i] = A[i].
- For l <= i <= r, the prefix includes D[l] increased by x but not D[r+1], so A'[i] = A[i]+x.
- For i >= r+1, the prefix includes both +x and -x; the two changes cancel out, so A'[i] = A[i].

This matches the exact definition of a range update. Thus the invariant continues to hold after one update. By induction, after any sequence of q updates, the prefix sum of D accurately reconstructs the resulting array.

## 11. Edge Cases to Handle

### 11.1. Empty Array

If n = 0, no valid range [l,r] exists. The difference array can be [0] or an empty array depending on the API; the class in this lesson uses one sentinel so diff = [0]. Calling range_add must not be allowed.

### 11.2. Single-Element Range

For l = r = p:

\[
D[p]\mathrel{+}=x,\qquad D[p+1]\mathrel{-}=x.
\]

The prefix sum increases only at p; positions after p are canceled by the decrement at p+1.

### 11.3. Range Covering the Entire Array

For [0,n-1]:

\[
D[0]\mathrel{+}=x,\qquad D[n]\mathrel{-}=x.
\]

Every real element increases by x. The sentinel merely marks the end right after the last element.

### 11.4. Negative or Zero Delta

A negative delta decreases elements in the range; the formula does not change. A zero delta leaves the result unchanged and can be skipped to save two writes.

### 11.5. Multiple Overlapping Updates

Updates accumulate at each boundary in D. Intersections do not need special handling; the prefix sum automatically aggregates all effects.

## 12. Point Updates and Changing Initial Values

A difference array is optimal for range add, though not equally natural for every kind of update.

### 12.1. Point Update

Updating A[p] += x corresponds to a range [p,p], so:

\[
D[p]\mathrel{+}=x,\qquad D[p+1]\mathrel{-}=x.
\]

This is simply a special case of range add.

### 12.2. Assigning A[p] = value

To assign an absolute value, you need the current value A[p] to compute delta:

\[
delta=value-A[p].
\]

Then apply range_add(p,p,delta). With a plain difference array, finding A[p] takes an O(n) worst-case prefix sum. With a Fenwick tree supporting prefix sums over D, you can read A[p] in O(log n) and update the two positions of D in O(log n) each.

### 12.3. Modifying an Element in the Original Array Before Building D

During data preparation before any updates occur, you can modify A[p] and rebuild D in O(n). Do not edit a single cell of D directly without deriving its effect on the two adjacent differences.

If changing A[p] += x on the D representation, it is indeed just D[p] += x and D[p+1] -= x; this is identical to a point range-add.

## 13. Difference Array Combined with a Fenwick Tree

If interleaved range updates and point queries are needed, we can store the difference array inside a Fenwick tree (Binary Indexed Tree).

- Range add [l,r] via two point updates on D: D[l] += x and D[r+1] -= x.
- Value A[p] is the prefix sum D[0..p].
- A Fenwick tree supports point updates and prefix sums in O(log n).

Therefore:

| Operation | Plain difference array | Fenwick over D |
| --- | --- | --- |
| Range add | O(1) | O(log n) |
| Point query | O(n) | O(log n) |
| Memory | O(n) | O(n) |

0-based Fenwick tree implementation:

~~~python
class Fenwick:
    def __init__(self, n):
        self.n = n
        self.bit = [0] * (n + 1)

    def add(self, index, delta):
        # Convert 0-based index to 1-based position.
        i = index + 1
        while i <= self.n:
            self.bit[i] += delta
            i += i & -i

    def prefix_sum(self, index):
        # Sum from 0 to index, inclusive.
        total = 0
        i = index + 1

        while i > 0:
            total += self.bit[i]
            i -= i & -i

        return total


class RangeAddPointQuery:
    def __init__(self, values):
        self.n = len(values)
        diff = build_difference_array(values)
        self.bit = Fenwick(self.n + 1)

        # Use n+1 positions, including the sentinel.
        for i, delta in enumerate(diff):
            self.bit.add(i, delta)

    def range_add(self, left, right, delta):
        if not (0 <= left <= right < self.n):
            raise IndexError("invalid update range")

        self.bit.add(left, delta)
        self.bit.add(right + 1, -delta)

    def point_query(self, index):
        if not 0 <= index < self.n:
            raise IndexError("index out of array bounds")
        return self.bit.prefix_sum(index)
~~~

Initializing Fenwick by calling add for each element of D takes O(n log n) in this simple example. Linear Fenwick construction from array D can be used if initialization needs optimization; that does not change subsequent update/query costs.

### 13.1. If Range Sum Is Also Needed

A plain difference array or one Fenwick tree on D solves range add and point query. If both **range add** and **range sum** are needed, two Fenwick trees can be used with a weighted prefix sum formula.

For a 0-based array and update [l,r] += x, a standard implementation uses two BITs on a 1-based representation. Let B1 and B2 be two Fenwick trees; we update at L=l+1 and R=r+1:

- B1[L] += x; B1[R+1] -= x.
- B2[L] += x·(L-1); B2[R+1] -= x·R.

The prefix sum of the first k elements (corresponding to positions 0 through k-1) is computed from the two BITs by:

\[
prefix(k)=k\cdot query(B1,k)-query(B2,k),
\]

where query(B,k) is the BIT sum over 1-based indices 1 through k. Range sum [l,r] is prefix(r+1)-prefix(l).

If the workload needs online range add + range sum, use the two-BIT structure or a lazy-propagation segment tree instead of scanning prefixes on a plain difference array.

## 14. When to Use a Difference Array, Fenwick Tree, or Segment Tree?

| Requirement | Suitable structure |
| --- | --- |
| Many range adds, only need the final array at the end | Difference array |
| Range adds, occasional materialize | Difference array |
| Online range add and point query | Fenwick tree over difference array |
| Online range add and range sum | Two Fenwick trees or lazy segment tree |
| Range assignment, min/max, sum, and varied lazy updates | Segment tree with lazy propagation |
| Point updates and range sum | Fenwick tree or segment tree |
| Flexible updates/queries across many associative operations | Segment tree |

A difference array is the simplest solution when updates are batched. Do not force it into an online structure if results must be queried immediately after every operation.

## 15. Extension to Two-Dimensional Range Updates

The difference idea extends to matrices. For an update adding x to rectangle [r1,r2] × [c1,c2], four corners of the 2D difference matrix are modified:

~~~text
D[r1][c1]         += x
D[r1][c2 + 1]     -= x
D[r2 + 1][c1]     -= x
D[r2 + 1][c2 + 1] += x
~~~

Then reconstruct the matrix using a 2D prefix sum. Allocate one extra sentinel row and column so coordinates r2+1 and c2+1 are always valid.

For example, updating a rectangle increases every cell inside by x; the four difference corners create two cancellations along rows and columns so cells outside remain unaffected.

This extends the same boundary principle, though care is required with prefix sum order and sentinel indices.

## 16. Common Mistakes

1. **Forgetting whether ranges are closed or half-open.** The r+1 formula depends on the endpoint convention.
2. **Only updating D[l].** Without D[r+1] -= x, every element after r also gets incremented.
3. **Using r instead of r+1 for the end point.** Element A[r] will not receive the update or cancels incorrectly.
4. **Not allocating a sentinel.** Updates ending at n-1 can write out of bounds.
5. **Reconstructing by adding D[i] to an un-updated A[i-1].** Must use a running prefix sum.
6. **Reading D[i] as A[i].** Value A[i] is the sum D[0..i].
7. **Querying points too often on a plain difference array.** Each prefix can be O(n); consider a Fenwick tree.
8. **Assigning a point without knowing delta.** Absolute assignment requires the current value.
9. **Forgetting to validate l <= r and r < n.** Can update invalid regions or corrupt the sentinel.
10. **Treating an empty array as having valid ranges.** When n=0, no [l,r] exists.
11. **Confusing two BITs for range sum with one BIT on D.** One BIT on D only suffices for range add/point query.
12. **Ignoring integer overflow.** Fixed-width integer languages can overflow when large deltas accumulate.
13. **Using the wrong corner signs in 2D.** Rectangle updates need four corners with signs +,-,-,+.
14. **Initializing D wrongly from A.** D[i] must be A[i]-A[i-1], not A[i]-A[i+1].
15. **Accumulating updates without materializing when outputting results.** D is a difference representation, not the final array directly.

## 17. Testing Against a Direct Update Model

A reliable testing approach is maintaining two copies:

- A reference array updated element-by-element directly.
- A difference array updating only two boundaries.

After each batch or each materialization, compare the two results.

~~~python
def test_difference_array():
    initial = [2, 5, 1, 4, 7, 3]
    reference = initial.copy()

    diff = build_difference_array(initial)

    operations = [
        (1, 4, 3),
        (0, 2, -2),
        (3, 5, 5),
        (2, 2, -7),
        (0, 5, 0),
    ]

    for left, right, delta in operations:
        range_add(diff, len(reference), left, right, delta)

        # Reference model: update element by element.
        for i in range(left, right + 1):
            reference[i] += delta

        assert materialize(diff, len(reference)) == reference

    # Test full-array range and endpoint.
    range_add(diff, len(reference), 0, 5, 4)
    for i in range(6):
        reference[i] += 4

    assert materialize(diff, len(reference)) == reference
~~~

Cases to include:

- n = 0, n = 1.
- Updating [0,0].
- Updating [n-1,n-1].
- Updating [0,n-1].
- Large negative deltas.
- Multiple fully or partially overlapping ranges.
- Updating the same range multiple times.
- Multiple updates whose deltas sum to 0.
- Negative and duplicate initial values.
- Large values to catch overflow in fixed-width integer languages.

## 18. Space Complexity and Numeric Type Selection

A difference array needs n+1 elements. Compared to the original n-element array, overhead is just one cell. If both A and D are stored, total space is O(n); after conversion, A can be discarded if the original copy is not needed.

Values in D can be negative even when all values in A are non-negative. For example, if A drops from 100 to 2, the difference is -98. Thus D's data type must support negative numbers.

With fixed-width integers, ensure the type is wide enough for:
- Differences between two initial values.
- Sums of many overlapping deltas.
- Prefix sums during reconstruction.

With floating-point numbers, rounding error can accumulate across many updates. If exact precision is required, use scaled integers or suitable decimal/rational types.

## 19. Practice Exercises and Hints

**Exercise 1.** Given A = [4, 9, 6, 8], build D with a sentinel.

*Hint:* D = [4, 5, -3, 2, 0].

**Exercise 2.** D = [3, 2, -5, 4, -1, 0]. Reconstruct the five elements of A.

*Hint:* Prefix sums are [3, 5, 0, 4, 3].

**Exercise 3.** Given n = 5, which cells of D change for update add(1,4,7)?

*Hint:* D[1] += 7 and D[5] -= 7; index 5 is the sentinel.

**Exercise 4.** Why do all D[i] with l < i <= r stay unchanged when adding x to [l,r]?

*Hint:* Both A[i] and A[i-1] increase by x, so their difference does not change.

**Exercise 5.** An array has n elements and q range updates. What is the worst-case direct cost vs. difference array followed by materialization?

*Hint:* Direct is O(nq) if ranges can have length O(n); difference array is O(n+q).

**Exercise 6.** Is a plain difference array suitable if 100,000 point queries are interleaved with 100,000 range updates?

*Hint:* Not optimal; each point query can be O(n). Use a Fenwick tree over D to achieve O(log n) for both range updates and point queries.

**Exercise 7.** To assign A[3] = 10 on a difference array, what must you know first?

*Hint:* You need the current value A[3] to compute delta = 10-A[3], then apply point update [3,3].

**Exercise 8.** If r = n-1, why must D[n] still be updated even though A[n] does not exist?

*Hint:* The sentinel records where the increment ends to maintain valid differences; when reconstructing the first n elements, the sentinel is not read as a new element.

**Exercise 9.** How many cells change in the difference matrix for a 2D rectangular update?

*Hint:* Four corners with signs +x, -x, -x, +x.

**Exercise 10.** Why is one Fenwick tree on D insufficient for range add and range sum?

*Hint:* One BIT gives prefix sums of D, i.e., point values of A; range sums of A require weighted sums of D's prefixes, usually handled with two BITs or a segment tree.

## 20. Key Takeaways

- A difference array stores changes between consecutive elements: D[0]=A[0], D[i]=A[i]-A[i-1].
- Reconstruct A via prefix sum: A[i]=D[0]+...+D[i].
- For closed range [l,r], adding x across the range only requires D[l] += x and D[r+1] -= x.
- D has length n+1 with sentinel D[n], safely supporting updates reaching the last element.
- Each range update is O(1); q updates and one materialization take O(n+q).
- A plain difference array fits batch updates; direct point queries take O(n).
- A Fenwick tree over D supports O(log n) range add and point query; two BITs support range add and range sum.
- Lazy segment trees fit when flexible range updates and queries are needed.
- A difference array can contain negative numbers even when the original array is non-negative; choose a sufficiently wide numeric type.
- In the 2D extension, rectangular updates modify four difference corners with signs +,-,-,+.

A difference array shines when many range updates are batched before results are read: each update writes only two boundaries, and a single prefix sum pass reconstructs the entire array. If frequent interleaved queries are needed, layer a Fenwick tree over the difference array or choose a segment tree suited to the query types instead of rescanning prefixes from the start every time.
