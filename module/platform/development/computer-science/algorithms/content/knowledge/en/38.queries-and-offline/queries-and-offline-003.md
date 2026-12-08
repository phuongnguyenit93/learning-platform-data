# Point Update, Range Update, and Aggregate Queries

## Learning Objectives

In **Queries and Offline**, we frequently encounter a sequence of numbers with many interleaved operations: modifying a single element, modifying all elements in a range, and querying sums or extrema over a range. When both the number of elements and the number of queries are large, rescanning the entire range after every operation can exceed time limits.

This lesson explains how to choose among **prefix sums**, **difference arrays**, **Fenwick trees**, and **segment trees with lazy propagation** for each update–query combination. The core focus is distinguishing two kinds of range updates:

- **Range add:** increase every element on `[l,r]` by d.
- **Range assign:** replace every element on `[l,r]` with v.

These two operations **do not commute**; designing lazy tags in the wrong order breaks sum, min, and max alike.

By the end of this lesson, you will be able to:

1. Standardize 0-based indexing and closed intervals `[l,r]`, avoiding off-by-one errors.
2. Choose structures for **point add / point set**, **range add / range assign**, and **range sum / min / max**.
3. Recognize when **offline** processing allows using difference arrays and prefix sums instead of trees.
4. Prove the dual-Fenwick formula for **range add + range sum**.
5. Implement a lazy segment tree supporting **both range add and range assign** with sum/min/max queries in O(log n).
6. Understand the significance of an associative merge (*monoid*) and the limitations of each aggregate.
7. Read, run, and verify a self-contained **Java 17+** program with reliable stdout.
8. Write brute-force array oracle tests, randomized checks, edge cases, and identify common mistakes.

---

## 1. Problem statement and notation conventions

Given sequence:

\[
a=[2,1,3,4,5].
\]

There are n elements, indexed `0..n−1`.

Throughout this lesson:

\[
\boxed{0\le l\le r<n}
\]

and **[l,r] denotes a closed interval including both endpoints**.

| Operation name | Meaning |
| --- | --- |
| `pointAdd(i,d)` | `a[i]\gets a[i]+d` |
| `pointSet(i,v)` | `a[i]\gets v` |
| `rangeAdd(l,r,d)` | `a[i]\gets a[i]+d` for all i∈[l,r] |
| `rangeAssign(l,r,v)` | `a[i]\gets v` for all i∈[l,r] |
| `rangeSum(l,r)` | `\sum_{i=l}^{r}a[i]` |
| `rangeMin(l,r)` | `\min_{i=l}^{r}a[i]` |
| `rangeMax(l,r)` | `\max_{i=l}^{r}a[i]` |

**Point add differs from point set:** e.g., if `a[2]=3`, `pointAdd(2,5)` yields 8, whereas `pointSet(2,5)` yields 5.

**Range add differs from range assign:** when a range holds `[1,3,4]`, adding 7 yields `[8,10,11]`, whereas assigning 7 yields `[7,7,7]`.

### 1.1. Aggregate queries

An "aggregate query" means combining a range into one result via a defined operation, such as:

- Sum.
- Minimum, maximum.
- GCD, XOR, AND/OR.
- Count or frequency under certain conditions.
- Matrix product or string concatenation in specialized problems.

Each merge operation has its own rules. A BIT storing **sums** does not automatically answer **min** quickly, and a lazy tag for range addition over sum/min/max does not automatically apply to XOR or GCD.

### 1.2. Static, online, and offline

**Static:** the array does not change after preprocessing; all subsequent operations are queries only.

**Online:** updates and queries can interleave, and each query must return the right answer for the state at query time.

**Offline:** all operations can be read up front or answers deferred and processed in a suitable order, provided each query's point-in-time meaning is preserved.

Example:

```text
sum(0,4)         -> 15
add(1,3,+2)
sum(0,4)         -> 21
```

Moving the update to the front and answering 21 for both queries is **wrong**, even though the full input was known up front. Offline processing does not mean ignoring semantic ordering.

---

## 2. Direct array: simple but potentially slow

With a `long[] a`, we have:

```text
pointAdd(i,d):         a[i] += d            O(1)
pointSet(i,v):         a[i] = v             O(1)

rangeAdd(l,r,d):       for i=l..r           O(n) worst case
rangeAssign(l,r,v):    for i=l..r           O(n) worst case

rangeSum(l,r):         for i=l..r           O(n) worst case
rangeMin(l,r):         for i=l..r           O(n) worst case
rangeMax(l,r):         for i=l..r           O(n) worst case
```

If `n=q=100000`, a sequence of q whole-array queries can require nearly:

\[
10^5\cdot10^5=10^{10}
\]

element reads or updates.

However, a direct array has a huge advantage: **serving as a reference oracle in testing**. On small arrays, it is easy to read and has fewer corner cases than a lazy segment tree. Do not omit this simple approach from your test suite.

---

## 3. Prefix sum: O(1) static range sum

Define prefix array `pref` of length `n+1`:

\[
\boxed{
pref[0]=0,\qquad pref[i+1]=pref[i]+a[i].
}
\]

Hence:

\[
\boxed{sum(l,r)=pref[r+1]-pref[l].}
\]

### 3.1. Example

```text
a     = [2,1,3,4,5]
pref  = [0,2,3,6,10,15]
```

Sum of range `[1,3]`:

\[
a[1]+a[2]+a[3]=1+3+4=8,
\]

\[
pref[4]-pref[1]=10-2=\boxed{8}.
\]

Since `pref[r+1]` sums `0..r` and `pref[l]` sums `0..l−1`, their difference leaves exactly `l..r`.

### 3.2. Complexity

- Build prefix: O(n).
- Memory: O(n).
- Each sum query: O(1).
- When `a[i]` is updated, every prefix from `pref[i+1]` to `pref[n]` may change: O(n) if maintained naively.

**Mistake:** Using a prebuilt prefix and continuing to query sums as if data hadn't changed after updates. Static prefixes **do not auto-synchronize** with updates.

### 3.3. Prefix for sums, not for every aggregate

Subtracting two prefix sums relies on the inverse of addition (subtraction). For `min`, there is no general formula:

```text
min(l,r) = minPrefix(r) - minPrefix(l-1)
```

That formula **does not exist** in the usual sense. If there are many static min queries, a sparse table may be more suitable.

---

## 4. Difference array: O(1) range add when all updates are known up front

Define differences:

\[
d[0]=a[0],\qquad d[i]=a[i]-a[i-1]\quad(i>0).
\]

Reconstruction:

\[
\boxed{a[i]=\sum_{j=0}^{i}d[j].}
\]

To add v to all of `[l,r]`:

\[
\boxed{d[l]\mathrel{+}=v}
\]

and if `r+1<n`:

\[
\boxed{d[r+1]\mathrel{-}=v.}
\]

