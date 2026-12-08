# Adapting Fenwick Trees for Range Updates and Range Sum Queries

A Fenwick tree (also called a **Binary Indexed Tree — BIT**) is usually introduced with two operations: adding a value at one position and computing a prefix sum. By shifting perspective from the value array to its **difference array**, we can use a Fenwick tree to update an entire range. By maintaining a second Fenwick tree, we can also answer range sum queries after range updates.

Three models must be distinguished:

- **Point update, range sum query:** standard Fenwick tree.
- **Range-add update, point query:** one Fenwick tree over the difference array.
- **Range-add update, range sum query:** two weighted Fenwick trees over the difference array.

This lesson belongs to the **Range Queries** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing invariants, operations, and time/space complexity for selecting suitable structures. This lesson focuses on **adapting Fenwick trees for range updates and sum queries**, including difference arrays, deriving the two-BIT formula, the `r+1` boundary index, Python implementations, hand-traced examples, and limitations of the technique.

After this lesson, you will be able to:

- Recall how Fenwick trees support point updates and prefix sum queries.
- Convert a range addition update into two point updates on a difference array.
- Use one BIT for range updates and single-point value queries.
- Use two BITs for range updates and prefix/range sum queries.
- Derive the formula `prefix_sum(p) = p * sum(B1,p) - sum(B2,p)` yourself.
- Correctly handle 1-based indexing and updates at position `n+1`.
- Analyze `O(log n)` time and `O(n)` space complexity.
- Recognize when Fenwick trees are suitable and when to choose a segment tree.

## 1. Standard Fenwick Tree: Point Update, Sum Query

A Fenwick tree stores sums of subranges whose lengths are powers of two. It does not store every range sum; instead, each cell represents a range determined by its index and the `lowbit` operation.

With 1-based indexing:

`lowbit(i) = i & -i`

Two basic operations:

- `add(i, delta)`: add `delta` to the element at position `i`.
- `prefix_sum(i)`: compute the sum of elements from `1` to `i`.

Range sums are computed as the difference of two prefix sums:

`range_sum(l, r) = prefix_sum(r) - prefix_sum(l-1)`.

### 1.1. Updates and Queries

When updating position `i`, Fenwick steps through parent nodes by adding `lowbit(i)`:

`i += i & -i`

When querying a prefix sum, Fenwick steps backward across stored ranges by subtracting `lowbit(i)`:

`i -= i & -i`

```text
add(i, delta):
    while i <= n:
        bit[i] += delta
        i += lowbit(i)

prefix_sum(i):
    result = 0
    while i > 0:
        result += bit[i]
        i -= lowbit(i)
    return result
```

Each operation visits `O(log n)` cells. Standard Fenwick trees fit point updates and range sum queries very well.

## 2. Difference Arrays: Turning Range Updates into Point Updates

Suppose the original array is `A[1..n]`. Define the difference array `D`:

- `D[1] = A[1]`.
- For `i > 1`: `D[i] = A[i] - A[i-1]`.

We can recover original elements via prefix sums:

`A[p] = D[1] + D[2] + ... + D[p]`.

In other words, `A[p]` is simply `prefix_sum(D,p)`.

### 2.1. Why Does a Range Update Only Change Two Positions?

Suppose we add `x` to every element in range `[l,r]`.

In the difference array:

- `D[l] += x`: values from position `l` onward increase by `x`.
- `D[r+1] -= x`: starting after `r`, the added amount must end.

Differences in between stay unchanged because adjacent elements both increase by `x`:

`(A[i] + x) - (A[i-1] + x) = A[i] - A[i-1]`.

Therefore:

```text
range_add(l, r, x):
    D[l]     += x
    D[r + 1] -= x
```

An update across `r-l+1` elements becomes two point updates.

### 2.2. Using One Fenwick Tree

We build a Fenwick tree over the difference array `D`.

- Range update adding `x` to `[l,r]`: call `add(l,+x)` and `add(r+1,-x)`.
- Read value at `p`: call `prefix_sum(p)` on the BIT of `D`.

Since `A[p] = Σ D[i]` for `i <= p`, one BIT suffices to answer point queries.

| Operation | Implementation | Complexity |
| --- | --- | --- |
| Add `x` to `[l,r]` | Two `add` calls at `l` and `r+1` | `O(log n)` |
| Read `A[p]` | `prefix_sum(p)` on `D` | `O(log n)` |

### 2.3. Example

Given initial array:

`A = [2, 4, 1, 5, 3]`.

Corresponding difference array:

`D = [2, 2, -3, 4, -2]`.

Add `3` to range `[2,4]`:

