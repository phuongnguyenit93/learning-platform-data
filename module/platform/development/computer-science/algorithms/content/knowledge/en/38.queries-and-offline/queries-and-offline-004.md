# Fenwick Trees for Prefix Sums and Query Transformations

## 1. The problem and prefix-sum thinking

In **Queries and Offline**, a fundamental problem type is maintaining a sequence `a[0..n−1]` under repeated queries and updates:

- **Point add:** increase an element `a[i]` by `delta`.
- **Point set:** set `a[i]` to a new value.
- **Prefix sum:** compute the sum of elements from the start of the array up to a point.
- **Range sum:** compute the sum over closed range `[L,R]`.
- **Range add:** uniformly add a value to every element in closed range `[L,R]`.
- **Point get:** query the current value at a single position.
- **Prefix lower bound:** find the first position whose prefix sum reaches a threshold, in cases where prefix sums are monotone.

If the array **does not change**, a static prefix sum suffices:

~~~text
prefix[0] = 0
prefix[i+1] = prefix[i] + a[i]

sum(L,R) = prefix[R+1] - prefix[L]
~~~

Building the prefix once takes O(n), and range queries take O(1). However, when `a[i]` is updated, many trailing prefixes change. Rebuilding all prefixes every time could cost O(n) per update.

A **Fenwick Tree (Binary Indexed Tree, BIT)** is a compact structure for dynamic group sums, supporting point updates and prefix sums in **O(log n)** time using **O(n)** memory.

The key takeaway of this lesson is not just memorizing the two loops `i += i & -i` and `i -= i & -i`: we also learn **query transformation via difference arrays**, enabling the same Fenwick idea to solve three models:

| Update | Query | Tool |
| --- | --- | --- |
| Point add | Range sum | One BIT on `a` |
| Range add | Point value | One BIT on differences `d` |
| Range add | Range sum | Two BITs on weighted differences |
| Point set | Range sum | One BIT on `a` plus current value array |
| No updates | Range sum | Static prefix sum may be simpler |

Choose the **exact operation model** before applying formulas. A standard sum BIT **does not automatically** support range add / range sum without transforming the stored state.

## 2. What is a Fenwick Tree?

A Fenwick Tree stores **sums of contiguous blocks** of the array. It is typically implemented as a single 1D array named `bit`, without creating tree node objects or pointers.

Its internal structure uses **1-based indexing**. For a positive integer i:

~~~text
lowbit(i) = i & (-i)
~~~

`lowbit(i)` isolates the lowest set 1-bit in the binary representation of i. Examples:

| i | Binary | lowbit(i) | Range stored by `bit[i]` (1-based) |
| ---: | --- | ---: | --- |
| 1 | 0001 | 1 | [1,1] |
| 2 | 0010 | 2 | [1,2] |
| 3 | 0011 | 1 | [3,3] |
| 4 | 0100 | 4 | [1,4] |
| 5 | 0101 | 1 | [5,5] |
| 6 | 0110 | 2 | [5,6] |
| 7 | 0111 | 1 | [7,7] |
| 8 | 1000 | 8 | [1,8] |

**Storage invariant**:

~~~text
bit[i] = sum of a[j] for
         j = i-lowbit(i)+1 .. i
         using 1-based a
~~~

When using Java `int[]` or `long[]`, our external API still accepts **0-based** indices and adds 1 before entering the BIT. Separating these two indexing systems must be explicit to prevent off-by-one bugs.

### Why does each point touch only O(log n) blocks?

Block sizes are powers of two. Any prefix sum decomposes into at most O(log n) disjoint blocks. Updating one element traverses at most O(log n) blocks containing that element.

The block count does not depend on element values, so both negative and positive values work for standard sum queries.

### A BIT is not a "binary search tree"

A Fenwick Tree does not order keys like a BST. It is an organization of **prefix sums** over the bit structure of indices, suitable whenever the combining operation has the properties required by the query type.

## 3. 0-based convention and `prefixExclusive`

To make the program ergonomic, the entire lesson API uses:

~~~text
a[0], a[1], ..., a[n-1]

prefixExclusive(end) = a[0]+...+a[end-1]
                       (end from 0 to n)

sumInclusive(L,R)   = a[L]+...+a[R]
                       (0 <= L <= R < n)
~~~

Hence:

~~~text
sumInclusive(L,R)
    = prefixExclusive(R+1)
    - prefixExclusive(L)
~~~

The empty prefix at `end=0` is 0. The full array sum is at `end=n`.

### Mapping indices into the Fenwick Tree

To update `a[index]` in the 0-based API, the first BIT slot to modify is:

~~~text
i = index + 1
~~~

To compute `prefixExclusive(end)`, we start at:

~~~text
i = end
~~~

No `+1` is needed when querying with an **exclusive** right endpoint, because `end` itself is the count of leading elements to sum.

### Why boundary conditions matter

- `n=0`: `prefixExclusive(0)=0` is valid; there are no valid points to update or nonempty ranges to query.
- `sumInclusive(0,0)` is valid when `n≥1`.
- `sumInclusive(L,R)` with `L>R` is rejected in the demo; if a problem permits empty ranges, redefine the API to return 0 consistently.
- `prefixExclusive(n)` is valid, while `prefixExclusive(n+1)` is invalid.
- `[L,R]` is closed; do not forget `R+1` when summing.

## 4. Point add and prefix sum query

Whenever `a[index]` increases by `delta`, we must add `delta` to **every Fenwick block containing `a[index]`**.

Update pseudocode:

~~~text
add(index, delta):
    require 0 <= index < n

    i = index + 1
    while i <= n:
        bit[i] += delta
        i += lowbit(i)
~~~

Prefix sum pseudocode:

~~~text
prefixExclusive(end):
    require 0 <= end <= n

    answer = 0
    i = end
    while i > 0:
        answer += bit[i]
        i -= lowbit(i)

    return answer
~~~

### Explaining the update jump

From BIT index i, `i += lowbit(i)` moves to a larger block that also contains the modified element. Continue until `i>n`.

### Explaining the prefix jump

`i -= lowbit(i)` strips off the exact block `[i-lowbit(i)+1, i]` just added to the result, continuing with the remaining prefix. The summed blocks are disjoint and cover `[1,end]` exactly.

### Runtime

The number of index increments or decrements is finite and grows as O(log n). For `n=1`, each operation touches only one block. For large n, BITs typically have small constant factors and compact memory.

### A dangerous infinite loop bug

If using **1-based** BIT indexing yet calling `add(0,delta)` and writing:

~~~java
for (int i = 0; i <= n; i += i & -i) {
    // i stays 0, never advances
}
~~~