### 4.1. Proof

At position l, the prefix sum of `d` starts increasing by v. From l through r, it retains that +v offset. At `r+1`, we subtract v so elements after r are no longer increased. If `r=n−1`, there are no trailing elements, so we do not write `d[n]`.

### 4.2. Example

```text
initial a = [2,1,3,4,5]
initial d = [2,-1,2,1,1]

rangeAdd(1,3,+2)
    d[1] += 2
    d[4] -= 2

d after update = [2,1,2,1,-1]
reconstructed a = [2,3,5,6,5]
```

### 4.3. When to use

If there are q **range adds** and only the final array is needed, a difference array takes O(1) per update and O(n) to reconstruct, totaling:

\[
\boxed{O(n+q).}
\]

If sum queries appear after each update at different points in time, simply having `d` does **not** give O(1) answers; query state must be maintained with a Fenwick/segment tree or another offline approach.

**Range assign is not range add:** `rangeAssign` overwrites previous values, so the two-point difference array trick does not directly solve online range assignment.

---

## 5. Fenwick tree (Binary Indexed Tree) for point updates

A Fenwick tree or **BIT** manages prefix sums using ranges whose sizes are determined by the lowest set bit.

In **1-based** representation, define:

\[
\boxed{lowbit(i)=i\mathbin{\&}(-i).}
\]

Node `BIT[i]` stores the sum:

\[
\boxed{
BIT[i]=\sum_{j=i-lowbit(i)+1}^{i}a[j].
}
\]

### 5.1. Computing prefix

```text
prefix(i):
    s = 0
    while i > 0:
        s += BIT[i]
        i -= i & -i
    return s
```

For example, `i=12` (binary `1100`) has `lowbit(12)=4`, so `BIT[12]` covers positions `9..12`; next `i=8` covers `1..8`. Together the two ranges cover `1..12` exactly.

### 5.2. Point add

```text
add(i, delta):
    while i <= n:
        BIT[i] += delta
        i += i & -i
```

Adding `lowbit` to i advances to the next BIT node whose range contains the original position i.

### 5.3. 0-based range sum

When the external API uses 0-based indexing and closed `[l,r]`, define:

\[
P(r)=a[0]+\cdots+a[r],\qquad P(-1)=0.
\]

Then:

\[
\boxed{sum(l,r)=P(r)-P(l-1).}
\]

One point add or prefix query takes O(log n), so range sum is also O(log n). One BIT needs O(n) memory. Building via n adds takes O(n log n); an O(n) linear build variant exists when the entire initial array is known.

### 5.4. Point set via delta

A BIT performs additions, not direct assignments. To set `a[i]=v`:

1. Fetch `old=a[i]` from an auxiliary array or query `[i,i]`.
2. Compute `delta=v-old`.
3. Add `delta` at i.

If each BIT query/update takes O(log n), point set also takes O(log n).

---

## 6. Three easily confused Fenwick configurations

| Data stored in BIT | Fast update | Fast query |
| --- | --- | --- |
| BIT over `a` | Point add | Range sum |
| BIT over `d` (differences) | Range add | Point value |
| **Two BITs** over `d` and `j·d` | **Range add** | **Range sum** |

In the second configuration, a range add maps to two updates on `d`, while a point value is a prefix of `d`. However, to answer **range sum** directly, we must extend to **two BITs**.

### 6.1. Deriving two BITs by swapping summation order

Using a 0-based base array and differences:

\[
a[i]=\sum_{j=0}^{i}d[j].
\]

Let `S(t)` be the sum of the **first t elements**, from `a[0]` through `a[t−1]`:

\[
S(t)=\sum_{i=0}^{t-1}a[i]
=\sum_{i=0}^{t-1}\sum_{j=0}^{i}d[j].
\]

Swapping sums:

\[
S(t)=\sum_{j=0}^{t-1}(t-j)d[j].
\]

Expanding:

\[
\boxed{
S(t)=t\sum_{j=0}^{t-1}d[j]
-\sum_{j=0}^{t-1}j\,d[j].
}
\]

Maintain:

- **B1** storing `d[j]`.
- **B2** storing `j·d[j]`.

When querying:

\[
\boxed{S(t)=t\cdot B1.prefix(t)-B2.prefix(t),}
\]

where `prefix(t)` on a 1-based BIT returns the sum of positions `1..t`.

Range sum:

\[
\boxed{sum(l,r)=S(r+1)-S(l).}
\]

### 6.2. Range add `[l,r]` with two BITs

In the 0-based difference array:

\[
d[l]\mathrel{+}=v,
\]

\[
d[r+1]\mathrel{-}=v
\quad\text{if }r+1<n.
\]

Because BIT indices are 1-based:

| BIT position | B1 update | B2 update |
| --- | --- | --- |
| `l+1` | `+v` | `+l·v` |
| `r+2` if `r+1<n` | `−v` | `−(r+1)·v` |

**Off-by-one pitfall:** the canceling update is at **r+2** in the 1-based BIT, not `r+1`.

Each BIT update and prefix query takes O(log n), so range add and range sum are both O(log n), using O(n) memory.

### 6.3. Verification example

```text
[2,1,3,4,5]
rangeAdd(1,3,+2)
[2,3,5,6,5]
```

Sum `[0,4]`:

\[
2+3+5+6+5=\boxed{21}.
\]

The dual-BIT formula returns `S(5)=21`.

### 6.4. Limitations of two BITs

- **Does not directly support range min/max** via the summation formula.
- **Range assign** by calling point-set across a range of length L takes O(L log n); that is a valid way to **cross-check** on small tests, not an optimal structure for assigning whole ranges.
- If the problem requires range add, range assign, and sum/min/max together, a **lazy segment tree** is more suitable.

---

## 7. Segment tree for sum/min/max

A **segment tree** partitions a sequence into binary segments.

Each node p represents `[L,R]`; if `L<R` and `M=\lfloor(L+R)/2\rfloor`:

- Left child `[L,M]`.
- Right child `[M+1,R]`.

Each node stores:

\[
\boxed{(sum[p],min[p],max[p]).}
\]

At leaf i:

\[
sum=min=max=a[i].
\]

At a parent node, merge both children:

\[
\boxed{
\begin{aligned}
sum[p]&=sum[left]+sum[right],\\
min[p]&=\min(min[left],min[right]),\\
max[p]&=\max(max[left],max[right]).
\end{aligned}
}
\]

### 7.1. Range query

When querying `[l,r]`:

- Node completely inside query: return the summary stored at the node.
- Node partially overlaps: query children overlapping `[l,r]` and merge.
- Node outside query: do not descend.

A contiguous range query visits only O(log n) canonical nodes in balanced tree analysis; tree memory is O(n).

### 7.2. Point update

Updating one index i is updating range `[i,i]`. Only the path from root to leaf is traversed, modifying the leaf and recomputing ancestor nodes:

\[
\boxed{O(\log n).}
\]

### 7.3. Why do range updates need lazy propagation?

If updating `[l,r]` descends to every leaf, a range of length L requires O(L) leaf modifications. **Lazy propagation** updates a node's summary as soon as its segment is completely covered, recording a "pending update" to push down to children only when needed. Thus:

\[
\boxed{\text{rangeAdd/rangeAssign}=O(\log n)}
\]

in a balanced tree with proper lazy rules.

"Lazy" means deferring **propagating updates to children**; the current node's own summary **must be immediately accurate**.

---

## 8. Lazy tag for range addition

A node managing `[L,R]` has length:

\[
len=R-L+1.
\]

Adding d to every element of this range updates:

\[
\boxed{
sum\gets sum+d\cdot len,
}
\]

\[
\boxed{
min\gets min+d,\qquad max\gets max+d.
}
\]

Explanation: the sum increases by d exactly `len` times, while shifting every element by the same amount shifts both extrema by d.

### 8.1. Composing two additions

If `Add(3)` is pending and `Add(5)` arrives, the net effect is `Add(8)`. Hence:

\[
addTag\gets addTag+d.
\]

### 8.2. Push and pull

**push:** when a query/update must enter children, pass the parent's tag down to both children, updating the children's summaries and pending tags. Then clear the parent's tag.

**pull:** after modifying children, recompute the parent's `sum`/`min`/`max` via the merge formulas.

Forgetting to **push before descending on a partial overlap** or forgetting to **pull after updating children** are two classic bugs causing wrong answers.

---

## 9. Lazy tag for range assignment and operation order

Assigning v across a node of `len` elements:

\[
\boxed{sum\gets v\cdot len,\qquad min=max=v.}
\]

The assign tag can store:

```text
hasAssign = true
assignTag = v
addTag = 0
```

### 9.1. Why must assignment clear prior additions?

Execute:

```text
x = 5
add +3    => 8
assign 1  => 1
```

Upon assignment, **earlier** additions have no remaining effect. If `+3` were retained and later pushed to children, children could become 4 instead of 1.

Therefore `applyAssign` must **overwrite any old assign tag** and **clear `addTag`**.

### 9.2. Addition after assignment

Execute:

```text
assign 1
add +4
```

The result must be 5. If the node already has `hasAssign=true`, applying `Add(d)` must do:

\[
\boxed{assignTag\gets assignTag+d}.
\]

Do not forget to update the assign tag, because children will later receive that exact value.

### 9.3. Composition table

Read the operations in the table **from left to right in chronological order**:

| Earlier | Newly arriving | Final net effect |
| --- | --- | --- |
| Add(a) | Add(b) | Add(a+b) |
| Add(a) | Set(v) | Set(v) |
| Set(v) | Add(b) | Set(v+b) |
| Set(v) | Set(w) | Set(w) |

Key takeaway:

\[
\boxed{\text{Add then Set differs from Set then Add}.}
\]

Example:

- Add(+3), Set(1) → result 1.
- Set(1), Add(+3) → result 4.

### 9.4. Tag normalization rules in the Java code

`LazySegmentTree` below maintains:

- `hasAssign=true` ⇒ `assignTag` has already absorbed every addition occurring after the latest assignment at this node, and `addTag=0`.
- `hasAssign=false` ⇒ an `addTag` may be present.
- `push` propagates the assign tag first (if present), then the add tag (if present), and clears the parent's tags.

With this normalized invariant, a node never holds two separate active tags simultaneously. Using a separate `hasAssign` also handles `Set(0)` properly: an assigned value of 0 **does not mean "no tag"**.

---

## 10. Correctness proof of the lazy segment tree

### 10.1. Invariant

At every node p managing `[L,R]`:

1. `sum[p]` equals the logical sum of all current values in `[L,R]`.
2. `min[p]`, `max[p]` equal the logical extrema of the same range.
3. Lazy tags precisely represent the net effect already applied to the node but **not yet pushed down to its two children**.
4. Before either child is needed, `push` updates them to reflect pending updates from the parent.

### 10.2. Base case

At leaf `[i,i]`, `sum=min=max=a[i]` with no tags, so the invariant holds.

When building a parent from two valid children, the sum/min/max merges yield exact summaries for the union of the two segments.

### 10.3. Full-cover update

If an update covers the entire node, `applyAdd` or `applyAssign` updates the summaries accurately using `len`, and composes tags in chronological order. Children may remain stale, with the discrepancy captured in the tags.

### 10.4. Partial-overlap update

`push` first so children are synchronized; recursively update overlapping children; then `pull` to restore accurate parent summaries. Correctness follows by induction on tree height.

### 10.5. Query

Query `[l,r]` partitions into disjoint tree segments. At fully covered nodes, stored summaries are accurate; at partially overlapping nodes, we push before querying children. Associative merging yields the exact whole-range answer.

**The proof must account for overlapping add/set tags**, not just a single update on a fully covered segment.

---

## 11. Complete example with interleaved updates

Initial sequence:

```text
a = [2,1,3,4,5]
```

### Step 1 — Initial sum

\[
sum(0,4)=2+1+3+4+5=\boxed{15}.
\]

Min=1, max=5.

### Step 2 — Point add

```text
pointAdd(2,+5)
a = [2,1,8,4,5]
```

Sum:

\[
sum(1,3)=1+8+4=\boxed{13}.
\]

### Step 3 — Range add

```text
rangeAdd(1,3,+2)
a = [2,3,10,6,5]
```

Sum:

\[
sum(0,4)=2+3+10+6+5=\boxed{26}.
\]

Min=2, max=10.

### Step 4 — Range assign

```text
rangeAssign(0,2,7)
a = [7,7,7,6,5]
```

Sum:

\[
sum(0,4)=7+7+7+6+5=\boxed{32}.
\]

Min=5, max=7.

### Step 5 — Point set

```text
pointSet(4,-1)
a = [7,7,7,6,-1]
```

Sum on `[3,4]`:

\[
sum(3,4)=6-1=\boxed{5}.
\]

Range min = −1, range max = 6. Final total array sum = 26.

### 11.1. Why run two structures in parallel?

**Dual Fenwick trees** and the **lazy segment tree** both yield fast sums after point adds and range adds.

For `rangeAssign(0,2,7)`:

- Segment tree needs only one O(log n) update.
- To cross-check sums, the demo program performs **3 `pointSet` calls** on the Fenwick structure, not an O(log n) range assign.

They still match at **32** and end at the same total **26**. Min/max come from the segment tree because the dual Fenwick serves **sums** and does not store extrema.

---

## 12. Java 17+: dual Fenwick and lazy segment tree with assign/add

The standalone program contains:

1. `RangeFenwick` using two BITs for `rangeAdd`, `rangeSum`, `pointSet`.
2. `LazySegmentTree` using lazy tags for `rangeAdd`, `rangeAssign`, `pointAdd`, `pointSet`, and sum/min/max queries.
3. `Summary` record returning three statistics for a range.
4. Helper functions for prefix/difference arrays illustrating static/offline options.
5. Hand-worked Section 11 example and boundary cases.

**File:** `RangeQueryUpdateDemo.java`.

**Arithmetic contract:** data and deltas are assumed small enough that **all additions, subtractions, multiplications by length, and intermediate sums fit within `long`**. Java does not automatically throw on `long` `+` or `*` overflow; this code is an algorithm demo, not an arbitrary-precision library. If extreme values are expected, specify strict bounds or use `Math.addExact`/`Math.multiplyExact` or `BigInteger` with a consistent error-handling design.

### 12.1. Complete source code

```java
import java.util.Arrays;

public final class RangeQueryUpdateDemo {

    private static void checkRange(int n, int l, int r) {
        if (l < 0 || r < l || r >= n) {
            throw new IllegalArgumentException(
                    "Expected 0 <= l <= r < n");
        }
    }

    public record Summary(long sum, long min, long max) {
        static Summary merge(Summary a, Summary b) {
            return new Summary(
                    a.sum() + b.sum(),
                    Math.min(a.min(), b.min()),
                    Math.max(a.max(), b.max()));
        }
    }

    // Two Fenwick trees: range add and range sum.
    // External indexes are 0-based, ranges [l,r] inclusive.
    public static final class RangeFenwick {
        private final int n;
        private final long[] b1;
        private final long[] b2;

        public RangeFenwick(long[] initial) {
            if (initial == null || initial.length == 0) {
                throw new IllegalArgumentException(
                        "Need a nonempty array");
            }

            n = initial.length;
            b1 = new long[n + 1];
            b2 = new long[n + 1];

            for (int i = 0; i < n; i++) {
                rangeAdd(i, i, initial[i]);
            }
        }

        private void update(long[] bit, int index, long delta) {
            for (int i = index; i <= n; i += i & -i) {
                bit[i] += delta;
            }
        }

        private long query(long[] bit, int index) {
            long answer = 0;

            for (int i = index; i > 0; i -= i & -i) {
                answer += bit[i];
            }

            return answer;
        }

        public void rangeAdd(int l, int r, long delta) {
            checkRange(n, l, r);

            // Difference d[l] += delta.
            update(b1, l + 1, delta);
            update(b2, l + 1, delta * l);

            // Difference d[r+1] -= delta, if in bounds.
            if (r + 1 < n) {
                update(b1, r + 2, -delta);
                update(b2, r + 2, -delta * (r + 1L));
            }
        }

        // Sum a[0..r], with prefix(-1)=0.
        private long prefix(int r) {
            if (r < 0) {
                return 0L;
            }

            int t = r + 1;
            return t * query(b1, t) - query(b2, t);
        }

        public long rangeSum(int l, int r) {
            checkRange(n, l, r);
            return prefix(r) - prefix(l - 1);
        }

        public void pointSet(int index, long value) {
            checkRange(n, index, index);
            long current = rangeSum(index, index);
            rangeAdd(index, index, value - current);
        }
    }

    // Lazy segment tree: range add, range assign,
    // sum/min/max queries. All external indexes 0-based.
    public static final class LazySegmentTree {
        private final int n;
        private final long[] sum;
        private final long[] minimum;
        private final long[] maximum;
        private final long[] addTag;
        private final long[] assignTag;
        private final boolean[] hasAssign;

        public LazySegmentTree(long[] initial) {
            if (initial == null || initial.length == 0) {
                throw new IllegalArgumentException(
                        "Need a nonempty array");
            }

            n = initial.length;

            if (n > (Integer.MAX_VALUE - 5) / 4) {
                throw new IllegalArgumentException(
                        "Array too large for 4*n tree");
            }

            int capacity = 4 * n + 5;
            sum = new long[capacity];
            minimum = new long[capacity];
            maximum = new long[capacity];
            addTag = new long[capacity];
            assignTag = new long[capacity];
            hasAssign = new boolean[capacity];

            build(1, 0, n - 1, initial);
        }

        private void build(int p, int lo, int hi, long[] a) {
            if (lo == hi) {
                sum[p] = a[lo];
                minimum[p] = a[lo];
                maximum[p] = a[lo];
                return;
            }

            int mid = lo + (hi - lo) / 2;
            build(p * 2, lo, mid, a);
            build(p * 2 + 1, mid + 1, hi, a);
            pull(p);
        }

        private void pull(int p) {
            int left = p * 2;
            int right = left + 1;

            sum[p] = sum[left] + sum[right];
            minimum[p] = Math.min(
                    minimum[left], minimum[right]);
            maximum[p] = Math.max(
                    maximum[left], maximum[right]);
        }

        private void applyAssign(
                int p, int lo, int hi, long value) {

            long len = (long) hi - lo + 1L;

            sum[p] = value * len;
            minimum[p] = value;
            maximum[p] = value;

            hasAssign[p] = true;
            assignTag[p] = value;
            addTag[p] = 0L;
        }

        private void applyAdd(
                int p, int lo, int hi, long delta) {

            long len = (long) hi - lo + 1L;

            sum[p] += delta * len;
            minimum[p] += delta;
            maximum[p] += delta;

            // Compose the new update AFTER older updates.
            if (hasAssign[p]) {
                assignTag[p] += delta;
            } else {
                addTag[p] += delta;
            }
        }

        private void push(int p, int lo, int hi) {
            if (lo == hi) {
                return;
            }

            int mid = lo + (hi - lo) / 2;
            int left = p * 2;
            int right = left + 1;

            if (hasAssign[p]) {
                applyAssign(
                        left, lo, mid, assignTag[p]);
                applyAssign(
                        right, mid + 1, hi, assignTag[p]);
                hasAssign[p] = false;
            }

            if (addTag[p] != 0L) {
                applyAdd(
                        left, lo, mid, addTag[p]);
                applyAdd(
                        right, mid + 1, hi, addTag[p]);
                addTag[p] = 0L;
            }
        }

        private void modify(
                int p, int lo, int hi,
                int l, int r,
                boolean assigning, long value) {

            if (l <= lo && hi <= r) {
                if (assigning) {
                    applyAssign(p, lo, hi, value);
                } else {
                    applyAdd(p, lo, hi, value);
                }
                return;
            }

            push(p, lo, hi);

            int mid = lo + (hi - lo) / 2;

            if (l <= mid) {
                modify(
                        p * 2, lo, mid,
                        l, r, assigning, value);
            }

            if (r > mid) {
                modify(
                        p * 2 + 1, mid + 1, hi,
                        l, r, assigning, value);
            }

            pull(p);
        }

        public void rangeAdd(int l, int r, long delta) {
            checkRange(n, l, r);
            modify(1, 0, n - 1, l, r, false, delta);
        }

        public void rangeAssign(int l, int r, long value) {
            checkRange(n, l, r);
            modify(1, 0, n - 1, l, r, true, value);
        }

        public void pointAdd(int i, long delta) {
            rangeAdd(i, i, delta);
        }

        public void pointSet(int i, long value) {
            rangeAssign(i, i, value);
        }

        private Summary ask(
                int p, int lo, int hi, int l, int r) {

            if (l <= lo && hi <= r) {
                return new Summary(
                        sum[p], minimum[p], maximum[p]);
            }

            push(p, lo, hi);

            int mid = lo + (hi - lo) / 2;

            if (r <= mid) {
                return ask(p * 2, lo, mid, l, r);
            }

            if (l > mid) {
                return ask(
                        p * 2 + 1, mid + 1, hi, l, r);
            }

            Summary left = ask(
                    p * 2, lo, mid, l, r);
            Summary right = ask(
                    p * 2 + 1, mid + 1, hi, l, r);

            return Summary.merge(left, right);
        }

        public Summary query(int l, int r) {
            checkRange(n, l, r);
            return ask(1, 0, n - 1, l, r);
        }
    }

    private static long[] prefixSums(long[] a) {
        long[] prefix = new long[a.length + 1];

        for (int i = 0; i < a.length; i++) {
            prefix[i + 1] = prefix[i] + a[i];
        }

        return prefix;
    }

    private static long[] difference(long[] a) {
        long[] diff = new long[a.length];

        if (a.length > 0) {
            diff[0] = a[0];
        }

        for (int i = 1; i < a.length; i++) {
            diff[i] = a[i] - a[i - 1];
        }

        return diff;
    }

    public static void main(String[] args) {
        long[] original = {2, 1, 3, 4, 5};

        long[] prefix = prefixSums(original);
        long[] diff = difference(original);

        System.out.println(
                "Original: " + Arrays.toString(original));
        System.out.println(
                "Static prefix: " + Arrays.toString(prefix));
        System.out.println(
                "Static sum [1,3]: "
                        + (prefix[4] - prefix[1]));
        System.out.println(
                "Initial difference: " + Arrays.toString(diff));

        // Offline range add [1,3] += 2 in difference array.
        diff[1] += 2;
        diff[4] -= 2;

        long[] rebuilt = new long[diff.length];
        long running = 0;

        for (int i = 0; i < diff.length; i++) {
            running += diff[i];
            rebuilt[i] = running;
        }

        System.out.println(
                "After offline difference add: "
                        + Arrays.toString(rebuilt));

        // Fresh independent structures for online operations.
        RangeFenwick bit = new RangeFenwick(original);
        LazySegmentTree tree =
                new LazySegmentTree(original);

        System.out.println(
                "Initial sum [0,4]: "
                        + tree.query(0, 4).sum());
        System.out.println(
                "Initial BIT sum [0,4]: "
                        + bit.rangeSum(0, 4));

        // 1) Point add at index 2.
        bit.rangeAdd(2, 2, 5);
        tree.pointAdd(2, 5);

        System.out.println(
                "After point add, sum [1,3]: "
                        + tree.query(1, 3).sum());

        // 2) Range add at [1,3].
        bit.rangeAdd(1, 3, 2);
        tree.rangeAdd(1, 3, 2);

        Summary afterAdd = tree.query(0, 4);

        System.out.println(
                "After range add, total: "
                        + afterAdd.sum());
        System.out.println(
                "After range add, min/max: "
                        + afterAdd.min() + "/" + afterAdd.max());
        System.out.println(
                "BIT total after range add: "
                        + bit.rangeSum(0, 4));

        // 3) Range assignment. Segment tree: O(log n).
        tree.rangeAssign(0, 2, 7);

        // BIT has no efficient range assignment here.
        // Use three point sets ONLY for cross-checking.
        for (int i = 0; i <= 2; i++) {
            bit.pointSet(i, 7);
        }

        Summary afterAssign = tree.query(0, 4);

        System.out.println(
                "After range assign, total: "
                        + afterAssign.sum());
        System.out.println(
                "After range assign, min/max: "
                        + afterAssign.min() + "/"
                        + afterAssign.max());
        System.out.println(
                "BIT total after 3 point sets: "
                        + bit.rangeSum(0, 4));

        // 4) Point set at index 4.
        tree.pointSet(4, -1);
        bit.pointSet(4, -1);

        Summary tail = tree.query(3, 4);

        System.out.println(
                "After point set, sum [3,4]: "
                        + tail.sum());
        System.out.println(
                "After point set, min/max [3,4]: "
                        + tail.min() + "/" + tail.max());
        System.out.println(
                "Final tree sum: "
                        + tree.query(0, 4).sum());
        System.out.println(
                "Final BIT sum: "
                        + bit.rangeSum(0, 4));

        LazySegmentTree single =
                new LazySegmentTree(new long[] {8});

        single.rangeAdd(0, 0, -3);
        single.rangeAssign(0, 0, -2);

        System.out.println(
                "Single element after add/set: "
                        + single.query(0, 0).sum());

        boolean invalidRangeRejected = false;

        try {
            tree.query(-1, 3);
        } catch (IllegalArgumentException ex) {
            invalidRangeRejected = true;
        }

        System.out.println(
                "Invalid range rejected: "
                        + invalidRangeRejected);

        boolean emptyRejected = false;

        try {
            new LazySegmentTree(new long[0]);
        } catch (IllegalArgumentException ex) {
            emptyRejected = true;
        }

        System.out.println(
                "Empty array rejected: " + emptyRejected);
    }
}
```

