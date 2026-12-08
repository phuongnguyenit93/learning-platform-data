# Fenwick Trees: Responsibility Ranges of Each Index

## 1. Why Does Each Index in a Fenwick Tree Cover a Range?

When computing the prefix sum of an array, we could add elements sequentially from the start of the array up to the target position. That approach is simple, but each query can take O(n). If we need to update an element and continue querying repeatedly, recomputing from scratch every time is wasteful.

A **Fenwick tree**, also known as a **Binary Indexed Tree (BIT)**, stores partial sums to support single-point updates and prefix sum queries in O(log n). The core idea is: each cell `bit[i]` is responsible for a contiguous range ending at index i.

With 1-based internal indexing, the length of the range covered by i is:

\[
lowbit(i)=i\ \&\ (-i)
\]

Therefore, cell `bit[i]` stores the sum over the range:

\[
\boxed{[i-lowbit(i)+1,\ i]}
\]

This segment is called the *responsibility range*—the range that index i is responsible for aggregating. The ranges of two different indices may be nested or disjoint; they do not form a global partition. When querying a prefix, the algorithm picks a group of disjoint ranges that combine into the requested segment. When updating an element, the algorithm visits precisely those cells whose responsibility ranges contain that position.

In the **Range Queries** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson focuses on the meaning of each index's responsibility range. We will read lowbit, determine the range stored by `bit[i]`, trace index chains during queries/updates, and prove why the selected ranges form an exact partition.

**After this lesson, you will be able to:**

1. Compute `lowbit(i)` from the binary representation of i.
2. Determine the exact range `[i-lowbit(i)+1, i]` covered by `bit[i]`.
3. Explain why `prefix_sum` uses disjoint ranges to cover a prefix.
4. Explain why updating one position must modify the index chain `i += lowbit(i)`.
5. Distinguish 1-based internal indexing from 0-based array indexing in the API.
6. Analyze the complexity and invariants of a Fenwick tree.

## 2. Indexing Convention: Internally 1-Based

A Fenwick tree typically uses 1-based indexing because the `lowbit(i)` formula and step jumps do not work properly at i = 0.

For an original array:

```text
Python array index:    0   1   2   3   4   5
Value:                 4   2   7   1   3   5

Internal BIT index:    1   2   3   4   5   6
Corresponding value:   4   2   7   1   3   5
```

The element at array index 0 is stored as element 1 of the Fenwick tree. In general:

\[
internal\_index=array\_index+1.
\]

Cell `bit[0]` is left unused and does not participate in queries or updates. Thus, if the array has n elements, the BIT array needs n+1 cells.

In this lesson, responsibility-range formulas always use 1-based internal indices. When moving to the Python API later, we convert indices at the method boundary.

## 3. The lowbit Function and Its Binary Meaning

`lowbit(i)` extracts the lowest set bit (1-bit) of a positive integer i—equivalently, the largest power of 2 that divides i.

Examples:

| i | Binary | lowbit(i) | Interpretation |
| ---: | --- | ---: | --- |
| 1 | `0001` | 1 | 2⁰ |
| 2 | `0010` | 2 | 2¹ |
| 3 | `0011` | 1 | 2⁰ |
| 4 | `0100` | 4 | 2² |
| 5 | `0101` | 1 | 2⁰ |
| 6 | `0110` | 2 | 2¹ |
| 7 | `0111` | 1 | 2⁰ |
| 8 | `1000` | 8 | 2³ |
| 10 | `1010` | 2 | 2¹ |
| 12 | `1100` | 4 | 2² |

In bit arithmetic:

\[
lowbit(i)=i\ \&\ (-i).
\]

Example with i = 12:

```text
 12 = 0000 1100
-12 = 1111 0100   (two's complement representation)
     ---------
&    0000 0100 = 4
```

Thus `lowbit(12) = 4`. For positive i, this formula retains only the lowest 1-bit and clears all remaining 1-bits.

