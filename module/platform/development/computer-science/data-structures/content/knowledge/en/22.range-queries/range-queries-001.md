# Range Query Models and Boundary Conventions

> **Chapter:** Range Queries  
> **Course:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A **range query** asks for a result computed over a contiguous portion of a sequence, such as the sum, minimum, maximum, number of elements satisfying a condition, or an associative combination over elements within an index interval. The same problem can be implemented using a direct scan, prefix sums, a Fenwick tree, a segment tree, or a sparse table; the choice depends on the aggregation operation and how frequently the data is updated.

Before choosing a data structure, you must specify **which range is being queried**. The difference between a closed range `[l,r]` and a half-open range `[l,r)` is a common source of off-by-one errors. This lesson adopts the half-open range as its internal convention: including index `l` and excluding index `r`. As a result, the length of a range is always `r-l`, an empty range is naturally represented by `[l,l)`, and the right boundary can equal `n` for an `n`-element array.

We will build the query model, convert between index conventions, handle empty/single-element/full-array ranges, distinguish static and dynamic queries, and connect these models to prefix sums, difference arrays, Fenwick trees, and segment trees. The goal is to establish a clear boundary contract before writing algorithms within the scope of `COMPUTER_SCIENCE_DATA_STRUCTURES`.

## 1. Range Query Model

Given an array:

\[
A=[A_0,A_1,\ldots,A_{n-1}]
\]

with `n` elements indexed from `0` to `n-1`. A range query takes two boundaries `l` and `r`, and aggregates the elements belonging to that range.

Under the half-open convention:

\[
A[l:r]=\{A_i\mid l\le i<r\}.
\]

A sum query can be written as:

\[
Q_{\mathrm{sum}}(l,r)=\sum_{i=l}^{r-1} A_i.
\]

A min query:

\[
Q_{\min}(l,r)=\min_{l\le i<r} A_i.
\]

Other queries may count elements, compute max, gcd, XOR, string concatenation, or combine with another operation. The two boundaries are part of the **query API**; every underlying data structure must use the same interpretation.

### 1.1. Valid Boundary Domain

For an array of length `n`, a half-open range is valid when:

\[
0\le l\le r\le n.
\]

This allows:

- `l=0`: starting from the first element.
- `r=n`: ending immediately after the last element.
- `l=r`: an empty range.
- `l=0,r=n`: the entire array.

Range length:

\[
|[l,r)|=r-l.
\]

There is no `+ 1`. This is the property that makes half-open ranges convenient in loops and APIs.

### 1.2. Concrete Example

Given:

```python
A = [4, 7, -2, 5, 9]
```

| Range | Included indices | Elements | Length |
|---|---|---|---:|
| `[0,5)` | 0, 1, 2, 3, 4 | 4, 7, -2, 5, 9 | 5 |
| `[1,4)` | 1, 2, 3 | 7, -2, 5 | 3 |
| `[2,3)` | 2 | -2 | 1 |
| `[3,3)` | none | empty | 0 |
| `[4,5)` | 4 | 9 | 1 |
| `[5,5)` | none | empty | 0 |

For `[1,4)`:

\[
Q_{\mathrm{sum}}(1,4)=7+(-2)+5=10.
\]

Index 4 is not included because the right boundary is excluded.

## 2. Half-Open Ranges vs. Closed Ranges

The two commonly encountered conventions are:

- **Closed range** `[l,r]`: includes both elements at index `l` and `r`.
- **Half-open range** `[l,r)`: includes the element at index `l` but excludes the element at index `r`.

For a valid closed range on a 0-indexed array:

\[
0\le l\le r<n,\qquad length=r-l+1.
\]

For a half-open range:

\[
0\le l\le r\le n,\qquad length=r-l.
\]

### 2.1. Converting Between Conventions