- `D[2] += 3`, so `D[2] = 5`.
- `D[5] -= 3`, so `D[5] = -5`.

New difference array:

`D = [2, 5, -3, 4, -5]`.

Take prefix sum of `D` up to position `3`:

`A[3] = 2 + 5 - 3 = 4`.

The new array is `[2, 7, 4, 8, 3]`, so the value at position `3` is indeed `4`.

## 3. From Range Update / Point Query to Range Update / Range Sum

One BIT over `D` answers `A[p]`, but if we need a range sum we must compute:

`A[1] + A[2] + ... + A[p]`.

Each `A[j]` is itself a prefix sum of `D`. We need to turn this sum of prefix sums into an expression involving only a few BIT queries.

This is why **two Fenwick trees** are used.

### 3.1. Deriving the Prefix Sum Formula

From the difference array definition:

`A[j] = Σ D[i]` for `1 <= i <= j`.

Prefix sum of the original array up to `p`:

`S(p) = A[1] + A[2] + ... + A[p]`.

Substitute the expression for `A[j]`:

```text
S(p)
 = D[1]
 + (D[1] + D[2])
 + (D[1] + D[2] + D[3])
 + ...
 + (D[1] + ... + D[p])
```

Count how many times each `D[i]` appears:

- `D[1]` appears `p` times.
- `D[2]` appears `p-1` times.
- `D[3]` appears `p-2` times.
- `D[p]` appears `1` time.

Therefore:

```text
S(p) = p*D[1] + (p-1)*D[2] + ... + 1*D[p]
     = Σ (p-i+1) * D[i], i=1..p
```

Split the coefficient:

`p-i+1 = p-(i-1)`.

Which yields:

```text
S(p)
 = p * Σ D[i] - Σ (i-1)*D[i]
       i<=p           i<=p
```

We only need to maintain two prefix sums:

- `B1(p) = Σ D[i]`.
- `B2(p) = Σ (i-1) * D[i]`.

Thus:

`S(p) = p * B1(p) - B2(p)`.

### 3.2. Meaning of the Two BITs

We use:

- First Fenwick tree storing `D[i]`.
- Second Fenwick tree storing `(i-1) * D[i]`.

When a difference array element `D[i]` changes by `delta`, update both simultaneously:

- BIT 1 at `i` adds `delta`.
- BIT 2 at `i` adds `(i-1) * delta`.

When adding `x` to range `[l,r]`, the difference array changes at two positions:

| Position | Change in `D` | BIT 1 | BIT 2 |
| ---: | ---: | ---: | ---: |
| `l` | `+x` | `+x` | `+(l-1)x` |
| `r+1` | `-x` | `-x` | `-rx` |

Then:

- Prefix sum up to `p`: `prefix_sum(p) = p * query(BIT1,p) - query(BIT2,p)`.
- Range sum `[l,r]`: `prefix_sum(r) - prefix_sum(l-1)`.

Each BIT still requires only point updates and prefix sum queries.

## 4. Basic Fenwick Implementation

First, implement a 1-based Fenwick tree. In this lesson, the structure may receive updates at `n+1` to record the end of a range reaching the end of the array. Therefore we allocate capacity `n+1`, though queries over original data only go up to `n`.

```python
class Fenwick:
    def __init__(self, size: int):
        if size < 0:
            raise ValueError("size must be non-negative")
        self.n = size
        self.bit = [0] * (size + 1)

    def add(self, index: int, delta: int) -> None:
        if not 1 <= index <= self.n:
            raise IndexError("Fenwick index out of range")

        while index <= self.n:
            self.bit[index] += delta
            index += index & -index

    def prefix_sum(self, index: int) -> int:
        if not 0 <= index <= self.n:
            raise IndexError("Fenwick prefix out of range")

        result = 0
        while index > 0:
            result += self.bit[index]
            index -= index & -index
        return result
```

With `Fenwick(n+1)`, the `bit` array has `n+2` Python slots. The Fenwick cell at index `n+1` can accept the right-boundary delta; `prefix_sum(p)` with `p <= n` never reads position `n+1`.

## 5. Single-BIT Implementation: Range Update, Point Query

The class below stores the difference array:

```python
class RangeAddPointQuery:
    def __init__(self, n: int):
        if n < 0:
            raise ValueError("n must be non-negative")
        self.n = n
        # Use n+1 to accept updates at r+1 when r == n.
        self.bit = Fenwick(n + 1)

    def range_add(self, left: int, right: int, delta: int) -> None:
        if not 1 <= left <= right <= self.n:
            raise IndexError("invalid range")

        self.bit.add(left, delta)
        self.bit.add(right + 1, -delta)

    def point_query(self, index: int) -> int:
        if not 1 <= index <= self.n:
            raise IndexError("index out of range")
        return self.bit.prefix_sum(index)
```