### 12.2. Compile and run

With JDK 17+:

```bash
javac RangeQueryUpdateDemo.java
java RangeQueryUpdateDemo
```

**Expected stdout:**

```text
Original: [2, 1, 3, 4, 5]
Static prefix: [0, 2, 3, 6, 10, 15]
Static sum [1,3]: 8
Initial difference: [2, -1, 2, 1, 1]
After offline difference add: [2, 3, 5, 6, 5]
Initial sum [0,4]: 15
Initial BIT sum [0,4]: 15
After point add, sum [1,3]: 13
After range add, total: 26
After range add, min/max: 2/10
BIT total after range add: 26
After range assign, total: 32
After range assign, min/max: 5/7
BIT total after 3 point sets: 32
After point set, sum [3,4]: 5
After point set, min/max [3,4]: -1/6
Final tree sum: 26
Final BIT sum: 26
Single element after add/set: -2
Invalid range rejected: true
Empty array rejected: true
```

### 12.3. How to read the dual Fenwick

`b1` and `b2` store two prefix sums of differences. Range add update in `RangeFenwick`:

```java
update(b1, l + 1, delta);
update(b2, l + 1, delta * l);

if (r + 1 < n) {
    update(b1, r + 2, -delta);
    update(b2, r + 2, -delta * (r + 1L));
}
```

