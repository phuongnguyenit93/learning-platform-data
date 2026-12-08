# Square-Root Decomposition and Block-Based Processing

**Square-root decomposition** partitions a sequence or state space into **contiguous blocks**, each containing roughly \(\sqrt n\) elements. Instead of reading every element of a long range, we use **precomputed aggregate summaries of blocks lying completely inside the range**, processing only the two boundary fringes directly. This technique sits midway between \(O(n)\) linear scans and more complex structures like Fenwick or segment trees. It also forms the foundation for **Mo's algorithm**, which **reorders offline queries by block** to reuse an actively maintained `[L,R)` window.

This lesson belongs to **Queries and Offline** in Computer Science Algorithms, focusing on **Square-Root Decomposition and Block-Based Processing**. We cover: choosing block size; indexing and handling the final partial block; range sum + point update; range add + range sum via **per-block lazy tags**; invariants, correctness proofs, and complexity; **Mo's algorithm for range distinct value queries**; coordinate compression, zigzag sorting, online vs. offline distinctions; choosing techniques by query type; standalone **Java 17+** code and randomized tests with brute-force oracles.

## 1. Problem model and notation

Given array \(a[0],a[1],\dots,a[n-1]\), possibly containing negative numbers and duplicates. Common operations:

- **Range sum:** compute \(\sum_{i=l}^{r-1} a[i]\).
- **Point set:** assign \(a[p]=x\).
- **Point add:** increase \(a[p]\) by \(\Delta\).
- **Range add:** increase every \(a[i]\), \(l\le i<r\), by \(\Delta\).
- **Distinct count:** count how many distinct values appear in the range.

Throughout this lesson, **every range uses the half-open convention `[l,r)`**, containing `l` and **excluding `r`**:

\[
0\le l\le r\le n.
\]

An empty range \([l,l)\) has sum 0 and distinct count 0. This convention is very clean because **range length = `r−l`**. If a problem gives closed `[l,r]`, convert to `[l,r+1)` after checking \(r<n\).

### Online and offline in this context

**Online queries:** receive an operation and must answer immediately before seeing later operations. For example: range sum, then point set, then another query. Block decomposition with sums and lazy tags supports this mode.

**Offline queries:** know the **entire query list** up front and may **reorder computation**, provided final answers map back to their original query slots. **Mo's algorithm** falls here. If updates interleave with queries, never arbitrarily reorder queries across **different array versions** while ignoring update timestamps.

## 2. Block partitioning with size B

Choose an integer block size \(B\ge1\). Each index i belongs to block:

\[
\operatorname{block}(i)=\left\lfloor\frac i B\right\rfloor.
\]

Block b covers the index range:

\[
[bB,\ \min(n,(b+1)B)).
\]

Number of blocks:

\[
K=\left\lceil\frac nB\right\rceil.
\]

If `n=0`, there are 0 blocks; set `B=1` in code to avoid division by zero. For `n>0`, a standard choice is \(B=\max(1,\lfloor\sqrt n\rfloor)\). Choosing \(\lceil\sqrt n\rceil\) is also valid; exact operation counts may differ slightly.

### Example `n=10, B=3`

| Block | Contained indices | Length |
| --- | --- | ---: |
| 0 | 0,1,2 | 3 |
| 1 | 3,4,5 | 3 |
| 2 | 6,7,8 | 3 |
| 3 | 9 | 1 |

The last block **has only one element**, not three. Never read or update past `n` just because \((b+1)B\) exceeds the array length.

For `[2,9)`, we process:

- Partial head before full blocks: index 2.
- Two full blocks: `[3,6)` and `[6,9)`.
- No partial tail since `r=9` hits a block boundary.

Every element in `[2,9)` is counted **exactly once**; no element outside the range enters the sum.

## 3. Why `B≈√n`?

Suppose each block stores the sum of its elements. To answer a range query:

- At most roughly \(n/B\) full blocks must be combined.
- The two partial boundary ends together touch at most \(O(B)\) elements.

Hence:

\[
T_{\text{range query}}=O(B+n/B).
\]

Choosing B to balance \(B\) and \(n/B\) gives \(B\approx\sqrt n\), yielding \(O(\sqrt n)\) per query.

Example `n=10,000`:

- `B=1`: may inspect up to 10,000 blocks.
- `B=100`: at most roughly 100 full blocks and roughly 200 boundary elements.
- `B=10,000`: practically one block, scanning many boundary elements for short queries.

**This balances an upper bound**, not claiming every query always takes \(\sqrt n\) steps. Very short ranges scan just a few elements; full-array queries aligned with blocks run very fast via block sums.

For specific workloads, fixed sizes like 128, 256, or 512 sometimes outperform \(\lfloor\sqrt n\rfloor\) due to CPU cache and operation mix, though benchmarking is required before concluding.

## 4. Basic approach: range sum and point update

Store two arrays:

- `value[i]`: true value of element i.
- `blockSum[b]`: sum of all elements in block b.

The invariant is:

\[
\operatorname{blockSum}[b]=
\sum_{i=bB}^{\min(n,(b+1)B)-1}\operatorname{value}[i].
\]

### Preprocessing

Iterate `i=0..n−1`, adding `value[i]` to `blockSum[i/B]`. Time is O(n), memory is O(n) including the copy of `value`, where block sums alone take \(O(n/B)\).

### Range sum query `[l,r)`

Start at `i=l`. If `i` is a **block start** and that entire block fits in `[i,r)`, add `blockSum[i/B]` and jump past the block's end. Otherwise, add `value[i]` and increment `i` by one.

Pseudocode:

~~~text
RANGE_SUM(l,r):
    require 0 <= l <= r <= n
    ans = 0
    i = l
    while i < r:
        b = i / B
        end = min(n, (b + 1) * B)
        if i == b * B and end <= r:
            ans += blockSum[b]
            i = end
        else:
            ans += value[i]
            i++
    return ans
~~~

For an incomplete trailing block, **`end` must be `min(n,...)`**; that way even the final block's sum can be used when `[l,r)` covers it completely.

### Point update

To assign `value[p]=x`:

\[
\Delta=x-\operatorname{value}[p].
\]

Then:

- `value[p]=x`.
- `blockSum[p/B]+=Δ`.

