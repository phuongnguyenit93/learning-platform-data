# Lazy Propagation for Range Updates

**Lazy propagation** is a technique that extends a **segment tree** to efficiently handle **batch updates over a contiguous range**. Instead of descending to every element upon receiving "add 5 to indices l through r," the tree immediately updates the aggregate information of nodes that completely cover the range and records a **pending update tag** (*lazy tag*). Only when deeper processing inside that range is needed is the tag **pushed down to the children** (*push*).

Thanks to this technique, an n-element array can support interleaved operations such as:

- **Adding a value to every element of range \([l,r]\)** (*range add*).
- **Assigning a value to every element of range \([l,r]\)** (*range assign / range set*).
- **Querying the sum, minimum, and maximum of a range** (*range sum/min/max*).

With a properly built segment tree and update tags **composed in the right order**, each contiguous range operation takes **O(log n)** worst-case time, after O(n) build time and O(n) memory.

This topic sits in **Queries and Offline**, yet a segment tree with lazy propagation operates **online**: after each update command, it can immediately answer the next query without knowing the full list of commands in advance. It is important to distinguish this technique from a *difference array*, which suits batching updates and summarizing offline.

This lesson moves from the basic segment tree, node invariants, `apply / push / pull` mechanics, and **noncommutative SET and ADD** tag composition, to a **standalone Java 17+ program** featuring sum/min/max queries, bounds checking, overflow detection, and a **plain-array reference oracle**. Assigning 0, adding negative numbers, overlapping updates, single-element ranges, and differing update orders are all covered in detail.

## 1. Problem statement

Given an array of n integer elements:

\[
a[0],a[1],\ldots,a[n-1].
\]

This lesson uses **0-based indexing** and **closed** ranges \([l,r]\), meaning both `a[l]` and `a[r]` are included. A valid operation requires:

\[
\boxed{0\le l\le r<n.}
\]

We need to process many commands in their exact order of arrival:

**Range add update:**

\[
\forall i\in[l,r],\quad a[i]\leftarrow a[i]+d.
\]

**Range assign update:**

\[
\forall i\in[l,r],\quad a[i]\leftarrow v.
\]

**Range sum query:**

\[
\operatorname{sum}(l,r)=\sum_{i=l}^{r}a[i].
\]

**Range minimum query:**

\[
\operatorname{min}(l,r)=\min_{l\le i\le r}a[i].
\]

**Range maximum query:**

\[
\operatorname{max}(l,r)=\max_{l\le i\le r}a[i].
\]

Example:

~~~text
a = [5, -2, 7, 1, 4, 0]
add(1, 4, +3)       -> [5,  1, 10,  4, 7, 0]
assign(2, 5, -1)    -> [5,  1, -1, -1,-1,-1]
add(3, 5, +4)       -> [5,  1, -1,  3, 3, 3]
~~~

Operations must be **applied in order**. You cannot group all assigns and adds arbitrarily, because "assign then add" differs from "add then assign."

## 2. Why can element-by-element updates be too slow?

A direct solution stores array `a` and performs:

~~~text
rangeAdd(l,r,d):
    for i from l to r:
        a[i] += d

rangeAssign(l,r,v):
    for i from l to r:
        a[i] = v
~~~

Each update takes:

\[
\Theta(r-l+1)
\]

time, up to Θ(n) when updating nearly the whole array. With q commands of length n, total time can be Θ(qn).

Conversely, *prefix sums* answer sum queries fast, yet a single **range update** can alter many prefix sums. Thus a static prefix sum array does not handle **interleaved updates and queries** well.

When there are many range updates and **only the final array is needed**, a *difference array* is a good choice:

~~~text
diff[l] += d
diff[r+1] -= d      // if r+1 < n
finally scan prefix sum of diff
~~~

However, if sum/min/max queries repeatedly appear **between updates**, we need a more structured state representation, such as a segment tree with lazy propagation.

## 3. What does a basic segment tree store?

Each node p of a segment tree represents a range \([L,R]\) in the original array.

- The root represents `[0,n−1]`.
- If `L<R`, split at \(M=\lfloor(L+R)/2\rfloor\).
- The left child represents `[L,M]`.
- The right child represents `[M+1,R]`.
- Leaves represent a single element.

Example 8-element array:

~~~text
                       [0,7]
                  /             \
               [0,3]           [4,7]
              /     \          /     \
           [0,1]   [2,3]    [4,5]   [6,7]
           /  \    /  \     /  \     /  \
          0    1  2    3   4    5   6    7
~~~

Node p holds three aggregates for the **entire range it represents**:

\[
\begin{aligned}
sum[p]&=\sum_{i=L}^{R}a[i],\\
min[p]&=\min_{i=L}^{R}a[i],\\
max[p]&=\max_{i=L}^{R}a[i].
\end{aligned}
\]

When no pending tags exist, a parent node's information is **merged** from its two children:

\[
\boxed{sum[p]=sum[2p]+sum[2p+1]}
\]

\[
\boxed{min[p]=\min(min[2p],min[2p+1])}
\]

\[
\boxed{max[p]=\max(max[2p],max[2p+1]).}
\]

In a 1-based tree array, the left child is `2*p` and the right child is `2*p+1`. The true number of nodes in the binary segment tree is O(n); a common allocation uses `4*n` elements to avoid rounding up tree size to a power of 2.

## 4. Why isn't an ordinary segment tree enough?

For sum queries, we can descend only to nodes overlapping `[l,r]` and merge aggregates without visiting every element.

Yet for a range update **without lazy tags**, changing every element under a fully covered node would still require descending to all leaves under that node.

Example:

~~~text
a = [1,2,3,4,5,6,7,8]
add(0,7,+10)
~~~

Updating each leaf individually touches 8 positions; for large n, that is O(n).

In fact, the new total of the entire range is computed immediately:

\[
sum[0..7]_{\text{new}}
=sum[0..7]_{\text{old}}+10\cdot8.
\]

Minimum and maximum also increase by exactly 10:

\[
min_{\text{new}}=min_{\text{old}}+10,\quad
max_{\text{new}}=max_{\text{old}}+10.
\]

We can **update the root node directly** and remember that its children **have not yet received that update**. That is the idea behind lazy propagation.

## 5. Meaning of a lazy tag

A **lazy tag** represents a transformation to be applied to **every element** in a node's range.

For a problem supporting both add and assign, consider two transformations:

\[
ADD(d):\quad x\mapsto x+d
\]

\[
SET(v):\quad x\mapsto v.
\]

When an update **completely covers** node p's segment `[L,R]`:

1. **Immediately update** `sum[p]`, `min[p]`, `max[p]` so node p's aggregates reflect the new state.
2. Record a **tag** so that if a later query/update must descend deeper, the same transformation can be applied to both children.
3. **Do not** descend into the children right now.

Because node p's aggregates are already accurate, if a query also **completely covers** node p, it returns immediately without pushing tags.

### Core invariant

For every node p representing `[L,R]`:

> **The aggregates sum/min/max at p always reflect every update received so far for `[L,R]`. If p holds an unpushed tag, p's children may not yet reflect that update; the tag is a promise to synchronize children before deeper traversal.**

Thus the tree remains correct even while some child nodes still hold "old" values.

Do not misinterpret `lazy[p]` as "`sum[p]` hasn't been computed yet." In truth, **`sum[p]` is already accurate**; it is p's children that are waiting for the update.

## 6. The `apply` function: updating a node's aggregates

Let the length of node p's segment be:

\[
len=R-L+1.
\]

### A. Applying `SET(v)`

When every element in the segment becomes v:

\[
\boxed{sum[p]=v\cdot len}
\]

\[
\boxed{min[p]=max[p]=v.}
\]

At the same time, any **earlier** pending updates on that same node must be **overwritten** by the new assignment. Therefore we set:

~~~text
hasSet[p] = true
setValue[p] = v
addValue[p] = 0
~~~

### B. Applying `ADD(d)`

When every element in the segment increases by d:

\[
\boxed{sum[p]\leftarrow sum[p]+d\cdot len}
\]

\[
\boxed{min[p]\leftarrow min[p]+d}
\]

\[
\boxed{max[p]\leftarrow max[p]+d.}
\]

The tag must compose with any existing tag:

- If the node already has a pending `SET(v)`, the new addition turns it into **`SET(v+d)`**.
- If the node only has a pending `ADD(a)`, the new addition turns it into **`ADD(a+d)`**.
- If there is no tag, treat it as `ADD(0)`.

Hence:

~~~text
if hasSet[p]:
    setValue[p] += d
else:
    addValue[p] += d
~~~

Crucial point: an `ADD` after a `SET` can be absorbed directly into **`setValue`**. Hence this design maintains the convention: **whenever `hasSet=true`, `addValue=0`**.

## 7. Tag composition and chronological order

At a single element x, define:

\[
A_v(x)=v,\qquad D_d(x)=x+d.
\]

Using \(f\circ g\) to mean **apply g first, then f**.

We have:

\[
\boxed{D_d\circ A_v=A_{v+d}.}
\]

Meaning **assign v then add d** equals **assign v+d**.

However:

\[
\boxed{A_v\circ D_d=A_v.}
\]

Meaning **add d then assign v** leaves only **assign v**: the new assignment wipes out the effect of the prior addition.

Two additions compose as:

\[
\boxed{D_b\circ D_a=D_{a+b}.}
\]

Two assignments compose as:

\[
\boxed{A_v\circ A_u=A_v.}
\]

The latest assignment wins.

Composition table:

| Existing tag at node | New command | Composed tag |
|---|---|---|
| None | `ADD(d)` | `ADD(d)` |
| `ADD(a)` | `ADD(d)` | `ADD(a+d)` |
| `SET(v)` | `ADD(d)` | `SET(v+d)` |
| None | `SET(v)` | `SET(v)` |
| `ADD(a)` | `SET(v)` | `SET(v)` |
| `SET(u)` | `SET(v)` | `SET(v)` |

This is **the most important table** when implementing a segment tree supporting both range add and range assign.

### Noncommutative example

~~~text
Initially an element x = 10

SET(3) then ADD(4):
    x = 3 then x = 7         -> result 7

ADD(4) then SET(3):
    x = 14 then x = 3        -> result 3
~~~

If both are treated as plain numbers that can be summed arbitrarily, wrong answers result.

## 8. Why is the `hasSet` flag necessary?

A common bug is using `setValue[p]=0` as a marker meaning "no pending assignment."

This is **wrong** because:

\[
SET(0)
\]

is a completely valid update command.

Example:

~~~text
a = [5, 7, 9]
assign(0,2,0)
query(0,2) -> 0
~~~

If `setValue=0` is treated as "no assign," children will not receive the reset to 0 when pushed, and element queries can return stale values.

The safe approach stores separately:

~~~text
boolean hasSet[p]
long    setValue[p]
long    addValue[p]
~~~

When `hasSet=false`, `setValue` may hold whatever leftover value is in memory, yet **must not be used**. When `hasSet=true`, `setValue` is the pending assignment value; by our convention, `addValue=0`.

A separate `boolean` also distinguishes `ADD(0)`—which can be treated as a no-op—from `SET(0)`, which **cannot be skipped**.

## 9. The `push` function: moving a parent's tags to its children

When node p representing `[L,R]` is not a leaf, split at M.

Before visiting part of its interior, synchronize both children by:

1. If the parent has a pending `SET(v)`: **apply `SET(v)`** to both left and right children, then clear the parent's assign flag.
2. If the parent has a pending `ADD(d)`: **apply `ADD(d)`** to both children, then clear the parent's add tag.

Pseudocode:

~~~text
push(p, L, R):
    if L == R:
        return

    M = floor((L+R)/2)

    if hasSet[p]:
        applySet(leftChild,  L,   M, setValue[p])
        applySet(rightChild, M+1, R, setValue[p])
        hasSet[p] = false

    if addValue[p] != 0:
        applyAdd(leftChild,  L,   M, addValue[p])
        applyAdd(rightChild, M+1, R, addValue[p])
        addValue[p] = 0
~~~

**The `SET` before `ADD` order** in general tag storage is essential when a structure stores both effects simultaneously. In our design, `apply` always absorbs `ADD` into `SET`, so **both tags are usually not active together**; nevertheless, the push order reflects the proper composition order.

### Why not modify `sum[p]` again during `push`?

Before `push`, `sum[p]` already reflects the update. When forwarding tags to children, we only bring **the children up to date with the parent**, not creating a new update for the whole range.

If `push` added `d·len` to `sum[p]` again, the parent's sum would be **updated twice**.

### Does pushing tags lose data?

No: the transformations are applied to both children before clearing the parent's tag. After `push`, children hold accurate information, and the parent still holds accurate aggregates that can be recomputed via `pull` if needed.

## 10. The `pull` function: merging aggregates from both children

After updating **part** of node p's segment, both children have been updated accordingly. Recompute the parent via:

~~~text
sum[p] = sum[left] + sum[right]
min[p] = min(min[left], min[right])
max[p] = max(max[left], max[right])
~~~

This is `pull(p)`.

Key points:

- **Apply:** immediately transforms a node's aggregates when its entire covered segment is updated.
- **Push:** forwards unpushed updates from parent to children when descending deeper.
- **Pull:** recomputes parent aggregates from both children after a partial update.

Every range update operation follows this structure:

~~~text
update(p, nodeSegment, querySegment, operation):
    if querySegment covers nodeSegment:
        apply(operation, p)
        return

    push(p)
    update(children that overlap)
    pull(p)
~~~

Forgetting `pull` causes full-segment queries on the parent after a partial update to read **stale sum/min/max**.

## 11. Range updates with lazy propagation

Suppose we need to add d on `[ql,qr]`, currently at node p covering `[L,R]`.

**Case 1 — complete cover:**

