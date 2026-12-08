# Fibonacci Heaps, Lazy Updates, and Amortized Guarantees

A binary heap is a popular choice for priority queues because insertions and minimum extractions both take `O(log n)` time, while peeking the minimum is `O(1)`. However, in certain graph algorithms, **decreasing a priority key (`decrease-key`)** can happen very frequently. If every call must walk up the heap's height, cumulative cost can become substantial.

A **Fibonacci heap** is designed to give `decrease-key` an **amortized `O(1)`** cost while also supporting `insert` and `meld` in amortized `O(1)`. The central idea is to **defer part of the structural work**: instead of immediately merging trees after every insertion, equal-degree trees are consolidated when extracting the minimum. When a node loses a child, it is cut only when necessary; cascading cuts are controlled by mark bits and potential analysis.

This lesson belongs to the **Heaps and Priority Queues** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data-structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while studying invariants, operations, and time/space complexity to choose suitable structures. This lesson focuses on **Fibonacci heap structure, lazy updates, and amortized analysis**, particularly the potential method.

## 1. Learning Objectives

After this lesson, you can:

1. Describe a Fibonacci heap as a collection of heap-ordered trees with a root list and a minimum pointer.
2. Explain why the structure defers consolidation after `insert` and `meld`.
3. Describe `extract-min`, merging trees of the same degree, and updating the minimum pointer.
4. Explain `cut` and `cascading cut`, along with the role of the `mark` bit.
5. Distinguish the actual worst-case complexity of a single operation from **amortized complexity** over a sequence of operations.
6. Use the potential function `Φ(H)=t(H)+2m(H)` to explain amortized bounds.
7. Understand why the maximum degree of a node is `O(log n)` via its relation to Fibonacci numbers.
8. Distinguish lazy consolidation in a Fibonacci heap from lazy invalidation using stale entries in a priority queue.
9. Compare Fibonacci heaps with binary heaps and choose structures by workload.
10. Recognize applications of `decrease-key` in Dijkstra's and Prim's algorithms.

## 2. Why Isn't a Binary Heap Optimal for Every Workload?

For a binary min-heap:

| Operation | Complexity |
|---|---:|
| `find-min` / `peek` | `O(1)` |
| `insert` | `O(log n)` |
| `extract-min` | `O(log n)` |
| `decrease-key` with handle | `O(log n)` |
| `meld` two heaps | Typically `O(n)` if merging and rebuilding |

In Dijkstra's algorithm, a vertex's tentative distance can be improved many times before it is settled. Each shorter path discovered can trigger `decrease-key`. On dense graphs with many edges, the number of key decreases can approach `O(E)`, where `E` is the edge count.

A Fibonacci heap lowers the amortized cost of this operation to `O(1)`. In return, the structure is more complex, uses more pointers, and typically carries larger constant factors than a binary heap.

**Key point:** A Fibonacci heap does not make every operation faster than a binary heap. It shines primarily in theoretical bounds when workloads feature heavy `decrease-key` and/or `meld`.

## 3. Overall Structure of a Fibonacci Heap

A Fibonacci heap is not a single tree. It is a **collection of heap-ordered trees**.

A heap typically stores:

```text
FibonacciHeap:
    min        // pointer to the root with the smallest key
    n          // total number of nodes
    root_list  // circular doubly linked list of roots

Node:
    key
    value
    parent
    child
    left
    right
    degree
    mark
```

Meaning:

- `min`: points to the root with the smallest key under the comparator.
- `n`: current number of nodes in the heap.
- `root_list`: circular doubly linked list holding all roots.
- `parent`: parent node; roots have `parent = None`.
- `child`: an arbitrary child node (or `None` if childless).
- `left`, `right`: sibling links in a circular doubly linked list at the same level.
- `degree`: number of direct children.
- `mark`: indicates whether a non-root node has lost at least one child since it last became a child of another node.

Trees satisfy **min-heap order**: a parent's key is no greater than any child's key. Consequently, the minimum of the entire heap always sits at a root; the `min` pointer lets us read it directly.

### Circular Doubly Linked Lists