then `lowbit(0)=0`, so the loop never progresses. That is why external code uses 0-based indices and always converts to `i=index+1`.

## 5. Tracing the BIT on a small array

Given:

~~~text
a = [2, -1, 3, 0, 4]
n = 5
~~~

Fenwick blocks:

~~~text
bit[1] = a[0]                       = 2
bit[2] = a[0]+a[1]                  = 1
bit[3] = a[2]                       = 3
bit[4] = a[0]+a[1]+a[2]+a[3]       = 4
bit[5] = a[4]                       = 4
~~~

Exclusive prefix sums:

~~~text
prefixExclusive(0) = 0
prefixExclusive(1) = 2
prefixExclusive(2) = 1
prefixExclusive(3) = 4
prefixExclusive(4) = 4
prefixExclusive(5) = 8
~~~

Sum of range `[1,3]`:

~~~text
a[1]+a[2]+a[3] = -1+3+0 = 2

prefixExclusive(4) - prefixExclusive(1)
= 4 - 2
= 2
~~~

If we perform **SET(2,7)**, `a[2]` rises from 3 to 7, so `delta=4`:

~~~text
a = [2, -1, 7, 0, 4]

sumInclusive(1,3) = -1+7+0 = 6
sumInclusive(0,4) = 12
~~~

Then **ADD(0,−2)**:

~~~text
a = [0, -1, 7, 0, 4]
sumInclusive(0,4) = 10
~~~

Both operations modify only O(log n) blocks without rebuilding the entire tree.

## 6. Building Fenwick: O(n log n) vs. O(n)

A simple way to build the initial BIT is:

~~~text
fenwick = empty BIT(n)

for i = 0..n-1:
    fenwick.add(i, a[i])
~~~

Since each `add` takes O(log n), the total is **O(n log n)**. This is easy to understand and fine when n is moderate.

However, a **linear O(n) build** is possible. First place `a[i−1]` in `bit[i]`, then propagate each block's sum to its parent in increasing index order:

~~~text
for i = 1..n:
    bit[i] += a[i-1]

    parent = i + lowbit(i)
    if parent <= n:
        bit[parent] += bit[i]
~~~

**Linear build invariant:** when visiting i, `bit[i]` has already gathered contributions from all smaller indices whose blocks forward to i. Pushing `bit[i]` to `parent` adds one child group to `parent`; groups propagate as i increases.

Example for `n=5`, after building:

~~~text
bit = [unused, 2, 1, 3, 4, 4]
~~~

Comparing `prefixExclusive(end)` between the O(n) build and O(n log n) element-by-element build for all `end` makes a great test.

### When doesn't linear build apply directly?

The technique assumes you already have the **values of the state array the Fenwick tree represents** at every index. If the state is a difference array or transformed data, you must build from the **properly transformed array**, not blindly from the raw input array.

For the dual-BIT case later, linear building from differences `d` and `j·d[j]` is possible, though the demo code intentionally uses primitive updates for clarity.

## 7. POINT SET, POINT ADD, and the difference

A standard BIT only knows how to add `delta` to block sums. If a problem requires:

~~~text
SET(index, newValue)
~~~

you must know the current `a[index]`:

~~~text
delta = newValue - a[index]
fenwick.add(index, delta)
a[index] = newValue
~~~

If you simply call `fenwick.add(index,newValue)`, the program **adds** `newValue` rather than **replacing** with `newValue`.

### Example

~~~text
Initially a[2]=3
SET(2,7)

delta = 7-3 = 4
~~~

This is equivalent to `ADD(2,4)`, **not** `ADD(2,7)`.

### Memory

To support `SET` conveniently, we store an auxiliary **current-values array** alongside the BIT. Memory stays O(n).

### Overflow when computing delta

If `newValue` and `oldValue` are `int`, cast to `long` **before subtracting**:

~~~java
long delta = (long) newValue - oldValue;
~~~

If written as `(long)(newValue - oldValue)`, subtraction can already overflow in `int` before casting.

The code below uses `long` for both values and sums. It assumes all addition/subtraction/multiplication results fit within `long`; for data that could exceed 64 bits, add overflow checks or wider numeric types as needed.

## 8. Difference array: turning range add into point add

A very important transformation is the **difference array**.

Given `a[0..n−1]`, define:

~~~text
d[0] = a[0]

d[i] = a[i] - a[i-1],  i >= 1
~~~

Hence:

~~~text
a[i] = d[0] + d[1] + ... + d[i]
     = prefixInclusive(d,i)
~~~

In other words, **a point value of `a`** equals a **prefix sum of `d`**.

### Range add operation

To increment all `a[i]` for `i∈[L,R]` by `delta`:

~~~text
d[L] += delta

if R+1 < n:
    d[R+1] -= delta
~~~

For every position i:

- If `i<L`, the prefix sum of `d` gains nothing.
- If `L≤i≤R`, the prefix sum includes `+delta` but not yet `−delta`.
- If `i>R`, both `+delta` and `−delta` appear and cancel out.

That is the exact desired range-add effect.

### Implications for Fenwick

If the BIT stores **`d`** instead of `a`:

~~~text
rangeAdd(L,R,delta):
    bitD.add(L,+delta)
    if R+1 < n:
        bitD.add(R+1,-delta)

pointGet(i):
    return bitD.prefixExclusive(i+1)
~~~

Each `rangeAdd` performs at most two point updates, and each `pointGet` performs one prefix sum, so both are **O(log n)**.

### This stores a different state than a normal BIT

BIT on `a`: taking prefix yields **the sum of `a`**.

BIT on `d`: taking prefix yields **a single value `a[i]`**.

Querying a range sum of `a` via `BIT(d).sumInclusive(L,R)` sums **differences**, not original values, producing the wrong answer.

## 9. Tracing range add – point get

Reusing:

~~~text
a = [2, -1, 3, 0, 4]
~~~

Differences:

~~~text
d = [2, -3, 4, -3, 4]
~~~

Check:

~~~text
prefix(d,0) = 2
prefix(d,1) = -1
prefix(d,2) = 3
prefix(d,3) = 0
prefix(d,4) = 4
~~~

Add `+5` to range `[1,3]`:

~~~text
d[1] += 5
d[4] -= 5

a = [2, 4, 8, 5, 4]

pointGet(2) = 8
pointGet(4) = 4
~~~

Then add `−2` to the **entire array** `[0,4]`:

~~~text
d[0] -= 2
R+1 = 5 == n => no trailing position to subtract

a = [0, 2, 6, 3, 2]

pointGet(0) = 0
pointGet(3) = 3
~~~

Skipping `−delta` at `n` is intentional: the array only has indices `0..n−1`, so effects past the end do not need storing.

### Why can't you skip the second endpoint update?