| Input convention | Equivalent half-open range |
|---|---|
| Zero-based inclusive `[L,R]` | `[L,R+1)` |
| Zero-based half-open `[L,R)` | Keep `[L,R)` |
| One-based inclusive `[L,R]` | `[L-1,R)` |
| Python slice `A[L:R]` | Already `[L,R)` |

For example, suppose a user enters one-based inclusive indices `[2,4]` on the sequence `[10,20,30,40,50]`. Converting to zero-based half-open:

\[
[L-1,R)=[1,4),
\]

which selects `[20,30,40]`.

With zero-based inclusive `[1,3]`, converting gives `[1,4)`, also selecting those three elements.

### 2.2. Why Normalize at the API Boundary?

If a program uses closed ranges in its external interface but uses half-open ranges in its data structures, convert **once at the API boundary**. Do not let each function guess the caller's convention.

For example:

```python
def inclusive_to_half_open(left: int, right: int, n: int) -> tuple[int, int]:
    """Convert zero-based [left, right] to [left, end) if valid."""
    if not (0 <= left <= right < n):
        raise IndexError("inclusive range is out of bounds")
    return left, right + 1
```

After conversion, all internal functions accept only `[l,r)`. This reduces special-case branches and avoids adding/subtracting 1 repeatedly across algorithm layers.

### 2.3. Closed Ranges Do Not Naturally Represent Empty Ranges

A closed range `[l,r]` with `l≤r` always contains at least one element. Some APIs adopt the convention that `l>r` means an empty range, but that is an extra rule and cannot be assumed by default across all libraries.

Half-open ranges have an unambiguous empty representation: `[l,l)`. Therefore, in this lesson, empty queries always use `l=r`.

## 3. Edge Cases That Must Be Defined

The most common bugs are not in the aggregation formula itself, but in boundary handling.

| Case | Half-open range | Meaning |
|---|---|---|
| Empty array | `[0,0)` when `n=0` | No elements |
| Full array | `[0,n)` | All elements |
| First element | `[0,1)` if `n≥1` | Only `A[0]` |
| Last element | `[n-1,n)` if `n≥1` | Only `A[n-1]` |
| Single-element range | `[i,i+1)` | Only `A[i]` |
| Empty range in the middle | `[i,i)` | No elements |
| Right boundary at array end | `r=n` | Valid |
| Left boundary past end | `l>n` | Invalid |
| Negative boundary | `l<0` or `r<0` | Invalid |
| Reversed boundaries | `l>r` | Invalid |

### 3.1. Empty Array

When `n=0`, the element index domain has no valid values, yet the half-open boundary domain still has exactly one valid range: `[0,0)`.

Do not attempt to access `A[0]` when `n=0`. Also do not compute the last index `n-1` before verifying the array is non-empty, because the result would be `-1`.

### 3.2. Last Element

For an array with `n=5`, the last index is 4. The range containing the last element is:

\[
[4,5),
\]

not `[4,4)`. The right boundary equals the array length, not the last index.

### 3.3. Empty Ranges and Aggregation Operations

An empty range has no elements. How the result is returned depends on the aggregation operation:

- Empty sum is usually 0.
- Empty XOR is usually 0.
- Empty product is usually 1.
- Empty element count is 0.
- Min/max on an empty set usually has no mathematical value; the API may return `None`/`optional`, or use an appropriate identity element if the value domain permits.

Do not return 0 for every empty query. For example, if the array can contain negative numbers, 0 is not a valid minimum identity for non-empty ranges and can hide bugs.

## 4. Boundary Validation Contract

A query function should validate:

1. The length of the data structure is `n`.
2. `l` and `r` are boundary indices of the exact integer type specified by the API.
3. `0≤l≤r≤n`.
4. The aggregation operation clearly defines the result when `l=r`.

Python example:

```python
def validate_range(n: int, left: int, right: int) -> None:
    if not (0 <= left <= right <= n):
        raise IndexError(
            f"invalid half-open range [{left}, {right}) for length {n}"
        )
```