This class assumes an initially all-zero array. If a non-zero initial array exists, load its initial difference array into the BIT before running queries.

Example:

```python
values = RangeAddPointQuery(5)
values.range_add(2, 4, 3)
values.range_add(3, 5, -1)

assert [values.point_query(i) for i in range(1, 6)] == [
    0, 3, 2, 2, -1
]
```

## 6. Two-BIT Implementation: Range Update, Range Sum Query

We wrap both Fenwick trees in one class. Helper `_add_difference(i, delta)` updates `D[i]` and simultaneously updates the weighted BIT.

```python
class RangeAddRangeSum:
    def __init__(self, n: int):
        if n < 0:
            raise ValueError("n must be non-negative")
        self.n = n
        # Both BITs accept updates at n+1.
        self.bit1 = Fenwick(n + 1)
        self.bit2 = Fenwick(n + 1)

    def _add_difference(self, index: int, delta: int) -> None:
        self.bit1.add(index, delta)
        self.bit2.add(index, (index - 1) * delta)

    def range_add(self, left: int, right: int, delta: int) -> None:
        if not 1 <= left <= right <= self.n:
            raise IndexError("invalid range")

        self._add_difference(left, delta)
        self._add_difference(right + 1, -delta)

    def prefix_sum(self, index: int) -> int:
        if not 0 <= index <= self.n:
            raise IndexError("prefix out of range")

        sum_d = self.bit1.prefix_sum(index)
        weighted_sum_d = self.bit2.prefix_sum(index)
        return index * sum_d - weighted_sum_d

    def range_sum(self, left: int, right: int) -> int:
        if not 1 <= left <= right <= self.n:
            raise IndexError("invalid range")

        return self.prefix_sum(right) - self.prefix_sum(left - 1)

    def point_query(self, index: int) -> int:
        return self.range_sum(index, index)
```

The public array indices are 1-based. If an application uses 0-based indexing, convert `left` and `right` to 1-based consistently at the API boundary.

### 6.1. Verification Example

```python
tree = RangeAddRangeSum(5)

tree.range_add(2, 4, 3)
tree.range_add(3, 5, -1)

# Logical array after two updates: [0, 3, 2, 2, -1]
assert tree.point_query(1) == 0
assert tree.point_query(2) == 3
assert tree.point_query(3) == 2
assert tree.point_query(4) == 2
assert tree.point_query(5) == -1

assert tree.prefix_sum(4) == 7
assert tree.range_sum(3, 5) == 3
assert tree.range_sum(1, 5) == 6
assert tree.range_sum(2, 2) == 3
```

### 6.2. Hand-Tracing a Query

After two updates:

- Add `3` to `[2,4]`.
- Add `-1` to `[3,5]`.

The logical array is:

`A = [0, 3, 2, 2, -1]`.

The difference array, including boundary position `n+1`, is:

`D = [0, 3, -1, 0, -3, 1]`.

To compute the prefix sum up to `p=4`:

- `B1(4) = D[1]+D[2]+D[3]+D[4] = 2`.
- `B2(4) = 0*D[1] + 1*D[2] + 2*D[3] + 3*D[4] = 1`.
- `S(4) = 4*2 - 1 = 7`.

Matches `0+3+2+2 = 7`.

Range sum `[3,5]`:

`S(5) - S(2) = 6 - 3 = 3`.

## 7. Why Update at `r+1`?

The difference array marks where a change begins and where that change ends.

When adding `x` to `[l,r]`:

- From `l`, every value has `x` added.
- After `r`, values no longer receive `x`.

Hence `-x` must be placed at `r+1`. If you forget this update, all elements after `r` are erroneously incremented as well.

Example `n=5`, adding `2` to `[2,4]`:

```text
Original array:
index:  1  2  3  4  5
value:  0  0  0  0  0

Updated array:
value:  0  2  2  2  0

Difference array changes:
D[2] += 2
D[5] -= 2
```

If `r=n`, position `r+1=n+1` lies outside the original array element domain yet is still required by the difference formula. Therefore the code gives the Fenwick tree capacity `n+1`. Queries only read up to `n`, so sentinel `n+1` does not affect the sum of valid elements.

## 8. Initializing from an Existing Array

The classes above start with an all-zero array. If an initial array `A` is given, build the difference array:

- `D[1] = A[1]`.
- `D[i] = A[i] - A[i-1]`.