Both the root list and child lists are typically circular doubly linked lists:

```text
       +-------------------------------+
       |                               |
       v                               |
    [A] <----> [B] <----> [C] <----> [D]
     ^                                 |
     +---------------------------------+

Any node can be spliced out of a list or spliced into
another list with a constant number of pointer updates.
```

As a result, cutting a node from its sibling list or concatenating two root lists takes `O(1)` pointer assignments once a handle to the node is known.

## 4. Invariants of a Fibonacci Heap

A Fibonacci heap maintains these invariants:

1. **Heap order:** every parent node has a key no greater than its children's keys (in a min-heap).
2. **Root list:** every node without a parent resides in the root list.
3. **Child list:** every child node appears exactly once in its parent's child list.
4. **Degree:** `degree(x)` equals `x`'s actual number of direct children.
5. **Minimum pointer:** if the heap is non-empty, `min` points to a root with the smallest key.
6. **Mark:** roots need not be marked; non-root nodes become marked after losing their first child.
7. **Node count:** `n` equals the total number of nodes across all trees.

There is no requirement that trees share the same height or degree. A Fibonacci heap may keep many root trees for a while; reducing the number of trees is deferred until `extract-min`.

## 5. The Lazy Consolidation Idea

In a binary heap, every insert must sift up to place the element inside a single complete tree.

In a Fibonacci heap, insertion is simpler:

1. Create a singleton node with no children.
2. Add that node to the root list.
3. If the new key is smaller than `min`, update `min`.
4. Increment `n`.

No tree merging, no searching deeper levels. After many inserts, the root list may contain many single-node trees.

**Lazy consolidation** means deferring the merging of trees until `extract-min`. When retrieving the minimum, the algorithm groups roots of equal degree to bound the remaining number of trees.

```text
After several inserts:

Root list:
  [4] <-> [9] <-> [2] <-> [7] <-> [5]
          min = [2]

No need to merge trees immediately.

On extract-min:
  - remove root [2]
  - promote [2]'s children to root list
  - merge roots with matching degrees
  - find new min
```

This is a form of **deferred work**: inserts are cheap, while `extract-min` absorbs the accumulated consolidation cost.

## 6. Insert and Find-Min

### Insert

Pseudocode:

```text
INSERT(H, key, value):
    x = new singleton node(key, value)
    add x to H.root_list

    if H.min == NIL or x.key < H.min.key:
        H.min = x

    H.n = H.n + 1
    return handle(x)
```

The new node has:

- `parent = None`
- `child = None`
- `degree = 0`
- `mark = false`

Insert requires a constant number of pointer updates and one key comparison. Actual time is `O(1)`.

### Find-Min

```text
FIND-MIN(H):
    return H.min
```

Because `min` is kept current across insert, meld, decrease-key, and extract-min, this operation runs in `O(1)` worst-case time.

## 7. Meld: Merging Two Fibonacci Heaps

Suppose two heaps `H1` and `H2` share the same comparator and hold disjoint node sets. We can:

1. Concatenate the root lists of `H1` and `H2` into one circular list.
2. Pick the smaller minimum pointer between `H1.min` and `H2.min`.
3. Add node counts.

```text
MELD(H1, H2):
    H.root_list = concatenate(H1.root_list, H2.root_list)
    H.min = smaller(H1.min, H2.min)
    H.n = H1.n + H2.n
    return H
```

With circular doubly linked lists, concatenating two root lists takes `O(1)` updates. Immediate consolidation is unnecessary. Hence `meld` costs `O(1)` actual time and `O(1)` amortized time.

The API must specify ownership after melding: can `H1` and `H2` still be used independently, or are they consumed/invalidated? Never let two heaps manage the same node after melding.

## 8. Extract-Min: Removing the Minimum Root and Consolidating

`extract-min` is the more involved operation:

1. Save node `z = H.min`.
2. Promote all children of `z` to the root list; set their `parent` to `None` and `mark=false`.
3. Remove `z` from the root list.
4. If no roots remain, set `min=None`.
5. If roots remain, run consolidation to link roots of matching degree.
6. Scan the post-consolidation root list to find the new minimum.
7. Decrement `n` and return `z`'s entry.