External indices are 0-based while the BIT is 1-based. Querying the prefix of `t` elements:

```java
return t * query(b1, t) - query(b2, t);
```

Then `sum[l,r]` is `prefix(r)-prefix(l-1)`, with `prefix(-1)=0`.

### 12.4. How to read the lazy segment tree

- `build` initializes leaf statistics, then `pull`s up to parents.
- `applyAdd` updates sum/min/max immediately; if assigning, adds to `assignTag`; otherwise adds to `addTag`.
- `applyAssign` overwrites sum/extrema, enables `hasAssign`, and clears `addTag`.
- `push` propagates tags from parent to both children when needed.
- `modify` updates a range, using `assigning` to select the update mode.
- `ask` returns the queried `Summary`, avoiding returning an "empty range" sentinel when min/max can hold extreme `long` values.

This implementation does not rely on `Long.MAX_VALUE`/`Long.MIN_VALUE` as an empty-range marker: if a query touches only one branch, `ask` returns that branch directly; if it touches both, it merges both.

### 12.5. Inputs and edge cases

- Empty or null array: rejected by constructor.
- `l<0`, `r>=n`, `l>r`: throws `IllegalArgumentException`.
- `n=1`: tree has a single leaf; add/assign/query still work.
- `Set(0)` still carries a tag via separate `hasAssign`.
- Negative data: min/max/sum follow the same rules.
- Each tree array has roughly `4n` elements; the code checks bounds before computing `4*n+5` to reduce `int` overflow risk.
- Fenwick builds via n point `rangeAdd`s: O(n log n), not to be confused with the O(n) linear build optimization for a single BIT.

---

## 13. Complexity table and applicability scope

For n elements and `L=r−l+1`:

| Structure | Build | Update | Query | Extra memory |
| --- | --- | --- | --- | --- |
| Plain array | O(n) | Point O(1), range O(L) | Range O(L) | O(1) beyond array |
| Static prefix sum | O(n) | Point O(n) if updating prefix | Sum O(1) | O(n) |
| Difference array | O(n) | Range add O(1) | Reconstruct full array O(n) | O(n) |
| 1-BIT Fenwick | O(n log n) via individual adds | Point add O(log n) | Sum O(log n) | O(n) |
| Dual Fenwick | O(n log n) in demo | Range add O(log n) | Sum O(log n) | O(n) |
| Lazy segment tree | O(n) | Range add/assign O(log n) | Sum/min/max O(log n) | O(n) |
| Static sparse table | O(n log n) | No efficient dynamic updates | Min O(1) | O(n log n) |
| Sqrt decomposition | O(n) | Roughly O(√n) depending on op | Roughly O(√n) | O(√n) block metadata |

A segment tree has height O(log n). Updating/querying a contiguous range touches O(log n) canonical nodes and O(log n) boundary nodes traversed recursively; each node does constant work for apply/push/pull/merge, hence **O(log n)**.

Total segment tree memory remains O(n) even with several `4n`-sized arrays. For very large n, practical memory overhead must be budgeted.

**Do not forget arithmetic word width:** `long` has a finite range. If sums can exceed `long`, an O(log n) bound on machine-word operations does not by itself prove exact integer results; appropriate arithmetic is required.

---

## 14. Monoid thinking for aggregate queries

A **monoid** consists of a set M, an **associative** merge `\oplus`, and an identity element e:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c),
\]

\[
e\oplus a=a\oplus e=a.
\]

Examples:

| Aggregate | Merge | Identity |
| --- | --- | --- |
| Sum | Addition | 0 |
| Min | Min | +∞ mathematically |
| Max | Max | −∞ mathematically |
| GCD (nonnegative) | GCD | 0 |
| XOR | XOR | 0 |
| String concatenation | Concatenation | Empty string |
| Square matrix multiplication | Multiplication | Identity matrix |

### 14.1. Associativity does not imply commutativity

String concatenation is associative:

```text
("a"+"b")+"c" = "a"+("b"+"c")
```

yet `"ab"` differs from `"ba"`. Matrix multiplication is also noncommutative in general. A segment tree still handles associative aggregates **if it preserves left-then-right segment order**.

Never reverse merge order for noncommutative operations.

### 14.2. Lazy updates require stronger conditions

Having an associative merge only suffices for **range aggregates**; for **lazy range updates**, you must also know:

1. How a whole-range update transforms the aggregate.
2. How two consecutive updates compose.
3. How to push effects from parent to both children without losing order.

For example, `Add(d)` transforms sum/min/max cleanly, but there is no formula to compute the new **GCD of all elements in a range** from just the old GCD and d.

### 14.3. Why can't a sum BIT be mechanically swapped to min?

Range sum uses `prefix(r)-prefix(l-1)`, relying on the inverse of addition. Min has no "subtraction of two prefix minimums" to recover an arbitrary range's minimum. Fenwick variants exist for specialized cases, but a **basic sum BIT does not support arbitrary dynamic min with the same formula**.

---

## 15. Offline methods, sparse table, Mo's, and sqrt decomposition

### 15.1. When all updates precede queries

If all q updates are **range adds** and sums are only queried afterward:

1. Use a difference array: O(q).
2. Reconstruct array: O(n).
3. Build prefix: O(n).
4. Each sum query: O(1).

Total:

\[
\boxed{O(n+q+m)}
\]

for m final queries.

This is typically simpler than a lazy segment tree because **interleaving across time is unnecessary**.

### 15.2. Offline with differing timestamps

If queries occur between updates, you cannot batch all updates into a final state and answer every query from it. Problems can sometimes be handled offline via **time-based divide-and-conquer**, **CDQ**, **parallel binary search**, or persistent structures where applicable, provided point-in-time correctness is proven.

### 15.3. Sparse table for static min

On an **immutable** array, a sparse table stores minimums on ranges of length `2^j`. An RMQ query `[l,r]` selects `k=\lfloor\log_2(r-l+1)\rfloor` and computes:

\[
\boxed{
\min(st[k][l],st[k][r-2^k+1]).
}
\]

The two segments may overlap because min is **idempotent**:

\[
\min(x,x)=x.
\]

Bounds:

- Build O(n log n).
- Range min O(1).
- **No** efficient online updates on the existing table.

For sums, overlapping two ranges double-counts elements; use prefix sums for static sums.

### 15.4. Mo's algorithm

Mo's reorders static range queries to move two pointers less, applicable when **adding/removing a single element** is cheap enough. A standard configuration is often cited around `O((n+q)√n)` operations, depending on variant and query count.

Standard Mo's does not natively handle interleaved updates; **Mo's with modifications** adds a time axis, increasing complexity depending on update semantics.