Then load `D[i]` into BIT 1 and `(i-1)D[i]` into BIT 2.

The simplest way is calling `_add_difference(i, D[i])` for each position. This takes `O(n log n)`. If initialization must be optimized, each Fenwick array can be built from its respective value array in `O(n)` using the linear build procedure.

Linear build pseudocode for one Fenwick tree:

```text
build(bit, values[1..n]):
    bit[1..n] = values[1..n]
    for i = 1..n:
        parent = i + lowbit(i)
        if parent <= n:
            bit[parent] += bit[i]
```

Apply twice:

- `values1[i] = D[i]`.
- `values2[i] = (i-1) * D[i]`.

If you want to store the update at `n+1` too, build over size `n+1` with `D[n+1] = -A[n]`. That element does not affect prefix queries up to `n`, while keeping the difference array boundaries complete.

## 9. Complexity Table

Let `n` be the number of elements in the array:

| Structure | Operation | Complexity |
| --- | --- | --- |
| Standard Fenwick | Point update | `O(log n)` |
| Standard Fenwick | Prefix sum | `O(log n)` |
| Standard Fenwick | Range sum | `O(log n)` |
| One BIT on difference array | Range-add update | `O(log n)` |
| One BIT on difference array | Point query | `O(log n)` |
| Two BITs on difference array | Range-add update | `O(log n)` |
| Two BITs on difference array | Prefix sum | `O(log n)` |
| Two BITs on difference array | Range sum | `O(log n)` |

Two BITs use two linear-sized arrays, so space is `O(n)`. The memory constant is nearly double that of a single BIT, yet still typically more compact than a segment tree with many nodes and metadata.

Initializing by inserting each difference element takes `O(n log n)`; linear Fenwick construction can reduce initialization to `O(n)`.

## 10. Limitations and Other Variants

### 10.1. This Technique Fits Addition

The formulas rely on properties of addition and subtraction to recover range sums from two prefix sums. You cannot replace addition with `min`, `max`, `gcd`, or an arbitrary combine operation and keep the same two-BIT formula.

Fenwick trees can support certain other operations under specific conditions, but the range-update/range-sum variant in this lesson relies on additive sums.

### 10.2. Range Add Is Not Range Assignment

`range_add(l,r,x)` means adding `x` to every element. It does not mean setting every element in the range to `x`.

Range assignment may require knowing old values of individual elements or a structure supporting lazy propagation for assignment. Two BITs on a difference array do not directly provide general range assignment in `O(log n)`.

### 10.3. Range Min/Max Queries

The two BITs here maintain sums. If you need:

- Range addition, range min/max queries.
- Range assignment, range sum queries.
- Multiple complex lazy update types.

A segment tree with lazy propagation is usually the better choice because each node stores range information and can defer updates to its children.

### 10.4. Indexing and Numeric Types

- Formulas in this lesson use 1-based indexing.
- If the external API uses 0-based indexing, add `1` to both endpoints before calling.
- For large integers, pick a wide enough numeric type to prevent overflow.
- For floating-point numbers, rounding error can accumulate across many updates; choose appropriate numeric types and tolerances.
- With `n=0`, no valid range exists to update or point-query; code must reject those operations.

## 11. Comparison with Lazy Propagation Segment Trees

| Criterion | Two Fenwicks | Lazy segment tree |
| --- | --- | --- |
| Range-add update | `O(log n)` | `O(log n)` |
| Range sum query | `O(log n)` | `O(log n)` |
| Memory | `O(n)` with two BITs | Usually `O(n)` with ~`4n` array |
| Code for range-add/range-sum | Compact formulas once derived | Needs node and lazy tag |
| Range assignment | Not directly supported in this model | Supported with suitable lazy tag |
| Range min/max | Not directly supported | Supported with suitable node and combine |
| Point update, sum query | Very natural | Works, but heavier structure |

If a problem only needs adding to a range and querying range sums, two Fenwick trees are typically shorter and lighter. If a problem has multiple update or query types, a segment tree is more flexible.

## 12. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Using 0-based indices directly with 1-based formulas | `lowbit(0)=0`, update loop may stall | Convert indices to 1-based |
| Forgetting to update `r+1` | Added value leaks past the range | Always add opposite-sign delta at `r+1` |
| Allocating BIT with capacity `n` only | Update at `n+1` dropped or errors | Allocate capacity `n+1` or handle boundary intentionally |
| Using one BIT for range-add/range-sum | Range sum query lacks sufficient info | Use two BITs with weight `(i-1)` |
| Using wrong factor in BIT 2 | Prefix sum is skewed by index | Use `B2[i] = (i-1) * D[i]` and `p*B1-B2` |
| Updating BIT 1 but forgetting BIT 2 | Both sums no longer represent the same difference array | Update both inside one internal helper |
| Querying `prefix_sum(0)` with unchecked BIT access | Potential boundary bug or index error | Explicitly define empty prefix sum as `0` |
| Confusing range add with range assign | Incorrect result when prior values differ | Check update semantics carefully |
| Using Fenwick for arbitrary min/max | Cannot recover range via derived formula | Pick segment tree or suitable structure |
| Not checking `left <= right` | Updates/queries an invalid interval | Validate bounds at the API |