### Why Merge Roots of Equal Degree?

If two roots share degree `d`, we can **link** them: the root with the larger key becomes a child of the root with the smaller key. The new root's degree increases by one.

```text
Before link (same degree):

      3                 8
    /   \             /   \
   ...  ...          ...  ...

After link:

          3
       /  |  \
      ... ... 8
               / \
             ... ...

The root with the smaller key stays parent.
```

After consolidation, at most one root remains per degree. Because the maximum degree is `O(log n)`, the root count after consolidation is also `O(log n)`.

## 9. Consolidation with a Degree Table

We use a temporary array `A`, where `A[d]` holds a root of degree `d` if one has been seen.

High-level pseudocode:

```text
CONSOLIDATE(H):
    A = empty array indexed by degree

    for each root w in a snapshot of H.root_list:
        if w.parent != NIL:
            continue
        x = w
        d = x.degree

        while A[d] is not empty:
            y = A[d]
            if y.key < x.key:
                swap(x, y)
            link(y, x)
            A[d] = empty
            d = x.degree

        A[d] = x

    rebuild H.root_list from all non-empty A[d]
    H.min = the root with smallest key
```

In practice, be careful when iterating the root list because linking mutates the list. Taking a snapshot of the initial roots or iterating carefully ensures no unprocessed root is skipped.

`link(y, x)` must:

- Remove `y` from the root list.
- Set `y.parent = x`.
- Insert `y` into `x`'s child list.
- Increment `x.degree`.
- Set `y.mark = false`.

Link two roots only when they share the same degree, keeping the root with the smaller key as parent to preserve heap order.

## 10. Cut: Detaching a Node from Its Parent

When decreasing the key of node `x`, the new key may become smaller than its parent `y`'s key. Leaving `x` as a child would violate heap order.

We **cut** `x` from `y`:

1. Remove `x` from `y`'s child list.
2. Decrement `y.degree`.
3. Set `x.parent=None`.
4. Set `x.mark=false`.
5. Add `x` to the root list.
6. Update `min` if necessary.

```text
CUT(H, x, y):
    remove x from y.child_list
    y.degree = y.degree - 1
    x.parent = NIL
    x.mark = false
    add x to H.root_list
```

Thanks to circular doubly linked lists, detaching and splicing a node whose position is known runs in `O(1)`.

## 11. Mark and Cascading Cut

A Fibonacci heap allows a non-root node to lose **one child** without being cut from its parent. On its first child loss, we set `mark=true`.

If an already-marked node loses another child, we cut that node from its parent and move it to the root list. Then we check its parent in turn. This process can propagate upward across multiple levels and is called a **cascading cut**.

Rule:

- Unmarked non-root loses its first child → mark it.
- Marked node loses another child → cut that node, then continue checking its parent.
- A cut node becomes a root and its mark resets to `false`.

Pseudocode:

```text
CASCADING-CUT(H, y):
    z = y.parent

    if z != NIL:
        if y.mark == false:
            y.mark = true
        else:
            CUT(H, y, z)
            CASCADING-CUT(H, z)
```

`mark` records that a node has lost one child since last becoming a child of a parent. Limiting loss to at most one child before being cut lets us prove that a degree-`k` node must root a sufficiently large subtree, thereby bounding the maximum degree.

## 12. Decrease-Key

`decrease-key` requires a handle to the node to update:

1. Check that the new key is not larger than the old key under the min-heap convention.
2. Assign the new key.
3. If the node has a parent and the new key is smaller than the parent's key, cut the node.
4. Call cascading cut on the old parent.
5. If the new key is smaller than `H.min.key`, update `H.min`.

```text
DECREASE-KEY(H, x, new_key):
    if new_key > x.key:
        error "new key is larger"

    x.key = new_key
    y = x.parent

    if y != NIL and x.key < y.key:
        CUT(H, x, y)
        CASCADING-CUT(H, y)

    if H.min == NIL or x.key < H.min.key:
        H.min = x
```

If node `x` is already a root, no cut is needed. If the new key is still no smaller than its parent's key, heap order holds and no structural change occurs.