This function does not automatically clamp boundaries to `0` or `n`. Silently clamping can turn a caller bug into a result that looks valid but violates intent.

If a product wants to support clamping, create a separate API with a clear name and documentation, such as `clamped_range_query`. Do not mix the two contracts "reject invalid range" and "clamp invalid range" in the same function.

### 4.1. Validate Before Converting

If an API accepts a closed range `[L,R]`, validate `0≤L≤R<n` before computing `R+1`. This avoids converting an invalid boundary or overflowing in languages with fixed-width integer types.

In C++, use appropriate index types, validate inputs before subtracting or adding, and avoid mixing negative integers with `std::size_t` without checking. A negative value converted to an unsigned type can become a very large number.

### 4.2. Do Not Use n - 1 as the Right Boundary

With half-open ranges, the full array is always `[0,n)`. There is no need to compute `n-1`. This rule also works when `n=0`, avoiding special-case boundary checks in many loops.

## 5. Workload Models: Queries and Updates

The same array can serve very different workloads. Before selecting a structure, identify two axes:

- **Queries:** computing sum/min/max/gcd/XOR/count over a range.
- **Updates:** immutable data, changing a single element, or adding/assigning a value across a whole range.

Three fundamental models:

| Model | Primary operations | Example |
|---|---|---|
| Static | Many queries, no updates | Finalized score array, querying sums over intervals |
| Point-dynamic | Range queries and single-position updates | Updating one product's price, then querying a group's total |
| Range-dynamic | Whole-range updates and range queries | Adding an allowance to a range of employees, querying a range total |

A structure optimal for static queries may be unsuitable under frequent updates. For instance, prefix sums allow very fast range sums, but changing one element forces adjusting all subsequent prefixes if the prefix array is maintained directly.

### 5.1. Distinguishing Three Operation Types

- **Range query:** read and aggregate elements in `[l,r)`.
- **Point update:** modify element `A[i]`.
- **Range update:** modify all elements `A[i]` with `l≤i<r`.

A problem may combine two or all three. For example, "range add + range sum" requires a structure supporting range updates and range sum queries; a single static prefix sum is not enough.

## 6. Aggregation Operations and Associativity

A range query typically combines elements using an operation `\oplus`:

\[
Q(l,r)=A_l\oplus A_{l+1}\oplus\cdots\oplus A_{r-1}.
\]

Many range query structures rely on **associativity**:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

If there is an identity element `e` such that:

\[
e\oplus a=a\oplus e=a,
\]

then the operation together with the identity element forms a *monoid*. A segment tree can handle associative operations of this kind, even when the operation is non-commutative, provided results are merged in left-to-right order.

Examples:

| Aggregation | Operation | Identity element |
|---|---|---|
| Sum | Addition | 0 |
| XOR | XOR | 0 |
| Product | Multiplication | 1 |
| Min | Smaller value | +∞ |
| Max | Larger value | -∞ |
| GCD | Greatest common divisor | 0 |
| String concatenation | String join | Empty string |

The identity elements for min/max assume the value domain can represent infinities or uses an appropriate result type. In production code, `None`/`optional` can be safer than a sentinel if no valid sentinel value exists.

### 6.1. Prefix Queries Require a Stronger Condition

Prefix sums rely on the property:

\[
P[r]-P[l]=\sum_{i=l}^{r-1}A_i.
\]

This is "canceling out the prefix before `l`" via subtraction. Not every aggregation operation has such a cancellation operation.

- Sum: uses subtraction.
- XOR: uses XOR again to cancel the prefix.
- Min/max: cannot obtain a range min by subtracting two prefix mins.
- GCD: cannot cancel a prefix with a simple inverse operation.

Therefore, do not choose a prefix array merely because a problem mentions "range". Check whether the aggregation supports prefix cancellation.

## 7. Prefix Sums for Static Sum Queries

For array `A`, define a prefix sum array of `n+1` elements:

\[
P[0]=0,\qquad P[i+1]=P[i]+A[i].
\]

Then:

\[
\boxed{sum(l,r)=P[r]-P[l]}
\]

for the half-open range `[l,r)`.

Reason: `P[r]` contains the sum from index 0 to `r-1`; `P[l]` contains the sum from 0 to `l-1`. Taking the difference removes the portion before `l`.

### 7.1. Step-by-Step Example

Given:

```python
A = [3, -2, 5, 1, 4]
```

Prefix sums:

```text
Boundary index i:  0   1   2   3   4   5
P[i]:              0   3   1   6   7  11
```

Query `[1,4)`:

\[
P[4]-P[1]=7-3=4.
\]

This matches `A[1]+A[2]+A[3]=-2+5+1=4`.

### 7.2. Python Implementation

```python
def build_prefix_sum(values: list[int]) -> list[int]:
    prefix = [0]
    for value in values:
        prefix.append(prefix[-1] + value)
    return prefix


def range_sum(prefix: list[int], left: int, right: int) -> int:
    n = len(prefix) - 1
    validate_range(n, left, right)
    return prefix[right] - prefix[left]


values = [3, -2, 5, 1, 4]
prefix = build_prefix_sum(values)

assert prefix == [0, 3, 1, 6, 7, 11]
assert range_sum(prefix, 1, 4) == 4
assert range_sum(prefix, 0, 5) == 11
assert range_sum(prefix, 3, 3) == 0
```

### 7.3. Complexity and Limitations

| Operation | Cost |
|---|---:|
| Build prefix sum | `O(n)` |
| Single range sum query `[l,r)` | `O(1)` |
| Prefix memory | `O(n)` |
| Single-element update if maintaining prefix directly | `O(n)` in general |

Prefix sums are suitable when data does not change after construction and there are many sum queries. If frequent point updates are needed, a Fenwick tree or segment tree is usually better.

### 7.4. C++: Prefix Sums with Half-Open Boundaries

```cpp
#include <cstddef>
#include <stdexcept>
#include <vector>

std::vector<long long> build_prefix_sum(
    const std::vector<long long>& values
) {
    std::vector<long long> prefix(values.size() + 1, 0);

    for (std::size_t i = 0; i < values.size(); ++i) {
        prefix[i + 1] = prefix[i] + values[i];
    }

    return prefix;
}

long long range_sum(
    const std::vector<long long>& prefix,
    std::size_t left,
    std::size_t right
) {
    if (prefix.empty()) {
        throw std::invalid_argument("prefix array must contain P[0]");
    }

    const std::size_t n = prefix.size() - 1;

    if (left > right || right > n) {
        throw std::out_of_range("invalid half-open range");
    }

    return prefix[right] - prefix[left];
}
```

The function takes `std::size_t`, so it cannot represent negative boundaries. If the original input uses signed integers, check for negative values before converting to unsigned. `long long` reduces overflow risk compared to `int`, but you must still ensure the actual sum fits in the representable range.

## 8. Difference Arrays for Range Addition Updates

Prefix sums support static sum queries. A related technique is the **difference array**, commonly used when there are many updates that add a value across an entire range.

Defined with an extended difference array of `n+1` cells:

\[
D[0]=A[0],\qquad D[i]=A[i]-A[i-1]\quad(0<i<n),\qquad D[n]=0.
\]

When adding `x` to the half-open range `[l,r)`:

\[
D[l]\mathrel{+}=x,\qquad D[r]\mathrel{-}=x.
\]

Because `0≤l≤r≤n`, both positions lie within the `(n+1)`-length difference array; when `r=n`, the sentinel cell `D[n]` records that the increment ends right after the last element.

After applying multiple updates, reconstruct the array by taking the prefix sum of `D`:

\[
A[i]=\sum_{j=0}^{i}D[j].
\]

### 8.1. Example