## 13. Practice Exercises

**Exercise 1 — Difference array.** Given `A=[3,5,5,2,7]` in 1-based indexing. Compute the difference array `D`.

**Exercise 2 — Range update.** Using `D` from Exercise 1, add `4` to range `[2,4]`. Which two positions of `D` change and by how much?

**Exercise 3 — Point query.** Why can a single BIT over `D` answer `A[p]` using one prefix sum?

**Exercise 4 — Derivation.** From `A[j]=Σ(i<=j)D[i]`, explain why `D[i]` appears `p-i+1` times in the sum `A[1]+...+A[p]`.

**Exercise 5 — Two BITs.** If `B1` stores `D[i]` and `B2` stores `(i-1)D[i]`, write the formula for prefix sum `A[1..p]`.

**Exercise 6 — Boundary updates.** When adding `x` to `[l,r]`, what deltas must be applied to BIT 1 and BIT 2 at `l` and `r+1`?

**Exercise 7 — Example.** Starting with an all-zero array, add `3` to `[2,4]`, then add `-1` to `[3,5]`. What are the final array and the sum of `[3,5]`?

**Exercise 8 — Complexity.** Why are range-add and range-sum still `O(log n)` even though two BITs are used?

**Exercise 9 — Initialization.** If the initial array is not all zeros, how should it be converted into a difference array? What is the cost of inserting each difference element?

**Exercise 10 — Limitations.** Why don't these two BITs directly support range assignment or range minimum queries?

**Exercise 11 — Choosing a structure.** A problem needs range addition and range sum queries, with no assignment updates or min/max queries. Would you pick two Fenwick trees or a segment tree? Explain why.

**Exercise 12 — Boundary `n+1`.** If `r=n`, why is a delta still created at `n+1` even though no array element exists at that position?

<details>
<summary>Answer Hints</summary>

1. `D=[3,2,0,-3,5]`.
2. `D[2] += 4` and `D[5] -= 4`; new difference array is `[3,6,0,-3,1]`.
3. Because `A[p]=D[1]+...+D[p]`, which is the prefix sum of the difference array.
4. `D[i]` appears in `A[i], A[i+1], ..., A[p]`, so `p-i+1` terms include it.
5. `S(p)=p*sum(B1,p)-sum(B2,p)`.
6. At `l`: BIT 1 adds `x`, BIT 2 adds `(l-1)x`. At `r+1`: BIT 1 adds `-x`, BIT 2 adds `-rx`.
7. Final array `[0,3,2,2,-1]`; sum of `[3,5]` equals `2+2-1=3`.
8. Each update calls `add` a constant number of times on two BITs; each sum query calls `prefix_sum` a constant number of times. Each sub-operation is `O(log n)`.
9. `D[1]=A[1]`, `D[i]=A[i]-A[i-1]`. Inserting each difference element into two BITs takes `O(n log n)`; linear build can achieve `O(n)`.
10. The formula relies on addition and subtraction to maintain a weighted sum; min/max lacks a corresponding inverse, while range assignment requires a different update model.
11. Two Fenwick trees are typically more compact and simpler for just range add / range sum; a segment tree fits if extending to assignment, min/max, or complex lazy updates.
12. `D[n+1] -= x` marks where the increment ends right after the last element. It keeps the difference array model accurate; valid queries only reach `n`, so this delta does not affect current results.

</details>

## 14. Key Takeaways

**A difference array turns a range addition update into two point updates.** One Fenwick tree storing `D` suffices for range updates and point queries, since `A[p]` is the prefix sum of `D`.

To query range sums, use two Fenwick trees: BIT 1 stores `D[i]`, and BIT 2 stores `(i-1)D[i]`. The prefix sum is `p * query(BIT1,p) - query(BIT2,p)`; the sum of `[l,r]` is the difference of two prefix sums. Both range updates and range sum queries take `O(log n)` time and `O(n)` memory. Keep 1-based indexing, handle the delta at `r+1`, and choose a segment tree when updates or queries go beyond additive sums.