A single `decrease-key` can trigger many cascading cuts in the worst case, yet its **amortized** cost is `O(1)`. This is the signature result of the Fibonacci heap.

## 13. Potential Function: Accounting for Deferred Work

For amortized analysis, define:

\[
\boxed{\Phi(H)=t(H)+2m(H)}
\]

Where:

- `t(H)`: number of roots currently in the root list.
- `m(H)`: number of non-root nodes currently marked (`mark=true`).

The potential function is always non-negative:

\[
\Phi(H)\ge 0.
\]

Intuition:

- More roots mean more unmerged trees; `extract-min` may have extra work to do.
- More marked nodes mean nodes that have already lost a child and may trigger cascading cuts later.
- The factor of `2` stores enough "credit" to pay for cascading cuts.

The amortized cost of the `i`-th operation is defined as:

\[
\boxed{\hat c_i=c_i+\Phi(H_i)-\Phi(H_{i-1})}
\]

where `c_i` is actual cost, `H_{i-1}` is the prior state, and `H_i` is the post-operation state.

If an operation does lots of actual work while dropping potential sharply, its amortized cost stays small. If an operation is cheap yet raises potential, it "deposits credit" for future operations.

## 14. Why Does Total Amortized Cost Bound Total Actual Cost?

Summing the definition over `N` operations:

\[
\sum_{i=1}^{N}\hat c_i
=\sum_{i=1}^{N}c_i+\Phi(H_N)-\Phi(H_0).
\]

Rearranging:

\[
\sum_{i=1}^{N}c_i
=\sum_{i=1}^{N}\hat c_i+\Phi(H_0)-\Phi(H_N).
\]

Since `Φ(H_N) ≥ 0`:

\[
\boxed{
\sum_{i=1}^{N}c_i
\le
\sum_{i=1}^{N}\hat c_i+\Phi(H_0)
}
\]

If the heap starts empty, `Φ(H_0)=0`. Thus if the total amortized cost of an operation sequence is `O(f(N))`, the total actual cost is also `O(f(N))`.

**Amortized does not mean every individual operation runs within that bound.** It bounds the total cost over a sequence of operations; a single operation may still be more expensive than the amortized bound.

## 15. Amortized Analysis of Insert and Meld

### Insert

Insert creates one new root:

- Actual cost `c_i=O(1)`.
- Root count increases by one: `Δt=+1`.
- Marked node count unchanged: `Δm=0`.

Therefore:

\[
\Delta\Phi=1,\qquad
\hat c_i=O(1)+1=O(1).
\]

Insert has amortized cost `O(1)`.

### Meld

Given two disjoint heaps with compatible comparators:

- Concatenating two root lists takes `O(1)`.
- Choosing the new minimum takes `O(1)`.
- Resulting root count and marked count equal the sums from both input heaps.

Hence the resulting potential equals the sum of input potentials; no consolidation fee is paid at meld time. Meld costs `O(1)` amortized (and `O(1)` list splices in the pointer model).

## 16. Amortized Analysis of Decrease-Key

Suppose one `decrease-key` performs `c` cuts, counting the initial cut of the target node if it occurs.

Each cut:

- Increases root count by one, so `t` grows by `c`.
- Unmarks every marked node that gets cut, reducing `m`.
- When cascading stops at an unmarked node, that node may get marked, increasing `m` by at most one.

With `c` cuts, among the cut nodes at most `c−1` were previously marked (the cascading nodes); one final stopping node may become newly marked. Therefore:

\[
\Delta m\le 1-(c-1)=2-c.
\]

It follows that:

\[
\Delta\Phi=\Delta t+2\Delta m
\le c+2(2-c)=4-c.
\]

In a cost model charging a constant number of units per cut and mark operation, actual cost is bounded by the number of cuts plus a fixed constant:

\[
c_i\le c+c_0.
\]

Combining with the potential change:

\[
\hat c_i=c_i+\Delta\Phi
\le (c+c_0)+(4-c)=c_0+4=O(1).
\]

Here is the intuition behind the analysis: cascading cuts spend real time, yet previously accumulated marks provide potential credit that pays for that work.