### 3.1. Viewing lowbit via Trailing Zero Bits

If i is divisible by 8 but not by 16, its trailing bits have the form ...1000; lowbit equals 8. If i is divisible by 4 but not by 8, the lowest two bits are 00 and the 1-bit immediately before them is the lowest set bit; lowbit equals 4.

The number of consecutive trailing zeros in binary indicates the exponent of the power of 2 in lowbit:

- Ends in ...1 → lowbit = 1.
- Ends in ...10 → lowbit = 2.
- Ends in ...100 → lowbit = 4.
- Ends in ...1000 → lowbit = 8.

## 4. Responsibility Range of bit[i]

The BIT cell at index i stores the sum of exactly `lowbit(i)` elements ending at i:

\[
bit[i]=\sum_{k=i-lowbit(i)+1}^{i}a[k].
\]

Here a is the original array indexed from 1 in the formula.

Examples:

- `bit[1]` stores the sum of range [1,1].
- `bit[2]` stores the sum of range [1,2].
- `bit[3]` stores the sum of range [3,3].
- `bit[4]` stores the sum of range [1,4].
- `bit[6]` stores the sum of range [5,6].
- `bit[12]` stores the sum of range [9,12].

This is the core definition of the responsibility range. A cell does not necessarily store only the value at that index; it can store the sum of multiple elements.

### 4.1. Responsibility Range Table from 1 to 12

| Index i | lowbit(i) | Responsibility range of bit[i] |
| ---: | ---: | --- |
| 1 | 1 | [1,1] |
| 2 | 2 | [1,2] |
| 3 | 1 | [3,3] |
| 4 | 4 | [1,4] |
| 5 | 1 | [5,5] |
| 6 | 2 | [5,6] |
| 7 | 1 | [7,7] |
| 8 | 8 | [1,8] |
| 9 | 1 | [9,9] |
| 10 | 2 | [9,10] |
| 11 | 1 | [11,11] |
| 12 | 4 | [9,12] |

Notice that ranges can be nested:

- `bit[1]` lies inside the range of `bit[2]`.
- The range of `bit[2]` lies inside the range of `bit[4]`.
- The range of `bit[4]` lies inside the range of `bit[8]`.

BIT cells do not form a global partition. They are range sums of varying sizes, structured so they can be assembled into prefixes.

### 4.2. Visualizing Selected Ranges

For indices 1 through 8:

```text
Index:   1  2  3  4  5  6  7  8

bit[1]:  [1]
bit[2]:  [1-----2]
bit[3]:        [3]
bit[4]:  [1-----------4]
bit[5]:              [5]
bit[6]:              [5-----6]
bit[7]:                    [7]
bit[8]:  [1-----------------------8]
```

Range lengths grow by powers of 2 at indices divisible by the corresponding power. For example, `bit[8]` covers eight elements, whereas `bit[6]` covers two elements.

## 5. Why Does the Range Start at i-lowbit(i)+1?

Let `t = lowbit(i)`. Since t is the largest power of 2 dividing i, i can be written as:

\[
i=q\cdot t
\]

with q being an odd integer. The range ending at i with length t is:

\[
[i-t+1,\ i].
\]

This is the final block of t elements ending at i. The block boundary aligns to multiples of t:

\[
i-t+1=(q-1)t+1.
\]

Because q is odd, this block starts immediately after the preceding even multiple of t. That alignment rule makes blocks chain together seamlessly as we strip off lowbit during a prefix query.

Example i = 12:

- `lowbit(12) = 4`.
- 12 is a multiple of 4, but not a multiple of 8.
- The responsibility range is the last four positions ending at 12: [9,12].

Example i = 10:

- `lowbit(10) = 2`.
- The responsibility range is [9,10].

## 6. Prefix Sum Query: Merging Disjoint Ranges

Definition:

\[
prefix(r)=\sum_{k=1}^{r}a[k].
\]

To compute the sum from 1 to r, the Fenwick tree takes cell `bit[r]`, then moves to index:

\[
r\gets r-lowbit(r).
\]

Repeat until r = 0.

Pseudocode:

```text
PREFIX_SUM(r):
    total = 0
    while r > 0:
        total = total + bit[r]
        r = r - lowbit(r)
    return total
```

In each iteration, the algorithm takes the responsibility range ending at r. The new index is the point right before that range:

\[
new\_r=r-lowbit(r).
\]

Therefore the next range ends at `new_r`, without overlapping the range just taken.

### 6.1. Example prefix(13)

Assume the BIT is large enough to include index 13:

1. `r = 13`, `lowbit(13) = 1`: take range [13,13].
2. `r = 12`, `lowbit(12) = 4`: take range [9,12].
3. `r = 8`, `lowbit(8) = 8`: take range [1,8].
4. `r = 0`: stop.

We get:

```text
prefix(13)
  = bit[13] + bit[12] + bit[8]
  = sum[13,13] + sum[9,12] + sum[1,8]
  = sum[1,13]
```

The three ranges [1,8], [9,12], [13,13] are disjoint and cover [1,13] completely. No element is missed or added twice.

This also matches the binary representation `13 = 8 + 4 + 1`. The query picks a block of length 1 ending at 13, a block of length 4 ending at 12, and a block of length 8 ending at 8. The 1-bits of r determine the sizes of the merged blocks, and lowbit identifies the next block to take.

### 6.2. Example prefix(11)

Index chain:

```text
11 → 10 → 8 → 0
```

Ranges:

- `bit[11]`: [11,11].
- `bit[10]`: [9,10].
- `bit[8]`: [1,8].

Combined:

\[
[1,8]\cup[9,10]\cup[11,11]=[1,11].
\]

This is why subtracting lowbit produces a partition of the prefix.

### 6.3. General Proof by Induction

At any step with index r > 0, cell `bit[r]` stores the sum over:

\[
[r-lowbit(r)+1,\ r].
\]

After taking this cell, the new index is `r' = r-lowbit(r)`. The remaining prefix is precisely [1,r']. By the same rule, subsequent steps partition [1,r']. Thus, after iterating down to 0, all selected ranges are disjoint and their union equals [1,r_initial].

## 7. Point Update: Finding All Ranges Containing That Position

Suppose we add delta to the element at position p. Every BIT cell whose responsibility range contains p must be updated.

The index chain is generated by:

\[
i\gets i+lowbit(i)
\]

starting from i = p, repeating while i does not exceed n.

Pseudocode:

```text
ADD(p, delta):
    i = p
    while i <= n:
        bit[i] = bit[i] + delta
        i = i + lowbit(i)
```

Every visited cell has a responsibility range containing position p. We do not modify every cell larger than p; we jump directly to the relevant ancestor blocks in the index structure.

### 7.1. Example Updating Position 5

With n = 12, starting at p = 5:

```text
5 → 6 → 8 → 16 (exceeds n, stop)
```

Modified cells:

| Index | lowbit | Responsibility range | Contains position 5? |
| ---: | ---: | --- | --- |
| 5 | 1 | [5,5] | Yes |
| 6 | 2 | [5,6] | Yes |
| 8 | 8 | [1,8] | Yes |

`bit[7]` is not modified because range [7,7] does not contain position 5. `bit[12]` is not modified because range [9,12] does not contain position 5 either.

### 7.2. Why Is the Step i+lowbit(i)?

The current cell i covers a block of length `t = lowbit(i)`. Index `i+t` is the endpoint of the next larger block whose range encloses the current block and position p. Adding lowbit skips indices that do not cover p and moves directly to the next enclosing aggregate cell.

For p = 5:

- `bit[5]` covers [5,5].
- `bit[6]` covers [5,6], enclosing the previous block plus element 6.
- `bit[8]` covers [1,8], enclosing block [5,6] and everything before it.

This chain continues until the index exceeds the array size.