\[
ql\le L\quad\text{and}\quad R\le qr.
\]

Call `applyAdd(p,L,R,d)` and stop without descending.

**Case 2 — partial overlap:**

1. Call `push(p,L,R)`.
2. Compute \(M=\lfloor(L+R)/2\rfloor\).
3. If `ql≤M`, update the left child.
4. If `qr>M`, update the right child.
5. Call `pull(p)`.

**Range assign** has the exact same recursive structure, replacing `applyAdd` with `applySet` at fully covered nodes.

### Explaining the O(log n) bound

We descend only when an update must process part of a node's children; fully covered nodes are handled **right there**.

A contiguous interval `[ql,qr]` decomposes into O(log n) canonical covered nodes and O(log n) boundary nodes along the paths from the root to `ql` and `qr`. Hence the number of nodes visited in one update is O(log n), not O(r−l+1).

Each node performs O(1) aggregate/tag work, so:

\[
\boxed{T_{\text{range update}}=O(\log n).}
\]

This bound **assumes tags compose in O(1)** and numbers fit in a constant number of machine words. If a tag holds a complex structure or multi-bit `BigInteger` arithmetic, account for that extra cost accordingly.

## 12. Range sum/min/max queries

A query \([ql,qr]\) also traverses the segment tree:

- If node p lies **completely** inside the query range, return the tuple \((sum[p],min[p],max[p])\) immediately.
- If it overlaps only partially, **push** so children are accurate, then collect results from overlapping children.
- Merge two results via \((sum_A+sum_B,\min(min_A,min_B),\max(max_A,max_B))\).

When a query lies entirely in the left child, query only the left child. Similarly for the right child. If the query crosses M, query both and merge.

Pseudocode:

~~~text
query(p, L, R, ql, qr):
    if ql <= L and R <= qr:
        return (sum[p], min[p], max[p])

    push(p,L,R)
    M = floor((L+R)/2)

    if qr <= M:
        return query(left, L,M, ql,qr)

    if ql > M:
        return query(right,M+1,R, ql,qr)

    leftStats  = query(left, L,M, ql,qr)
    rightStats = query(right,M+1,R, ql,qr)
    return merge(leftStats,rightStats)
~~~

**Complexity:** O(log n) worst case.

### Why can a query also modify internal storage?

A `query` call can **push tags from parent to children**. Therefore `lazy` arrays and internal aggregates can change, even though the **logical array represented by the tree does not change**.

For this reason, a `query` call with push is not strictly "read-only" on internal arrays. In multithreaded environments, do not assume concurrent `query` calls are automatically thread-safe. Appropriate locking, snapshots, immutable versions, or synchronization design are required.

## 13. Multi-step example supporting both ADD and SET

Initial array:

~~~text
index:  0   1   2   3   4   5
value:  5  -2   7   1   4   0
~~~

Execute sequentially:

| Step | Command | Logical array after command | full sum | min | max |
|---:|---|---|---:|---:|---:|
| 0 | Initial | [5,-2,7,1,4,0] | 15 | -2 | 7 |
| 1 | `add(1,4,+3)` | [5,1,10,4,7,0] | 27 | 0 | 10 |
| 2 | `assign(2,5,-1)` | [5,1,-1,-1,-1,-1] | 2 | -1 | 5 |
| 3 | `add(3,5,+4)` | [5,1,-1,3,3,3] | 14 | -1 | 5 |
| 4 | `assign(0,3,2)` | [2,2,2,2,3,3] | 14 | 2 | 3 |
| 5 | `add(1,2,-5)` | [2,-3,-3,2,3,3] | 4 | -3 | 3 |

After all updates:

\[
a=[2,-3,-3,2,3,3].
\]

Query range \([1,4]\), containing \([-3,-3,2,3]\):

\[
sum=-1,\quad min=-3,\quad max=3.
\]

Query \([5,5]\), containing only 3:

\[
sum=min=max=3.
\]

### Length-1 ranges

For \([i,i]\), length is 1. Range add increments the leaf's sum/min/max by d; range assign sets all three fields to v. Never push from a leaf to nonexistent "children."

### Full-array updates

For \([0,n-1]\), the update covers the root node. An assign or add updates aggregates at the **root immediately**, without touching leaves yet. When a subrange is later queried, the tag pushes down the required path.

## 14. Tag state diagram inside one node

You can view a tag as a **pending transformation function**.

Suppose node p previously represents elements:

~~~text
[2, 5, 8, 11]
~~~

Execute:

~~~text
assign(all, 7)
add(all, 3)
~~~

After `assign`:

~~~text
sum[p] = 28
min[p] = 7
max[p] = 7
hasSet[p] = true
setValue[p] = 7
addValue[p] = 0
~~~

After `add`:

~~~text
sum[p] = 40
min[p] = 10
max[p] = 10
hasSet[p] = true
setValue[p] = 10
addValue[p] = 0
~~~

If a query asks for the **whole range**, `sum=40` can be returned immediately.

If a query asks for the **second element**, `SET(10)` must be pushed to both children, descending to the leaf. The fully synchronized tree represents:

~~~text
[10, 10, 10, 10]
~~~

### Reverse order

~~~text
add(all, 3)
assign(all, 7)
~~~

Final state must be:

~~~text
[7, 7, 7, 7]
~~~

Final tag is `SET(7)`, **not** `SET(10)`. If a program keeps `lazyAdd=3` separately and pushes it after `SET(7)` out of chronological order, the answer is wrong.

## 15. Segment trees with tags as an "update algebra"

To generalize, view:

- **Node aggregate** as an object with an *associative merge* — e.g., sum, min, max.
- **Update tag** as a transformation acting uniformly on every element of a segment.
- A function **`applyTagToAggregate(tag, aggregate, len)`**.
- A function **`compose(newTag, oldTag)`** preserving chronological order.

When two distinct tags do not commute, `compose` must be defined carefully: **the new tag applies after the old tag**.

For example, with affine transformations:

\[
x\longmapsto ax+b,
\]

composing \((a_2,b_2)\) after \((a_1,b_1)\) yields:

\[
\boxed{(a_2a_1,\ a_2b_1+b_2).}
\]

A segment sum of length `len` transforms as:

\[
sum'=a\cdot sum+b\cdot len.
\]

Special cases:

- `ADD(d)` corresponds to \(a=1,b=d\).
- `SET(v)` corresponds to \(a=0,b=v\).

Thus supporting both `ADD` and `SET` is a **special case of lazy affine transformations**.

However, to update min/max under an arbitrary affine map, negative `a` reverses ordering; the roles of min and max must swap in the formula. This lesson implements only **`ADD` and `SET`**, and does not claim general multiplication or affine support.

## 16. Java 17+: segment tree with add/assign and sum/min/max queries

The program **`LazyPropagationRangeUpdatesDemo.java`** below is a standalone Java file. It includes:

- `SegmentTree` built from a source `long[]` without mutating the source array.
- `rangeAdd(l,r,delta)` and `rangeAssign(l,r,value)` with **closed, 0-based** ranges.
- `rangeQuery(l,r)` returning a `Stats(sum,min,max)` record.
- Three tags `hasSet`, `setTag`, `addTag` with **assign overwrites** and **add after assign** composition rules.
- `Math.addExact` and `Math.multiplyExact` to **detect `long` overflow** rather than silently wrapping around.
- Checks for empty arrays, out-of-bounds indices, and inverted ranges.
- Comparison against a **plain array**: 4,980 exhaustively enumerated updates, 28,380 small queries, and 97,500 random operations from a fixed seed.

Note: update operations may **not be atomic** if overflow throws mid-recursion. On `ArithmeticException`, the demo only reports the error and does not guarantee the tree remains valid for continued use; a production library needs pre-validation, rollback, or wider arithmetic as required.

~~~java
import java.util.Arrays;
import java.util.Random;

public class LazyPropagationRangeUpdatesDemo {

    record Stats(long sum, long min, long max) {
        static Stats merge(Stats a, Stats b) {
            return new Stats(
                Math.addExact(a.sum(), b.sum()),
                Math.min(a.min(), b.min()),
                Math.max(a.max(), b.max())
            );
        }

        @Override
        public String toString() {
            return "sum=" + sum + ", min=" + min + ", max=" + max;
        }
    }

    static final class SegmentTree {
        private final int n;
        private final long[] sum;
        private final long[] min;
        private final long[] max;

        private final long[] addTag;
        private final long[] setTag;
        private final boolean[] hasSet;

        SegmentTree(long[] input) {
            if (input == null) {
                throw new IllegalArgumentException("input must not be null");
            }
            if (input.length == 0) {
                throw new IllegalArgumentException("array must be nonempty");
            }
            if (input.length > Integer.MAX_VALUE / 4) {
                throw new IllegalArgumentException(
                    "array too large for 4*n tree allocation"
                );
            }

            n = input.length;
            int capacity = 4 * n;
            sum = new long[capacity];
            min = new long[capacity];
            max = new long[capacity];
            addTag = new long[capacity];
            setTag = new long[capacity];
            hasSet = new boolean[capacity];

            build(1, 0, n - 1, input);
        }

        private void build(int node, int left, int right,
                           long[] input) {
            if (left == right) {
                sum[node] = input[left];
                min[node] = input[left];
                max[node] = input[left];
                return;
            }

            int mid = left + (right - left) / 2;
            build(node * 2, left, mid, input);
            build(node * 2 + 1, mid + 1, right, input);
            pull(node);
        }

        private void pull(int node) {
            int lc = node * 2;
            int rc = lc + 1;

            sum[node] = Math.addExact(sum[lc], sum[rc]);
            min[node] = Math.min(min[lc], min[rc]);
            max[node] = Math.max(max[lc], max[rc]);
        }

        private void applyAssign(int node, int left, int right,
                                 long value) {
            long length = (long) right - left + 1L;
            long updatedSum = Math.multiplyExact(value, length);

            sum[node] = updatedSum;
            min[node] = value;
            max[node] = value;

            hasSet[node] = true;
            setTag[node] = value;
            addTag[node] = 0L;
        }

        private void applyAdd(int node, int left, int right,
                              long delta) {
            long length = (long) right - left + 1L;

            // Calculate before assigning: avoid partial node writes.
            long updatedSum = Math.addExact(
                sum[node],
                Math.multiplyExact(delta, length)
            );
            long updatedMin = Math.addExact(min[node], delta);
            long updatedMax = Math.addExact(max[node], delta);

            if (hasSet[node]) {
                long newSet = Math.addExact(setTag[node], delta);
                sum[node] = updatedSum;
                min[node] = updatedMin;
                max[node] = updatedMax;
                setTag[node] = newSet;
            } else {
                long newAdd = Math.addExact(addTag[node], delta);
                sum[node] = updatedSum;
                min[node] = updatedMin;
                max[node] = updatedMax;
                addTag[node] = newAdd;
            }
        }

        private void push(int node, int left, int right) {
            if (left == right) {
                return;
            }

            int mid = left + (right - left) / 2;
            int lc = node * 2;
            int rc = lc + 1;

            // Older pending SET must be applied before newer ADD.
            if (hasSet[node]) {
                applyAssign(lc, left, mid, setTag[node]);
                applyAssign(rc, mid + 1, right, setTag[node]);
                hasSet[node] = false;
                setTag[node] = 0L;
            }

            if (addTag[node] != 0L) {
                applyAdd(lc, left, mid, addTag[node]);
                applyAdd(rc, mid + 1, right, addTag[node]);
                addTag[node] = 0L;
            }
        }

        private void validateRange(int left, int right) {
            if (left < 0 || left > right || right >= n) {
                throw new IllegalArgumentException(
                    "invalid inclusive range"
                );
            }
        }

        void rangeAdd(int left, int right, long delta) {
            validateRange(left, right);
            update(1, 0, n - 1, left, right, delta, false);
        }

        void rangeAssign(int left, int right, long value) {
            validateRange(left, right);
            update(1, 0, n - 1, left, right, value, true);
        }

        private void update(int node, int left, int right,
                            int qLeft, int qRight,
                            long value, boolean assign) {
            if (qLeft <= left && right <= qRight) {
                if (assign) {
                    applyAssign(node, left, right, value);
                } else {
                    applyAdd(node, left, right, value);
                }
                return;
            }

            push(node, left, right);
            int mid = left + (right - left) / 2;

            if (qLeft <= mid) {
                update(node * 2, left, mid,
                       qLeft, qRight, value, assign);
            }
            if (qRight > mid) {
                update(node * 2 + 1, mid + 1, right,
                       qLeft, qRight, value, assign);
            }
            pull(node);
        }

        Stats rangeQuery(int left, int right) {
            validateRange(left, right);
            return query(1, 0, n - 1, left, right);
        }

        private Stats query(int node, int left, int right,
                            int qLeft, int qRight) {
            if (qLeft <= left && right <= qRight) {
                return new Stats(
                    sum[node], min[node], max[node]
                );
            }

            push(node, left, right);
            int mid = left + (right - left) / 2;

            if (qRight <= mid) {
                return query(
                    node * 2, left, mid, qLeft, qRight
                );
            }
            if (qLeft > mid) {
                return query(
                    node * 2 + 1, mid + 1, right, qLeft, qRight
                );
            }

            Stats leftStats = query(
                node * 2, left, mid, qLeft, qRight
            );
            Stats rightStats = query(
                node * 2 + 1, mid + 1, right, qLeft, qRight
            );

            return Stats.merge(leftStats, rightStats);
        }
    }

    // Independent, straightforward O(length) query oracle.
    static Stats slowQuery(long[] values, int left, int right) {
        long total = 0L;
        long smallest = Long.MAX_VALUE;
        long largest = Long.MIN_VALUE;

        for (int i = left; i <= right; i++) {
            total = Math.addExact(total, values[i]);
            smallest = Math.min(smallest, values[i]);
            largest = Math.max(largest, values[i]);
        }
        return new Stats(total, smallest, largest);
    }