Time is O(1), since only one block is affected. For **point add**, add Δ directly to `value` and `blockSum`, also O(1).

### Proof of correctness

**Initialization:** every element `i` is added once to its block's `blockSum`, so the block-sum invariant holds.

**Point update:** only the value at `p` changes by Δ; `p`'s block sum changes by Δ and all other blocks remain unchanged, preserving the invariant.

**Query:** the loop maintains that `ans` is the sum of `[l,i)` processed so far. Each step adds either one element `i` or a full block `[i,end)` contained within the query. These intervals are disjoint and advance monotonically toward `r`. When `i=r`, `ans` equals the exact sum of `[l,r)`.

## 5. Range updates: per-block lazy tags

Suppose operations become:

- `rangeAdd(l,r,delta)`: add `delta` to all elements in `[l,r)`.
- `rangeSum(l,r)`: compute the sum of current elements.

If every `rangeAdd` updated every individual element, long-range updates would take O(n). Instead we store a **lazy tag** per block to avoid modifying elements inside fully covered blocks.

### Three state arrays

- `base[i]`: base value of element i.
- `lazy[b]`: uniform shift attached to the **entire** block b.
- `total[b]`: **sum of actual values** inside block b.

For i in block b:

\[
\operatorname{actual}[i]=\operatorname{base}[i]+\operatorname{lazy}[b].
\]

For block b of length \(\operatorname{len}_b\):

\[
\operatorname{total}[b]
=\sum_{i\in b}\operatorname{base}[i]
+\operatorname{lazy}[b]\cdot\operatorname{len}_b.
\]

**This invariant is the heart of the algorithm.**

### Updating a full block

If all of block b lies inside `[l,r)`, we skip individual elements:

- `lazy[b] += delta`.
- `total[b] += delta * len_b`.

Reason: every element in the block increases by `delta`, so total increases by exactly \(\operatorname{len}_b\cdot\Delta\).

### Updating a partial block

If only part of block b is updated, we **must not increment `lazy[b]`**, because that would alter elements outside the range. Instead, for each modified `i`:

- `base[i] += delta`.
- `total[b] += delta`.

**No prior lazy push is needed** in this variant: `actual[i]` stays `base[i]+lazy[b]`, and updating one element increments `base[i]` directly. Keep this design consistent; never mix it with a push-based design and forget to update block totals.

### Querying

For a fully covered block, add `total[b]`. For an individual boundary element, add `base[i]+lazy[b]`.

Both `rangeAdd` and `rangeSum` still take \(O(B+n/B)=O(\sqrt n)\) time and O(n) total memory for `base`, block totals, and lazy arrays.

## 6. Why does block-level lazy work?

Proven by induction over the operation sequence.

**Initial state:** all `lazy=0`, `base` equals input, `total` equals input sum per block. Both invariants hold.

**Full-block range add:** `lazy` increases by Δ, so every `actual[i]` in the block rises by Δ. `total` rises by `Δ × length`, matching the sum of the new actuals.

**Partial-block range add:** only `base[i]` at selected indices rises by Δ, leaving `lazy` untouched. Hence `actual[i]` rises by Δ at those positions and stays unchanged elsewhere. `total` adds Δ per modified element.

**Range sum:** full blocks read `total`; boundaries read `base+lazy`. Because intervals are disjoint and cover `[l,r)`, the returned sum is exact.

### Example with two overlapping updates

Array:

`[5,1,5,2,3,2,4,5,1,3]`.

Initial sum 31.

Update `add([2,9),+4)`: 7 elements rise by 4, so total is \(31+7\cdot4=59\). Index 2 changes from 5 to 9, and `[1,6)` rises from 13 to 29.

Next `add([0,3),−2)`: the first three elements drop by 2, so the new total is \(59-3\cdot2=53\). Index 2 is now \(5+4-2=7\). `[0,3)` sums to \(5+1+5+4-6=9\). `[5,10)` sums to 31.

If a program reads `total` for full blocks yet forgets to add `lazy` when reading **boundary elements**, answers break after such overlapping updates.

## 7. Block partitioning does not make every problem O(√n)

The technique above works because **addition** combines independent block results cleanly. Several other quantities work too:

- **Range min/max:** store per-block min/max and scan boundaries. However, a point update lowering/raising an extremum may require rescanning the whole block in O(B).
- **Count of elements matching a condition:** store per-block counts; some queries combine by addition.
- **Sum of squares or moments:** store the necessary extra sums and update them via algebraic identities.
- **Range distinct value count:** **cannot** just add per-block distinct counts because the same value can appear in multiple blocks. Requires an appropriate structure or another algorithm like Mo's.

**There is no universal "split into blocks and sum directly" rule** for all query functions. First answer: **can block results merge accurately, and what state must be maintained under updates?**

## 8. Mo's algorithm: turning problems into offline queries

An important block-based technique is **Mo's algorithm**. It does not store independent block sums as above. Instead, it:

1. Receives the **entire list of queries** `[l,r)` before computing.
2. Partitions **left endpoints `l`** into blocks of length roughly B.
3. **Sorts queries** by `l`'s block and then by `r` within each group.
4. Maintains a **current window `[L,R)`** by adding/removing elements at its four boundaries.
5. Returns answers in **original query order**, not sorted order.

Mo's shines when a window answer updates fast under single-element add/remove, even when block answers lack a simple merge formula.

### Sample problem: distinct count on a static array

For each `[l,r)`, count how many **distinct values** appear in `a[l..r−1]`.

Maintain:

- `frequency[v]`: occurrences of value `v` inside the current window.
- `distinct`: count of `v` with `frequency[v]>0`.

When **adding** element `x`:
- If `frequency[x]==0`, increment `distinct`.
- Increment `frequency[x]`.

When **removing** element `x`:
- Decrement `frequency[x]`.
- If `frequency[x]==0`, decrement `distinct`.

All four sub-steps are O(1) once values map to frequency array indices.

### Half-open window `[L,R)`

To transition from current `[L,R)` to query `[l,r)`:

~~~text
while L > l:
    L--
    ADD(a[L])
while R < r:
    ADD(a[R])
    R++
while L < l:
    REMOVE(a[L])
    L++