## 17. Why Is Extract-Min Amortized O(log n)?

Before consolidation, the root list may contain `t` roots, even `Θ(n)` roots after many inserts.

`extract-min` may have to:

- Remove the minimum root.
- Promote its children to the root list.
- Scan the root list.
- Link roots of matching degree.
- Locate the new minimum.

Actual cost has the form `O(t + D(n))`, where `D(n)` is the maximum degree of any node. After consolidation, each degree has at most one root, so at most `O(D(n))` roots remain.

Potential drops because root count drops:

- Before the operation there are `t` roots.
- After consolidation there are at most `D(n)+1` roots.
- Promoting the minimum's children and linking roots are accounted for in the final root count; linking reduces the root count.
- Marks on the minimum's children are cleared upon becoming roots, never increasing the mark count.

Thus the potential change contains a negative term roughly `-(t - D(n))`, canceling the cost of scanning the root list. After canceling the `t`-dependent term, we are left with:

\[
\boxed{\hat c_{\mathrm{extract-min}}=O(D(n)).}
\]

In the next section, we prove `D(n)=O(log n)`. Therefore:

\[
\boxed{\hat c_{\mathrm{extract-min}}=O(\log n).}
\]

A single `extract-min` call can still cost `O(n)` when the root list is huge; the logarithmic bound is an **amortized** bound over a sequence of operations.

## 18. Why Is the Maximum Degree Only O(log n)?

The tricky part is that a Fibonacci heap does not enforce height-balanced trees. Yet the mark/cascading-cut rule guarantees that **any node of degree `k` must have a subtree whose size grows at least like the Fibonacci sequence**.

Let the children of a node `x`, in the order they were linked to `x`, be `y1, y2, ..., yk`.

- The first child has degree at least `0`.
- The second child has degree at least `0`.
- When the `i`-th child was linked, `x` already had at least `i−1` children. Two linked roots must have equal degree, so the new child had degree at least `i−1` at link time.
- After becoming a child of `x`, it can lose at most one child while remaining attached. If it lost a second child, cascading cut would detach it from `x`.
- Therefore, the current degree of `yi` is at least `max(0, i−2)`.

Let `S(k)` be the minimum number of nodes in any rooted tree of degree `k`. From the child degree bounds:

\[
S(0)=1,\quad S(1)\ge2,
\]

and for `k≥2`:

\[
S(k)\ge 1+\sum_{i=1}^{k}S(\max(0,i-2)).
\]

First few values:

| Degree `k` | Minimum Nodes `S(k)` | Corresponding Fibonacci Number |
|---:|---:|---:|
| 0 | 1 | `F2 = 1` |
| 1 | 2 | `F3 = 2` |
| 2 | 3 | `F4 = 3` |
| 3 | 5 | `F5 = 5` |
| 4 | 8 | `F6 = 8` |
| 5 | 13 | `F7 = 13` |

This yields the bound:

\[
S(k)\ge F_{k+2}.
\]

Fibonacci numbers grow exponentially with the golden ratio `φ=(1+√5)/2`. If the heap has `n` nodes:

\[
n\ge F_{D+2}\approx \frac{\varphi^{D+2}}{\sqrt5}.
\]

Taking logarithms:

\[
\boxed{D(n)=O(\log_{\varphi} n)=O(\log n).}
\]

This is why the Fibonacci heap is named after the Fibonacci sequence: the **node degree bound** is proved via the growth rate of these numbers.

## 19. Amortized Complexity Table

For a standard Fibonacci heap:

| Operation | Amortized Cost | Notes |
|---|---:|---|
| `make-heap` | `O(1)` | Create empty heap |
| `find-min` | `O(1)` | Read `min` pointer |
| `insert` | `O(1)` | Add a root, defer consolidation |
| `meld` / `union` | `O(1)` | Concatenate compatible root lists |
| `decrease-key` | `O(1)` | May cascade cuts in actual execution |
| `extract-min` | `O(log n)` | Consolidate and bound degrees |
| `delete` | `O(log n)` | Typically decrease key to minimum then extract |
| Arbitrary search | `O(n)` | Heap order does not support fast arbitrary key lookup |

