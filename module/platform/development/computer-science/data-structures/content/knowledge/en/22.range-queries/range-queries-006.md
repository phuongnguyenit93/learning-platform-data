# Sparse Tables for Static Data

A statistics system may need to answer millions of questions such as: the minimum value over a range of days [l, r), the peak temperature in a time interval, or the greatest common divisor of a sequence of numbers. If the data does not change after building the index, we can preprocess it so each query requires only a couple of array accesses.

A **sparse table** is a data structure that preprocesses ranges whose lengths are powers of two. For operations that are both **associative** and **idempotent**—such as min, max, gcd, bitwise AND, and bitwise OR—a sparse table answers non-empty range queries in **O(1)** after an O(n log n) build. This structure is especially useful for RMQ (Range Minimum Query) on static arrays.

This lesson belongs to the **Range Queries** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations through **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to choose suitable structures. This lesson focuses on sparse tables for static data, half-open range conventions, conditions for O(1) queries, Python implementation, and how to choose alternative structures when data changes or the operation is unsuitable.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why sparse tables suit static data with many range queries.
2. Describe the table `st[k][i]` storing the result over a range of length 2^k starting at i.
3. Build a sparse table by combining two halves of equal length.
4. Answer min/max/gcd queries on range [l, r) in O(1).
5. Explain the role of associativity and idempotence in the two-overlapping-block query.
6. Distinguish an O(1) sparse table from decomposing a range into O(log n) disjoint blocks.
7. Identify why addition cannot use the overlapping formula.
8. Implement a general sparse table in Python and test edge cases.
9. Compare sparse tables with prefix sums, Fenwick trees, and segment trees.
10. Choose a suitable structure based on operation, query frequency, and update requirements.

## 2. The Range Query Problem on Static Data

### 2.1. What Is a Range Query?

Given an array:

~~~text
A = [7, 2, 9, 4, 6, 1, 8]
~~~

A range query asks for a result computed over a contiguous slice of elements. For example:

- Minimum value in A[1..5].
- Maximum value from day 10 to day 30.
- GCD of the numbers in a range.
- Bitwise AND of flags in an interval.

If there are Q queries and each query scans the whole range, total time can reach O(Qn). When Q is very large, preprocessing becomes worthwhile.

### 2.2. What Does Static Data Mean?

In this lesson, **static data** means the array is not updated after building the sparse table.

We can:

1. Read the initial array.
2. Build the preprocessing table.
3. Answer many queries on the same array.
4. Keep the values unchanged throughout the lifetime of the index.

If an element changes, many precomputed entries can become invalid. A basic sparse table does not support efficient point updates; when updates occur, a segment tree or another structure is usually better.

### 2.3. Minimum Query Example

Given:

~~~text
A = [7, 2, 9, 4, 6, 1, 8]
~~~

A min query on [1, 6) examines elements at indices 1, 2, 3, 4, 5:

~~~text
A[1:6] = [2, 9, 4, 6, 1]
min = 1
~~~

A sparse table answers this by reading two precomputed entries instead of scanning five elements.

## 3. Range Conventions and Operations

### 3.1. Using Half-Open Ranges [l, r)

Throughout this lesson, we use:

\[
[l,r)=\{l,l+1,\ldots,r-1\}.
\]

The range length is:

\[
length=r-l.
\]

Validity condition for a query on an n-element array:

\[
0\le l<r\le n.
\]

The range must be non-empty. For min or max, the result of an empty range is undefined unless an appropriate identity element is provided.

The half-open convention has several benefits:

- Length is computed as r−l.
- Two ranges [a,b) and [b,c) concatenate without duplicating elements.
- The full array is [0,n).
- Converting between Python slicing and queries is natural.

### 3.2. Associative Operations

An operation op is associative if:

\[
op(op(a,b),c)=op(a,op(b,c)).
\]

Associativity lets us split a range into smaller pieces, compute each piece independently, and merge them regardless of parenthesization.

Examples:

- min: min(min(a,b),c) = min(a,min(b,c)).
- max: associative.
- gcd on non-negative integers: associative.
- Addition: associative.
- Bitwise AND/OR: associative.