### 15.5. Sqrt decomposition

Divide the array into blocks of length roughly √n. Each block stores sum/min/max metadata and optionally a lazy tag. Point update + sum typically runs in O(√n) in basic form; for range add, update full blocks via tags and border pieces directly.

If range assign is also needed, blocks must likewise handle **assign after add** and **add after assign** just like a segment tree. Using a lazy add tag does not automatically support assignment without additional logic.

---

## 16. Independent testing and invariants

### 16.1. Direct array oracle

In tests with small n, maintain `naive[]`:

```text
pointAdd(i,d):          naive[i] += d
pointSet(i,v):          naive[i] = v
rangeAdd(l,r,d):        for i=l..r: naive[i] += d
rangeAssign(l,r,v):     for i=l..r: naive[i] = v

query:
    expectedSum = sum naive[l..r]
    expectedMin = min naive[l..r]
    expectedMax = max naive[l..r]
```

Compare against dual BIT and lazy segment tree:

\[
sum_{\mathrm{BIT}}=sum_{\mathrm{tree}}=sum_{\mathrm{naive}},
\]

\[
min_{\mathrm{tree}}=min_{\mathrm{naive}},
\qquad
max_{\mathrm{tree}}=max_{\mathrm{naive}}.
\]

If a Fenwick structure does not support fast range assign, in **small tests** you can assign point-by-point to keep the oracle synchronized; be explicit that this is O(L log n), not optimal range assign.

### 16.2. Randomized testing

1. Pick n from 1 to 48.
2. Generate small integer arrays allowing negatives and 0.
3. Generate many pairs `l,r` with `0≤l≤r<n`.
4. Interleave range add, range assign, and queries.
5. On every query, compare segment tree sum/min/max with the direct array and sum with dual BIT.
6. Retain seeds to reproduce discrepancies.
7. Increase the frequency of **overlapping** add and assign updates; that is the most common bug source.

An independent model executed **144,000** random operations, including **72,000 queries** across n from 1 to 48. All results matched the oracle. This provides empirical implementation testing, **not a substitute for proving correctness across all inputs**.

### 16.3. Specific invariants

- Sum `[i,i]` equals the value of element i.
- Query `[0,n−1]` equals the full array sum.
- For every nonempty range, `min≤max`.
- Two consecutive `Add(a)`, `Add(b)` equal `Add(a+b)`.
- `Add(a)` followed by `Set(v)` equals `Set(v)`.
- `Set(v)` followed by `Add(a)` equals `Set(v+a)`.
- Updating `[l,r]` leaves elements outside the range unchanged.
- Queries do not change logical values even though `push` may mutate internal tree tags.
- Every child tag pushed down must preserve true **chronological order**.

### 16.4. Classic tag failure cases

**Assign after add:**

```text
a = [1,2,3,4]
add(0,3,+10)
assign(1,2,5)

a = [11,5,5,14]
sum(0,3) = 35
```

**Add after assign:**

```text
a = [1,2,3,4]
assign(0,3,7)
add(1,2,+3)

a = [7,10,10,7]
sum(0,3)=34
min(0,3)=7
max(0,3)=10
```

Testing only a single add or a single assign misses **tag composition** bugs.

### 16.5. Mandatory edge cases

| Case | Expected behavior / requirement |
| --- | --- |
| `n=1` | Single element can be added/set/queried |
| `l=r` | Equivalent to point update/query |
| `l=0` | `prefix(l−1)` must handle boundary |
| `r=n−1` | Dual BIT must not cancel beyond n |
| `delta=0` | Logical data unchanged |
| `Set(0)` | Must recognize assigning 0 via `hasAssign` |
| Negative values | Min/max/sum accurate |
| Disjoint ranges | Do not affect each other |
| Nested/overlapping ranges | Tags compose accurately |
| `l<0`, `r≥n`, `l>r` | Explicitly rejected |
| Null/empty array | Explicitly rejected |
| `long` overflow | Enforce input contract or overflow checks |

---

## 17. Common mistakes

1. **Confusing 0-based and 1-based** in BIT.
2. **Confusing closed `[l,r]` with `[l,r)`**.
3. **Using `pref[r]−pref[l]` for `[l,r]`**, dropping `a[r]`.
4. **Forgetting `pref[0]=0`**.
5. **Using stale prefixes after updates**.
6. **Assuming difference arrays give O(1) online range sums**.
7. **Forgetting `d[r+1]−=delta` when `r+1<n`**.
8. **Writing `d[n]` when `r=n−1`**, out-of-bounds access.
9. **Confusing point add with point set**.
10. **Assuming one point-add/range-sum BIT gives O(log n) range add**.
11. **Using `r+1` instead of `r+2` as the canceling BIT index in dual BIT**.
12. **Forgetting to multiply by `t` in `S(t)=tB1−B2`**.
13. **Mixing up `l·d` and `(r+1)·d` coefficients in B2**.
14. **Calling dual-BIT sum a dynamic range min/max structure**—incorrect.
15. **Calling point-by-point assignment in Fenwick an O(log n) range assign**.
16. **Range assign failing to clear old `addTag`**.
17. **Add after assign failing to increment `assignTag`**.
18. **Using `assignTag=0` to mean "no tag"**, breaking `Set(0)`.
19. **Pushing tags to children in the wrong order**.
20. **Forgetting to update node summaries when setting lazy tags**, breaking full-cover queries.
21. **Forgetting `push` before descending into a child on query**.
22. **Forgetting `pull` after updating children**.
23. **Reversing merge order on noncommutative operations**, such as string concatenation.
24. **Assuming every monoid supports the same lazy range add**—incorrect.
25. **Computing `minPrefix` by subtracting two prefix minimums**—invalid.
26. **Using a static sparse table on a dynamic array without rebuilding**.
27. **Summing two overlapping sparse table ranges**, double-counting.
28. **Changing semantic order of queries/updates in offline processing**.
29. **Assuming standard Mo's supports updates over time**.
30. **Ignoring O(n) memory overhead of multiple `4n` arrays in a segment tree**.
31. **Not guarding `long` overflow**, including `value*len` multiplication.
32. **Not validating `l>r`, `l<0`, `r≥n`**.
33. **Testing only `sum` without testing `min`/`max`**.
34. **Skipping independent oracles on small cases**.
35. **Testing only non-overlapping updates**, missing lazy bugs.
36. **Claiming the entire program is O(n) while the dual-BIT constructor does n O(log n) adds**.
37. **Claiming O(log n) range assign without lazy propagation** while updating every leaf.
38. **Confusing O(log n) updates with O(1)** for large n.
39. **Omitting `n=1` or empty-array handling**, causing recursion bugs.
40. **Returning `long` sentinel values for Min/Max without accounting for real extreme values**.

---

## 18. Self-check exercises