while R > r:
    R--
    REMOVE(a[R])

answer[id] = distinct
~~~

Expanding left/right before shrinking keeps the window valid even when moving between empty and disjoint queries.

**Invariant:** after every step, `frequency` tracks exact counts in `[L,R)`, and `distinct` counts values with `frequency>0`. When `L=l` and `R=r`, `distinct` is the query answer.

## 9. Sorting queries by `l`'s block

Each query has original index `id`, start `l`, and end `r`. With `B≈√n`:

- Primary key: \(\lfloor l/B\rfloor\).
- Within the same left block, sort `r` **ascending**.

A practical optimization called **zigzag/alternating order**:

- Even left block: sort `r` ascending.
- Odd left block: sort `r` descending.

The goal is reducing how far `R` sweeps back when switching groups. Answers must still be returned by original `id`.

### Why not sort by `l` then `r` normally?

Moving strictly by `l` lets `r` jump back and forth, causing `R` to scan nearly `n` elements per query, leading to O(nq) time. Mo's groups queries so windows stay close in a controlled traversal.

### Analyzing pointer movement counts

Let q be the number of queries and B be the left block size.

- **`L`** moves at most O(B) between two queries in the same block and O(n) overall advancing monotonically across blocks, giving `O(qB+n)`.
- **`R`** sweeps at most O(n) positions within each left block group (with ordered ascending/descending `r`), across roughly `n/B` groups, giving `O(n²/B)`.
- Each add/remove takes O(1) for distinct count.

Hence:

\[
T_{\text{moves}}=O(qB+n+n^2/B).
\]

With \(B\approx\sqrt n\):

\[
T_{\text{moves}}=O((n+q)\sqrt n).
\]

Add O(q log q) to sort q queries and **coordinate compression** O(n log n). Total:

\[
O(n\log n+q\log q+(n+q)\sqrt n).
\]

Memory is `O(n+q+u)`, where `u` is the number of distinct values (`u≤n`).

**Note:** this complexity assumes a **static** array with no updates between queries. Extending Mo's along a time dimension to handle updates is a different algorithm requiring update apply/rollback and 3D ordering—do not confuse it with the 2D version here.

## 10. Coordinate compression and negative values

Array values might be:

`[-1000000000, 5, 5, 2147483647, -1000000000]`.

You cannot directly allocate a `frequency` array indexed at `−1000000000` or size over two billion. Instead:

1. Copy the array and sort ascending.
2. Deduplicate to obtain distinct values.
3. For each `a[i]`, binary search its **rank from `0` to `u−1`**.
4. Index `frequency[rank]` instead of `frequency[a[i]]`.

Coordinate compression **preserves equality**, so it **does not change** distinct counts. Even with negatives or `Integer.MIN_VALUE` / `Integer.MAX_VALUE`, ranks stay small nonnegative integers.

When comparing large ints in comparators, use `Integer.compare(x,y)` rather than `x-y`, which can overflow `int`.

## 11. Hand-traced Mo's example

Array:

`a=[5,1,5,2,3,2,4,5,1,3]`.

Queries and answers:

| id | `[l,r)` | Elements in range | Distinct count |
| ---: | --- | --- | ---: |
| 0 | `[0,10)` | 5,1,5,2,3,2,4,5,1,3 | 5 |
| 1 | `[0,3)` | 5,1,5 | 2 |
| 2 | `[2,7)` | 5,2,3,2,4 | 4 |
| 3 | `[4,9)` | 3,2,4,5,1 | 5 |
| 4 | `[5,5)` | Empty | 0 |
| 5 | `[7,10)` | 5,1,3 | 3 |

Even though Mo's executes in block-sorted order, returned results remain:

`[5,2,4,5,0,3]`.

**Never** sum distinct counts of individual blocks. Blocks `[0,3)` and `[3,6)` may share 5 or 2 depending on data; summing per-block distinct counts double-counts shared values.

## 12. Should you use block decomposition, Mo's, Fenwick, or segment tree?

| Problem | Suitable choice | Reason |
| --- | --- | --- |
| Online range sum + point set/add | Fenwick tree, segment tree, or sqrt decomposition | Fenwick O(log n); sqrt O(√n) query and O(1) point update |
| Online range add + range sum | Lazy segment tree, dual Fenwick, or lazy sqrt blocks | Lazy sqrt blocks give O(√n) for both ops with easy-to-see invariants |
| Static range distinct with many known queries | Mo's or specialized offline methods | Cannot merge distinct directly from block sums |
| Static range minimum | Sparse table / segment tree / sqrt blocks | Sparse table gives O(1) queries after preprocessing on immutable data |
| Many updates interleaved with distinct queries | Suitable dynamic structure or Mo's with modifications | Cannot apply static Mo's and reorder across updates |
| Very small q, small n | Direct scan | Block/sort/compression overhead may not pay off |

**Asymptotic complexity is not the only factor:** update types, implementation complexity, memory, mergeability, immediate latency requirements, range length distributions, and time budgets all affect the choice.

## 13. Complete Java 17+ program

Save as **`SqrtDecompositionDemo.java`**. The program contains three modules:

1. `BlockSum`: precomputes block sums; `rangeSum(l,r)`, `pointSet(index,value)`, `pointAdd(index,delta)`. Queries are **online**.
2. `LazyRangeAddSum`: maintains per-block `base`, `lazy`, `total`; supports `rangeAdd(l,r,delta)`, `rangeSum(l,r)`, and `valueAt(i)`, also **online**.
3. `moDistinct`: takes all `[l,r)` queries, coordinate-compresses, sorts zigzag by \(\lfloor l/B\rfloor\), maintains the window, and returns answers by original id. This is **offline** processing on a static array.

Every class validates indices and supports empty ranges and empty arrays for valid queries. Sums use `long` to reduce overflow risk relative to `int` for moderately large data; still account for `long` overflow if `n` and values are huge.

### Full Java code

~~~java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Locale;
import java.util.Random;
import java.util.Set;

public class SqrtDecompositionDemo {

    static void checkRange(int left, int right, int n) {
        if (left < 0 || right < left || right > n) {
            throw new IllegalArgumentException(
                    "Require 0 <= left <= right <= n");
        }
    }