### 3.3. Idempotent Operations

An operation is idempotent if:

\[
op(x,x)=x.
\]

Examples:

- min(x,x) = x.
- max(x,x) = x.
- gcd(x,x) = x when the domain is non-negative integers; if data has negative numbers, normalize with absolute value before building the table.
- x AND x = x.
- x OR x = x.

Addition is not idempotent:

\[
x+x\ne x
\]

in general.

Idempotence is the crucial condition for O(1) queries via two overlapping blocks. A sparse table can still be used for non-idempotent associative operations, but it must combine **disjoint** blocks, typically requiring O(log n) blocks per query.

### 3.4. Element Order

The general implementation preserves left-to-right order when merging two halves. Commutativity is not needed to build the table or use the overlapping formula if the operation is both associative and idempotent; what matters is merging the two blocks in order and having the overlap appear consecutively in both results.

In our main examples, min, max, gcd, AND, and OR are commutative, so merge order makes no difference.

## 4. Sparse Table Idea: Power-of-Two-Length Ranges

### 4.1. Table Definition

Let A be an array with n elements. Define:

\[
st[k][i]
\]

as the result of applying the operation to the range:

\[
[i,i+2^k).
\]

In other words:

- `st[0][i]` holds A[i], because the range has length 1.
- `st[1][i]` holds the result over two elements A[i], A[i+1].
- `st[2][i]` holds the result over four elements starting at i.
- `st[3][i]` holds the result over eight elements starting at i.

Only ranges completely inside the array are stored.

### 4.2. Levels of the Table

For the example:

~~~text
A = [7, 2, 9, 4, 6, 1, 8]
~~~

Level k = 0:

~~~text
st[0] = [7, 2, 9, 4, 6, 1, 8]
~~~

Level k = 1, each cell is the min of two consecutive elements:

~~~text
st[1] = [2, 2, 4, 4, 1, 1]
~~~

Level k = 2, each cell is the min of four consecutive elements:

~~~text
st[2] = [2, 2, 1, 1]
~~~

Level k = 3 does not exist because 2^3 = 8 exceeds n = 7.

### 4.3. Build Formula

A range of length 2^k can be split into two consecutive halves, each of length 2^(k−1):

\[
[i,i+2^k)
=
[i,i+2^{k-1})
\cup
[i+2^{k-1},i+2^k).
\]

By associativity:

\[
st[k][i]
=
op\left(
st[k-1][i],
st[k-1][i+2^{k-1}]
\right).
\]

This is the core recurrence of a sparse table.

### 4.4. Diagram of Merging Two Halves

~~~text
Range of length 8 starting at i:

[i, i+8)
|-------------|
|-----|-------|
  4       4

st[3][i] = op(st[2][i], st[2][i+4])
~~~

Each cell at a new level is built from two cells at the previous level. Thus there is no need to recompute the whole range from scratch.

## 5. Building a Sparse Table in Python

### 5.1. General Implementation

The class below takes a sequence of values and an operation op. Table rows are stored compactly: row k only has n−2^k+1 valid cells.

~~~python
class SparseTable:
    def __init__(self, values, op):
        self.values = list(values)
        self.n = len(self.values)
        self.op = op
        self.table = []

        if self.n == 0:
            return

        # Level 0: ranges of length 1.
        self.table.append(self.values[:])

        k = 1
        while (1 << k) <= self.n:
            width = 1 << k
            half = width >> 1
            previous = self.table[k - 1]

            row = [
                op(previous[i], previous[i + half])
                for i in range(self.n - width + 1)
            ]

            self.table.append(row)
            k += 1

    def query(self, left, right):
        """Return result over half-open range [left, right)."""
        if not 0 <= left < right <= self.n:
            raise IndexError("query range must satisfy 0 <= left < right <= n")

        length = right - left
        k = length.bit_length() - 1
        width = 1 << k

        left_result = self.table[k][left]
        right_result = self.table[k][right - width]

        return self.op(left_result, right_result)
~~~

### 5.2. Building a Table for Minimum

~~~python
values = [7, 2, 9, 4, 6, 1, 8]
rmq = SparseTable(values, min)