Initially:

```text
A = [2, 2, 2, 2, 2]
D = [2, 0, 0, 0, 0, 0]
```

Add 3 to `[1,4)`:

```text
D[1] += 3
D[4] -= 3

D = [2, 3, 0, 0, -3, 0]
Prefix(D) = [2, 5, 5, 5, 2]
```

The updated array is `[2,5,5,5,2]`.

### 8.2. When Is a Difference Array Suitable?

If there are many range updates and you only need to materialize the array once at the end:

- Each range add update takes `O(1)`.
- Reconstructing the entire array takes `O(n)`.
- Auxiliary space takes `O(n)`.

If queries are needed immediately between updates, a plain difference array is insufficient; use a Fenwick tree or segment tree depending on the operations.

## 9. Fenwick Trees and Segment Trees for Dynamic Data

When data changes, the structure needs to update aggregated information instead of rebuilding the entire prefix array.

### 9.1. Fenwick Tree (Binary Indexed Tree)

A Fenwick tree supports:

- Point update: add `delta` to `A[i]`.
- Prefix sum: compute the sum of `[0,r)`.
- Range sum: take the difference of two prefixes.

For `n` elements:

| Operation | Cost |
|---|---:|
| Point update | `O(log n)` |
| Prefix sum `[0,r)` | `O(log n)` |
| Range sum `[l,r)` | `O(log n)` |
| Memory | `O(n)` |

A standard Fenwick tree fits addition and point updates. Variants exist for other operations, but you cannot assume every aggregate plugs into the exact same formula.

Python implementation example:

```python
class FenwickTree:
    def __init__(self, values: list[int]):
        self.n = len(values)
        self.bit = [0] * (self.n + 1)

        for index, value in enumerate(values):
            self.add(index, value)

    def add(self, index: int, delta: int) -> None:
        if not 0 <= index < self.n:
            raise IndexError("point index out of bounds")

        i = index + 1
        while i <= self.n:
            self.bit[i] += delta
            i += i & -i

    def prefix_sum(self, end: int) -> int:
        """Sum over [0, end)."""
        if not 0 <= end <= self.n:
            raise IndexError("prefix boundary out of bounds")

        result = 0
        i = end
        while i > 0:
            result += self.bit[i]
            i -= i & -i
        return result

    def range_sum(self, left: int, right: int) -> int:
        validate_range(self.n, left, right)
        return self.prefix_sum(right) - self.prefix_sum(left)


fenwick = FenwickTree([3, -2, 5, 1, 4])
assert fenwick.range_sum(1, 4) == 4
fenwick.add(2, 3)  # A[2] increases from 5 to 8
assert fenwick.range_sum(1, 4) == 7
```

The constructor above inserts each element using `add`, so build time is `O(n log n)`. There is a linear `O(n)` Fenwick tree construction method that propagates each node's contribution to its parent; initialization choice does not affect subsequent query/update complexity.

Note that `add(index, delta)` takes a **change amount**, not a new value. To assign `A[index]=new_value`, the caller must know the old value and call `add(index, new_value - old_value)`.

### 9.2. Segment Tree

A segment tree partitions the array into subranges, storing the aggregated result at each node. A parent node stores the merged result of its left and right children.

For an array of length `n`, a segment tree supports range queries and point updates in `O(log n)`. A lazy propagation variant also supports certain range updates in `O(log n)` per operation.

An iterative implementation for sums:

```python
class SumSegmentTree:
    def __init__(self, values: list[int]):
        self.n = len(values)
        self.size = 1
        while self.size < self.n:
            self.size *= 2

        self.tree = [0] * (2 * self.size)

        for i, value in enumerate(values):
            self.tree[self.size + i] = value

        for node in range(self.size - 1, 0, -1):
            self.tree[node] = (
                self.tree[2 * node] + self.tree[2 * node + 1]
            )

    def range_sum(self, left: int, right: int) -> int:
        validate_range(self.n, left, right)

        left += self.size
        right += self.size
        result = 0

        while left < right:
            if left & 1:
                result += self.tree[left]
                left += 1

            if right & 1:
                right -= 1
                result += self.tree[right]

            left //= 2
            right //= 2

        return result

    def set_value(self, index: int, value: int) -> None:
        if not 0 <= index < self.n:
            raise IndexError("point index out of bounds")

        node = self.size + index
        self.tree[node] = value
        node //= 2

        while node:
            self.tree[node] = (
                self.tree[2 * node] + self.tree[2 * node + 1]
            )
            node //= 2


segment = SumSegmentTree([3, -2, 5, 1, 4])
assert segment.range_sum(1, 4) == 4
segment.set_value(2, 8)
assert segment.range_sum(1, 4) == 7
assert segment.range_sum(3, 3) == 0
```

The tree uses the identity element 0 for addition, so empty queries return 0. When switching to min, max, or another operation, change the initial identity value and merge operation accordingly.

### 9.3. Comparing Fenwick Trees and Segment Trees

| Criterion | Fenwick tree | Segment tree |
|---|---|---|
| Prefix sum | `O(log n)` | `O(log n)` |
| Range sum | `O(log n)` via prefix difference | `O(log n)` directly |
| Point update | `O(log n)` | `O(log n)` |
| General range min/max | Not a simple standard choice | Directly supported |
| Range update | Has variants, e.g., two Fenwicks for range add + range sum | Lazy propagation |
| Memory | `O(n)` with small constant | Usually `O(n)` with larger constant |
| Implementation | Compact for sum/prefix | More flexible, more details |

Choose a Fenwick tree when the workload is mainly point adds and sum/prefix queries. Choose a segment tree when aggregations are diverse, general range queries are needed, or range updates with lazy propagation are required.

## 10. Sparse Tables for Static Queries

If the array does not change and min/max/gcd queries are performed repeatedly, a sparse table is worth considering.

- Build: `O(n log n)`.
- Range min/max/gcd query: typically `O(1)` after preprocessing.
- Element update: not suitable; changing data usually requires rebuilding.

For min, a sparse table exploits idempotence:

\[
\min(x,x)=x.
\]

A range can be covered by two power-of-2-length blocks that may overlap; the overlap is taken twice, but min leaves the result unchanged. This overlapping trick cannot be used for sums because the intersection would be added twice.

## 11. Boundary Conventions in Loops and APIs

Half-open ranges give loops natural conditions:

```python
for i in range(left, right):
    process(A[i])
```

The exact number of iterations is `right-left`. When `left=right`, the loop does not run; when `right=n`, the last element processed is at index `n-1`.

### 11.1. Array Slicing and Iterators

In Python, `A[left:right]` uses a half-open range. In C++, iterator ranges typically have the form `[first,last)`, where `last` points just past the last included element.

This consistency allows combining query APIs with slicing, iterators, and loops without adding 1 everywhere.

### 11.2. Two-Dimensional Range Queries

For a matrix `A` with `rows` rows and `cols` columns, a rectangle can be represented by:

\[
[row_1,row_2)\times[col_1,col_2).
\]

Validity conditions:

\[
0\le row_1\le row_2\le rows,
\]
\[
0\le col_1\le col_2\le cols.
\]

Number of cells in the rectangle:

\[
(row_2-row_1)(col_2-col_1).
\]

The half-open convention extends directly from one dimension to multiple dimensions.

## 12. Common Off-by-One Bugs