## 8. Relationship Between the Two Index Traversals

A Fenwick tree has two key loops:

| Purpose | Formula | Meaning |
| --- | --- | --- |
| Prefix query | `i -= lowbit(i)` | Step back to right before the range just added |
| Point update | `i += lowbit(i)` | Advance to the next aggregate range containing the updated point |

The two formulas look similar but move in opposite directions and serve different purposes.

```text
QUERY:   r → r-lowbit(r) → ... → 0
         pick disjoint blocks to assemble a prefix

UPDATE:  p → p+lowbit(p) → ... → > n
         update every BIT block containing p
```

Do not use the update formula in a query or vice versa. If a query adds lowbit, the index moves away from the prefix; if an update subtracts lowbit, the loop fails to reach enclosing blocks or drops to 0.

## 9. Complete Numerical Example

Consider the 1-based array:

\[
a=[2,1,3,4,5,2,1,6].
\]

Here n = 8. The BIT cells are:

| i | Responsibility range | Sum stored in bit[i] |
| ---: | --- | ---: |
| 1 | [1,1] | 2 |
| 2 | [1,2] | 3 |
| 3 | [3,3] | 3 |
| 4 | [1,4] | 10 |
| 5 | [5,5] | 5 |
| 6 | [5,6] | 7 |
| 7 | [7,7] | 1 |
| 8 | [1,8] | 24 |

### 9.1. Computing the Sum of the First Seven Elements

Query chain:

```text
7 → 6 → 4 → 0
```

Ranges:

- `bit[7] = sum[7,7] = 1`.
- `bit[6] = sum[5,6] = 7`.
- `bit[4] = sum[1,4] = 10`.

Therefore:

\[
prefix(7)=1+7+10=18.
\]

### 9.2. Adding 3 to the Fifth Element

Initially `a[5] = 5`. Update `a[5] += 3`:

```text
5 → 6 → 8 → 16 (stop because n = 8)
```

Cells incremented by 3:

- `bit[5]`: range [5,5].
- `bit[6]`: range [5,6].
- `bit[8]`: range [1,8].

Other cells do not cover element 5 and stay unchanged. After the update, the sum of the first seven elements is 21.

## 10. From Responsibility Ranges to Arbitrary Range Sums

Once we have prefix sums:

\[
prefix(r)=\sum_{k=1}^{r}a[k],
\]

we compute the closed range sum [l,r] by:

\[
\boxed{range(l,r)=prefix(r)-prefix(l-1)}.
\]

Reason: `prefix(r)` contains elements 1 through r; subtracting the portion from 1 through l-1 leaves exactly [l,r].

For a 0-based array in Python, if the API uses half-open ranges [left,right), the formula is:

\[
range\_sum(left,right)=prefix(right)-prefix(left).
\]

The half-open range contains positions left, left+1, ..., right-1.

## 11. Fenwick Tree Implementation in Python

The class below exposes a 0-based external API while converting to 1-based indexing internally. It supports:

- Building the BIT from an array in O(n).
- Adding delta to an element.
- Assigning a new value to an element.
- Computing the prefix sum of the first `end` elements.
- Computing the sum of half-open range [left,right).