assert rmq.query(1, 6) == 1
assert rmq.query(0, 3) == 2
assert rmq.query(3, 4) == 4
assert rmq.query(0, 7) == 1
~~~

### 5.3. Building Tables for Maximum and GCD

~~~python
from math import gcd

values = [18, 30, 42, 12, 24, 6]

range_max = SparseTable(values, max)
range_gcd = SparseTable(values, gcd)

assert range_max.query(1, 5) == 42
assert range_gcd.query(0, 3) == 6
assert range_gcd.query(3, 6) == 6
~~~

These operations are both associative and idempotent, so they can use the O(1) query formula. The GCD example uses non-negative integers; if inputs can be negative, normalize each element with `abs` before building the table.

### 5.4. Build Cost

There are about \(\lfloor\log_2 n\rfloor+1\) levels. Level k has n−2^k+1 cells, so total cells:

\[
\sum_{k=0}^{\lfloor\log_2 n\rfloor}(n-2^k+1)
=O(n\log n).
\]

Each new cell only requires one call to op, so:

- Build time: O(n log n), assuming op costs O(1).
- Memory: O(n log n).
- Number of levels: O(log n).

If the operation costs C instead of O(1), build time becomes O(n log n × C).

## 6. O(1) Query via Two Overlapping Blocks

### 6.1. Choosing the Largest Block Length Not Exceeding the Range

For query [l,r), set:

\[
len=r-l
\]

and:

\[
k=\lfloor\log_2 len\rfloor,\qquad block=2^k.
\]

The two chosen blocks are:

- Left block: [l, l+block).
- Right block: [r−block, r).

Both have the same length block and both lie inside the query range.

### 6.2. Example

For range [1,6), length is 5:

\[
k=\lfloor\log_2 5\rfloor=2,\quad block=4.
\]

The two blocks:

~~~text
A = [7, 2, 9, 4, 6, 1, 8]
     0  1  2  3  4  5  6

Query [1, 6):
     [2, 9, 4, 6, 1]

Left block [1, 5):
     [2, 9, 4, 6]

Right block [2, 6):
        [9, 4, 6, 1]

Intersection:
        [9, 4, 6]
~~~

The two blocks cover the entire query; a middle portion appears in both.

### 6.3. Why Does Overlapping Not Corrupt the Result?

Let:

- P be the portion belonging only to the left block.
- M be the intersection.
- S be the portion belonging only to the right block.

The left block result is op(P, M), and the right block result is op(M, S). Merging them gives:

\[
op(op(P,M),op(M,S)).
\]

By associativity, we can regroup:

\[
op(P,op(M,op(M,S))).
\]

Because the operation is idempotent:

\[
op(M,M)=M.
\]

Hence the result equals:

\[
op(P,op(M,S)),
\]

which is the result over the entire range [l,r).

If the two blocks merely touch without overlapping (when len is an exact power of two), they combine into the query range with no element repeated. The formula still holds.

### 6.4. Query Complexity

A query only needs to:

1. Compute k via bit_length().
2. Read two cells in the table.
3. Call the operation once.

Thus a query takes O(1) time and O(1) auxiliary space, assuming the operation costs O(1).

## 7. Suitable and Unsuitable Operations

### 7.1. Common Operations

| Operation | Associative | Idempotent | O(1) Sparse Table |
| --- | --- | --- | --- |
| Minimum | Yes | Yes | Yes |
| Maximum | Yes | Yes | Yes |
| GCD | Yes | Yes | Yes |
| Bitwise AND | Yes | Yes | Yes |
| Bitwise OR | Yes | Yes | Yes |
| Sum | Yes | No | Cannot use two overlapping blocks |
| Product | Yes | No | Cannot use two overlapping blocks in general |
| XOR | Yes | No | Cannot use two overlapping blocks in general |

The main condition is that the operation must be associative and idempotent. The common examples above are also commutative, though the overlapping formula only requires ordered associativity and idempotence.

### 7.2. Why Can't Range Sums Use Two Overlapping Blocks?

Given the array:

~~~text
A = [1, 2, 3, 4, 5]
~~~

Query sum [0,5), choosing block = 4:

- Left block [0,4): sum = 10.
- Right block [1,5): sum = 14.

Adding the two results gives 24, whereas the true sum is 15. Elements 2, 3, 4 were added twice.

The reason is:

\[
x+x\ne x.
\]

Addition is associative but not idempotent.

### 7.3. How to Handle Range Sums

If data is static and only sums are needed, **prefix sums** are usually simpler:

\[
prefix[i]=A[0]+A[1]+\cdots+A[i-1].
\]

Then:

\[
sum(l,r)=prefix[r]-prefix[l].
\]

Preprocessing O(n), each query O(1), memory O(n).

If point updates and sum queries are needed, use a Fenwick tree or segment tree. If the operation is min/max and updates exist, a segment tree is usually better than a basic sparse table.

### 7.4. Associative Operations That Are Not Idempotent

We can still use a sparse table to answer queries by decomposing [l,r) into **disjoint** power-of-two blocks. Each block is read from the table once; results are merged left to right.

The decomposition uses at most O(log n) blocks, so a query takes O(log n). This works for associative operations such as sum, string concatenation, or matrix multiplication (with each operation's cost accounted for separately).

If O(1) queries are needed for an arbitrary associative operation on static data, consider a **Disjoint Sparse Table**. That structure builds prefixes and suffixes within blocks so a query merges exactly two disjoint parts with one operation; it is a distinct variant from the overlapping sparse table in this lesson.

## 8. Application: Range Minimum Query (RMQ)

### 8.1. What Is RMQ?

RMQ asks for the minimum value in a range of an array:

\[
RMQ(l,r)=\min(A[l],A[l+1],\ldots,A[r-1]).
\]

This is the classic use case for a sparse table.

Sensor data example:

~~~text
Hourly temperatures:
[31, 29, 30, 27, 28, 25, 26, 32]

RMQ(2, 7) = min(30, 27, 28, 25, 26) = 25
~~~

If sensor data is frozen and the system receives massive query traffic, a sparse table answers every RMQ in O(1).

### 8.2. Value Queries vs. Index Queries

Sometimes we need the index of the minimum value, not just the value itself. We can store pairs (value, index) and use an operation that picks the lexicographically smaller pair:

~~~python
def choose_leftmost_min(a, b):
    return min(a, b)

items = [(value, index) for index, value in enumerate([7, 2, 9, 2, 6])]
argmin_table = SparseTable(items, choose_leftmost_min)

assert argmin_table.query(0, 5) == (2, 1)
~~~

Because Python tuple comparison compares the first element and then the second, (value,index) chooses the minimum value and breaks ties by picking the leftmost index. This selection is associative and idempotent, so it still fits an O(1) sparse table.

### 8.3. RMQ and LCA

An important application is finding the Lowest Common Ancestor (LCA) in a tree:

1. Run an Euler tour of the tree to produce a sequence of visited vertices.
2. Store `(depth, vertex)` pairs at each Euler position.
3. Take the first occurrence positions of u and v, and order them ascending to form an RMQ range.
4. The element with minimum depth in that range holds vertex LCA(u,v); use consistent tie-breaking if needed.

Step 4 is RMQ over a sequence of pairs, selecting the pair with smaller depth (and tie-breaking by vertex if needed). A sparse table can preprocess this sequence and answer each LCA in O(1) after indexing, provided the tree structure and Euler tour do not change.

## 9. Sparse Tables vs. Other Range Query Structures

### 9.1. High-Level Comparison

| Structure | Build | Range query | Point update | Operations |
| --- | --- | --- | --- | --- |
| Prefix sums | O(n) | O(1) for sum | O(n) if rebuilt | Sum or operation with suitable inverse |
| Idempotent sparse table | O(n log n) | O(1) | Not efficient | Associative + idempotent |
| Disjoint decomposition sparse table | O(n log n) | O(log n) | Not efficient | Associative |
| Disjoint Sparse Table | O(n log n) | O(1) | Not efficient | Associative |
| Fenwick tree | O(n) or O(n log n) | O(log n) for suitable prefix/range | O(log n) | Typically sum and operations with inverse |
| Segment tree | O(n) | O(log n) | O(log n) | Associative operations |

The table describes standard versions; exact update and operation support depend on the implementation.

### 9.2. When to Choose a Sparse Table?

Choose an O(1) sparse table when:

- The array does not change after preprocessing.
- There are many range queries.
- The operation is associative and idempotent.
- O(n log n) memory is acceptable.
- You want concise and fast queries, especially for RMQ.

### 9.3. When to Choose a Segment Tree?

Choose a segment tree when:

- There are point updates or range updates.
- You need min/max/sum/gcd queries over changing data.
- The operation is associative but not idempotent.
- Data must stay up to date online after every update.

### 9.4. When to Choose a Fenwick Tree or Prefix Sums?

- Prefix sums: static data, repeated range sum queries.
- Fenwick tree: prefix/range sums with point updates; extensible to certain other operations.
- Sparse table: static data, min/max/gcd or similar idempotent operations.

## 10. Correctness and Invariants

### 10.1. Per-Cell Invariant

For all valid k and i:

\[
st[k][i]
=
op(A[i],A[i+1],\ldots,A[i+2^k-1]).
\]

At level 0, the invariant holds because `st[0][i] = A[i]`.

Assume the invariant holds at level k−1. Level k combines two consecutive ranges, each of length 2^(k−1), using the build formula. Associativity guarantees the result equals the operation applied across the entire range of length 2^k. By induction, the invariant holds at every level.

### 10.2. Query Invariant

For query [l,r), the two blocks:

\[
[l,l+2^k)
\]

and:

\[
[r-2^k,r)
\]

lie inside the query range and cover the entire range. They may overlap, but the intersection appears exactly twice consecutively in the combined expression. Idempotence eliminates the repeated occurrence; associativity lets us regroup parentheses without altering the result.

Therefore `op(st[k][l], st[k][r−2^k])` is the exact result for the entire range.

## 11. Common Mistakes

**Mistake 1 — Using a sparse table for continuously updated data.** One modification can invalidate many cells across multiple levels; a segment tree is more suitable.

**Mistake 2 — Thinking every associative operation works with O(1) overlapping queries.** Idempotence is also required.

**Mistake 3 — Using two overlapping blocks to compute sums.** The intersection gets counted twice.

**Mistake 4 — Confusing half-open [l,r) with closed [l,r].** This lesson uses half-open; length is r−l and indices must be strictly less than r.

**Mistake 5 — Computing k via inaccurate logs or floating-point rounding.** Use `length.bit_length() - 1` to compute floor(log2(length)) accurately for positive integers.

**Mistake 6 — Building ranges that extend past the end of the array.** Level k has only n−2^k+1 valid cells.

**Mistake 7 — Querying an empty range.** The level selection formula has no meaning when length = 0; code should explicitly reject empty ranges.

**Mistake 8 — Forgetting that an empty array has no valid queries.** The constructor may create an empty table, but every query must be rejected.

**Mistake 9 — Merging two halves with the wrong offset.** The right half starts at i+2^(k−1), not i+2^k.

**Mistake 10 — Using a stateful or non-deterministic operation.** Sparse tables assume op returns the same result on identical inputs; avoid functions depending on time or mutating data.

**Mistake 11 — Not defining tie-breaking rules when values are equal.** If argmin/argmax positions are needed, define tie-breaking such as picking the smallest index.

**Mistake 12 — Confusing a regular sparse table with a Disjoint Sparse Table.** A regular table uses two overlapping blocks and requires idempotence for O(1); a Disjoint Sparse Table is a separate structure using disjoint segments for general associative operations.

**Mistake 13 — Estimating memory as only O(n).** The table has O(n log n) cells; for large n, memory can become the bottleneck before query time does.

**Mistake 14 — Forgetting the cost of the operation itself.** The O(1) per-query analysis assumes op costs O(1); if op acts on long strings or large matrices, that cost must be accounted for separately.

## 12. Practice Exercises with Answers

Use the array:

~~~text
A = [7, 2, 9, 4, 6, 1, 8]
~~~

### Exercise 1 — Query Length

What is the length of range [1,6)?

**Answer:** 5 elements.

### Exercise 2 — Required Level

For a range of length 5, what are k and block?

**Answer:** k = floor(log2 5) = 2; block = 4.

### Exercise 3 — Two Blocks

For query [1,6), what are the two blocks of length 4?

**Answer:** [1,5) and [2,6).

### Exercise 4 — RMQ

What is the minimum value on [1,6)?

**Answer:** 1.

### Exercise 5 — Idempotence

Why does min work with the two-overlapping-block formula?

**Answer:** Because min(x,x)=x; the intersection is evaluated twice without changing the result.

### Exercise 6 — Range Sum

Why can't two overlapping blocks be used to compute sums?

**Answer:** The intersection gets added twice, and x+x does not equal x in general.

### Exercise 7 — Number of Levels

Which levels k are needed for an array of n = 7 elements?

**Answer:** k = 0, 1, 2 because 2^k does not exceed 7.

### Exercise 8 — Row Size

At level k = 2 with n = 7, how many valid cells exist?

**Answer:** 7−4+1 = 4 cells.

### Exercise 9 — Single-Element Query

What does RMQ(i,i+1) return?

**Answer:** A[i]. Here k=0 and both blocks are the single-element range.

### Exercise 10 — GCD

Can GCD use an O(1) sparse table?

**Answer:** Yes. GCD is associative and idempotent if results are normalized to non-negative.

### Exercise 11 — Point Update

If A[3] changes after building the table, can we just update st[0][3]?

**Answer:** No. Every range at higher levels containing index 3 may also become wrong; a basic sparse table does not support efficient updates.

### Exercise 12 — Choosing a Structure for Sums

A static array only needs many range sum queries. Which structure is simpler than a sparse table?

**Answer:** Prefix sums: O(n) build, O(1) query via the difference of two prefixes.

### Exercise 13 — Non-Idempotent Associative Operations

If range string concatenation is needed, can a sparse table be used?

**Answer:** You can decompose into O(log n) disjoint blocks, or use a Disjoint Sparse Table to achieve O(1); do not use the two-overlapping-block formula.

### Exercise 14 — LCA

Why can a sparse table support LCA via an Euler tour?

**Answer:** LCA reduces to depth RMQ over an Euler tour range; minimum depth is an idempotent operation.

## 13. Workflow for Choosing a Range Query Structure

When facing a range query problem, determine:

1. **Does the data change?** If there are updates, a basic sparse table is usually unsuitable.
2. **What is the operation?** Min, max, gcd, AND, OR, sum, or another combine operation?
3. **Is it associative?** If not, blocks cannot be merged via standard sparse table formulas.
4. **Is it idempotent?** Required to use O(1) overlapping two-block queries.
5. **Is order required?** For non-commutative operations, preserve left-to-right merge order.
6. **Can ranges be empty?** If so, define an identity or a separate API rule.
7. **Query-to-update ratio:** Many queries on static data make preprocessing worthwhile.
8. **Memory:** Is O(n log n) within budget?
9. **Pick the approach:** O(1) sparse table, O(log n) disjoint decomposition, prefix sums, Fenwick, or segment tree.
10. **Testing:** n=0, n=1, length-1 ranges, full array, power-of-two lengths, and lengths just below/above powers of two.

## 14. Summary

A **sparse table** preprocesses ranges of length 1, 2, 4, 8, ... by combining two known halves. For a static array of length n and an O(1) operation, building the table takes O(n log n) time and space.

For **associative and idempotent** operations such as min, max, gcd, AND, and OR, a query [l,r) can use two blocks of length \(2^{\lfloor\log_2(r-l)\rfloor}\) at the two ends of the range. The two blocks cover the whole range and may overlap; idempotence eliminates duplicated contributions, so queries take only O(1).

Do not apply the overlapping formula to sum, product, or XOR in general. For static sums, prefix sums are usually simpler; for mutable data, a segment tree or Fenwick tree fits better. If the operation is only associative without idempotence, decompose into O(log n) disjoint blocks or consider a Disjoint Sparse Table.

Remember three points when choosing a structure: **static data, associative operation, and idempotence for O(1) overlapping queries**. When all three align, a sparse table provides a compact query mechanism and very fast RMQ lookups.