The bounds in this table are **amortized bounds**, except `find-min` which is also `O(1)` worst-case. Do not interpret "`decrease-key` is `O(1)`" to mean every call executes only a single assignment.

## 20. Deleting an Arbitrary Node

Given a handle to node `x`, one way to implement delete is:

1. Decrease `x`'s key below every other key (e.g., `−∞` in numeric domains).
2. Call `extract-min`.

```text
DELETE(H, x):
    DECREASE-KEY(H, x, NEGATIVE_INFINITY)
    EXTRACT-MIN(H)
```

Amortized cost:

\[
O(1)+O(\log n)=O(\log n).
\]

With general comparators lacking `−∞`, use a sentinel defined to precede every key or implement direct deletion with a handle. Never assume every data type has a negative infinity value.

Without a handle when only payload is known, finding the node can cost `O(n)`; the `O(log n)` delete bound excludes that arbitrary search step.

## 21. Lazy Consolidation vs. Lazy Invalidation

Both techniques defer work, yet they defer **two different kinds of work**:

| Technique | What Is Deferred? | When Is It Processed? | Cost / Risk |
|---|---|---|---|
| Lazy consolidation in Fibonacci heap | Merging roots of matching degree | On `extract-min` | Root list can grow large; extract-min must merge trees |
| Lazy invalidation in standard heap PQ | Removing/updating stale entries | When stale entry is popped | Heap can hold many stale entries and use extra memory |

### Lazy Invalidation with a Binary Heap

A Dijkstra implementation using `heapq` can avoid in-place key decreases:

1. When a vertex's distance improves, push a new entry.
2. Track best distances in a `dist` table.
3. Treat old entries as stale or canceled.
4. On pop, if the popped distance differs from `dist[v]`, skip it as outdated.

```python
import heapq


def dijkstra_lazy(graph, source):
    dist = {v: float("inf") for v in graph}
    dist[source] = 0
    heap = [(0, source)]

    while heap:
        popped_distance, u = heapq.heappop(heap)

        # Skip stale entry if dist[u] was already improved.
        if popped_distance != dist[u]:
            continue

        for v, weight in graph[u]:
            candidate = popped_distance + weight
            if candidate < dist[v]:
                dist[v] = candidate
                heapq.heappush(heap, (candidate, v))

    return dist
```

This is a **lazy duplicate/stale-entry strategy**, not a Fibonacci heap. It is simple and often effective in practice, though heap size can reach `O(E)` across relaxations; heap operation cost scales with actual heap size, not just vertex count `V`.

## 22. Fibonacci Heaps in Dijkstra and Prim

### Dijkstra

On graphs with non-negative edge weights, Dijkstra requires:

- `extract-min` to select the unsettled vertex with the smallest distance.
- `decrease-key` when discovering a shorter path to a vertex.

Using a Fibonacci heap:

- At most `V` inserts.
- `V` extract-mins.
- At most `O(E)` successful decrease-keys.

Total time:

\[
O(V)+O(V\log V)+O(E)=
\boxed{O(E+V\log V)}.
\]

With a binary heap, a handle-based decrease-key implementation yields `O((V+E)\log V)`; a lazy duplicate implementation can hold up to `E` entries in the heap, often written as `O((V+E)\log E)`.

### Prim

Prim's algorithm also maintains a key per vertex: the minimum edge weight connecting that vertex to the current spanning tree. When a lighter edge is found, it calls `decrease-key`.

With a Fibonacci heap, the theoretical bound for connected adjacency-list graphs is `O(E+V log V)`.

**Remember:** these bounds assume operations and structures are implemented properly; Dijkstra still requires non-negative weights. A Fibonacci heap does not alter graph algorithm correctness preconditions.

## 23. Fibonacci Heap vs. Binary Heap and Pairing Heap