    static void checkIndex(int index, int n) {
        if (index < 0 || index >= n) {
            throw new IllegalArgumentException(
                    "Index outside array");
        }
    }

    static int blockSize(int n) {
        return Math.max(1, (int) Math.sqrt(n));
    }

    // Online range sums and point assignments/additions.
    static final class BlockSum {
        final int n;
        final int size;
        final long[] value;
        final long[] blockTotal;

        BlockSum(int[] input) {
            if (input == null)
                throw new IllegalArgumentException("Null input");
            n = input.length;
            size = blockSize(n);
            value = new long[n];
            blockTotal = new long[(n + size - 1) / size];

            for (int i = 0; i < n; i++) {
                value[i] = input[i];
                blockTotal[i / size] += value[i];
            }
        }

        long rangeSum(int left, int right) {
            checkRange(left, right, n);
            long result = 0;
            int i = left;

            while (i < right) {
                int b = i / size;
                int end = Math.min(n, (b + 1) * size);
                if (i == b * size && end <= right) {
                    result += blockTotal[b];
                    i = end;
                } else {
                    result += value[i];
                    i++;
                }
            }
            return result;
        }

        void pointSet(int index, long newValue) {
            checkIndex(index, n);
            long delta = newValue - value[index];
            value[index] = newValue;
            blockTotal[index / size] += delta;
        }

        void pointAdd(int index, long delta) {
            checkIndex(index, n);
            pointSet(index, value[index] + delta);
        }

        int blockCount() {
            return blockTotal.length;
        }
    }

    // Online range additions and range sums with block lazy tags.
    static final class LazyRangeAddSum {
        final int n;
        final int size;
        final long[] base;
        final long[] lazy;
        final long[] blockTotal;

        LazyRangeAddSum(int[] input) {
            if (input == null)
                throw new IllegalArgumentException("Null input");
            n = input.length;
            size = blockSize(n);
            base = new long[n];
            int blocks = (n + size - 1) / size;
            lazy = new long[blocks];
            blockTotal = new long[blocks];

            for (int i = 0; i < n; i++) {
                base[i] = input[i];
                blockTotal[i / size] += base[i];
            }
        }

        void rangeAdd(int left, int right, long delta) {
            checkRange(left, right, n);
            int i = left;

            while (i < right) {
                int b = i / size;
                int end = Math.min(n, (b + 1) * size);

                if (i == b * size && end <= right) {
                    // Every element in this block changes.
                    lazy[b] += delta;
                    blockTotal[b] += delta * (end - i);
                    i = end;
                } else {
                    // Only this border element changes.
                    base[i] += delta;
                    blockTotal[b] += delta;
                    i++;
                }
            }
        }

        long rangeSum(int left, int right) {
            checkRange(left, right, n);
            long result = 0;
            int i = left;

            while (i < right) {
                int b = i / size;
                int end = Math.min(n, (b + 1) * size);

                if (i == b * size && end <= right) {
                    result += blockTotal[b];
                    i = end;
                } else {
                    result += base[i] + lazy[b];
                    i++;
                }
            }
            return result;
        }

        long valueAt(int index) {
            checkIndex(index, n);
            return base[index] + lazy[index / size];
        }
    }

    record Query(int left, int right, int id) {}

    // Mo's algorithm for DISTINCT values in STATIC ranges [l,r).
    static int[] moDistinct(int[] input, int[][] ranges) {
        if (input == null || ranges == null)
            throw new IllegalArgumentException("Null Mo input");

        int n = input.length;
        int q = ranges.length;
        int size = blockSize(n);

        // Coordinate compression handles negatives and huge ints.
        int[] sorted = input.clone();
        Arrays.sort(sorted);
        int unique = 0;
        for (int v : sorted) {
            if (unique == 0 || sorted[unique - 1] != v)
                sorted[unique++] = v;
        }

        int[] compressed = new int[n];
        for (int i = 0; i < n; i++) {
            compressed[i] = Arrays.binarySearch(
                    sorted, 0, unique, input[i]);
        }

        Query[] order = new Query[q];
        for (int id = 0; id < q; id++) {
            if (ranges[id] == null || ranges[id].length != 2)
                throw new IllegalArgumentException("Invalid query");
            int left = ranges[id][0];
            int right = ranges[id][1];
            checkRange(left, right, n);
            order[id] = new Query(left, right, id);
        }

        // Alternating right-end direction reduces pointer resets.
        Arrays.sort(order, (x, y) -> {
            int bx = x.left() / size;
            int by = y.left() / size;
            if (bx != by) return Integer.compare(bx, by);
            if ((bx & 1) == 0)
                return Integer.compare(x.right(), y.right());
            return Integer.compare(y.right(), x.right());
        });

        int[] freq = new int[unique];
        int[] answer = new int[q];
        int left = 0;
        int right = 0;
        int distinct = 0;

        for (Query query : order) {
            while (left > query.left()) {
                int code = compressed[--left];
                if (freq[code]++ == 0) distinct++;
            }
            while (right < query.right()) {
                int code = compressed[right++];
                if (freq[code]++ == 0) distinct++;
            }
            while (left < query.left()) {
                int code = compressed[left++];
                if (--freq[code] == 0) distinct--;
            }
            while (right > query.right()) {
                int code = compressed[--right];
                if (--freq[code] == 0) distinct--;
            }
            answer[query.id()] = distinct;
        }
        return answer;
    }

    // Slow independent oracles for randomized QA.
    static long bruteSum(long[] a, int left, int right) {
        long result = 0;
        for (int i = left; i < right; i++) result += a[i];
        return result;
    }

    static int bruteDistinct(int[] a, int left, int right) {
        Set<Integer> seen = new HashSet<>();
        for (int i = left; i < right; i++) seen.add(a[i]);
        return seen.size();
    }