    static void check(SegmentTree tree, long[] oracle,
                      int left, int right, String label) {
        Stats got = tree.rangeQuery(left, right);
        Stats expected = slowQuery(oracle, left, right);

        if (!got.equals(expected)) {
            throw new AssertionError(
                label + " range=[" + left + "," + right + "]"
                + " expected=" + expected
                + " actual=" + got
            );
        }
    }

    static void verifyExhaustiveSmall() {
        long updateCases = 0L;
        long queryChecks = 0L;
        long[] updateValues = {-3L, 0L, 3L};

        // Every array length 1..3 with values from {-2,-1,0,1,2}.
        for (int n = 1; n <= 3; n++) {
            int patterns = 1;
            for (int i = 0; i < n; i++) {
                patterns *= 5;
            }

            for (int code = 0; code < patterns; code++) {
                int state = code;
                long[] initial = new long[n];

                for (int i = 0; i < n; i++) {
                    initial[i] = (state % 5) - 2;
                    state /= 5;
                }

                for (int left = 0; left < n; left++) {
                    for (int right = left; right < n; right++) {
                        for (int mode = 0; mode < 2; mode++) {
                            for (long value : updateValues) {
                                SegmentTree tree =
                                    new SegmentTree(initial);
                                long[] oracle = initial.clone();

                                if (mode == 0) {
                                    tree.rangeAdd(left, right, value);
                                    for (int i = left; i <= right; i++) {
                                        oracle[i] += value;
                                    }
                                } else {
                                    tree.rangeAssign(left, right, value);
                                    for (int i = left; i <= right; i++) {
                                        oracle[i] = value;
                                    }
                                }

                                for (int ql = 0; ql < n; ql++) {
                                    for (int qr = ql; qr < n; qr++) {
                                        check(
                                            tree, oracle, ql, qr,
                                            "exhaustive"
                                        );
                                        queryChecks++;
                                    }
                                }
                                updateCases++;
                            }
                        }
                    }
                }
            }
        }

        System.out.println(
            "Exhaustive one-update checks: PASS ("
            + updateCases + " updates, "
            + queryChecks + " queries)"
        );
    }

    static void verifyRandomSequences() {
        Random random = new Random(502L);
        int cases = 650;
        int operations = 150;

        for (int test = 0; test < cases; test++) {
            int n = 1 + random.nextInt(24);
            long[] source = new long[n];
            for (int i = 0; i < n; i++) {
                source[i] = random.nextInt(101) - 50;
            }

            long[] original = source.clone();
            long[] oracle = source.clone();
            SegmentTree tree = new SegmentTree(source);

            for (int step = 0; step < operations; step++) {
                int left = random.nextInt(n);
                int right = random.nextInt(n);

                if (left > right) {
                    int temp = left;
                    left = right;
                    right = temp;
                }

                int mode = random.nextInt(5);
                if (mode == 0) {
                    long delta = random.nextInt(61) - 30;
                    tree.rangeAdd(left, right, delta);
                    for (int i = left; i <= right; i++) {
                        oracle[i] += delta;
                    }
                } else if (mode == 1) {
                    long value = random.nextInt(101) - 50;
                    tree.rangeAssign(left, right, value);
                    for (int i = left; i <= right; i++) {
                        oracle[i] = value;
                    }
                } else {
                    check(tree, oracle, left, right, "random");
                }

                if (step % 17 == 0) {
                    check(tree, oracle, 0, n - 1, "global");
                    for (int i = 0; i < n; i++) {
                        check(tree, oracle, i, i, "point");
                    }
                }
            }

            if (!Arrays.equals(source, original)) {
                throw new AssertionError(
                    "constructor/update mutated source"
                );
            }
        }

        System.out.println(
            "Random operation sequences: PASS ("
            + cases + " cases x " + operations + " operations)"
        );
    }

    static void printStats(String label,
                           SegmentTree tree, int left, int right) {
        System.out.println(
            label + ": " + tree.rangeQuery(left, right)
        );
    }

    public static void main(String[] args) {
        long[] source = {5, -2, 7, 1, 4, 0};
        SegmentTree tree = new SegmentTree(source);

        printStats("Initial [0,5]", tree, 0, 5);

        tree.rangeAdd(1, 4, 3);
        printStats("After add [1,4] by 3", tree, 0, 5);

        tree.rangeAssign(2, 5, -1);
        printStats("After assign [2,5] to -1", tree, 0, 5);

        tree.rangeAdd(3, 5, 4);
        printStats("After add [3,5] by 4", tree, 0, 5);

        tree.rangeAssign(0, 3, 2);
        printStats("After assign [0,3] to 2", tree, 0, 5);

        tree.rangeAdd(1, 2, -5);
        printStats("After add [1,2] by -5", tree, 0, 5);

        printStats("Query [1,4]", tree, 1, 4);
        printStats("Query [5,5]", tree, 5, 5);

        long[] finalArray = new long[source.length];
        for (int i = 0; i < finalArray.length; i++) {
            finalArray[i] = tree.rangeQuery(i, i).sum();
        }
        System.out.println(
            "Final array: " + Arrays.toString(finalArray)
        );

        try {
            tree.rangeQuery(-1, 3);
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Invalid range rejected: " + e.getMessage()
            );
        }

        try {
            new SegmentTree(new long[0]);
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Empty input rejected: " + e.getMessage()
            );
        }

        verifyExhaustiveSmall();
        verifyRandomSequences();
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac -encoding UTF-8 LazyPropagationRangeUpdatesDemo.java
java LazyPropagationRangeUpdatesDemo
~~~

**Expected stdout:**

~~~text
Initial [0,5]: sum=15, min=-2, max=7
After add [1,4] by 3: sum=27, min=0, max=10
After assign [2,5] to -1: sum=2, min=-1, max=5
After add [3,5] by 4: sum=14, min=-1, max=5
After assign [0,3] to 2: sum=14, min=2, max=3
After add [1,2] by -5: sum=4, min=-3, max=3
Query [1,4]: sum=-1, min=-3, max=3
Query [5,5]: sum=3, min=3, max=3
Final array: [2, -3, -3, 2, 3, 3]
Invalid range rejected: invalid inclusive range
Empty input rejected: array must be nonempty
Exhaustive one-update checks: PASS (4980 updates, 28380 queries)
Random operation sequences: PASS (650 cases x 150 operations)
~~~

### Contents of the two test suites

**Exhaustive:** builds every array of length `n=1..3` with values in `{-2,-1,0,1,2}`. For each array, considers every update interval and tests six actions:

- Add d equal to −3, 0, or 3.
- Assign v equal to −3, 0, or 3.

After **each independent update on a fresh tree**, compares sum/min/max of **every possible query range** against a plain-array oracle. The number of update cases is:

\[
\begin{aligned}
&5^1\cdot1\cdot6
+5^2\cdot3\cdot6
+5^3\cdot6\cdot6\\
&=30+450+4500=\boxed{4980}.
\end{aligned}
\]

Number of compared queries:

\[
30\cdot1+450\cdot3+4500\cdot6
=\boxed{28380}.
\]

**Random sequences:** with seed `502L`, generates 650 arrays of length `1..24`. Each array receives 150 interleaved updates and queries, totaling:

\[
\boxed{650\cdot150=97500\text{ operations}.}
\]

At periodic checkpoints, both the whole range and every single point are checked; after each suite, it verifies the input array was **not mutated**. Calculations stay within small integers to focus on catching tag logic and tree bugs rather than intentionally triggering overflow.

### Value of both test types

The exhaustive suite verifies correctness over the **entire enumerated small space** for single updates. The random suite adds **multi-step overlapping update sequences**, where SET/ADD tag composition is exercised and bugs surface only after several tag pushes.

Still, finite testing **does not replace a general correctness proof** based on node invariants, tag composition, and tree induction.

## 17. Walkthrough of key parts of the Java code

### A. `Stats` is an immutable record

`Stats(sum,min,max)` bundles a range's three results. `merge` combines two adjacent segments:

\[
(sum_A+sum_B,\ \min(min_A,min_B),\ \max(max_A,max_B)).
\]

`toString()` simply formats readable sample output. Using a record lets tests call `equals` to compare all three fields, avoiding missing any field.

### B. Does not mutate the source array

The constructor reads values from `input` to build leaves without writing back to `input[i]`. Updates only mutate the tree's internal arrays.

Hence if a caller keeps `long[] source` and calls `rangeAdd`, values in `source` **remain unchanged**. To retrieve a snapshot of the new logical state, query point-by-point or add an O(n) array export method.

### C. `applyAssign` always clears `lazyAdd`

A new assign overwrites all older additions on that segment. `applyAssign` must set:

~~~text
hasSet[node] = true
setTag[node] = value
addTag[node] = 0
~~~

If `addTag=0` is omitted, a later `push` could apply the old addition **after the assignment**, inverting chronological order and giving wrong answers.

### D. `applyAdd` updates the right tag

If `hasSet[node]=true`, the new addition must be added into **`setTag`**, not separately into `addTag` when the design enforces a single normalized tag form.

If `hasSet=false`, add to `addTag`. In both cases, update the node's sum/min/max immediately.

### E. `push` before descending

If node p completely covered an earlier update, p's aggregates were updated while its children may remain stale. Before querying or updating **partially**, `push` must run before reading/editing children.

Forgetting this causes old transformations to be lost, or a subsequent `pull` to merge stale children and overwrite the parent with wrong values.

### F. `pull` after partial update

`pull` guarantees the parent's aggregates equal the merge of both children after relevant updates finish. No `pull` is needed when the whole segment is updated via `apply` and returns immediately.

### G. `query` can push without mutating the logical array

Because a partial query can push tags, the tree's internal arrays may change even without calling `rangeAdd` or `rangeAssign`. That is normal lazy propagation behavior.

### H. Overflow checking

Java `long` has finite bounds; computing `delta*length` can overflow before adding to `sum`. The code uses `Math.multiplyExact` then `Math.addExact` to detect this.

This is an educational example that **does not guarantee rollback** if an exception occurs mid-way through a partial update. In transactional systems, ensure atomicity or prechecks by design.

## 18. Correctness proof by induction

We prove simultaneously for node aggregates and tags.

**Invariant I — accurate aggregates:** For every node p representing `[L,R]`, `sum[p]`, `min[p]`, `max[p]` equal the sum/min/max of the **logical array after all received updates** over `[L,R]`.

**Invariant II — tags represent unsynchronized updates:** If p holds tags, p's children may not yet have received those transformations. Running `push` brings children up to date without changing the logical state.

### Base case: `build`

At leaves `L=R`, all three aggregates equal `a[L]`. At internal nodes, if both children are accurate, `pull` computes exact sum/min/max on the union of both segments. Initially all tags are empty, so I and II hold.

### Inductive step: full-cover update

If update \([ql,qr]\) covers `[L,R]`:

- For `ADD(d)`, formulas `sum+d·len`, `min+d`, `max+d` hold because every element increases by d.
- For `SET(v)`, formulas `sum=v·len`, `min=max=v` hold because every element equals v.

Tag composition respects **chronological order**, so unpushed updates are accurately represented. Both invariants hold.

### Inductive step: partial update

If an update affects only part of a node:

1. `push` synchronizes children, preserving the logical array.
2. Recursion updates overlapping children, which by induction hypothesis end with accurate aggregates.
3. `pull` merges both children, giving the parent accurate aggregates.

Thus both invariants remain true after the update.

### Inductive step: query

If a node is completely covered, return accurate aggregates by I.

If it only overlaps partially, `push` ensures children are accurate before recursing. Results from one or both children merge accurately because addition and min/max are associative over disjoint ranges.

Hence every query returns the **exact sum/min/max of the range** after all preceding updates.

### Critical points not to skip

The proof relies on:

- `ADD` and `SET` tags being **composed in the right order**.
- Aggregates being **applied immediately** at fully covered nodes.
- **Pushing before** descending deeper.
- **Pulling after** partial updates.
- Contiguous ranges with a compatible merge structure.

If any one of these is missing, the O(log n) time bound may still hold while **answers become wrong**.

## 19. Complexity analysis

Suppose `n≥1` and there are q update/query commands.

| Step | Time | Extra memory |
|---|---|---|
| Build tree from array | O(n) | O(n) |
| Range add | O(log n) | O(log n) recursion stack |
| Range assign | O(log n) | O(log n) recursion stack |
| Range sum/min/max | O(log n) | O(log n) recursion stack |
| Point query | O(log n) | O(log n) stack |
| Export all n points via n queries | O(n log n) | O(n) for output |
| Process q arbitrary commands | O(n+q log n) total | O(n) for tree |

The tree uses five `long[]` arrays: `sum`, `min`, `max`, `addTag`, `setTag`; and one `boolean[] hasSet`, each of size O(n). Hence:

\[
\boxed{\text{Tree memory}=O(n).}
\]

If exporting the entire logical array, you can traverse the whole tree pushing tags down to leaves in O(n) time, though the example queries point-by-point for simplicity, taking O(n log n).

### Why isn't it O(log² n)?

A range query does **not** run a separate O(log n) search for each node on O(log n) paths; it visits relevant nodes directly in one recursion. The total number of visited nodes for a contiguous interval is O(log n), giving O(log n) time.

More complex problems where each node holds an inner structure queried in O(log n) can take O(log² n), but that is **not** the cost of this sum/min/max tree with `ADD`/`SET` tags.

## 20. Edge cases to handle