If you only do `d[L]+=delta` and omit subtracting `d[R+1]`, elements **past R** also increase. This is the classic "range add leaks to the end of the array" bug.

## 10. Two Fenwick trees: range add and range sum

Harder model:

~~~text
rangeAdd(L,R,delta)
rangeSum(L,R)
~~~

Both operations affect or read **a range**. A single BIT over `a` cannot update a range fast; a single BIT over `d` only answers **`pointGet`** fast. We need a deeper transformation using **two BITs**.

### Derivation from differences

With `d` as before:

~~~text
a[i] = SUM_{j=0..i} d[j]
~~~

Let `P(e)` be the sum of the **first `e` elements** of `a`:

~~~text
P(e) = SUM_{i=0..e-1} a[i]
     = SUM_{i=0..e-1} SUM_{j=0..i} d[j]
~~~

Swap summation order: each `d[j]` with `j<e` appears in `a[j],...,a[e−1]`, i.e., **`e−j` times**:

~~~text
P(e) = SUM_{j=0..e-1} (e-j)*d[j]

     = e * SUM_{j=0..e-1} d[j]
       - SUM_{j=0..e-1} j*d[j]
~~~

We construct:

~~~text
B1: BIT storing d[j]
B2: BIT storing j*d[j]    // j is 0-based index

prefixExclusive(e)
    = e * B1.prefixExclusive(e)
      - B2.prefixExclusive(e)
~~~

And therefore:

~~~text
sumInclusive(L,R)
    = prefixExclusive(R+1)
      - prefixExclusive(L)
~~~

### Translating `rangeAdd` onto two BITs

Adding `delta` over `a[L..R]` changes differences at most at two positions:

~~~text
d[L] += delta
d[R+1] -= delta  (if R+1<n)
~~~

So update:

~~~text
B1.add(L, +delta)
B2.add(L, +delta*L)

if R+1 < n:
    B1.add(R+1, -delta)
    B2.add(R+1, -delta*(R+1))
~~~

**This is the 0-based formula.** In literature written internally 1-based, many formulas use `(L−1)` or `R` in the second BIT; those versions are equivalent after index conversion, but **never mix the two formulas**.

### Complexity

- Range update: at most four `BIT.add` calls, O(log n).
- Prefix sum: two `BIT.prefix` calls, O(log n).
- Range sum: two prefix sums, O(log n).
- Memory: two BIT arrays of size `n+1` each, still **O(n)**.

### Arithmetic conditions

`B2` stores products `j*d[j]`; `P(e)` computes `e*prefix(B1)`. Intermediate sums can exceed individual elements and even exceed the final answer. If input constraints can exceed 64 bits, analyze **overflow in intermediate computations**, not just in the final answer. The Java lesson assumes all intermediate calculations stay within `long`.

## 11. Numerical example for two BITs

Initialize:

~~~text
a = [2, -1, 3, 0, 4]
total = 8
~~~

Update:

~~~text
rangeAdd(1,3,+5)
~~~

After update:

~~~text
a = [2,4,8,5,4]

sumInclusive(0,4) = 23
sumInclusive(1,3) = 17
~~~

Verify via the difference formula:

~~~text
d = [2, 2, 4, -3, -1]
j*d[j] = [0, 2, 8, -9, -4]

P(5) = 5*(2+2+4-3-1) - (0+2+8-9-4)
     = 5*4 - (-3)
     = 23

P(4) = 4*(2+2+4-3) - (0+2+8-9)
     = 4*5 - 1
     = 19

P(1) = 1*2 - 0 = 2
sumInclusive(1,3) = P(4)-P(1) = 17
~~~

Then:

~~~text
rangeAdd(0,4,-2)

a = [0,2,6,3,2]

sumInclusive(0,4) = 13
sumInclusive(0,2) = 8
sumInclusive(3,4) = 5
~~~

A range touching the trailing boundary `[0,n−1]` is still valid: only `L` is updated in the difference array because `R+1` is out of bounds. A single-point range `[i,i]` is also valid and equivalent to a point add.

### If you only need range add / point get

Do not default to two BITs when the problem only asks `pointGet`. A single difference BIT from Section 8 is simpler and saves constant factors/memory.

## 12. Finding the first position with a sufficient prefix sum

An advanced Fenwick application: array `a` holds **nonnegative frequencies or weights**, and we want the smallest index `i` such that:

~~~text
a[0] + ... + a[i] >= target
~~~

This is an **order statistic / find k-th** operation over frequencies, such as finding the k-th element in a multiset stored at compressed indices.

### Precondition

All contributing values must be **nonnegative** so that prefix sums are nondecreasing. If negative values exist, prefix sums can rise and fall, and binary lifting over BIT blocks is no longer guaranteed to find the first position meeting the threshold.

Suppose:

~~~text
freq = [0,2,0,3,1]
prefix inclusive = [0,2,2,5,6]
~~~

Results:

| target | First 0-based index with prefix ≥ target |
| ---: | ---: |
| 1 | 1 |
| 2 | 1 |
| 3 | 3 |
| 5 | 3 |
| 6 | 4 |
| 7 | Does not exist |

The demo code returns `−1` if `target > total frequency` and rejects `target≤0`. Requiring positive `target` makes the k-th element rank well-defined.

### Binary lifting on BIT blocks

Maintain a prefix whose sum is guaranteed **strictly less than `target`**. Try powers of two from largest to smallest; if appending the next block still keeps the sum strictly below `target`, accept the jump and subtract that block's sum from the remaining threshold.

~~~text
position = 0    // number of elements skipped so far
remaining = target

for jump = highest power of two <= n; jump > 0; jump /= 2:
    next = position + jump

    if next <= n AND bit[next] < remaining:
        position = next
        remaining -= bit[next]

return position   // 0-based index
~~~

Beforehand check `target<=total`; if exceeded, return `−1`.

The algorithm avoids calling O(log n) `prefixExclusive` at every search step by using `bit[next]` block sums directly, finishing in **O(log n)** once the tree's total is known.

### Difference from binary search on prefix

An alternative is binary searching the index and calling `prefixExclusive(mid)`, costing O(log² n). Fenwick binary lifting achieves O(log n). Both still require monotone prefix sums.

## 13. When the transformation applies and when it doesn't

Fenwick for sums relies on properties of addition:

- Associativity: `(a+b)+c=a+(b+c)`.
- Identity element 0.
- Inverse of addition: to extract a range sum from two prefix sums, we **subtract**.
- On updates, we can propagate `delta` into affected blocks.

For **XOR**, prefix sums and inversion have an analogous variant because XOR is self-inverse. However, the **two-BIT range add / range sum** formula here was derived for **arithmetic addition** and index weights; never blindly replace `+` with XOR across all formulas.