    static void randomPointTests(Random random) {
        for (int test = 0; test < 550; test++) {
            int n = random.nextInt(101); // Include n=0.
            int[] initial = new int[n];
            long[] brute = new long[n];

            for (int i = 0; i < n; i++) {
                initial[i] = random.nextInt(201) - 100;
                brute[i] = initial[i];
            }

            BlockSum ds = new BlockSum(initial);
            for (int op = 0; op < 140; op++) {
                int type = random.nextInt(3);
                if (type == 0 && n > 0) {
                    int index = random.nextInt(n);
                    long value = random.nextInt(301) - 150;
                    ds.pointSet(index, value);
                    brute[index] = value;
                } else if (type == 1 && n > 0) {
                    int index = random.nextInt(n);
                    long delta = random.nextInt(301) - 150;
                    ds.pointAdd(index, delta);
                    brute[index] += delta;
                } else {
                    int left = random.nextInt(n + 1);
                    int right = left + random.nextInt(n - left + 1);
                    long actual = ds.rangeSum(left, right);
                    long expected = bruteSum(brute, left, right);
                    if (actual != expected)
                        throw new AssertionError(
                                "Point model mismatch at "
                                + test + ":" + op);
                }
            }
        }
        System.out.println("pointRandom=PASS (550 cases)");
    }

    static void randomLazyTests(Random random) {
        for (int test = 0; test < 550; test++) {
            int n = random.nextInt(101);
            int[] initial = new int[n];
            long[] brute = new long[n];

            for (int i = 0; i < n; i++) {
                initial[i] = random.nextInt(201) - 100;
                brute[i] = initial[i];
            }

            LazyRangeAddSum ds = new LazyRangeAddSum(initial);
            for (int op = 0; op < 140; op++) {
                int type = random.nextInt(3);
                if (type == 0) {
                    int left = random.nextInt(n + 1);
                    int right = left + random.nextInt(n - left + 1);
                    long delta = random.nextInt(201) - 100;
                    ds.rangeAdd(left, right, delta);
                    for (int i = left; i < right; i++)
                        brute[i] += delta;
                } else if (type == 1 && n > 0) {
                    int index = random.nextInt(n);
                    if (ds.valueAt(index) != brute[index])
                        throw new AssertionError(
                                "Lazy point mismatch at "
                                + test + ":" + op);
                } else {
                    int left = random.nextInt(n + 1);
                    int right = left + random.nextInt(n - left + 1);
                    if (ds.rangeSum(left, right)
                            != bruteSum(brute, left, right))
                        throw new AssertionError(
                                "Lazy range mismatch at "
                                + test + ":" + op);
                }
            }
        }
        System.out.println("lazyRandom=PASS (550 cases)");
    }

    static void randomMoTests(Random random) {
        for (int test = 0; test < 420; test++) {
            int n = random.nextInt(81);
            int[] input = new int[n];

            for (int i = 0; i < n; i++) {
                int kind = random.nextInt(31);
                if (kind == 0)
                    input[i] = Integer.MIN_VALUE;
                else if (kind == 1)
                    input[i] = Integer.MAX_VALUE;
                else
                    input[i] = random.nextInt(31) - 15;
            }

            int q = random.nextInt(101);
            int[][] ranges = new int[q][2];
            for (int id = 0; id < q; id++) {
                int left = random.nextInt(n + 1);
                int right = left + random.nextInt(n - left + 1);
                ranges[id][0] = left;
                ranges[id][1] = right;
            }

            int[] actual = moDistinct(input, ranges);
            for (int id = 0; id < q; id++) {
                int expected = bruteDistinct(
                        input, ranges[id][0], ranges[id][1]);
                if (actual[id] != expected)
                    throw new AssertionError(
                            "Mo mismatch at " + test + ":" + id);
            }
        }
        System.out.println("moRandom=PASS (420 cases)");
    }

    public static void main(String[] args) {
        int[] a = {5, 1, 5, 2, 3, 2, 4, 5, 1, 3};
        BlockSum point = new BlockSum(a);
        System.out.println("array=" + Arrays.toString(a));
        System.out.println("blockSize=" + point.size
                + " blockCount=" + point.blockCount());
        System.out.println("point initial total="
                + point.rangeSum(0, 10)
                + " middle=" + point.rangeSum(2, 8)
                + " empty=" + point.rangeSum(5, 5));

        point.pointSet(3, 9);
        point.pointAdd(9, -5);
        System.out.println("point after total="
                + point.rangeSum(0, 10)
                + " middle=" + point.rangeSum(2, 8)
                + " local=" + point.rangeSum(3, 6)
                + " index9=" + point.value[9]);

        LazyRangeAddSum lazy = new LazyRangeAddSum(a);
        System.out.println("lazy initial total="
                + lazy.rangeSum(0, 10));
        lazy.rangeAdd(2, 9, 4);
        System.out.println("lazy after first total="
                + lazy.rangeSum(0, 10)
                + " sub[1,6)=" + lazy.rangeSum(1, 6)
                + " value[2]=" + lazy.valueAt(2));
        lazy.rangeAdd(0, 3, -2);
        System.out.println("lazy after second total="
                + lazy.rangeSum(0, 10)
                + " head[0,3)=" + lazy.rangeSum(0, 3)
                + " tail[5,10)=" + lazy.rangeSum(5, 10)
                + " value[2]=" + lazy.valueAt(2));

        int[][] queries = {
            {0, 10}, {0, 3}, {2, 7},
            {4, 9}, {5, 5}, {7, 10}
        };
        System.out.println("mo distinct="
                + Arrays.toString(moDistinct(a, queries)));

        BlockSum emptyPoint = new BlockSum(new int[0]);
        LazyRangeAddSum emptyLazy =
                new LazyRangeAddSum(new int[0]);
        System.out.println("empty sum="
                + emptyPoint.rangeSum(0, 0)
                + " lazy=" + emptyLazy.rangeSum(0, 0)
                + " mo=" + Arrays.toString(
                    moDistinct(new int[0],
                        new int[][]{{0, 0}})));

        try {
            lazy.rangeAdd(7, 5, 1);
            throw new AssertionError("Expected invalid range");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidRange=rejected");
        }
        try {
            point.pointSet(10, 1);
            throw new AssertionError("Expected invalid point");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidPoint=rejected");
        }
        try {
            moDistinct(a, new int[][]{{-1, 2}});
            throw new AssertionError("Expected invalid Mo query");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidMoQuery=rejected");
        }

        Random random = new Random(5042026L);
        randomPointTests(random);
        randomLazyTests(random);
        randomMoTests(random);
    }
}
~~~