| Criterion | Binary heap | Fibonacci heap | Pairing heap |
|---|---|---|---|
| Structure | Array-backed complete tree | Collection of pointer-based trees | Pointer-based tree |
| `find-min` | `O(1)` | `O(1)` | `O(1)` |
| `insert` | `O(log n)` worst-case | `O(1)` amortized | `O(1)` amortized in common analyses |
| `meld` | Usually not cheap | `O(1)` amortized | `O(1)` amortized |
| `decrease-key` | `O(log n)` | `O(1)` amortized | Often fast in practice; theoretical bound varies by variant |
| `extract-min` | `O(log n)` | `O(log n)` amortized | Amortized bound varies by variant |
| Memory and pointers | Compact, contiguous | Many pointers/metadata | Pointer-based, fewer rules than Fibonacci |
| Implementation complexity | Low | High | Medium |

Fibonacci heaps stand out in asymptotic bounds, yet in many real applications binary heaps or pairing heaps run faster thanks to better memory locality, fewer pointers, and simpler code.

## 24. When Is a Fibonacci Heap Worth Using?

Consider a Fibonacci heap when:

- The workload has vastly more `decrease-key` calls than `extract-min`.
- Frequent heap melding is required.
- Tight theoretical bounds matter, such as asymptotic Dijkstra/Prim analysis.
- Handles and node lifecycles can be managed cleanly.
- Pointer overhead and implementation complexity are acceptable.

Prefer a binary heap or simpler implementation when:

- `decrease-key` is rare or lazy duplicates suffice.
- Melding is unnecessary.
- Contiguous array storage for cache locality is desirable.
- The team needs code that is easy to test and maintain.
- Benchmarks show a simpler structure outperforms on the real workload.

Never pick based solely on one `O(1)` or `O(log n)` cell. Account for **operation ratios**, data sizes, memory, constant factors, and operational complexity.

## 25. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Consolidating after every insert | Loses `O(1)` amortized insert benefit | Defer consolidation until `extract-min` |
| Forgetting to update `min` on insert/decrease-key | `find-min` returns the wrong root | Compare and update `min` on every operation that can introduce a new minimum |
| Promoting min's children to roots while keeping old parent | Broken parent–child links | Set `parent=None`, `mark=false` |
| Linking two roots of different degrees | Consolidation breaks degree invariant | Link only when degrees match |
| Keeping the larger-key root as parent | Violates heap order | Smaller-key root must become parent |
| Forgetting to update degree on cut/link | Degree table uses stale degrees | Keep `degree` synced with direct child count |
| Not clearing `mark` when cutting a node | Potential and cascading cuts break | Nodes moved to root list must have `mark=false` |
| Cutting a node on its first lost child | Loses amortized benefit of marks | Mark on first loss, cut starting on subsequent loss |
| Skipping cascading cut when a marked node loses a child | Node can lose too many children, breaking degree bound | Recurse cascading cut up to parent |
| Thinking `decrease-key` is always `O(1)` worst-case | Ignores long cascading cut chains | Distinguish worst-case from amortized |
| Losing node handles | Cannot locate node for `decrease-key` | Return/track node handles or accept `O(n)` search |
| Using an inconsistent comparator | Heap order becomes ill-defined | Comparator must define a valid ordering |
| Confusing lazy consolidation with lazy invalidation | Misjudges memory and cost | Identify which work is being deferred |
| Choosing a structure solely by amortized bounds | Ignores constant factors and locality | Benchmark on real workloads |

## 26. Practice Exercises

**Exercise 1 — Structure.** Must a Fibonacci heap always contain just one tree?

**Hint:** No. It is a collection of heap-ordered trees connected via a root list.

**Exercise 2 — Insert.** Why does insert not require immediate consolidation?

**Hint:** The new node can become a singleton root; heap order stays valid and `min` updates in `O(1)`.

**Exercise 3 — Extract-min.** Why must this operation merge roots of matching degree?

**Hint:** Linking equal-degree roots bounds the number of roots and supports the logarithmic degree bound.

**Exercise 4 — Mark.** A non-root node loses its first child. What happens?

**Hint:** Set `mark=true`; do not cut the node from its parent yet.

**Exercise 5 — Cascading cut.** An already marked node loses another child. What does the algorithm do?

**Hint:** Cut the node from its parent, move it to the root list, clear its mark, and continue checking its parent.