### Why is range minimum different from range sum?

If you only store prefix minimums, you cannot get `min(L,R)` by subtracting two prefix minimums. Minimum lacks the corresponding inverse for this query pattern.

Specialized BIT variants support certain monotone/prefix min queries under specific constraints; a basic sum BIT **does not support range min with arbitrary point assignments**.

### When to use a Segment Tree

A Segment Tree is better when the problem requires:

- Range min/max with point set.
- Range assign + range sum.
- Range add + range min/max.
- Complex aggregate queries storing richer metadata.
- Lazy propagation for updates that do not reduce cleanly to two difference additions.

**Do not** favor a BIT purely for shorter code if the state it maintains does not fit the operations.

## 14. Choosing a structure by operation table

| Data and operations | Natural structure | Main cost |
| --- | --- | --- |
| Static array, range sum queries only | Prefix sum | Build O(n), query O(1) |
| Point add + prefix sum | Single BIT | Each op O(log n) |
| Point set + range sum | BIT + current value array | Update/query O(log n) |
| Range add + point get | BIT over differences | Update/query O(log n) |
| Range add + range sum | Two BITs | Update/query O(log n) |
| Point add + range min | Segment Tree is better | O(log n) |
| Range assign + range sum | Lazy Segment Tree | Typically O(log n) |
| Static range minimum | Sparse Table for RMQ | Preprocessing, O(1) min query |
| Add/remove frequencies by compressed key, find k-th | Frequency BIT | Update and find k-th O(log n) |
| Queries over huge coordinates with few positions | Coordinate compression + BIT | Compress then BIT |
| Threshold counting, full batch known | Offline sort + BIT | Depends on event/query count |

Not every O(log n) tool is identical. Compare **operation contracts**, memory complexity, online capability, code footprint, handling of negative values, and state reconstruction needs.

## 15. Java 17: BIT variants in one standalone program

`FenwickTransformDemo.java` includes:

1. `Fenwick`: point add, `prefixExclusive`, `rangeInclusive`, linear build, `lowerBound` on nonnegative frequencies.
2. `PointSetRangeSum`: keeps an array copy and supports point SET, point ADD, and range SUM.
3. `RangeAddPointGet`: one BIT over differences, range add and point get.
4. `RangeAddRangeSum`: two BITs, range add and range sum.
5. A demo with negative values, boundary-touching ranges, SET/ADD, find k-th, and invalid input checks.
6. An independent exhaustive test suite on small arrays and frequencies, requiring no libraries outside Java 17.

**Unified conventions**: all API indices are 0-based; `prefixExclusive(end)` excludes `end`; `[left,right]` ranges are closed. Values and sums use `long` within ranges that do not overflow either results **or intermediate arithmetic**.