### Compile and run

~~~bash
javac -encoding UTF-8 SqrtDecompositionDemo.java
java SqrtDecompositionDemo
~~~

### Expected output

~~~text
array=[5, 1, 5, 2, 3, 2, 4, 5, 1, 3]
blockSize=3 blockCount=4
point initial total=31 middle=21 empty=0
point after total=33 middle=28 local=14 index9=-2
lazy initial total=31
lazy after first total=59 sub[1,6)=29 value[2]=9
lazy after second total=53 head[0,3)=9 tail[5,10)=31 value[2]=7
mo distinct=[5, 2, 4, 5, 0, 3]
empty sum=0 lazy=0 mo=[0]
invalidRange=rejected
invalidPoint=rejected
invalidMoQuery=rejected
pointRandom=PASS (550 cases)
lazyRandom=PASS (550 cases)
moRandom=PASS (420 cases)
~~~

### Reading the output

**`blockSize=3, blockCount=4`:** \(\lfloor\sqrt{10}\rfloor=3\), forming four blocks of lengths `[3,3,3,1]`.

**`point initial`:** full array sum is 31, `[2,8)` sum is 21, empty `[5,5)` has sum 0.

**`point after`:** sets index 3 from 2 to 9 (+7), then adds −5 at index 9 (3→−2). Final sum is \(31+7−5=33\). `[2,8)` changes to 28 since it contains index 3 but not index 9. `[3,6)` is `9+3+2=14`.

**`lazy after first`:** `[2,9)` has 7 elements increased by 4, sum \(31+28=59\); `[1,6)` has four elements increased, rising from 13 to 29. Value `a[2]` rises from 5 to 9.

**`lazy after second`:** the first three elements drop by 2, new sum \(59−6=53\). `[0,3)` is 9, `[5,10)` is 31, `a[2]` becomes 7.

**`mo distinct`:** six results in original query order are 5, 2, 4, 5, 0, 3. Even though Mo's altered execution order, returned order stays unchanged.

**`empty`:** all three structures handle empty arrays and `[0,0)` cleanly without dividing by zero.

**`invalidRange`/`invalidPoint`/`invalidMoQuery`:** out-of-bounds indices or `l>r` are rejected without returning sums from invalid memory.

**PASS lines:** algorithms are verified against direct-scan oracles on many random arrays/queries, including negatives, duplicates, boundary indices, empty ranges, and `Integer.MIN_VALUE`/`Integer.MAX_VALUE` in Mo's. This verifies implementation; general correctness still rests on the invariants presented earlier.

## 14. Indexing and trailing-block pitfalls

### 14.1. Block assignment via integer division

Index `i` from `0..n−1` belongs to block `i/B`. Dividing by `B=0` crashes; always keep `B≥1`. If `n=0`, there are no elements to partition, yet empty queries may still arrive.

### 14.2. Incomplete last block

For `n=10, B=3`, the last block holds only index 9. The end formula must be:

`min(n, (b+1)*B)`.

If you increment the last block by `delta` yet add `delta*B` to `total`, you count **two nonexistent elements**.

### 14.3. Confusing closed and half-open ranges

A problem asking for the sum from `l` to `r` **inclusive of `r`** must convert to `[l,r+1)`. For `l=r`, a closed range has one element; half-open `[l,l)` is **empty**. Keep conventions uniform end-to-end, including in test oracles.

### 14.4. Failing to update block info on updates

If `pointSet` mutates `value[i]` without updating `blockSum[i/B]`, a query spanning that full block returns stale sums.

### 14.5. Double-counting lazy

When range-adding a full block, **update only `lazy` and `total`**, never adding `delta` to all `base[i]` and also adding `delta` to `lazy` without compensating logic. On partial boundary queries, read `base+lazy`. On full blocks, read `total` only, without adding `lazy` again.

### 14.6. Modifying data during static Mo's

Static Mo's relies on every query seeing **the exact same array**. If an update lies between query 1 and query 2, and query 2 sorts before query 1, answers are computed on the wrong array version. Use an online structure, split phases, or study Mo's with modifications.

## 15. Pros and cons of the variants

**Plain block decomposition** is very easy to implement, especially when O(1) point updates matter and O(√n) range queries fit time limits. Yet for range sums, a **Fenwick tree** typically achieves \(O(\log n)\) for both point update and range sum, making it faster when `n` is large.

**Lazy block decomposition** for range add and range sum has easy-to-verify invariants; with large query/update counts, a **lazy segment tree** typically provides \(O(\log n)\) per operation. If only range add + point query is needed, a difference array works offline after all updates, or a Fenwick tree as appropriate.

**Mo's algorithm** is useful when:
- The array does not update across the query batch.
- There are very many range queries.
- Boundary element add/remove operations are cheap.
- Results cannot easily merge from independent blocks.
- Answers can wait until all queries are known.

It incurs query sorting and coordinate compression overhead, and pointer moves can be sizable. For small `q`, direct scanning or a specialized algorithm is simpler and faster.

### Choosing B in Mo's

Setting `B≈√n` is an intuitive starting point with standard bounds. If `q` differs greatly from `n`, balancing \(qB+n^2/B\) suggests varying B with `n` and `q`, while still factoring in sort cost, `ADD`/`REMOVE` cost, and real cache behavior. Optimizations like **Hilbert order** are also used in practice to cut pointer moves, though they require exact implementation and independent verification.

## 16. Independent testing and cross-verification

A self-testing setup for block algorithms should build a **simple, slow, clear oracle** for small inputs.

### Range sum oracle

Keep a `brute` array. On every `pointSet`, `pointAdd`, or `rangeAdd`, update the exact range directly. On query `[l,r)`, compute:

\[
\operatorname{expected}=\sum_{i=l}^{r-1}\operatorname{brute}[i].
\]

Compare with `BlockSum.rangeSum` or `LazyRangeAddSum.rangeSum`. Do not merely compare two block implementations against each other, as both could share an indexing bug.

### Distinct oracle

Use `HashSet<Integer>`. For query `[l,r)`, insert every `a[i]` into the Set and take `size()`. This is O(r−l) per query yet captures the exact meaning of distinct count without relying on Mo's sorting.