**Exercise 6 — Potential.** Given a heap with 5 roots and 3 marked non-root nodes, what is the potential?

**Hint:** `Φ=5+2·3=11`.

**Exercise 7 — Amortized insert.** An insert adds one root and changes no marks. What is ΔΦ?

**Hint:** `+1`; actual cost is constant so amortized cost is `O(1)`.

**Exercise 8 — Decrease-key.** Why can multiple cuts still result in `O(1)` amortized cost?

**Hint:** Each cut increments root count yet unmarks cascading nodes; the potential drop offsets actual work proportional to the number of cuts.

**Exercise 9 — Degree bound.** What role does the rule "a node loses at most one child before being cut" play?

**Hint:** It establishes a lower bound on children's degrees in linking order, ensuring subtree sizes grow at least like Fibonacci numbers.

**Exercise 10 — Delete.** Why does deleting via `decrease-key` then `extract-min` cost `O(log n)` amortized?

**Hint:** `O(1)` amortized `decrease-key` plus `O(log n)` amortized `extract-min`.

**Exercise 11 — Lazy invalidation.** Dijkstra using `heapq` pushes multiple entries for the same vertex and skips stale entries on pop. Is that a Fibonacci heap?

**Hint:** No. That is a lazy duplicate/stale-entry strategy on a binary heap.

**Exercise 12 — Choosing a structure.** An application has heavy `decrease-key` and `meld` and needs strong worst-sequence bounds. Why consider a Fibonacci heap? When does a binary heap remain preferable?

**Hint:** Fibonacci heap offers `O(1)` amortized `decrease-key` and `meld`; a binary heap is simpler, tighter, and has better locality when those operations do not dominate.

## 27. Checklist When Analyzing or Selecting a Fibonacci Heap

Before implementing or adopting one, check:

1. **Comparator:** min-heap or max-heap, and is ordering consistent?
2. **Root list:** are all roots in a circular doubly linked list?
3. **Minimum pointer:** does `min` always point to the smallest root?
4. **Heap order:** is every parent key no greater than its children's keys?
5. **Degree:** does direct child count match the `degree` field?
6. **Mark:** does losing the first child mark the node, and does a subsequent loss trigger cascading cut?
7. **Cut:** is a cut node detached from its child list, parent's degree updated, and node promoted to root?
8. **Extract-min:** are children moved to the root list with marks cleared?
9. **Consolidation:** are only equal-degree roots linked, with the smaller root as parent?
10. **Meld:** do both heaps have compatible comparators with no shared node ownership?
11. **Handles:** do `decrease-key`/`delete` target the exact intended node?
12. **Potential:** are we using `Φ=t+2m` and distinguishing actual vs. amortized cost?
13. **Degree bound:** are Fibonacci properties used to prove `D(n)=O(log n)`?
14. **Workload:** are there enough `decrease-key`/`meld` calls for theoretical gains to matter?
15. **Lazy strategy:** are we deferring consolidation or holding stale entries?

## 28. Summary

**A Fibonacci heap is a collection of heap-ordered trees using a root list, minimum pointer, degrees, and marks to defer restructuring.** `insert` and `meld` simply splice root lists; `extract-min` performs consolidation. When `decrease-key` breaks heap order, the node is cut; if its parent is already marked, cascading cuts promote nodes up to the root list.

The amortized guarantees are explained by the potential function:

\[
\Phi(H)=t(H)+2m(H),
\]

where `t` is the root count and `m` is the number of marked non-root nodes. `insert`, `meld`, and `decrease-key` cost `O(1)` amortized; `extract-min` and `delete` cost `O(log n)` amortized. Maximum degree is `O(log n)` because a degree-`k` node's subtree has size at least on the order of the Fibonacci number `F(k+2)`.

**Amortized bounds guarantee the total cost of an operation sequence, not a small worst-case bound for every individual call.** Fibonacci heaps excel when `decrease-key` and `meld` occur heavily, yet pointer overhead and implementation complexity mean binary heaps or lazy invalidation remain practical defaults in many applications. Choose based on workload, contract, and measured cost.