| Case | Correct behavior |
|---|---|
| `n=1` | Tree has one leaf; queries/updates still work |
| `n=0` | Java code rejects since min/max on an empty array is undefined |
| \([l,r]=[0,n-1]\) | Update covers root, no immediate descent to leaves needed |
| \([l,r]=[i,i]\) | Single element only |
| `ADD(0)` | Leaves values unchanged; can keep or skip tag as optimization |
| `SET(0)` | Must truly execute; never treat as "no tag" |
| Negative `ADD` | `sum`/`min`/`max` decrease accordingly |
| Negative `SET` | `sum=value·len`, `min=max=value` |
| Multiple overlapping `ADD`s | Sum deltas properly |
| `SET` then `ADD` | Compose into `SET(v+d)` |
| `ADD` then `SET` | Keep only the new `SET` |
| `SET` then `SET` | Latest `SET` wins |
| Disjoint ranges | Non-overlapping regions remain untouched |
| Negative index, index `>n−1` | Throw range error |
| `l>r` | Throw error; do not auto-swap in API |
| Addition sum exceeding `long` | Detect or use wider type |
| Query after many unpushed updates | Must return right answer via applied aggregates and push when needed |
| Full-range mix of assigns/adds | Composed tag matches true command order |

### Note on overlapping updates

Example:

~~~text
a = [0,0,0,0]
add(0,3,5)       -> [5,5,5,5]
assign(1,2,1)    -> [5,1,1,5]
add(2,3,-2)      -> [5,1,-1,3]
~~~

Omitting `push` before assigning `[1,2]` leaves children unaware of the root's +5 addition, corrupting aggregates on `pull`.

### No "empty state" for valid queries

The code only accepts \([l,r]\) with `l≤r`. Hence a `Stats` instance always represents **at least one element**, avoiding an artificial identity with `min=+∞` and `max=−∞` in the public API.

If empty ranges must be supported, explicitly define empty-range sum/min/max per application requirements and update the query method consistently.

## 21. Comparison with Fenwick Tree and Difference Array

| Requirement | Typical suitable choice | Notes |
|---|---|---|
| Many range adds, then read final array | Difference array | O(1) per update, O(n) final scan; offline |
| Prefix sum queries, point updates | Fenwick Tree | O(log n), compact structure |
| Range add and range sum | Two Fenwick Trees or lazy segment tree | Both can achieve O(log n) |
| Interleaved range assign and range add | Lazy segment tree | Clean `SET`/`ADD` tag composition |
| Range add and min/max queries | Lazy segment tree | Min/max aggregates respond in O(1) to `ADD` |
| Range assign and sum/min/max queries | Lazy segment tree | `APPLY SET` replaces aggregates directly |
| Queries only on unchanging array | Prefix sum, sparse table, segment tree by op | Lazy not necessarily needed |
| Point updates and range queries | Regular segment tree | Lazy not required |
| Huge coordinate domain, sparse points | Dynamic/sparse segment tree | Allocate nodes on demand; still analyze bounds |
| Multiple historical versions required | Persistent segment tree with proper tags | More complex design; not automatic from current code |

**Difference arrays** excel when all updates can be batched and no intermediate queries are needed. **Fenwick Trees** are compact when only addition and sums are needed. Lazy segment trees shine when **multiple aggregate types and multiple range update types** are required.

### Not every operation has an O(1) tag

An `ADD` tag works cleanly for sum/min/max. Yet if you want both **range chmin** (\(\min(a_i,x)\)) and range sum queries, the new sum cannot be deduced solely from `(sum,min,max)` in general.

Harder problems may require **Segment Tree Beats**, tracking metadata like second-max and max-frequency, or a different structure. Do not treat `ADD`/`SET` as a "magic template" for every range update.

## 22. Common mistakes

1. **Forgetting to update `sum`/`min`/`max` immediately in `apply`**, causing full-cover queries to return stale numbers.
2. **Adding again to parent aggregates during `push`**, double-applying updates.
3. **Forgetting `push` before partially visiting a node**, reading stale children.
4. **Forgetting `pull` after a partial update**, leaving parent aggregates stale.
5. **Using `setTag=0` to signify no `SET`**, dropping `SET(0)`.
6. **Keeping old `addTag` when a new `SET` arrives**, causing old additions to run after the assignment.
7. **Adding `ADD` after `SET` into `addTag` inconsistently**, pushing in the wrong order.
8. **Composing `ADD` then `SET` as `SET(v+d)`**, when the new `SET` must overwrite.
9. **Composing `SET` then `ADD` as `SET(v)`**, dropping `d`.
10. **Pushing tags to children in the wrong order**, applying later commands before earlier ones.
11. **Forgetting to clear parent tags after `push`**, re-applying updates on future pushes.
12. **Calling `push` on a leaf and accessing nonexistent children**, causing index/recursion bugs.
13. **Computing `len` as `R−L` instead of `R−L+1`**, corrupting sums after range updates.
14. **Confusing closed `[l,r]` with half-open `[l,r)`**, causing off-by-one bugs.
15. **Confusing 0-based with 1-based indices**, querying/updating wrong positions.
16. **Not rejecting `l>r`**, letting the tree return arbitrary garbage.
17. **Testing only `sum` and skipping `min`/`max`**, missing aggregate apply bugs.
18. **Using `Long.MAX_VALUE` sentinel for empty state without distinguishing real extreme values**, breaking when real data holds that value.
19. **Forgetting `min`/`max` on `SET(v)`**, leaving pre-assign extrema.
20. **Assuming negative `ADD` swaps min and max**, when shifting every element by the same constant preserves order so both add `delta`.
21. **Updating non-overlapping ranges by descending into both children anyway**, adding cost/bugs.
22. **Forgetting to recompute parent when only one child updates**, leaving parent stale.
23. **Treating `query` with `push` as internally read-only**, causing race conditions under multithreading.
24. **Using `long` without checking `delta·len` overflow**, risking silent wrap-around.
25. **Checking overflow only on the final sum rather than before multiplying**, after overflow already happened.
26. **Continuing to use the tree after an exception mid-update without rollback**, reading partially mutated state.
27. **Allocating `new long[4*n]` when `4*n` overflows `int`**, yielding a negative array size.
28. **Confusing O(log n) per operation with O(n) for all q commands**, forgetting `q log n`.
29. **Claiming both range updates and range queries on static prefix sums are O(1)**, ignoring prefix rebuild cost.
30. **Using a difference array and expecting immediate O(1) queries between updates**, violating the offline model.
31. **Using a single Fenwick tree for range assign + sum without proving how**, dropping assignment semantics.
32. **Calling `SET` and `ADD` commutative**, making results depend on wrong execution order.
33. **Testing only one update at a time**, missing composition bugs across overlapping commands.
34. **Testing only positive arrays**, missing negative `ADD` and negative `SET`.
35. **Not testing `SET(0)` and `ADD(0)`**, missing special tag cases.
36. **Not checking that the source array stays intact**, violating the wrapper contract.
37. **Failing to distinguish accurate node aggregates from unsynchronized children**, misunderstanding lazy propagation.
38. **Assuming every update can apply to aggregates in O(1)**, misapplying to range chmin, gcd, or histograms.
39. **Initializing max/min to the first element before computing the right segment**, corrupting queries.
40. **Changing merge from sum to min while forgetting to update `apply` and tags**, breaking correctness.
41. **Adding `delta` to `sum` without multiplying by `len`**, failing on ranges longer than 1.
42. **Querying both children even when the query intersects only one**, wasting work or creating empty `Stats`.
43. **Merging statistics from two overlapping segments**, double-counting elements.
44. **Failing to restrict updates to valid index bounds**, reading out of array bounds.
45. **Evaluating only speed on small inputs and claiming bug-freedom**, lacking invariant proofs and multi-step tests.