### Test suites embedded in code

| Group | Datasets | Coverage |
| --- | ---: | --- |
| Point set/add + range sum | 550 | Arrays length `0..100`; 140 ops/case, `long[]` oracle |
| Range add + range sum/point get | 550 | Arrays length `0..100`; 140 ops/case, overlapping updates and negative deltas |
| Mo distinct | 420 | Arrays length `0..80`; `0..100` queries/case, duplicates and extreme `int`s |

Verify **empty array**, **empty range**, **`l=r=n`**, **indices 0 and `n−1`**, trailing blocks shorter than B, negatives, overlapping updates, extreme values, and duplicate queries. Add large stress tests to measure speed; small-input oracle tests do not automatically prove you won't TLE when `n` reaches millions.

**Distinction:** passing 1,520 test datasets is not a proof for **all inputs**. General correctness comes from the invariants of `blockSum`/`lazy`/`frequency` and disjoint segment coverage arguments.

## 17. Performance analysis and optimization

### Initialization cost

`BlockSum` and `LazyRangeAddSum` preprocess in O(n). Mo's requires O(n log n) coordinate compression, O(q log q) query sorting, and pointer movement bounded by \(O((n+q)\sqrt n)\). When running multiple query batches on the same array, consider reusing the compressed array.

### Memory cost

- `BlockSum`: `value` O(n), `blockTotal` O(n/B).
- `LazyRangeAddSum`: `base` O(n), `lazy` and `total` O(n/B).
- `moDistinct`: `compressed` and `sorted` O(n), `Query[]` and `answer` O(q), `freq` O(u).

On massive inputs, keeping multiple array copies simultaneously can be costly. In production, allocate only needed structures.

### Overflow and value ranges

Sums use `long`, though summing beyond 64 bits can still overflow. When absolute safety is required, add overflow checks with `Math.addExact`/`Math.multiplyExact` or use `BigInteger` trading off speed. The demo code assumes sums fit within `long`.

Array values in Mo's are compressed into ranks, so even `Integer.MIN_VALUE` never becomes a negative array index. Only pass ranks into `freq`, never raw input values.

### When should you avoid block decomposition?

- Complex combinations of updates/queries make block summaries hard to maintain.
- Immediate answers are needed and queries fit O(log n) Fenwick/segment trees.
- Only a few queries exist, where direct scan is fast enough and simpler.
- Data updates continuously while attempting to use static Mo's.
- `ADD`/`REMOVE` in Mo's is too expensive or lacks a valid `REMOVE` inverse.

## 18. Common mistakes

1. Choosing `B=0` when `n=0` and hitting division by zero.
2. Reading past `n` by assuming the trailing block always has B elements.
3. Mixing `[l,r]` in one place with `[l,r)` in another.
4. Adding boundary elements twice after already adding the full block.
5. Dropping the final element due to a wrong loop condition.
6. Forgetting to update `blockSum` on `pointSet`/`pointAdd`.
7. Adding `delta` to `blockTotal` without multiplying by length during full-block updates.
8. Multiplying `delta` by B instead of the trailing block's actual length.
9. Incrementing a block's `lazy` when only part of the block is updated.
10. Forgetting to add `lazy` when querying boundary elements.
11. Adding `lazy` onto `total` which already includes `lazy`, double-counting.
12. Mixing the `base+lazy` model with a lazy-push model inconsistently.
13. Assuming block results merge cleanly for every function, including distinct count.
14. Summing per-block distinct counts as the range's distinct count.
15. Picking `B=1` or `B=n` without understanding `O(B+n/B)`.
16. Running Mo's online one query at a time while expecting offline bounds.
17. Sorting queries with Mo's without storing original `id` to restore order.
18. Sorting by `l/B` with `B=0` when `n=0`.
19. Confusing R as **exclusive** in `[L,R)`.
20. Incrementing `distinct` on `ADD` even when `freq` is already `>0`.
21. Decrementing `distinct` on `REMOVE` when `freq` stays `>0`.
22. Removing an element not inside the window, making frequencies negative silently.
23. Returning answers in sorted order instead of restoring `id`.
24. Skipping coordinate compression on negative/large values and indexing `freq` directly.
25. Writing comparators as `x−y`, causing integer overflow.
26. Reordering queries across updates, reading the wrong array version.
27. Confusing pointer step count with query count `q`, ignoring `R` scans.
28. Calling Mo's `O(√n)` **per query** while omitting total and preprocessing costs.
29. Assuming every Mo's problem has an easy `REMOVE`.
30. Skipping tests on empty intervals `[n,n)` and `[0,0)`.
31. Skipping tests on `n=1`, `B=1`, and whole-array ranges.
32. Using `int` for large sums, overflowing even when elements are `int`.
33. Testing two identical-logic implementations without a brute-force oracle.
34. Seeing 500 tests pass and treating that as a proof for all cases.
35. Using a heavier data structure than needed when `q` is tiny.
36. Ignoring memory cost of coordinate compression and query sorting on large data.

## 19. Exercises with answers

**Ex 1.** With `n=10, B=3`, how many blocks exist? **Answer:** \(\lceil10/3\rceil=4\).

**Ex 2.** Which indices are in the last block of Ex 1? **Answer:** index 9, length 1.

**Ex 3.** Which block contains `i=7` when `B=3`? **Answer:** \(\lfloor7/3\rfloor=2\).

**Ex 4.** What is the end formula for block `b`? **Answer:** `min(n,(b+1)*B)`.

**Ex 5.** Why `B≈√n`? **Answer:** balances O(B) boundaries and O(n/B) full blocks.

**Ex 6.** Length of `[l,r)`? **Answer:** `r−l`.

**Ex 7.** Sum of `[4,4)`? **Answer:** 0.

**Ex 8.** Convert closed `[2,5]` to half-open? **Answer:** `[2,6)`.

**Ex 9.** What is the `BlockSum` invariant? **Answer:** `blockTotal[b]` equals the sum of all `value[i]` in block `b`.

**Ex 10.** `pointSet` raises `p` from `x` to `y`; how does `blockTotal` update? **Answer:** add `y−x` to `blockTotal[p/B]`.

**Ex 11.** `BlockSum.pointSet` complexity? **Answer:** O(1).