### Exercise 1
Distinguish `pointAdd`, `pointSet`, `rangeAdd`, and `rangeAssign`.

### Exercise 2
For array `[2,1,3,4,5]`, write the length-6 prefix array.

### Exercise 3
Compute the sum of `[1,3]` using prefix sums.

### Exercise 4
Why does a point update affect many prefix values?

### Exercise 5
Define the difference array.

### Exercise 6
Which positions must be modified to add to range `[l,r]` via a difference array?

### Exercise 7
What sequence results from adding 2 to `[1,3]` on the initial array?

### Exercise 8
Why are difference arrays suited for offline processing?

### Exercise 9
Write the `lowbit(i)` formula for a BIT.

### Exercise 10
Which range sum does 1-based `BIT[i]` store?

### Exercise 11
Why does `pointAdd` in a BIT ascend via `i+=lowbit(i)`?

### Exercise 12
Write range sum in terms of two prefixes.

### Exercise 13
Which update/query pair does a single BIT over `a` support?

### Exercise 14
Which difference sums do two BITs store?

### Exercise 15
Derive `S(t)=t·B1.prefix(t)−B2.prefix(t)`.

### Exercise 16
When range-adding `[l,r]` in 0-based indexing, which two 1-based BIT positions are updated?

### Exercise 17
Why don't two BITs automatically give range min?

### Exercise 18
What are the merge rules for sum/min/max from two child nodes?

### Exercise 19
What does lazy propagation defer?

### Exercise 20
When adding d to a range of length `len`, how do sum/min/max update?

### Exercise 21
When assigning v to a range of length `len`, how do sum/min/max update?

### Exercise 22
Why must assigning after adding clear `addTag`?

### Exercise 23
What tag results from `Set(5)` followed by `Add(3)`?

### Exercise 24
What tag results from `Add(9)` followed by `Set(2)`?

### Exercise 25
Why must we `push` before querying part of a range?

### Exercise 26
What is the complexity of range add/assign/query on a lazy segment tree?

### Exercise 27
After `pointAdd(2,5)` in the example, what is the sum of `[1,3]`?

### Exercise 28
After `rangeAdd(1,3,2)`, what is the array?

### Exercise 29
After `rangeAssign(0,2,7)`, what are the total sum and overall min/max?

### Exercise 30
After `pointSet(4,-1)`, what are min/max of `[3,4]`?

### Exercise 31
What property does a monoid require for its merge operation?

### Exercise 32
Give an example of an associative but noncommutative merge operation.

### Exercise 33
Why can an O(1) min sparse table combine two overlapping segments?

### Exercise 34
When are a difference array and final prefix better than a lazy segment tree?

### Exercise 35
Give a test case that catches an "assign after add" bug.

### Exercise 36
Why can't updates be moved to the front when queries occur at different points in time?

### Exercise 37
With a single element `−3`, after `Set(0)` then `Add(5)`, what are sum/min/max?

### Exercise 38
Why do two BITs still achieve O(log n) range sum despite needing two prefixes?

### Exercise 39
If you need range assign and min/max without sum, should you use two sum BITs?

### Exercise 40
Which `long` operations can overflow in the demo code?

### Suggested answers

1. `pointAdd` increments one element; `pointSet` assigns one element; `rangeAdd` increments every element in a range; `rangeAssign` assigns every element in a range.
2. `[0,2,3,6,10,15]`.
3. `pref[4]−pref[1]=10−2=8`.
4. Every prefix containing the modified index must change.
5. `d[0]=a[0]`, `d[i]=a[i]−a[i−1]` for `i>0`.
6. `d[l]+=v` and, if `r+1<n`, `d[r+1]−=v`.
7. `[2,3,5,6,5]`.
8. O(1) per update, O(n) to reconstruct the final array after all updates.
9. `i&(-i)`.
10. `[i−lowbit(i)+1,i]`.
11. Visits precisely the nodes whose managed ranges include the updated position.
12. `sum(l,r)=prefix(r)−prefix(l−1)`.
13. Point add + range sum.
14. BIT1 stores `d[j]`, BIT2 stores `j·d[j]`.
15. `S(t)=\sum_{j<t}(t-j)d[j]=t\sum_{j<t}d[j]−\sum_{j<t}j d[j]`.
16. `l+1` and `r+2` (if `r+1<n`).
17. Min lacks an inverse like addition/subtraction for prefixes.
18. Sum adds, min takes min, max takes max.
19. Defers pushing updates from a fully covered node down to its children, not deferring updating the node's own summaries.
20. `sum+=d·len, min+=d, max+=d`.
21. `sum=v·len, min=max=v`.
22. Because `Set` overwrites additions that occurred before `Set`.
23. `Set(8)`.
24. `Set(2)`.
25. Children may be stale relative to the parent's lazy tag.
26. O(log n) per operation; O(n) build.
27. `13`.
28. `[2,3,10,6,5]`.
29. Array `[7,7,7,6,5]`; sum `32`; min `5`, max `7`.
30. Min `−1`, max `6`.
31. Associativity and an identity element.
32. String concatenation or matrix multiplication.
33. Min is idempotent: `min(x,x)=x`.
34. When all range-add updates precede all queries and only the final array is needed.
35. `add(0,3,+10)` then `assign(1,2,5)` on `[1,2,3,4]` must yield sum `35`.
36. Because each query must reflect the state at its own timestamp.
37. `Sum=min=max=5`.
38. Each BIT prefix takes O(log n); a constant number of calls remains O(log n).
39. No; a lazy segment tree with extrema aggregates and an assign tag is more suitable.
40. Sums, `delta·len` multiplication, `pointSet` delta subtraction, and tag additions can overflow.

---

## Key Takeaways

Do not pick a data structure merely because you see "range query"; identify the **update type** and **aggregate type** first:

- **Prefix sum:** O(1) range sum queries when there are no updates.
- **Difference array:** O(1) range add and O(n) reconstruction when updates can be processed offline.
- **Single-BIT Fenwick:** O(log n) point add + range sum.
- **Dual Fenwick:** O(log n) range add + range sum, but no O(log n) range assign this way.
- **Lazy segment tree:** O(log n) for range add, range assign, and sum/min/max queries.

Two formulas to remember:

\[
\boxed{S(t)=t\cdot B1.prefix(t)-B2.prefix(t)}
\]

and:

\[
\boxed{
Add(d):\ (sum,min,max)\gets(sum+d\cdot len,min+d,max+d).
}
\]

\[
\boxed{
Set(v):\ (sum,min,max)\gets(v\cdot len,v,v).
}
\]

**Assign after add** clears older additions; **add after assign** adds to the pending assigned value. Every implementation must specify 0-based/1-based indexing, closed `[l,r]` vs. half-open ranges, the `r=n−1` boundary, negative data, overflow risks, and independent testing on small arrays.