| Bug | Why it is wrong | How to fix |
|---|---|---|
| Treating `right` as the last element index in `[l,r)` | Element at `r` is included erroneously | Treat `r` as the boundary after the last element |
| Using `r-l+1` for a half-open range | Length is off by +1 | Use `r-l` |
| Using `P[r+1]-P[l]` with half-open prefix | Includes extra `A[r]` | Use `P[r]-P[l]` |
| Dropping last element on full-array query | Used `r=n-1` | Use `r=n` |
| Creating single-element range `[i,i)` | This is an empty range | Use `[i,i+1)` |
| Allowing `l>r` without a rule | Can cause bad loops or invalid indices | Reject or explicitly define empty behavior |
| Automatically clamping boundaries | Hides caller bugs | Choose an explicit reject/clamp contract |
| Adding 1 before validating inclusive boundaries | Can overflow or convert invalid ranges | Validate first, then convert |
| Mixing zero-based and one-based | Shifts every query | Normalize at the input API boundary |
| Using an unsuitable sentinel for min/max | Empty results may be wrong | Use the true identity or optional |

### 12.1. Pre-Implementation Checklist

- [ ] Is the array 0-indexed or 1-indexed?
- [ ] Is the right boundary inclusive or exclusive?
- [ ] Are empty ranges allowed?
- [ ] Can the right boundary equal `n`?
- [ ] Are out-of-domain inputs rejected or clamped?
- [ ] Is an empty query result the identity, an error, or optional?
- [ ] Does the data have point updates or range updates?
- [ ] Does the aggregation operation have associativity and an identity element?
- [ ] Does prefix querying have a suitable prefix cancellation operation?
- [ ] Is the numeric type wide enough for the aggregated results?

## 13. Choosing a Structure by Problem

| Workload | Suggested structure | Main cost |
|---|---|---|
| Static array, many sum queries | Prefix sum | Build `O(n)`, query `O(1)` |
| Many range-add updates, only materialize at end | Difference array | Update `O(1)`, materialize `O(n)` |
| Point updates + sum queries | Fenwick tree | Each operation `O(log n)` |
| Point updates + general range aggregate | Segment tree | Each operation `O(log n)` |
| Range updates + range queries | Lazy segment tree or specialized structure | Typically `O(log n)` |
| Static array, many min/max/gcd queries | Sparse table | Build `O(n log n)`, query `O(1)` |
| Few queries, small data | Direct scan | Each query `O(r-l)`, simple code |

Do not pick a structure based solely on one operation's bound. Consider total query count, update count, aggregate type, memory, and ordering requirements.

## 14. Boundary Testing Example

A small test suite should cover both valid and invalid ranges:

```python
def test_range_contract():
    values = [4, 7, -2, 5, 9]
    prefix = build_prefix_sum(values)

    # Full array.
    assert range_sum(prefix, 0, 5) == 23

    # Single element at start and end.
    assert range_sum(prefix, 0, 1) == 4
    assert range_sum(prefix, 4, 5) == 9

    # Middle range.
    assert range_sum(prefix, 1, 4) == 10

    # Empty ranges at start, middle, and end.
    assert range_sum(prefix, 0, 0) == 0
    assert range_sum(prefix, 2, 2) == 0
    assert range_sum(prefix, 5, 5) == 0

    # Empty array has exactly one valid range.
    empty_prefix = build_prefix_sum([])
    assert range_sum(empty_prefix, 0, 0) == 0

    # Invalid boundaries must be rejected.
    for left, right in [(-1, 0), (0, 6), (3, 2), (6, 6)]:
        try:
            range_sum(prefix, left, right)
        except IndexError:
            pass
        else:
            raise AssertionError("invalid range was accepted")
```

Boundary testing is especially helpful for prefix sums and segment trees because both structures often use boundary indices instead of element indices. Run the same test cases across every implementation to ensure they enforce the same contract.

## 15. Practice Exercises and Hints

**Exercise 1 — Reading a half-open range.** Given `A=[8,3,6,2,9]`, which elements are in `[1,4)` and what is its length?

*Hint:* Take indices 1, 2, 3: `[3,6,2]`; length `4-1=3`.

**Exercise 2 — Last element.** In a 12-element 0-indexed array, what is the range containing the last element?