## 23. Exercises and self-check questions

**Exercise 1.** What problem does a segment tree with lazy propagation solve?

*Answer:* Updating an entire contiguous range without touching every individual element immediately, while still answering interleaved range queries.

**Exercise 2.** What must node p representing `[L,R]` store to support sum/min/max?

*Answer:* The sum, minimum, and maximum of that range.

**Exercise 3.** If d is added to every element of a segment of length `len`, by how much does `sum` change?

*Answer:* **`d·len`**.

**Exercise 4.** Under the same addition, how do `min` and `max` change?

*Answer:* Both increase by **`d`**.

**Exercise 5.** If the whole segment is assigned v, what do `sum`/`min`/`max` become?

*Answer:* \(\boxed{sum=v\cdot len,\ min=max=v}\).

**Exercise 6.** Why must a separate `hasSet` flag be stored?

*Answer:* Because `SET(0)` is a valid assignment; 0 cannot serve as a "no tag" sentinel.

**Exercise 7.** What do `SET(3)` followed by `ADD(4)` compose into?

*Answer:* **`SET(7)`**.

**Exercise 8.** What do `ADD(4)` followed by `SET(3)` compose into?

*Answer:* **`SET(3)`**.

**Exercise 9.** What do `ADD(2)` followed by `ADD(−5)` compose into?

*Answer:* **`ADD(−3)`**.

**Exercise 10.** What do `SET(9)` followed by `SET(−1)` compose into?

*Answer:* **`SET(−1)`**.

**Exercise 11.** What does `apply` do?

*Answer:* Immediately updates the node's aggregates and composes the pending tag for children.

**Exercise 12.** What does `push` do?

*Answer:* Forwards pending tags from parent to both children in chronological order, then clears the parent's tags.

**Exercise 13.** What does `pull` do?

*Answer:* Merges `sum`/`min`/`max` from both children to recompute the parent after a partial update.

**Exercise 14.** If an update completely covers node `[L,R]`, must it visit all leaves?

*Answer:* No; apply to the node, record the tag, and return from that recursion branch.

**Exercise 15.** When a query completely covers a node holding an unpushed tag, can the node's aggregates be returned immediately?

*Answer:* **Yes**, because the node's aggregates were already updated by `apply`.

**Exercise 16.** When a query covers only part of a node with a pending tag, what must happen before descending to children?

*Answer:* **Push** the tag to synchronize both children.

**Exercise 17.** How much time does building the segment tree take?

*Answer:* **O(n)**.

**Exercise 18.** What is the complexity of `rangeAdd` and `rangeAssign` in this design?

*Answer:* **O(log n)** per operation.

**Exercise 19.** What is the cost of `rangeSum`/`min`/`max`?

*Answer:* **O(log n)** per range query.

**Exercise 20.** For n elements and q operations, what is the total time?

*Answer:* \(O(n+q\log n)\).

**Exercise 21.** What is the asymptotic memory of a tree with `O(4n)` arrays?

*Answer:* **O(n)**.

**Exercise 22.** Given `[1,2,3,4]`, `add(1,3,+2)`, what does the array become?

*Answer:* **`[1,4,5,6]`**.

**Exercise 23.** Next, `assign(0,2,0)`, what does the array become?

*Answer:* **`[0,0,0,6]`**.

**Exercise 24.** Next, `query(0,3)`, what are `sum`/`min`/`max`?

*Answer:* **`6, 0, 6`**.

**Exercise 25.** If we want to add to many ranges and only print the array after all updates, do we need a segment tree?

*Answer:* Not necessarily; **difference array + prefix sum** can be simpler and faster.

**Exercise 26.** If we need to answer queries between updates, is a static prefix sum enough?

*Answer:* No; we must update the structure or use a dynamic solution like a segment tree.

**Exercise 27.** Given a range with `min=-2, max=8`, after `ADD(-5)` what are `min`/`max`?

*Answer:* **`−7` and `3`**.

**Exercise 28.** Given a range of length 4, after `SET(-3)`, what is the sum?

*Answer:* **`−12`**.

**Exercise 29.** Why do `SET` and `ADD` not commute?

*Answer:* Because a newer `SET` wipes out prior values, whereas a newer `ADD` shifts an already-assigned value.

**Exercise 30.** If `Math.multiplyExact` throws during a range update, is the demo code considered rolled back to its initial state?

*Answer:* **No**. Arithmetic exceptions do not provide atomicity for the whole update; separate rollback/validation design is required.

**Exercise 31.** Why must random tests include many overlapping `SET` and `ADD` commands?

*Answer:* To expose chronological tag composition bugs that single-command tests miss.

**Exercise 32.** Does a point query \([i,i]\) return the current value of `a[i]`?

*Answer:* Yes; sum, min, and max of a single-element range all equal `a[i]`.

**Exercise 33.** Does this lazy segment tree automatically support range chmin + range sum?

*Answer:* No. Different aggregates/tags and potentially Segment Tree Beats are needed.

**Exercise 34.** If `query` performs `push`, can multiple queries run concurrently without synchronization on the same tree?

*Answer:* Do not assume thread safety; `query` can mutate internal arrays, so proper synchronization is needed.

**Exercise 35.** If 1-based indexing is used instead of 0-based, what must change?

*Answer:* Consistently adjust bounds and segment-splitting rules, or convert inputs to 0-based before calling the API.

**Summary:** Lazy propagation lets segment trees perform **range updates and range queries in O(log n)** by **applying directly to aggregates of fully covered nodes**, **storing tags to defer child updates**, **pushing when descending**, and **pulling on partial updates**. When supporting both **range assign** and **range add**, tag composition is noncommutative: **a new `SET` overwrites older tags; `ADD` after `SET` becomes `SET(v+d)`; `ADD` after `ADD` accumulates**. Each node stores `sum`/`min`/`max` and `hasSet`/`setTag`/`addTag`, where a separate flag for `SET` is vital for handling **`SET(0)`**. The Java 17 program demonstrates closed 0-based range operations, overflow detection, and slow-array comparison across 4,980 exhaustive updates, 28,380 queries, and 97,500 multi-step operations. Distinguish **updated logical state** from **unsynchronized children**, and choose a lazy tree when **interleaved updates and queries** are truly needed; if updates can simply be batched offline, simpler tools like difference arrays may be more appropriate.