Save the complete program as **`FenwickTransformDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public class FenwickTransformDemo {

    private static void checkRange(int n, int left, int right) {
        if (left < 0 || left > right || right >= n) {
            throw new IllegalArgumentException(
                    "range out of bounds");
        }
    }

    private static final class Fenwick {
        private final int n;
        private final long[] bit;

        Fenwick(int n) {
            if (n < 0) {
                throw new IllegalArgumentException(
                        "negative size");
            }
            this.n = n;
            this.bit = new long[n + 1];
        }

        static Fenwick fromArrayLinear(long[] values) {
            Objects.requireNonNull(values, "values");
            Fenwick tree = new Fenwick(values.length);
            for (int i = 1; i <= values.length; i++) {
                tree.bit[i] += values[i - 1];
                int parent = i + (i & -i);
                if (parent <= tree.n) {
                    tree.bit[parent] += tree.bit[i];
                }
            }
            return tree;
        }

        void add(int index, long delta) {
            if (index < 0 || index >= n) {
                throw new IllegalArgumentException(
                        "index out of bounds");
            }
            for (int i = index + 1; i <= n; i += i & -i) {
                bit[i] += delta;
            }
        }

        long prefixExclusive(int end) {
            if (end < 0 || end > n) {
                throw new IllegalArgumentException(
                        "prefix out of bounds");
            }
            long result = 0L;
            for (int i = end; i > 0; i -= i & -i) {
                result += bit[i];
            }
            return result;
        }

        long rangeInclusive(int left, int right) {
            checkRange(n, left, right);
            return prefixExclusive(right + 1)
                    - prefixExclusive(left);
        }

        // Only valid if all represented frequencies are >= 0.
        // Find first zero-based index whose inclusive prefix
        // reaches target. -1 means target exceeds total.
        int lowerBound(long target) {
            if (target <= 0L) {
                throw new IllegalArgumentException(
                        "target must be positive");
            }
            if (target > prefixExclusive(n)) {
                return -1;
            }

            int position = 0;
            long remaining = target;
            int jump = Integer.highestOneBit(n);

            while (jump > 0) {
                long candidate = (long) position + jump;
                if (candidate <= n
                        && bit[(int) candidate] < remaining) {
                    position = (int) candidate;
                    remaining -= bit[position];
                }
                jump >>= 1;
            }
            return position;
        }
    }

    private static final class PointSetRangeSum {
        private final long[] values;
        private final Fenwick tree;

        PointSetRangeSum(long[] initial) {
            Objects.requireNonNull(initial, "initial");
            this.values = initial.clone();
            this.tree = Fenwick.fromArrayLinear(values);
        }

        void set(int index, long newValue) {
            if (index < 0 || index >= values.length) {
                throw new IllegalArgumentException(
                        "index out of bounds");
            }
            long delta = newValue - values[index];
            tree.add(index, delta);
            values[index] = newValue;
        }

        void add(int index, long delta) {
            if (index < 0 || index >= values.length) {
                throw new IllegalArgumentException(
                        "index out of bounds");
            }
            tree.add(index, delta);
            values[index] += delta;
        }

        long prefixExclusive(int end) {
            return tree.prefixExclusive(end);
        }

        long sum(int left, int right) {
            return tree.rangeInclusive(left, right);
        }
    }

    private static final class RangeAddPointGet {
        private final int n;
        private final Fenwick differences;

        RangeAddPointGet(long[] initial) {
            Objects.requireNonNull(initial, "initial");
            n = initial.length;
            long[] diff = new long[n];
            for (int i = 0; i < n; i++) {
                diff[i] = initial[i]
                        - (i == 0 ? 0L : initial[i - 1]);
            }
            differences = Fenwick.fromArrayLinear(diff);
        }

        void rangeAdd(int left, int right, long delta) {
            checkRange(n, left, right);
            differences.add(left, delta);
            if (right + 1 < n) {
                differences.add(right + 1, -delta);
            }
        }

        long pointGet(int index) {
            if (index < 0 || index >= n) {
                throw new IllegalArgumentException(
                        "index out of bounds");
            }
            return differences.prefixExclusive(index + 1);
        }
    }

    private static final class RangeAddRangeSum {
        private final int n;
        private final Fenwick first;
        private final Fenwick weighted;

        RangeAddRangeSum(long[] initial) {
            Objects.requireNonNull(initial, "initial");
            n = initial.length;
            first = new Fenwick(n);
            weighted = new Fenwick(n);

            // Simple initialization: a single-point range add.
            // Can also build both BITs linearly from differences.
            for (int i = 0; i < n; i++) {
                if (initial[i] != 0L) {
                    rangeAdd(i, i, initial[i]);
                }
            }
        }

        void rangeAdd(int left, int right, long delta) {
            checkRange(n, left, right);

            first.add(left, delta);
            weighted.add(left, delta * left);

            if (right + 1 < n) {
                first.add(right + 1, -delta);
                weighted.add(right + 1,
                        -delta * (right + 1));
            }
        }

        long prefixExclusive(int end) {
            if (end < 0 || end > n) {
                throw new IllegalArgumentException(
                        "prefix out of bounds");
            }
            return end * first.prefixExclusive(end)
                    - weighted.prefixExclusive(end);
        }

        long sum(int left, int right) {
            checkRange(n, left, right);
            return prefixExclusive(right + 1)
                    - prefixExclusive(left);
        }
    }

    private static long naiveSum(
            long[] values, int left, int right) {
        long total = 0L;
        for (int i = left; i <= right; i++) {
            total += values[i];
        }
        return total;
    }

    private static long verifyOnlineSums(
            PointSetRangeSum online, long[] expected) {
        long checked = 0;
        for (int left = 0; left < expected.length; left++) {
            long direct = 0L;
            for (int right = left;
                    right < expected.length; right++) {
                direct += expected[right];
                if (online.sum(left, right) != direct) {
                    throw new AssertionError(
                            "point-update BIT differs from naive");
                }
                checked++;
            }
        }
        return checked;
    }

    private record TestCounts(
            long arrays, long initialRanges,
            long onlineSumChecks, long rangeUpdates,
            long pointGetChecks, long dualSumChecks,
            long frequencyArrays, long rankChecks) {}

    private static TestCounts verifyExhaustive() {
        long arrays = 0L;
        long initialRanges = 0L;
        long onlineSumChecks = 0L;
        long rangeUpdates = 0L;
        long pointGetChecks = 0L;
        long dualSumChecks = 0L;

        // All arrays length 0..5, values in {-1,0,1}.
        for (int n = 0; n <= 5; n++) {
            int cases = 1;
            for (int i = 0; i < n; i++) {
                cases *= 3;
            }

            for (int code = 0; code < cases; code++) {
                long[] values = new long[n];
                int number = code;
                for (int i = 0; i < n; i++) {
                    values[i] = number % 3 - 1;
                    number /= 3;
                }

                // Compare linear build with point-add build
                // and independently computed prefix sums.
                Fenwick linear = Fenwick.fromArrayLinear(values);
                Fenwick iterative = new Fenwick(n);
                for (int i = 0; i < n; i++) {
                    iterative.add(i, values[i]);
                }

                long directPrefix = 0L;
                for (int end = 0; end <= n; end++) {
                    if (end > 0) {
                        directPrefix += values[end - 1];
                    }
                    if (linear.prefixExclusive(end)
                            != directPrefix
                            || iterative.prefixExclusive(end)
                               != directPrefix) {
                        throw new AssertionError(
                                "Fenwick construction mismatch");
                    }
                }

                PointSetRangeSum online =
                        new PointSetRangeSum(values);
                initialRanges += (long) n * (n + 1) / 2;
                onlineSumChecks += verifyOnlineSums(
                        online, values);

                long[] changed = values.clone();
                for (int index = 0; index < n; index++) {
                    online.set(index, 2L);
                    changed[index] = 2L;
                    onlineSumChecks += verifyOnlineSums(
                            online, changed);
                }

                // For every possible update interval, initialize
                // from original and add +2 just to that interval.
                for (int left = 0; left < n; left++) {
                    for (int right = left;
                            right < n; right++) {
                        RangeAddPointGet point =
                                new RangeAddPointGet(values);
                        RangeAddRangeSum dual =
                                new RangeAddRangeSum(values);
                        long[] after = values.clone();

                        point.rangeAdd(left, right, 2L);
                        dual.rangeAdd(left, right, 2L);
                        for (int i = left; i <= right; i++) {
                            after[i] += 2L;
                        }
                        rangeUpdates++;

                        for (int i = 0; i < n; i++) {
                            if (point.pointGet(i) != after[i]) {
                                throw new AssertionError(
                                        "range-add point-get mismatch");
                            }
                            pointGetChecks++;
                        }

                        for (int ql = 0; ql < n; ql++) {
                            for (int qr = ql; qr < n; qr++) {
                                if (dual.sum(ql, qr)
                                        != naiveSum(after, ql, qr)) {
                                    throw new AssertionError(
                                            "two-BIT range sum mismatch");
                                }
                                dualSumChecks++;
                            }
                        }
                    }
                }
                arrays++;
            }
        }

        long frequencyArrays = 0L;
        long rankChecks = 0L;

        // All nonnegative frequency arrays length 0..6,
        // each frequency in {0,1,2}.
        for (int n = 0; n <= 6; n++) {
            int cases = 1;
            for (int i = 0; i < n; i++) {
                cases *= 3;
            }

            for (int code = 0; code < cases; code++) {
                long[] frequency = new long[n];
                int number = code;
                long total = 0L;
                for (int i = 0; i < n; i++) {
                    frequency[i] = number % 3;
                    number /= 3;
                    total += frequency[i];
                }

                Fenwick fenwick =
                        Fenwick.fromArrayLinear(frequency);
                for (long target = 1;
                        target <= total + 1; target++) {
                    int expectedIndex = -1;
                    long prefix = 0L;
                    for (int i = 0; i < n; i++) {
                        prefix += frequency[i];
                        if (prefix >= target) {
                            expectedIndex = i;
                            break;
                        }
                    }

                    if (fenwick.lowerBound(target)
                            != expectedIndex) {
                        throw new AssertionError(
                                "Fenwick lowerBound mismatch");
                    }
                    rankChecks++;
                }
                frequencyArrays++;
            }
        }

        if (arrays != 364L
                || initialRanges != 4647L
                || onlineSumChecks != 26655L
                || rangeUpdates != 4647L
                || pointGetChecks != 22008L
                || dualSumChecks != 63831L
                || frequencyArrays != 1093L
                || rankChecks != 7108L) {
            throw new AssertionError(
                    "exhaustive count mismatch");
        }

        return new TestCounts(
                arrays, initialRanges, onlineSumChecks,
                rangeUpdates, pointGetChecks, dualSumChecks,
                frequencyArrays, rankChecks);
    }

    public static void main(String[] args) {
        long[] original = {2, -1, 3, 0, 4};

        PointSetRangeSum online =
                new PointSetRangeSum(original);

        System.out.println("initial prefix 5 = "
                + online.prefixExclusive(5));
        System.out.println("initial range [1,3] = "
                + online.sum(1, 3));

        online.set(2, 7L);
        System.out.println("after SET(2,7) [1,3] = "
                + online.sum(1, 3));

        online.add(0, -2L);
        System.out.println("after ADD(0,-2) total = "
                + online.sum(0, 4));
        System.out.println("original array unchanged = "
                + Arrays.equals(original,
                        new long[] {2, -1, 3, 0, 4}));

        Fenwick linear = Fenwick.fromArrayLinear(original);
        Fenwick iterative = new Fenwick(original.length);
        for (int i = 0; i < original.length; i++) {
            iterative.add(i, original[i]);
        }
        boolean equal = true;
        for (int end = 0; end <= original.length; end++) {
            if (linear.prefixExclusive(end)
                    != iterative.prefixExclusive(end)) {
                equal = false;
            }
        }
        System.out.println(
                "linear build equals point-add build = " + equal);

        RangeAddPointGet points =
                new RangeAddPointGet(original);
        points.rangeAdd(1, 3, 5L);
        System.out.println(
                "range-add/point after +5: index2="
                + points.pointGet(2)
                + ", index4=" + points.pointGet(4));
        points.rangeAdd(0, 4, -2L);
        System.out.println(
                "range-add/point after -2: index0="
                + points.pointGet(0)
                + ", index3=" + points.pointGet(3));

        RangeAddRangeSum dual =
                new RangeAddRangeSum(original);
        dual.rangeAdd(1, 3, 5L);
        System.out.println(
                "two BIT after +5: total="
                + dual.sum(0, 4)
                + ", range[1,3]=" + dual.sum(1, 3));
        dual.rangeAdd(0, 4, -2L);
        System.out.println(
                "two BIT after -2: total="
                + dual.sum(0, 4)
                + ", range[0,2]=" + dual.sum(0, 2)
                + ", range[3,4]=" + dual.sum(3, 4));

        Fenwick frequencies = Fenwick.fromArrayLinear(
                new long[] {0, 2, 0, 3, 1});
        System.out.println(
                "prefix lowerBound: 1->"
                + frequencies.lowerBound(1L)
                + ", 2->" + frequencies.lowerBound(2L)
                + ", 3->" + frequencies.lowerBound(3L)
                + ", 5->" + frequencies.lowerBound(5L)
                + ", 6->" + frequencies.lowerBound(6L)
                + ", 7->" + frequencies.lowerBound(7L));

        try {
            online.sum(4, 5);
        } catch (IllegalArgumentException error) {
            System.out.println(
                    "invalid range: " + error.getMessage());
        }
        try {
            dual.rangeAdd(3, 2, 1L);
        } catch (IllegalArgumentException error) {
            System.out.println(
                    "invalid update: " + error.getMessage());
        }
        try {
            frequencies.lowerBound(0L);
        } catch (IllegalArgumentException error) {
            System.out.println(
                    "invalid rank: " + error.getMessage());
        }

        System.out.println(
                "empty prefix = "
                + new Fenwick(0).prefixExclusive(0));

        TestCounts counts = verifyExhaustive();
        System.out.println(
                "exhaustive arrays = " + counts.arrays());
        System.out.println(
                "exhaustive initial ranges = "
                + counts.initialRanges());
        System.out.println(
                "exhaustive online sum checks = "
                + counts.onlineSumChecks());
        System.out.println(
                "exhaustive range updates = "
                + counts.rangeUpdates());
        System.out.println(
                "exhaustive point-get checks = "
                + counts.pointGetChecks());
        System.out.println(
                "exhaustive two-BIT sum checks = "
                + counts.dualSumChecks());
        System.out.println(
                "exhaustive frequency arrays = "
                + counts.frequencyArrays());
        System.out.println(
                "exhaustive rank checks = "
                + counts.rankChecks());
        System.out.println("all checks passed = true");
    }
}
~~~

### Compile and run

~~~bash
javac FenwickTransformDemo.java
java FenwickTransformDemo
~~~

**Deterministic stdout from the examples and exhaustive loops:**

~~~text
initial prefix 5 = 8
initial range [1,3] = 2
after SET(2,7) [1,3] = 6
after ADD(0,-2) total = 10
original array unchanged = true
linear build equals point-add build = true
range-add/point after +5: index2=8, index4=4
range-add/point after -2: index0=0, index3=3
two BIT after +5: total=23, range[1,3]=17
two BIT after -2: total=13, range[0,2]=8, range[3,4]=5
prefix lowerBound: 1->1, 2->1, 3->3, 5->3, 6->4, 7->-1
invalid range: range out of bounds
invalid update: range out of bounds
invalid rank: target must be positive
empty prefix = 0
exhaustive arrays = 364
exhaustive initial ranges = 4647
exhaustive online sum checks = 26655
exhaustive range updates = 4647
exhaustive point-get checks = 22008
exhaustive two-BIT sum checks = 63831
exhaustive frequency arrays = 1093
exhaustive rank checks = 7108
all checks passed = true
~~~

### Demo code contract

- This is a **standalone** program, not incomplete code snippets.
- All test inputs lie in small numeric ranges so `long` computations do not overflow.
- Private helper checks are invoked directly from `main` to verify behavior without an external test library.
- Using `long[]` does not mean products `index*delta` or block sums can never overflow; users must enforce appropriate data bounds.
- When an operation is invalid, the program throws an exception before mutating BITs for that operation; out-of-contract arithmetic overflow has no transaction rollback mechanism.
- `lowerBound` is only valid when frequencies are nonnegative; the code does not verify nonnegativity on every call because that is an **algorithmic precondition**.

## 16. Exhaustive testing with an independent-idea oracle

A trustworthy test does not just run one example and eyeball a total. Here we build an **oracle** using direct loop summation on a plain array, without using Fenwick logic to compute expected results.

### Sum and update test suite

Generate every array of length `n=0..5`, each element drawn from `{−1,0,1}`:

~~~text
3^0 + 3^1 + 3^2 + 3^3 + 3^4 + 3^5
= 1 + 3 + 9 + 27 + 81 + 243
= 364 arrays
~~~

Each array of length n has:

~~~text
n*(n+1)/2
~~~

nonempty closed ranges.

Test groups:

1. **Linear build** vs. point-add build on every prefix.
2. **Point SET** sequentially setting each position to 2; after each SET, verify all range sums via direct summation.
3. **Range add/point get:** for every valid `[L,R]` on the initial array, create a fresh structure, add `+2` over the range, and compare every `pointGet` against a loop-updated array.
4. **Range add/range sum:** similarly, after each range update, check the sum of **every** query range via direct summation.

Independently counted totals:

| Metric | Count |
| --- | ---: |
| Value arrays `n≤5` | 364 |
| Original ranges `[L,R]` | 4,647 |
| Online range sums before & after each SET | 26,655 |
| Single-range update cases | 4,647 |
| Point values after range updates | 22,008 |
| Dual-BIT range sums after range updates | 63,831 |

Even though arrays are short, the cases are diverse enough to catch off-by-one bugs, wrong right-endpoint updates, mixing up `d` vs. `a`, or wrong multipliers on the second BIT.

### Frequency `lowerBound` suite

Generate every array of length `0..6`, each frequency in `{0,1,2}`:

~~~text
1+3+9+27+81+243+729
= 1093 frequency arrays
~~~

For each array, test every `target` from 1 to `total+1`, comparing `Fenwick.lowerBound` against a left-to-right prefix scan loop.

Total comparisons:

~~~text
7108 lowerBound comparisons
~~~

Because many frequencies are 0, tests include flat prefix-sum segments, where binary lifting easily trips over `<=` vs. `<`.

### Do not confuse exhaustive testing with a general proof

Exhaustive testing enumerates all inputs of specific small domains and lengths; it **cannot by itself prove** correctness for all n or overflow-freedom for all `long` values. A general proof must rest on BIT block invariants and difference-array derivations.

## 17. Complexity and implementation considerations

For n elements, m point updates/queries, and q range updates/queries:

| Component | Time | Memory |
| --- | ---: | ---: |
| Empty Fenwick | O(n) to allocate and zero-initialize | O(n) |
| Build via n point adds | O(n log n) | O(n) |
| Linear build | O(n) | O(n) |
| Point add | O(log n) | O(1) auxiliary |
| Prefix sum | O(log n) | O(1) auxiliary |
| Range sum from two prefixes | O(log n) | O(1) auxiliary |
| Range add + point get with one diff BIT | O(log n)/op | O(n) |
| Range add + range sum with two BITs | O(log n)/op | O(n) |
| LowerBound via binary lifting | O(log n) | O(1) auxiliary |
| q sum queries on static array via prefix | O(n+q) total | O(n) |

### Hidden memory

`PointSetRangeSum` keeps an extra copy of the array to support `SET`. `RangeAddPointGet` keeps the difference BIT without keeping a copy of the original array. `RangeAddRangeSum` keeps two BITs.

All three are O(n), but **their memory constants differ**. For huge n, choosing the structure and numeric type (`int` vs. `long`) can significantly affect RAM usage.

### When `n=0`

Building is still valid and prefix sum 0 equals 0. However, you cannot call `add(0,...)`, `pointGet(0)`, or query `[0,0]`. Handling `n=0` explicitly avoids anomalous loops and out-of-bounds accesses.

### When `n` is too large or values are too wide

Java arrays have index and memory limits; allocating `long[n+1]` can exceed RAM or overflow `n+1` at extreme bounds. In standard algorithmic problems, n must be bounded to fit allocation limits; sparse/coordinate-compression approaches may suit large coordinate domains with few stored points.

`long` for sums is a common choice, yet **does not replace overflow checks** if domain inputs have extreme 64-bit values. Where needed, use `Math.addExact`, `Math.multiplyExact` for checked integer math, or `BigInteger` if the numeric range demands it.

## 18. Fenwick in offline queries and coordinate compression

Fenwick is an **online data structure**, meaning once the index system is known, it handles updates/queries in real-time order. Yet it is also an **internal workhorse** inside many offline algorithms.

### Inversion counting example

Given array `a`, a pair `(i,j)` is an inversion if `i<j` and `a[i]>a[j]`. Sweep left to right, tracking counts of seen values in a frequency BIT.

At `a[i]`:

~~~text
number of previous values > a[i]
    = totalPreviouslySeen
      - count(previous values <= a[i])
~~~

Since values may be negative or huge, coordinate-compress first:

1. Extract distinct values and sort them.
2. Assign each value a rank `0..d−1`.
3. Use a BIT over the `d` ranks to store frequencies.
4. When processing `a[i]`, query how many values are `<=` or `>` by rank, then `add(rank,1)`.

Total time O(n log n), memory O(n). If input values already lie in a small index range, skip compression.

### Offline range distinct count example

If `[L,R]` queries are known up front, sort queries by R and sweep the array. Maintain a mark of 1 at the **last occurrence** of each value, unmarking the previous occurrence, and use a BIT to sum marks on `[L,R]`.

This is a technique of **reordering query processing** to leverage point updates + range sums. The BIT itself has no idea queries arrive sorted by R; the offline algorithm creates that ordering.

### Distinguishing two design steps

- **Data/query transformation:** reduces the original problem to updates and prefix/range sums.
- **Fenwick structure:** executes those transformed updates and prefix sums quickly.

If the transformation is wrong, a flawlessly implemented BIT still gives wrong answers for the original problem.

## 19. Common mistakes and limitations

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using BIT `i=0` in a 1-based update loop | Loop stalls | Use `index+1` |
| Confusing `[L,R]` with `[L,R)` | Off-by-one element | Use `prefix(R+1)−prefix(L)` |
| Building BIT from differences yet querying like BIT over `a` | Answer is not sum of `a` | Redefine stored state |
| Range add updating only `d[L]` | Increases everything after R too | Subtract `d[R+1]` if in bounds |
| Updating `d[n]` when `R=n−1` | Out-of-bounds access | Skip out-of-range update |
| Writing point SET as `ADD(newValue)` | Adds wrong delta | Use `newValue−oldValue` |
| Reversing loop order in linear build | Parent propagates before collecting all children | Iterate increasing i |
| Mixing 0/1-based dual-BIT formulas | Wrong multipliers | Derive from `d[j]` and `j·d[j]` |
| Dropping factor `j` in B2 | Wrong range sums | B2 stores `j*d[j]` |
| Querying `prefix(e)` with `e<0` or `e>n` | Out of bounds | Validate |
| Using `lowerBound` with negative frequencies | Prefix not monotone | Require all `frequency≥0` |
| `lowerBound` using `<=` fails when target equals prefix | Skips first valid index | Keep `< target` condition |
| Assuming one sum BIT supports arbitrary min/max | Missing inverse | Choose Segment Tree |
| Using `int` for large sums | Overflow | Use `long` and bounds |
| Product `index*delta` overflowing `long` | Overflow in B2 | Check bounds or use wider type |
| Testing code against code computing the same state | Shared bugs slip through | Brute-force oracle on plain array |
| Sorting original array for coordinate compression | Scrambles positional range queries | Compress on a copy / mapping |
| Using 2 BITs when only range add / point get is needed | Unnecessary complexity | One difference BIT suffices |
| Ignoring duplicate values in rank assignment | Wrong occurrence order | Map equal values identically |
| Mixing up update and query snapshot times | Stale/future results mixed | Preserve operation order |
| Claiming O(1) for all Fenwick ops | Wrong complexity | O(log n), except O(n) linear build |
| Assuming all queries must be known up front for BIT | Confusing algorithm and structure | BIT works online |
| Using huge data without checking RAM | `OutOfMemoryError` | Use compression/sparse/other design |

### Regular invariant checks

When debugging an update, recompute a few prefixes via a loop over the original array. When debugging two BITs, check:

~~~text
P(e) = e*sum(B1,0..e-1) - sum(B2,0..e-1)
~~~

at `e=0,1,n` and update boundary points. For small n, scanning every `[L,R]` after **every** update catches most transformation bugs.

## 20. Practice exercises and summary

### Exercises

1. Explain why static prefix sums do not fit workloads with many point updates.
2. Compute `lowbit(i)` for i from 1 to 16.
3. Draw the range of every `bit[i]` in a Fenwick tree when `n=8`.
4. Prove `bit[i]` stores the sum of `[i−lowbit(i)+1,i]` in 1-based indexing.
5. Write the `add(index,delta)` loop for a 0-based API.
6. Explain why a raw 1-based update with `i=0` can loop infinitely.
7. Write `prefixExclusive(end)` and trace the `lowbit` subtraction steps.
8. Compute the `bit` entries for `[2,-1,3,0,4]`.
9. Compute `prefixExclusive(5)` and `sumInclusive(1,3)`.
10. Trace `SET(2,7)` using `delta=4`.
11. Distinguish point ADD and point SET.
12. Prove that building via n adds takes O(n log n).
13. Implement the O(n) linear Fenwick build and verify all prefixes.
14. State the invariant for propagating `bit[i]` to `parent`.
15. Construct the difference array `d` for `[2,-1,3,0,4]`.
16. Prove `a[i]=prefixInclusive(d,i)`.
17. Perform `rangeAdd(1,3,+5)` via two points on `d`.
18. Explain why `R+1=n` must not be written into the BIT.
19. Implement range add / point get using one BIT on `d`.
20. Find a counterexample when updating `d[L]` without subtracting `d[R+1]`.
21. Derive `P(e)` by swapping the order of two summations.
22. Prove `P(e)=e*prefix(B1,e)-prefix(B2,e)` with `B2` storing `j*d[j]`.
23. Implement range add / range sum with two BITs for 0-based indices.
24. Explain the coefficients `L` and `R+1` in `B2` updates.
25. Compute the sums by hand after two updates `[1,3]+5`, `[0,4]−2`.
26. Compare a single difference BIT against dual BITs in functionality and memory.
27. State the nonnegativity precondition of Fenwick `lowerBound`.
28. Find indices for ranks 1, 2, 3, 5, 6 of `[0,2,0,3,1]`.
29. Explain why rank 7 does not exist.
30. Implement `lowerBound` via binary lifting in O(log n).
31. Compare Fenwick `lowerBound` with binary search + prefix in O(log² n).
32. Construct a counterexample where negative values make prefixes non-monotone.
33. Explain why prefix minimums do not give range min via subtraction.
34. Choose a structure for range assign + range sum.
35. Extend the API to empty arrays with only `prefixExclusive(0)`.
36. Design tests for single-element ranges and both array endpoints.
37. Exhaustively enumerate all arrays of length `0..5` over `−1,0,1`.
38. Verify point SET and all range sums with a direct-summation oracle.
39. For every range on small arrays, add `+2` and verify range-add point-get.
40. With the same inputs, verify all range sums via two BITs after updates.
41. Explain the meaning of the numbers 364; 4,647; 26,655; 22,008; 63,831.
42. Enumerate nonnegative frequency arrays of length `0..6` and verify 7,108 `lowerBound` queries.
43. Describe an inversion counting problem using coordinate compression and a frequency BIT.
44. Describe an offline range distinct problem using last occurrence and a BIT.
45. When updates interleave with queries, explain the requirement to preserve time order.
46. Design an API throwing exceptions for invalid indices and ranges.
47. Choose numeric types / overflow checks for `delta*index` in dual BITs.
48. Compare Fenwick, static prefix, Segment Tree, and Mo's for a concrete workload.
49. Prove correctness of point add / prefix via disjoint blocks.
50. Prove correctness of dual BITs from `d[j]` for every valid range.

### Final checklist

- Does the problem require **point add, point set, range add, point get, or range sum**?
- Does the array receive updates or only static queries?
- Does the API use **0-based** externally and **1-based** internally in the BIT?
- Are range queries `[L,R]` or `[L,R)`?
- Are you using `prefixExclusive(R+1)-prefixExclusive(L)` correctly?
- Does the BIT state store **`a`**, **`d`**, or **`j·d[j]`**?
- For point SET, did you compute delta from the current value?
- For `rangeAdd`, did you handle both `d[L]` and `d[R+1]` when in bounds?
- For dual BITs, does the formula match your indexing convention?
- For find k-th, are all frequencies nonnegative and `target>0`?
- Have you handled `n=0`, single-element ranges, and updates touching the array end?
- Do you know the numeric bounds to avoid overflow in the BIT and weighted products?
- Have you run exhaustive tests against an independent, simple array oracle?
- For offline queries, have you proven that sorting/transforming leaves answers unchanged?

**Conclusion:** A Fenwick Tree maintains block sums to perform **point adds and prefix sums in O(log n)**. The **difference array** transformation converts **range add → two point updates**, enabling one BIT to support **range add / point get**. Re-deriving prefix sums from differences gives:

~~~text
P(e) = e*prefix(B1,e) - prefix(B2,e)

B1 stores d[j]
B2 stores j*d[j]       // j = 0-based
~~~

which lets two BITs support both **range add and range sum in O(log n)**. When a static array only receives sum queries, an O(1)-per-query prefix sum can be better. When operations need min/max, range assignment, or complex states, a Segment Tree or another structure may be more appropriate. The most important thing is not memorizing BIT loop templates, but **knowing what quantity you store, proving the query transformation, and keeping indexing conventions consistent**.