*Hint:* `[11,12)`.

**Exercise 3 — Empty full array.** When `n=0`, what valid half-open range represents the entire array?

*Hint:* `[0,0)`; do not access `A[0]`.

**Exercise 4 — Converting inclusive.** Convert the zero-based inclusive range `[2,5]` to half-open.

*Hint:* `[2,6)`.

**Exercise 5 — Converting one-based.** An API accepts a one-based inclusive range `[3,7]`. Convert it to zero-based half-open.

*Hint:* `[2,7)`.

**Exercise 6 — Length.** Why is the length of `[l,r)` equal to `r-l`, while `[l,r]` is `r-l+1`?

*Hint:* Half-open excludes the right boundary; closed includes both endpoints.

**Exercise 7 — Prefix sum.** Given `A=[2,5,-1,4]`, build the prefix array and compute the sum of `[1,4)`.

*Hint:* `P=[0,2,7,6,10]`; result `P[4]-P[1]=8`.

**Exercise 8 — Empty range.** Why is `sum(l,l)=0` with prefix sums, whereas `min(l,l)` does not necessarily return an array element?

*Hint:* Empty sum has identity 0; min of an empty set has no value unless an identity or optional is specified.

**Exercise 9 — Point update.** A prefix sum has been built from an array. If `A[i]` changes, which prefixes may have to change?

*Hint:* Every `P[j]` with `j>i`; potentially `O(n)` prefixes.

**Exercise 10 — Difference array.** Add 4 to `[2,5)`. Which two positions in the difference array are updated?

*Hint:* `D[2]+=4`, `D[5]-=4`; the difference array needs space up to boundary `r`.

**Exercise 11 — Fenwick tree.** Does `add(i, delta)` accept a new value or a change amount?

*Hint:* It accepts a change amount; to assign a new value, pass `new-old`.

**Exercise 12 — Segment tree.** Why can a parent node combine the results of its two child nodes?

*Hint:* The aggregation requires associativity, and the left/right subtrees represent two contiguous subranges.

**Exercise 13 — Sparse table.** Why can a min query use two overlapping power-of-2 blocks without double-counting the intersection?

*Hint:* Min is idempotent: `min(x,x)=x`; this trick does not work for sums.

**Exercise 14 — Choosing a structure.** A static array has millions of sum queries and no updates. Which structure is reasonable?

*Hint:* Prefix sum, `O(n)` build, `O(1)` per query.

**Exercise 15 — Choosing a dynamic structure.** An array has frequent point updates and range sum queries. Name two options and their main difference.

*Hint:* Fenwick tree is compact for sum; segment tree is more flexible for other aggregates.

**Exercise 16 — Contract check.** A function accepts `[l,r)` and allows `r=n`. Why does this not access `A[n]`?

*Hint:* The loop only processes `i<r`; the last element accessed is at `n-1`.

**Exercise 17 — Unsigned bug.** In C++, what can happen if `left=-1` is converted to `std::size_t` before validation?

*Hint:* The negative value converts to a huge unsigned integer; post-conversion checks no longer reflect the original intent.

**Exercise 18 — 2D extension.** For an 8-row, 10-column matrix, write the half-open rectangular range taking rows 2 through 5 and columns 3 through 7.

*Hint:* `[2,6) × [3,8)`.

---

**Key takeaway:** A range query needs a single boundary contract. Using zero-based half-open `[l,r)` makes the validity condition `0≤l≤r≤n`, the length `r-l`, an empty range `[l,l)`, and the full array `[0,n)`. Convert inclusive/one-based ranges right at the API boundary and keep this convention internally. Choose prefix sums for static sum queries, difference arrays for many range-add updates before reconstruction, Fenwick trees for point updates + sums, segment trees for flexible aggregates, and sparse tables for suitable static queries. Always test empty ranges, first/last elements, the full array, boundary `n`, reversed boundaries, and empty inputs before trusting the result.