**Ex 12.** `BlockSum.rangeSum` complexity with `B≈√n`? **Answer:** O(√n).

**Ex 13.** For `[5,1,5,2,3,2,4,5,1,3]`, full sum? **Answer:** 31.

**Ex 14.** Sum of `[2,8)` on that array? **Answer:** 21.

**Ex 15.** Setting `a[3]=9` from `a[3]=2`, how much does the total increase? **Answer:** 7.

**Ex 16.** After Ex 15, adding −5 to `a[9]`, final sum? **Answer:** `31+7−5=33`.

**Ex 17.** Which three state arrays does `LazyRangeAddSum` store? **Answer:** `base[i]`, `lazy[b]`, `blockTotal[b]`.

**Ex 18.** Actual value at `i` when using lazy? **Answer:** `base[i]+lazy[i/B]`.

**Ex 19.** Adding `+delta` to a full block of length `len` increases `total` by how much? **Answer:** `len×delta`.

**Ex 20.** Should a partial-block update increment the block's `lazy`? **Answer:** no; increment `base` of each boundary element instead.

**Ex 21.** Why must boundary queries read `base+lazy`? **Answer:** `base` does not reflect full-block updates not yet pushed to individual elements.

**Ex 22.** Adding 4 on `[2,9)` for `n=10`, how much does total increase? **Answer:** `7×4=28`.

**Ex 23.** Total after that update? **Answer:** 59.

**Ex 24.** Next, subtracting 2 on `[0,3)`, new total? **Answer:** 53.

**Ex 25.** After both updates above, what is `a[2]`? **Answer:** 7.

**Ex 26.** Can distinct counts be summed across blocks? **Answer:** no; values repeated across blocks would be counted multiple times.

**Ex 27.** Why is Mo's an offline algorithm? **Answer:** requires knowing the query list up front to reorder execution.

**Ex 28.** Should Mo's return answers in sorted order? **Answer:** no; store original `id` and return in input order.

**Ex 29.** Adding value `x` with `freq[x]=0` changes `distinct` how? **Answer:** `distinct` increases by 1.

**Ex 30.** Adding `x` with `freq[x]=3` increases `distinct`? **Answer:** no, only `freq` rises to 4.

**Ex 31.** Removing `x` when `freq[x]` drops `1→0`? **Answer:** `distinct` decreases by 1.

**Ex 32.** Removing `x` when `freq[x]` drops `3→2`? **Answer:** `distinct` stays unchanged.

**Ex 33.** Distinct count of `[5,1,5]`? **Answer:** 2.

**Ex 34.** On `[5,1,5,2,3,2,4,5,1,3]`, distinct `[2,7)`? **Answer:** 4 (`5,2,3,4`).

**Ex 35.** Does coordinate compression alter equality between values? **Answer:** no; equal values receive identical ranks.

**Ex 36.** Why use `Integer.compare` instead of `x−y` in comparators? **Answer:** subtracting two large `int`s can overflow.

**Ex 37.** With O(1) `ADD`/`REMOVE`, total Mo's pointer-move complexity for `B≈√n`? **Answer:** `O((n+q)√n)`.

**Ex 38.** What other overheads does Mo's have? **Answer:** sorting queries O(q log q) and coordinate compression O(n log n).

**Ex 39.** If updates interleave with queries, can plain static Mo's be used? **Answer:** no; queries would no longer read the same array version.

**Ex 40.** When `q` is tiny, what should you consider? **Answer:** direct scan can be cheaper than building blocks, sorting, and compressing.

**Ex 41.** With `n=0`, what is the only valid range? **Answer:** `[0,0)`, with both sum and distinct equal to 0.

**Ex 42.** When testing `BlockSum`, what oracle should be used? **Answer:** a `brute` array updated directly and a loop summing elements per query.

**Ex 43.** When testing Mo's distinct, what oracle should be used? **Answer:** a `HashSet` of elements in the range.

**Ex 44.** If value sums exceed `long`, what is the solution? **Answer:** overflow checks or `BigInteger` matching constraints.

## 20. Checklist

1. Does the problem use closed or half-open ranges?
2. Is `[l,r)` used consistently in code, examples, and oracles?
3. Is `B` always `≥1`, even when `n=0`?
4. Are `K=ceil(n/B)` and an incomplete trailing block handled accurately?
5. Is block `end` clipped at `n`?
6. Does block summary merging match the query type?
7. Do point updates update block totals properly?
8. Does full-block range add increment `total` by `delta × true length`?
9. Does boundary range add avoid changing the block's `lazy`?
10. Do boundary queries add both `base` and `lazy`?
11. Do full-block queries use `total` (which already includes `lazy`) without double-counting?
12. Are `l<0`, `r>n`, `l>r`, and out-of-bounds indices rejected?
13. Have `n=0`, `n=1`, `B=1`, `r=n`, `l=r` been tested?
14. For Mo's, do all queries apply to **the same static array**?
15. Does Mo's preserve original `id` before sorting?
16. Does Mo's keep `[L,R)` consistent across `ADD`/`REMOVE`?
17. Does `freq` decrement `distinct` accurately when counts hit 0?
18. Are values coordinate-compressed if `a[i]` can be negative or huge?
19. Do comparators avoid subtraction overflow?
20. Are initialization, query, update, and memory costs distinguished?
21. Are outputs compared against independent oracles on many small inputs?
22. Have extreme `int`s, duplicates, negatives, and overlapping updates been tested?
23. Were Fenwick/segment trees considered if O(log n) guarantees are needed?
24. Did you avoid mistaking empirical test passes for an invariant proof?

**Takeaway:** square-root decomposition splits n elements into blocks of length roughly \(\sqrt n\), combining **direct boundary scans** with **block summaries** to achieve O(√n) for many range queries/updates. Block lazy tags must maintain `actual=base+lazy` and `total=sum(actual)`. **Mo's algorithm** leverages the same blocking idea **to reorder offline queries**, maintaining a sliding window via `ADD`/`REMOVE` in roughly \(O((n+q)\sqrt n)\) moves for `B≈√n`. Correctness depends on **invariants, indexing, and the online/offline model**, not solely on picking B near \(\sqrt n\).