```python
class FenwickTree:
    def __init__(self, values):
        self.values = list(values)
        self.n = len(self.values)
        self.bit = [0] + self.values[:]

        # Build BIT bottom-up in O(n).
        for i in range(1, self.n + 1):
            parent = i + (i & -i)
            if parent <= self.n:
                self.bit[parent] += self.bit[i]

    def add(self, index, delta):
        if not 0 <= index < self.n:
            raise IndexError("index out of range")

        self.values[index] += delta
        i = index + 1

        while i <= self.n:
            self.bit[i] += delta
            i += i & -i

    def set_value(self, index, value):
        if not 0 <= index < self.n:
            raise IndexError("index out of range")

        delta = value - self.values[index]
        self.add(index, delta)

    def prefix_sum(self, end):
        # Sum of values[0:end], with end in [0, n].
        if not 0 <= end <= self.n:
            raise IndexError("prefix boundary out of range")

        total = 0
        i = end

        while i > 0:
            total += self.bit[i]
            i -= i & -i

        return total

    def range_sum(self, left, right):
        # Sum of half-open range [left, right).
        if not 0 <= left <= right <= self.n:
            raise IndexError("invalid range")

        return self.prefix_sum(right) - self.prefix_sum(left)


values = [2, 1, 3, 4, 5, 2, 1, 6]
fenwick = FenwickTree(values)

assert fenwick.prefix_sum(7) == 18
assert fenwick.range_sum(3, 7) == 12

fenwick.add(4, 3)  # element at index 4 increases by 3
assert fenwick.prefix_sum(7) == 21
assert fenwick.range_sum(4, 5) == 8

fenwick.set_value(0, 10)
assert fenwick.range_sum(0, 1) == 10
```

### 11.1. Why Is Construction O(n)?

We initialize `bit[i]` with value `a[i]`. Then each cell i passes its accumulated sum to index:

\[
parent=i+lowbit(i).
\]

The loop runs in ascending order of i, so when a cell passes its sum to parent, all smaller child cells have already contributed to it. Each index performs at most one transfer, so construction takes O(n).

## 12. Key Invariants of a Fenwick Tree

A Fenwick tree storing sums must maintain these invariants:

1. `bit[0]` is unused.
2. For each i from 1 to n, `bit[i]` equals the sum over [i-lowbit(i)+1, i].
3. On every update to element p, every cell whose responsibility range contains p gets delta added.
4. Prefix queries select disjoint ranges whose union equals [1,r].
5. BIT size equals n+1 if the original array has n elements.

If a BIT cell is under-updated or over-updated, prefix queries can fail even if some other queries happen to return the right number.

## 13. Complexity

For n elements:

| Operation | Time |
| --- | ---: |
| Compute lowbit | O(1) |
| Prefix sum query | O(log n) |
| Single point update | O(log n) |
| Range sum via two prefixes | O(log n) |
| Bottom-up BIT build | O(n) |
| Memory | O(n) |

Each query iteration strips at least one lowest 1-bit from the index, so the iteration count is bounded by the number of bits of n, i.e., O(log n). For updates, the index advances across power-of-two blocks and steps are also bounded by O(log n).

## 14. Scope and Limitations

A basic Fenwick tree is well-suited for:

- Updating a value at one position by a delta.
- Querying prefix sums.
- Querying range sums when addition has subtraction.
- Certain combine operations with matching algebraic properties, such as XOR.

For sums, subtraction lets us take the difference of two prefixes to get any range. Not every operation has an inverse. For example, you cannot generally obtain min(l,r) by taking the difference of two prefix minimums. Min/max queries or complex range updates may require another structure or a specialized Fenwick variant with its own constraints.

A Fenwick tree also does not store the list of elements in each range directly; it stores only responsibility sums. If you need to query richer information or perform broader range operations, a segment tree may fit better.

## 15. Common Mistakes

### Mistake 1 — Using Index 0 Directly in lowbit Formulas

`lowbit(0) = 0`, so the update loop `i += lowbit(i)` will not advance. Use 1-based internal indexing.

### Mistake 2 — Thinking bit[i] Only Stores a[i]

A BIT cell stores the sum of the entire range [i-lowbit(i)+1,i], not just a single element.

### Mistake 3 — Going the Wrong Direction in Queries

Queries use `i -= lowbit(i)` to step back to the remaining prefix.

### Mistake 4 — Going the Wrong Direction in Updates

Updates use `i += lowbit(i)` to find the next enclosing aggregate cell containing the modified position.

### Mistake 5 — Overlapping Ranges in Prefix Queries

Selected ranges must be disjoint. Each step subtracts lowbit so the new endpoint sits immediately before the range just taken.

### Mistake 6 — Updating Every Index Greater Than p

Only cells on the chain `p, p+lowbit(p), ...` cover position p. Larger indices whose ranges start after p must not be modified.

### Mistake 7 — Confusing Closed and Half-Open Ranges

In internal formulas, ranges are closed [l,r]. The Python API in this lesson uses [left,right) for convenience with slicing; convert boundaries accurately.

### Mistake 8 — Using Prefix Differences for Operations Without Inverses

The formula `prefix(r)-prefix(l-1)` relies on subtraction for sums. It cannot be blindly applied to min or max.

### Mistake 9 — Building a BIT by Calling add for Each Element and Thinking It Is O(n)

Calling add n times takes O(n log n). Only the parent-propagation loop in the implementation achieves O(n).

## 16. Self-Check Exercises

**Exercise 1 — lowbit.** Compute `lowbit(18)`, `lowbit(24)`, and `lowbit(31)`.

**Exercise 2 — Responsibility range.** Which range does cell `bit[14]` cover?

**Exercise 3 — Indexing.** A Python array has an element at index 6. What is its internal index in the BIT?

**Exercise 4 — Prefix chain.** When querying `prefix(13)`, what sequence of indices is visited?

**Exercise 5 — Partition.** Do the ranges selected when querying `prefix(13)` overlap? What range do they cover?

**Exercise 6 — Update chain.** With n = 20, updating internal position p = 6 modifies which BIT indices?

**Exercise 7 — Update range.** Why does `bit[7]` not need modification when updating position 5?

**Exercise 8 — Range sum.** If `prefix(9)=31` and `prefix(3)=10`, what is the sum of closed range [4,9]?

**Exercise 9 — Invariant.** Write the sum formula that `bit[i]` must store.

**Exercise 10 — Complexity.** Why doesn't a prefix query need to add sequentially from 1 to r?

**Exercise 11 — Construction.** Why does propagating sums from i to `i+lowbit(i)` in ascending order of i build the BIT in O(n)?

**Exercise 12 — Limitation.** Why can't the difference of two prefix minimums give the minimum on an arbitrary range?

### Selected Answer Hints

- **Exercise 1:** `lowbit(18)=2`, `lowbit(24)=8`, `lowbit(31)=1`.
- **Exercise 2:** `lowbit(14)=2`, so the range is [13,14].
- **Exercise 3:** Internal index is 7.
- **Exercise 4:** `13 → 12 → 8 → 0`.
- **Exercise 5:** No overlap; ranges [13,13], [9,12], [1,8] cover exactly [1,13].
- **Exercise 6:** `6 → 8 → 16`; 32 exceeds n so it stops. Modifies cells 6, 8, and 16.
- **Exercise 7:** Range of `bit[7]` is [7,7], which does not contain position 5.
- **Exercise 8:** `31 - 10 = 21`.
- **Exercise 9:** `bit[i] = sum(a[i-lowbit(i)+1 ... i])`.
- **Exercise 10:** Responsibility ranges assemble into a prefix partition; the number of selected ranges is O(log n).
- **Exercise 11:** Each i transfers its sum at most once to its parent; child contributions have already reached i before i is processed.
- **Exercise 12:** Min has no inverse operation analogous to subtraction; two prefix minimum values are insufficient to recover the minimum of the middle range.

## 17. Key Takeaways

In a 1-based Fenwick tree, each cell `bit[i]` covers exactly the range [i-lowbit(i)+1, i], with `lowbit(i)=i & -i`. During a prefix query, we take `bit[i]` and decrement i by lowbit; each new range ends immediately before the previous one, so the ranges are disjoint and merge into the exact prefix. During a point update at p, we increment the index by lowbit to visit the aggregate ranges containing p. Because both index chains take at most O(log n) steps, point updates and prefix queries are O(log n); range sums are computed as the difference of two prefixes. The most important takeaway is understanding each index's responsibility range: a BIT does not store individual elements at every cell, but rather range sums aligned to the binary representation of the index.
