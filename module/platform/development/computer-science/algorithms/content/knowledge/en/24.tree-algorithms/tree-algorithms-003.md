# Euler Tour to Flatten Subtrees into Ranges

**Euler tour to flatten subtrees into ranges** is a technique that assigns each vertex of a **rooted tree** a contiguous position in DFS order so that **every vertex in the subtree of u lies inside a single contiguous segment** of the new array. After this transformation, operations such as *computing a subtree's value sum*, *adding a value to all vertices in a subtree*, or *updating a single vertex's value* can be handled by array data structures like **prefix sums, Fenwick trees, or segment trees with lazy propagation**.

This lesson belongs to the **Tree Algorithms** section of Computer Science Algorithms. The key point is not merely memorizing the formula `[tin[u], tout[u])`, but understanding **why a subtree becomes a range**, **when the Euler timer increments**, **the two boundary conventions**, **fixed-root assumptions**, and **the limitations when querying paths or changing tree structure**.

In this lesson, we use **entry-time Euler DFS** (*entry-time Euler order / preorder flattening*): each vertex is recorded in the array **exactly once** upon first entering it. This variant is commonly called the *Euler tour technique*, though it must be distinguished from a full Euler tour recording both entry and exit events, or an Euler walk used for LCA.

## 1. Model: Tree, Root, Subtrees, and Vertex Values

An **undirected tree** has n vertices, exactly n−1 edges, and is connected and acyclic. Choose a vertex r as the **root**. For every non-root vertex, we define `parent[u]` — the vertex immediately before u on the unique path from r to u. Vertices below u in the root–parent–child hierarchy are called **descendants** of u; the subtree of u consists of **u and all descendants of u**.

Example with root 0:

~~~text
             0
           /   \
          1     2
         / \   / \
        3   4 5   6
           / \
          7   8
~~~

**Undirected** edge list, in the order added to adjacency lists:

~~~text
0--1, 0--2
1--3, 1--4
2--5, 2--6
4--7, 4--8
~~~

We assign values to vertices 0..8:

~~~text
node:   0 1 2 3 4 5 6 7 8
value:  5 3 8 2 4 6 1 7 9
~~~

Under root 0:
- The subtree of 4 is `{4,7,8}`.
- The subtree of 1 is `{1,3,4,7,8}`.
- The subtree of 2 is `{2,5,6}`.
- The subtree of 0 is **all nine vertices**.
- The subtree of leaf 7 contains only **the single vertex 7**.

This property **depends on the chosen root**. Changing the root can change parents and subtree sets, even though the undirected edges remain unchanged.

### Computational Goals

Suppose we have two types of operations:
1. `SUM(u)`: compute the sum of `value[v]` over all v in the subtree of u.
2. `ADD(u,delta)`: add the same `delta` to every vertex in the subtree of u.

If each query traverses every vertex in the subtree again, a single query can take O(n). With q queries, the worst case can be O(nq). We want to turn a subtree's scope into **an array range** so we can apply well-known range data structures.

## 2. Entry-Only Euler Traversal

Initialize `timer=0`, an array `order[]` of length n, and two arrays `tin[]` and `tout[]`.

When DFS enters u:
1. Set `tin[u]=timer`.
2. Record `order[timer]=u`.
3. Increment `timer` by 1.
4. Traverse **all subtrees of each child** of u one by one.
5. Just before leaving u, set `tout[u]=timer`. **Do not increment `timer` on exit.**

This convention yields:

\[
\boxed{\text{vertices in the subtree of }u
=\{order[i]\mid tin[u]\le i<tout[u]\}.}
\]

This is a **half-open** interval:

\[
\boxed{[tin[u],\;tout[u])}.
\]

Consequence:

\[
\boxed{sizeSubtree[u]=tout[u]-tin[u].}
\]

**Boundary meaning:** `tin[u]` is u's position in `order`; `tout[u]` is the position **immediately after the last vertex** of the subtree, not the position of the last vertex itself. If u is a leaf, `tout[u]=tin[u]+1`.

### Why Use Half-Open Intervals?

With 0-based arrays:
- Sum query for subtree u: `query(tin[u], tout[u])`.
- Range-add update for subtree u: `add(tin[u], tout[u], delta)`.
- Element count: `tout[u]-tin[u]`.
- Subtree of the root r (the entire tree): `[0,n)`.

If your data structure uses **closed** intervals `[l,r]`, convert to `[tin[u],tout[u]-1]`. Never mix the two conventions, as it easily updates one extra vertex or omits the last element.

### “Euler Tour” Has Several Variations

In the literature, you may encounter:
- **Preorder / entry-only:** each vertex appears once, `order` has length n. This is what this lesson uses to obtain **one contiguous subtree range**.
- **Recording both entry and exit events:** each vertex may be recorded twice; the event sequence has length 2n. For per-vertex values, you cannot simply sum all events in the range without adjusting the formula.
- **Euler walk for LCA:** records a vertex each time an edge is traversed downward/upward, giving length 2n−1; used for LCA via RMQ, not the same as the n-element array here.

Therefore always verify **when `timer` increments** and **whether `tout` is inclusive or exclusive** before using any formula labeled “Euler”.

## 3. DFS Pseudocode and Traversal Order

For an undirected tree, each edge appears in the adjacency lists of both endpoints. When moving from u to v, record `parent[v]=u` and **do not immediately go back to `parent`** as if it were a child.

~~~text
timer = 0

dfs(u, p):
    parent[u] = p
    tin[u] = timer
    order[timer] = u
    timer++

    for v in adj[u]:
        if v == p:
            continue
        dfs(v, u)

    tout[u] = timer
~~~

The pseudocode above assumes the input is **already a valid tree**. If the input has a cycle, merely skipping the parent is not enough to prevent infinite recursion. When handling real-world inputs, use `visited[]` and check connectivity/acyclicity, or validate the tree with an independent algorithm beforehand.

### Iterative Version to Avoid Java Stack Overflow

A path-shaped tree can have depth n−1. Recursive Java DFS can throw `StackOverflowError` when n is large. The program below uses:
- `ArrayDeque<Integer> stack` storing the active DFS path;
- `nextIndex[u]` tracking the **next unexamined neighbor index** of u;
- `seen[u]` to ensure no previously discovered vertex is revisited;
- `tin[u]=−1` before entry, assigning its position exactly once;
- when `nextIndex[u]` reaches `adjacency[u].size()`, set `tout[u]=timer` and pop u from the stack.

Important distinction: **do not set `tout` right after pushing children onto the stack**. It must be assigned only after **all subtrees** have finished, otherwise the subtree interval will miss vertices.

Iterative pseudocode:

~~~text
seen[root] = true
parent[root] = -1
push(root)

while stack not empty:
    u = stack.peek()

    if tin[u] == -1:
        tin[u] = timer
        order[timer] = u
        timer++

    if nextIndex[u] < adj[u].size():
        v = adj[u][nextIndex[u]]
        nextIndex[u]++

        if v == parent[u]:
            continue
        if seen[v]:
            reject non-tree cycle

        seen[v] = true
        parent[v] = u
        push(v)
    else:
        tout[u] = timer
        pop()
~~~

Upon completion, `timer=n` must hold. If any vertex was never reached by DFS, the input is disconnected. The sample program also verifies that there are exactly n−1 edges, valid endpoints, and no self-loops.

## 4. Computing Euler Order on the Nine-Vertex Example

With root 0 and adjacency lists preserving the listed edge order, DFS visits vertices in order:

~~~text
order = [0, 1, 3, 4, 7, 8, 2, 5, 6]
index =   0  1  2  3  4  5  6  7  8
~~~

Entry times (`tin`) and post-subtree times (`tout`):

| u | parent[u] | tin[u] | tout[u] | Half-open Interval | Size |
| ---: | ---: | ---: | ---: | --- | ---: |
| 0 | −1 | 0 | 9 | [0,9) | 9 |
| 1 | 0 | 1 | 6 | [1,6) | 5 |
| 2 | 0 | 6 | 9 | [6,9) | 3 |
| 3 | 1 | 2 | 3 | [2,3) | 1 |
| 4 | 1 | 3 | 6 | [3,6) | 3 |
| 5 | 2 | 7 | 8 | [7,8) | 1 |
| 6 | 2 | 8 | 9 | [8,9) | 1 |
| 7 | 4 | 4 | 5 | [4,5) | 1 |
| 8 | 4 | 5 | 6 | [5,6) | 1 |

The flattened array obtained by placing vertex u's value at index `tin[u]`:

~~~text
order index:       0  1  2  3  4  5  6  7  8
node:              0  1  3  4  7  8  2  5  6
flat value:        5  3  2  4  7  9  8  6  1
~~~

The interval of **subtree 4** is `[3,6)`, containing `order[3..5]=[4,7,8]` with values `[4,7,9]`. Sum:

\[
SUM(4)=4+7+9=20.
\]

The interval of **subtree 1** is `[1,6)`, containing `[1,3,4,7,8]` with values `[3,2,4,7,9]`, sum `25`.

The interval of **subtree 2** is `[6,9)`, containing `[2,5,6]` with values `[8,6,1]`, sum `15`.

The entire tree has sum `45`. For leaf 7, interval `[4,5)` has only one element.

### Two Children Form Two Disjoint Intervals

The child subtrees of 1 are:
- Subtree 3 is `[2,3)`.
- Subtree 4 is `[3,6)`.

They do not overlap. Concatenating them in DFS entry order gives the descendants of 1 as `[2,6)`, and adding vertex 1 itself at `tin[1]=1` yields subtree 1 as `[1,6)`.

This property continues to hold at every depth of the tree.

## 5. Proof That a Subtree Equals a Single Interval

### DFS Invariant

When `tin[u]` is assigned, `timer` points to the next empty slot of `order`. From the moment u begins processing until `tout[u]` is assigned, DFS **processes only u and vertices inside u's subtree**. It never leaves u's subtree to enter an outside branch and then come back, because DFS explores **each child branch completely** before returning to its parent.

Vertex u itself is recorded once at `tin[u]`. All descendants are recorded contiguously after u; no vertex outside the subtree intervenes before u exits. Since `timer` increments once per entered vertex, the positions used are the consecutive integers from `tin[u]` to `tout[u]−1`.

Hence:

\[
\{tin[v]\mid v\in subtree(u)\}
=\{tin[u],tin[u]+1,\ldots,tout[u]-1\}.
\]

This argument also proves:

\[
|subtree(u)|=tout[u]-tin[u].
\]

### Ancestor Corollary

With a fixed root:

\[
u \text{ is an ancestor of }v\text{ (including }u=v)
\iff tin[u]\le tin[v]<tout[u].
\]

This check runs in O(1) once `tin/tout` are built. If a **strict ancestor** excluding u itself is required, add the condition `u!=v`.

For any two vertices u, v in a rooted tree, their two subtree intervals are either:
- **nested** (one interval contains the other), when one vertex is an ancestor of the other;
- **disjoint**, when neither vertex is an ancestor of the other.

Two subtree intervals can never **partially overlap without containment**.

### Important Limitation

The contiguous-interval property holds only for **subtrees under the chosen root**. It does **not** mean an arbitrary path between two vertices is a single Euler interval.

For example, the path from 3 to 5 in the tree above is:

~~~text
3 → 1 → 0 → 2 → 5
~~~

Their Euler positions are `[2,1,0,6,7]`, **not contiguous**. To update or query an **arbitrary path**, you need a different technique such as **Heavy-Light Decomposition (HLD)**, which splits paths into multiple segments, or another specialized path data structure.

## 6. From Subtrees to Array Range Queries

Set:

\[
flat[tin[u]]=value[u].
\]

From here on, an operation on subtree u becomes an operation on `flat[tin[u]..tout[u]-1]`.

| Tree Problem | Array Problem |
| --- | --- |
| Sum of values in subtree u | Range sum `[tin[u],tout[u])` |
| Min/max of values in subtree u | Range min/max on the same interval |
| Add delta to all vertices in subtree u | Range add on the same interval |
| Assign new value to vertex u alone | Point set at `tin[u]` |
| Add delta to vertex u alone | Point add at `tin[u]` |
| Number of vertices in subtree u | `tout[u]-tin[u]`, O(1) |
| Is u an ancestor of v? | `tin[u]<=tin[v]<tout[u]`, O(1) |

**Key takeaway:** Euler traversal is only **a re-indexing scheme**; it does not make updates fast by itself. Query complexity depends on the data structure placed on top of `flat[]`.

### No Updates: Prefix Sums

With `prefix[0]=0` and:

\[
prefix[i+1]=prefix[i]+flat[i],
\]

the sum of subtree u is:

\[
SUM(u)=prefix[tout[u]]-prefix[tin[u]].
\]

Building `prefix` takes O(n); each sum query takes O(1). However, if vertex values are updated, subsequent prefix values would need O(n) recomputation unless you switch to a dynamic data structure.

### Single-Vertex Updates and Subtree Sums: Fenwick Tree

If you only change the value of **one vertex at a time**, use a Fenwick / Binary Indexed Tree in Euler order:
- Point add at `tin[u]`: O(log n).
- Subtree range sum: difference of two prefix sums, O(log n).
- Point set: track current value or point-query to compute delta, then point add, O(log n).

This is simpler than a segment tree if the problem **does not need range add**.

### Subtree Range Add and Subtree Sum: Lazy Segment Tree

If you need both:
- `ADD_SUBTREE(u,delta)`: add `delta` to the whole range `[tin[u],tout[u])`,
- `SUM_SUBTREE(u)`: compute the sum over the same range,

use a **segment tree with lazy propagation**. Adding onto a range that completely covers a segment tree node only updates its sum and lazy tag, without descending to every leaf.

This lesson chooses a **lazy segment tree** for the Java program because one structure handles subtree sums, subtree additions, reading a vertex value, and setting a vertex value.

## 7. Lazy Segment Tree: How It Handles Entire Ranges

Each segment tree node represents a half-open interval `[l,r)`:
- `sum[node]` is the **current sum** of all elements in the interval;
- `lazy[node]` is the pending addition not yet pushed to child nodes.

Adding the same `delta` to the entire interval `[l,r)` affects `r−l` elements, so:

\[
sum[node]\gets sum[node]+\delta\,(r-l)
\]

and:

\[
lazy[node]\gets lazy[node]+\delta.
\]

No leaves need to be touched.

When a subsequent query or update must descend into child nodes, we **push**:
1. Apply the parent's `lazy` value to both children, each scaled by **its own interval length**.
2. Reset the parent's `lazy` value to 0.
3. Continue processing the portions intersecting the target range.

If the target range completely covers a node, use the stored sum directly. If disjoint, return 0 for a sum query or skip for a range-add update. If partially overlapping, push and recurse into both children.

### Operations on the Tree

- `sumSubtree(u) = seg.sum(tin[u],tout[u])`.
- `addSubtree(u,delta) = seg.add(tin[u],tout[u],delta)`.
- `nodeValue(u) = seg.sum(tin[u],tin[u]+1)`.
- `setNode(u,newValue)`: read `old` at `tin[u]`, compute `delta=newValue-old`, and add `delta` to the point range `[tin[u],tin[u]+1)`.

One range query or update touches O(log n) nodes in a lazy segment tree, so all four operations run in **O(log n)** time. Point set performs one point query and one point update, still O(log n).

**Do not confuse adding to a subtree with assigning a whole subtree:** range add replaces `value[x]` with `value[x]+delta`; range assign replaces it with **the same new value**. Those two lazy tags have different semantics and require dedicated composition rules if both are supported. The sample program supports **range add** and **point set**, not range assign.

## 8. Complete Java 17 Program

The program has two independent components:
- **Euler flattening:** builds the undirected tree, validates edge count and endpoints, runs iterative DFS to compute `tin`, `tout`, `parent`, `depth`, and `order`. Checks `seen[]` to reject cycles and verifies all n vertices are visited.
- **LazySegmentTree:** builds over the flattened array and supports half-open range addition and range sum queries.

`SubtreeEngine` ties both components together and exposes operations directly in terms of **original vertex indices**.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class EulerSubtreeDemo {
    record Tour(int root, int[] tin, int[] tout,
            int[] parent, int[] depth, int[] order) {}

    static List<List<Integer>> makeTree(
            int n, int[][] edges) {
        if (n <= 0) {
            throw new IllegalArgumentException(
                    "Tree must have vertices");
        }
        if (edges == null || edges.length != n - 1) {
            throw new IllegalArgumentException(
                    "Tree requires n-1 edges");
        }

        List<List<Integer>> graph = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            graph.add(new ArrayList<>());
        }
        for (int[] e : edges) {
            if (e == null || e.length != 2
                    || e[0] < 0 || e[0] >= n
                    || e[1] < 0 || e[1] >= n) {
                throw new IllegalArgumentException(
                        "Invalid edge");
            }
            int u = e[0], v = e[1];
            if (u == v) {
                throw new IllegalArgumentException("Self-loop");
            }
            graph.get(u).add(v);
            graph.get(v).add(u);
        }
        return graph;
    }

    // Entry-only Euler DFS: each vertex enters order exactly once.
    static Tour flattenTree(
            List<List<Integer>> g, int root) {
        int n = g.size();
        if (root < 0 || root >= n) {
            throw new IllegalArgumentException("Invalid root");
        }

        int[] tin = new int[n];
        int[] tout = new int[n];
        int[] parent = new int[n];
        int[] depth = new int[n];
        int[] order = new int[n];
        int[] nextIndex = new int[n];
        boolean[] seen = new boolean[n];
        Arrays.fill(tin, -1);
        Arrays.fill(parent, -2);

        ArrayDeque<Integer> stack = new ArrayDeque<>();
        seen[root] = true;
        parent[root] = -1;
        stack.push(root);
        int timer = 0;

        while (!stack.isEmpty()) {
            int u = stack.peek();
            if (tin[u] == -1) {
                tin[u] = timer;
                order[timer] = u;
                timer++;
            }

            if (nextIndex[u] < g.get(u).size()) {
                int v = g.get(u).get(nextIndex[u]++);
                if (v == parent[u]) continue;
                if (seen[v]) {
                    throw new IllegalArgumentException(
                            "Not a tree");
                }
                seen[v] = true;
                parent[v] = u;
                depth[v] = depth[u] + 1;
                stack.push(v);
            } else {
                // Only AFTER visiting the entire subtree.
                tout[u] = timer; // exclusive
                stack.pop();
            }
        }

        if (timer != n) {
            throw new IllegalArgumentException(
                    "Disconnected tree");
        }
        return new Tour(root, tin, tout, parent, depth, order);
    }

    static long[] flatValues(Tour t, long[] values) {
        int n = t.order().length;
        if (values == null || values.length != n) {
            throw new IllegalArgumentException(
                    "Invalid value array");
        }
        long[] flat = new long[n];
        for (int i = 0; i < n; i++) {
            flat[i] = values[t.order()[i]];
        }
        return flat;
    }

    static final class LazySegmentTree {
        final int n;
        final long[] sum;
        final long[] lazy;

        LazySegmentTree(long[] flat) {
            this.n = flat.length;
            this.sum = new long[4 * Math.max(1, n)];
            this.lazy = new long[4 * Math.max(1, n)];
            if (n > 0) build(1, 0, n, flat);
        }

        void build(int p, int l, int r, long[] flat) {
            if (r - l == 1) {
                sum[p] = flat[l];
                return;
            }
            int m = l + (r - l) / 2;
            build(p * 2, l, m, flat);
            build(p * 2 + 1, m, r, flat);
            sum[p] = Math.addExact(sum[p * 2], sum[p * 2 + 1]);
        }

        void apply(int p, int l, int r, long delta) {
            sum[p] = Math.addExact(
                    sum[p], Math.multiplyExact(delta, r - l));
            lazy[p] = Math.addExact(lazy[p], delta);
        }

        void push(int p, int l, int r) {
            if (lazy[p] == 0 || r - l == 1) return;
            int m = l + (r - l) / 2;
            apply(p * 2, l, m, lazy[p]);
            apply(p * 2 + 1, m, r, lazy[p]);
            lazy[p] = 0;
        }

        void checkRange(int l, int r) {
            if (l < 0 || r < l || r > n) {
                throw new IllegalArgumentException("Invalid range");
            }
        }

        void add(int l, int r, long delta) {
            checkRange(l, r);
            if (l == r) return;
            add(1, 0, n, l, r, delta);
        }

        void add(int p, int l, int r,
                int ql, int qr, long delta) {
            if (qr <= l || r <= ql) return;
            if (ql <= l && r <= qr) {
                apply(p, l, r, delta);
                return;
            }
            push(p, l, r);
            int m = l + (r - l) / 2;
            add(p * 2, l, m, ql, qr, delta);
            add(p * 2 + 1, m, r, ql, qr, delta);
            sum[p] = Math.addExact(
                    sum[p * 2], sum[p * 2 + 1]);
        }

        long query(int l, int r) {
            checkRange(l, r);
            if (l == r) return 0;
            return query(1, 0, n, l, r);
        }

        long query(int p, int l, int r,
                int ql, int qr) {
            if (qr <= l || r <= ql) return 0;
            if (ql <= l && r <= qr) return sum[p];
            push(p, l, r);
            int m = l + (r - l) / 2;
            return Math.addExact(
                    query(p * 2, l, m, ql, qr),
                    query(p * 2 + 1, m, r, ql, qr));
        }
    }

    static final class SubtreeEngine {
        final Tour tour;
        final LazySegmentTree seg;

        SubtreeEngine(int n, int[][] edges,
                int root, long[] values) {
            List<List<Integer>> g = makeTree(n, edges);
            tour = flattenTree(g, root);
            seg = new LazySegmentTree(flatValues(tour, values));
        }

        void checkNode(int u) {
            if (u < 0 || u >= tour.order().length) {
                throw new IllegalArgumentException("Invalid node");
            }
        }

        int sizeSubtree(int u) {
            checkNode(u);
            return tour.tout()[u] - tour.tin()[u];
        }

        long sumSubtree(int u) {
            checkNode(u);
            return seg.query(
                    tour.tin()[u], tour.tout()[u]);
        }

        void addSubtree(int u, long delta) {
            checkNode(u);
            seg.add(tour.tin()[u], tour.tout()[u], delta);
        }

        long nodeValue(int u) {
            checkNode(u);
            return seg.query(tour.tin()[u], tour.tin()[u] + 1);
        }

        void setNode(int u, long newValue) {
            checkNode(u);
            long old = nodeValue(u);
            long delta = Math.subtractExact(newValue, old);
            seg.add(tour.tin()[u], tour.tin()[u] + 1, delta);
        }
    }

    static String subtreeNodes(Tour t, int u) {
        return Arrays.toString(Arrays.copyOfRange(
                t.order(), t.tin()[u], t.tout()[u]));
    }

    public static void main(String[] args) {
        int[][] edges = {
            {0,1}, {0,2}, {1,3}, {1,4},
            {2,5}, {2,6}, {4,7}, {4,8}
        };
        long[] values = {5,3,8,2,4,6,1,7,9};

        SubtreeEngine engine =
                new SubtreeEngine(9, edges, 0, values);
        Tour t = engine.tour;
        System.out.println(
                "order=" + Arrays.toString(t.order()));
        System.out.println(
                "tin=" + Arrays.toString(t.tin()));
        System.out.println(
                "tout=" + Arrays.toString(t.tout()));
        System.out.println(
                "parent=" + Arrays.toString(t.parent()));
        System.out.println(
                "flat=" + Arrays.toString(flatValues(t, values)));

        System.out.println("subtree1=["
                + t.tin()[1] + "," + t.tout()[1] + ")"
                + " nodes=" + subtreeNodes(t, 1));
        System.out.println("subtree4=["
                + t.tin()[4] + "," + t.tout()[4] + ")"
                + " nodes=" + subtreeNodes(t, 4));
        System.out.println("size4=" + engine.sizeSubtree(4));

        System.out.println("sumRoot=" + engine.sumSubtree(0));
        System.out.println("sum1=" + engine.sumSubtree(1));
        System.out.println("sum4=" + engine.sumSubtree(4));
        System.out.println("sum2=" + engine.sumSubtree(2));

        engine.addSubtree(4, 10);
        System.out.println(
                "afterAdd4_sum4=" + engine.sumSubtree(4));
        System.out.println(
                "afterAdd4_sum1=" + engine.sumSubtree(1));
        System.out.println(
                "afterAdd4_sumRoot=" + engine.sumSubtree(0));
        System.out.println(
                "afterAdd4_node7=" + engine.nodeValue(7));

        engine.setNode(7, 0);
        System.out.println(
                "afterSet7_node7=" + engine.nodeValue(7));
        System.out.println(
                "afterSet7_sum4=" + engine.sumSubtree(4));
        System.out.println(
                "afterSet7_sumRoot=" + engine.sumSubtree(0));

        engine.addSubtree(2, -2);
        System.out.println(
                "afterAdd2_sum2=" + engine.sumSubtree(2));
        System.out.println(
                "afterAdd2_sumRoot=" + engine.sumSubtree(0));
        System.out.println(
                "afterAdd2_sum4=" + engine.sumSubtree(4));

        // Build a NEW tour if the root changes.
        SubtreeEngine reroot =
                new SubtreeEngine(9, edges, 4, values);
        Tour tr = reroot.tour;
        System.out.println("reroot4_order="
                + Arrays.toString(tr.order()));
        System.out.println("reroot4_subtree1=["
                + tr.tin()[1] + "," + tr.tout()[1] + ")"
                + " nodes=" + subtreeNodes(tr, 1));

        SubtreeEngine single = new SubtreeEngine(
                1, new int[0][0], 0, new long[]{-5});
        Tour ts = single.tour;
        System.out.println("singleInterval=["
                + ts.tin()[0] + "," + ts.tout()[0] + ")");
        System.out.println("singleSum=" + single.sumSubtree(0));
        single.addSubtree(0, 7);
        System.out.println(
                "singleAfterAdd=" + single.sumSubtree(0));

        try {
            new SubtreeEngine(4,
                    new int[][]{{0,1}, {1,2}, {2,0}},
                    0, new long[4]);
            throw new AssertionError("Cycle was accepted");
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "cycleRejected=" + ex.getMessage());
        }

        try {
            new SubtreeEngine(3, new int[][]{{0,1}},
                    0, new long[3]);
            throw new AssertionError("Bad edge count accepted");
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "badCountRejected=" + ex.getMessage());
        }
    }
}
~~~

Save the code as **EulerSubtreeDemo.java**, using **JDK 17 or later**:

~~~bash
javac EulerSubtreeDemo.java
java EulerSubtreeDemo
~~~

**Expected output (with the adjacency order in the code):**

~~~text
order=[0, 1, 3, 4, 7, 8, 2, 5, 6]
tin=[0, 1, 6, 2, 3, 7, 8, 4, 5]
tout=[9, 6, 9, 3, 6, 8, 9, 5, 6]
parent=[-1, 0, 0, 1, 1, 2, 2, 4, 4]
flat=[5, 3, 2, 4, 7, 9, 8, 6, 1]
subtree1=[1,6) nodes=[1, 3, 4, 7, 8]
subtree4=[3,6) nodes=[4, 7, 8]
size4=3
sumRoot=45
sum1=25
sum4=20
sum2=15
afterAdd4_sum4=50
afterAdd4_sum1=55
afterAdd4_sumRoot=75
afterAdd4_node7=17
afterSet7_node7=0
afterSet7_sum4=33
afterSet7_sumRoot=58
afterAdd2_sum2=9
afterAdd2_sumRoot=52
afterAdd2_sum4=33
reroot4_order=[4, 1, 0, 2, 5, 6, 3, 7, 8]
reroot4_subtree1=[1,7) nodes=[1, 0, 2, 5, 6, 3]
singleInterval=[0,1)
singleSum=-5
singleAfterAdd=2
cycleRejected=Not a tree
badCountRejected=Tree requires n-1 edges
~~~

### Explanation of Output Groups

**Flatten:** root 0 produces order `[0,1,3,4,7,8,2,5,6]`. In `flat`, the value at index i is the value of vertex `order[i]`, **not necessarily the value of vertex i**.

**Initial sums:** entire tree 45; subtree 1 sums to 25, subtree 4 sums to 20, subtree 2 sums to 15.

**Add to subtree 4:** all three vertices 4,7,8 increase by 10. Subtree 4's sum increases by `3×10=30` to 50. Subtree 1's sum also increases by 30 to 55; the entire tree goes from 45 to 75. Vertex 7's individual value rises from 7 to 17.

**Set vertex 7 to 0:** only one vertex decreases by 17. Subtree 4's sum goes from 50 to 33; the entire tree goes from 75 to 58.

**Add −2 to subtree 2:** only the three vertices 2,5,6 decrease by 2 each. Subtree 2's sum goes from 15 to 9; the entire tree goes from 58 to 52; subtree 4 is unchanged and remains 33.

**Reroot at 4:** produces a **new** Euler tour. Subtree 1 is now `{1,0,2,3,5,6}` instead of the old `{1,3,4,7,8}`. This set occupies `[1,7)` in the new Euler order. The program intentionally uses the **initial** value array for the rerooting example without carrying over earlier segment tree updates.

**Single-vertex tree:** `tin[0]=0`, `tout[0]=1`, subtree is itself; initial sum −5, after adding 7 becomes 2.

**Non-tree inputs:** the cycle 0–1–2–0 with an isolated vertex 3 still has n−1 edges, so DFS detects an edge leading to an already `seen` vertex and throws `Not a tree`. A case with only one edge for three vertices violates the n−1 edge-count check and is rejected early.

### Safety Notes on the Java Example

- `Tour` is a record containing arrays; Java **does not deep-copy** arrays when constructing a record. The demo treats the tour arrays as **read-only** after construction. If packaging as a public library, make defensive copies or hide mutability to protect invariants.
- `LazySegmentTree` uses `Math.addExact` and `Math.multiplyExact` to detect overflow; `setNode` uses `Math.subtractExact`. It assumes intermediate sums, `delta × interval length` products, and lazy tags all fit in `long`. If an operation throws `ArithmeticException` mid-update, the structure does not guarantee rollback to the prior state; **do not keep using the engine as if the operation had not occurred**. For larger value ranges, use `BigInteger` or validate numeric bounds before updating.
- Tree DFS uses an explicit stack and `nextIndex[]` to prevent stack overflow on deep paths. The segment tree methods remain recursive, but recursion depth is only O(log n) for reasonable array sizes.
- `makeTree` checks n>0, exactly n−1 edges, valid endpoints, and no self-loops; `flattenTree` rejects revisiting a non-parent vertex and verifies all n vertices are visited. This prevents mistakenly applying subtree formulas to cyclic or disconnected data.
- Never alter edges or the root **after `tin/tout` have been built** while assuming the old indices remain valid.

## 9. Program Correctness

### Correctness of `flattenTree`

**Invariant 1:** every vertex has `tin[u]!=−1` after being placed into `order` exactly once. `seen[]` prevents pushing a vertex into two DFS branches, and each vertex receives `tin` once.

**Invariant 2:** on the stack, vertices represent the active path from `root` to the current vertex. `nextIndex[u]` advances only as adjacent edges are inspected, so no edge is skipped. When u is popped, all of u's children have already been popped.

**Invariant 3:** `tout[u]` is set to `timer` precisely when no unexamined neighbors remain; at this moment, all descendants of u already lie contiguously in `order` starting from `tin[u]`.

For a valid tree input, `root` explores all n vertices. From these three invariants, `[tin[u],tout[u])` contains exactly the vertices of u's subtree. Using an explicit iterative stack instead of the recursive call stack does not alter the processing order of any edge.

### Correctness of `LazySegmentTree`

Each node represents an interval `[l,r)` and stores the exact current sum of elements in that interval. When adding the same `delta` across the entire interval, the sum increases by `delta×(r−l)`; the lazy tag records the addition not yet distributed to children.

When descending, `push` splits the pending addition to both children scaled by their respective interval lengths, keeping the parent sum equal to the sum of its two children. For queries, disjoint intervals contribute 0; fully covered intervals contribute `sum[node]`; partially overlapping intervals return the sum of the two children's answers. For range add, fully covered intervals are updated directly, while partially overlapping intervals are handled in children and the parent sum is recomputed.

Hence querying and adding on `[tin[u],tout[u])` affect all and only the vertices in u's subtree. Point set performs one point query and one `delta` addition at a single position, preserving this invariant.

## 10. Complexity Analysis

Let n be the number of vertices. In a valid tree, m=n−1:

| Operation | Time | Auxiliary Space |
| --- | --- | --- |
| Build tree adjacency list | O(n) | O(n) to store bidirectional edges |
| Iterative Euler DFS for `tin/tout/order` | O(n) | O(n) |
| Build `flat` and segment tree | O(n) | O(n) |
| `sizeSubtree(u)` | O(1) | O(1) |
| `sumSubtree(u)` | O(log n) | O(log n) segment tree stack |
| `addSubtree(u,delta)` | O(log n) | O(log n) |
| `nodeValue(u)` | O(log n) | O(log n) |
| `setNode(u,new)` | O(log n) | O(log n) |
| Ancestor-only check via `tin/tout` | O(1) | O(1) |

Total preprocessing is **O(n)**, and processing q queries of the types above is **O(q log n)**; total time **O(n+q log n)** and space O(n). These bounds assume `long` addition takes O(1), the tree and root remain fixed, and **do not include the cost of printing all vertices of a subtree**. Actually outputting all k vertices of a subtree takes Ω(k) just for the output.

With **prefix sums** and no updates, preprocessing is O(n) and each sum query is O(1). With a **Fenwick tree** and point updates only, each update or subtree sum takes O(log n). Choose the simplest structure sufficient for your operation set rather than forcing a lazy segment tree onto every problem.

### Checking Subtree Update Cost

An update `ADD(u,delta)` over k vertices increases subtree u's sum by `k×delta`, where `k=tout[u]-tin[u]`. When querying the sum of **another ancestor subtree**, the increase depends on the number of vertices in the **intersection** of the two subtrees. Because subtree intervals are either nested or disjoint, intersections are cleanly structured and naturally fit range add / range sum.

In the example above, adding +10 to subtree 4 increases subtree 1's sum by 30 because `[3,6)` lies completely inside `[1,6)`; it leaves subtree 2's sum unchanged because `[6,9)` is disjoint from `[3,6)`.

## 11. Rerooting and Structural Changes

### Rerooting Does Not Preserve Every Interval

Using the same tree, change the root from 0 to 4. The parent–child edges reverse along the path from 0 to 4. Vertex 1 becomes a child of 4, and the subtree of 1 under the new root contains:

~~~text
{1, 0, 2, 3, 5, 6}
~~~

In the **old**-root `order` `[0,1,3,4,7,8,2,5,6]`, the corresponding positions do not form a single interval: `{0,1,2,6,7,8}`.

If you re-run Euler flattening with the **new root 4**, the new `order` is:

~~~text
[4, 1, 0, 2, 5, 6, 3, 7, 8]
~~~

Subtree 1 is once again a contiguous interval **[1,7)**. There is no contradiction: contiguity always holds **with respect to the fixed root used to compute the Euler order**.

If a system receives many rerooting queries, you can use formulas based on ancestor relationships and subtree complements, or specialized techniques. Never silently use old `tin/tout` intervals as if the root had not changed.

### Adding or Removing Edges

When edges are added or removed, descendant sets and DFS order can change. Old `tin/tout` values are **no longer guaranteed** valid. For static trees, preprocess once. For truly dynamic trees with link/cut operations, you need different structures or recomputation of the Euler tour whenever structure changes; you cannot treat an edge update like a normal value range update.

### Weights on Edges Rather Than Vertices

If a problem assigns weights to **edges**, a common technique stores the weight of edge `parent[u]→u` at vertex **u**'s position (except the root, which has no parent edge). When you need the sum of weights of **edges lying entirely inside subtree u**, you must **exclude u's slot** and query `[tin[u]+1,tout[u])`; querying the sum of edges on a path from parent to u is a different problem and must not exclude slots arbitrarily.

This representation lets you reuse the Euler array, provided you clearly document **whether values live on vertices or edges**.

## 12. Independent Testing and Invariants to Verify

Beyond comparing stdout lines, verify **properties** rather than a single example.

### Testing on Small Trees

For any rooted tree:
1. `order` must be a permutation of `0..n−1`.
2. `tin[order[i]]=i`.
3. `0<=tin[u]<tout[u]<=n`.
4. `tout[u]-tin[u]` must equal the actual number of vertices in u's subtree.
5. The set `{order[tin[u]],...,order[tout[u]-1]}` must equal the set of descendants of u (including u) computed from parent links.
6. For any u,v, `tin[u]<=tin[v]<tout[u]` must match whether u is an ancestor of v.

An independent verification checked these invariants across **1,442 labeled trees of 1..6 vertices**, testing **every valid root** for a total of **8,477 tree/root runs**:
- n=1: 1 tree, 1 root;
- n=2: 1 tree, 2 roots;
- n=3: 3 trees, 9 tree/root pairs;
- n=4: 16 trees, 64 pairs;
- n=5: 125 trees, 625 pairs;
- n=6: 1,296 trees, 7,776 pairs.

This set can be generated via Prüfer codes for labeled trees (for n≥2, there are `n^(n−2)` trees). This is **finite verification**, not a replacement for the contiguity proof in Section 5.

### Testing Range Updates

On small arrays containing both negative and positive numbers, compare the lazy segment tree against a **plain array**:
- Add `delta` to every element in the corresponding range of the plain array.
- Set a single element by replacing the value at that index.
- Compare range sums against direct array iteration.
- Check the total array sum after every operation.

An independent cross-check used 24 array lengths, 20 datasets per length, and 75 operations per dataset, totaling **36,000 operations**. All range query results and total array sums matched the simple array simulation.

That tests the **segment tree** separately from the **Euler** invariants. Combined end-to-end tests should also compare against a slow algorithm that directly traverses descendants and updates/sums vertices one by one.

**Note:** the test counts above describe independent algorithmic checks, **not** automated tests executed by `main()` in the Java program above. `main()` demonstrates deterministic examples, edge cases, and invalid input handling.

### How to Check an Update Result

For any u, save the list of vertices in `order[tin[u]..tout[u]-1]`. After running `addSubtree(u,delta)`, only vertices in that list should increase. Any vertex v outside the interval must remain unchanged.

You can check the sum change via `delta×(tout[u]-tin[u])` for subtree u itself. If values can be negative, sums can still decrease; never assume an update always increases sums.

## 13. Edge Cases and Common Mistakes

| Case | Result / Rule |
| --- | --- |
| Single-vertex tree | `order=[root]`, `tin=0`, `tout=1`, subtree size 1 |
| Root is 0 or another vertex | Both valid if in tree; Euler order depends on root |
| Root's subtree | Root's interval is always `[0,n)` |
| Leaf vertex | `tout[u]=tin[u]+1` |
| Very deep path tree | Iterative DFS avoids stack overflow when building Euler tour |
| Star tree | Leaves have single-element intervals; root has the whole tree |
| Negative or zero vertex values | Sums and updates still work; not sentinels |
| Cycle or self-loop | Not a tree; must reject |
| n−1 edges but disconnected | Not a tree; may include a cycle |
| Adding/removing edges after preprocessing | Old Euler tour may be invalid; rebuild or use dynamic tree techniques |
| Rerooting after preprocessing | Subtrees change; do not reuse old root's intervals |
| Path query u–v | Not necessarily a single Euler interval |
| Adding to whole subtree | Use range add, not point add |
| Setting one vertex | Point set, not subtree range assign |
| Weights on edges | Must define mapping to child vertex positions |
| Overflow in `long` | Detected by `Math.addExact`/`multiplyExact`/`subtractExact` |

Common mistakes:
1. **Confusing closed and half-open intervals**, querying `[tin,tout]` instead of `[tin,tout)`.
2. **Incrementing `timer` on exit** when building an entry-only array, breaking `tout` as the right boundary.
3. **Setting `tout` immediately after initiating child DFS calls**, before subtrees finish.
4. **Failing to skip `parent`** in an undirected tree, causing infinite recursion back to parent.
5. **Skipping `parent` without verifying the input is a tree**, looping if input contains other cycles.
6. **Treating vertex ID and Euler position as the same**, updating `flat[u]` instead of `flat[tin[u]]`.
7. **Confusing Euler order with ascending vertex label order**, even though DFS follows adjacency order.
8. **Excluding u itself from its subtree** when the problem defines subtree inclusively.
9. **Forgetting a leaf has a one-element interval**, causing empty queries or spilling into neighbors.
10. **Assuming every path u–v is a single Euler interval**, leading to wrong path queries.
11. **Rerooting and reusing old intervals** without recomputing or using complement formulas.
12. **Adding/removing edges and reusing old `tin/tout`**, breaking the subtree invariant.
13. **Using static prefix sums when updates exist without refreshing**, returning stale sums.
14. **Using a plain point-add Fenwick tree for both range add and range sum** without the necessary difference-array technique.
15. **Forgetting to multiply the lazy `delta` by the interval length**, producing wrong sums.
16. **Failing to push lazy tags before descending to children**, causing partial queries or updates to read stale data.
17. **Forgetting to recompute parent sums after updating both children**, corrupting covering queries.
18. **Using range assign as range add** (or vice versa), mixing up semantics.
19. **Using `int` for large sums** causing overflow; even `long` has limits.
20. **Continuing to use the segment tree after an update is aborted by `ArithmeticException`**, even though state may already be partially modified.

## 14. Practice Exercises with Answers

**Exercise 1 — Computing intervals.** In the sample tree rooted at 0, `order=[0,1,3,4,7,8,2,5,6]`. Which interval does subtree 4 occupy, and how many vertices does it have?

*Answer:* `[3,6)`, consisting of three vertices `[4,7,8]`; `tout[4]−tin[4]=6−3=3`.

**Exercise 2 — Subtree sum.** What values are in subtree 1, and what is their sum?

*Answer:* Values `[3,2,4,7,9]`, sum `25`.

**Exercise 3 — Subtree addition.** If we add 10 to subtree 4, by how much does subtree 1's sum increase?

*Answer:* All three vertices of subtree 4 also belong to subtree 1, so subtree 1's sum increases by `3×10=30`, from 25 to 55.

**Exercise 4 — Disjoint branches.** After adding 10 to subtree 4, does subtree 2's sum change?

*Answer:* No, because `[3,6)` for subtree 4 and `[6,9)` for subtree 2 are disjoint; subtree 2's sum stays 15.

**Exercise 5 — Setting one vertex.** After `ADD(4,10)`, vertex 7 has value 17. If we set vertex 7 to 0, how does subtree 4's sum change?

*Answer:* It decreases by 17, from 50 to 33.

**Exercise 6 — Static preprocessing.** If there are only subtree sum queries and no updates at all, what structure suffices for O(1) per query?

*Answer:* Use prefix sums over `flat`; return `prefix[tout[u]]−prefix[tin[u]]`.

**Exercise 7 — Point updates only.** You need point add and subtree sums; what is the simplest structure?

*Answer:* A Fenwick tree over Euler order; each operation is O(log n).

**Exercise 8 — Closed intervals.** A range-sum library expects closed intervals `[l,r]`. How do you convert subtree u from this lesson?

*Answer:* Use `[tin[u],tout[u]−1]`.

**Exercise 9 — Ancestry.** In the sample tree, is 4 an ancestor of 8? Check with `tin/tout`.

*Answer:* Yes, because `tin[4]=3<=tin[8]=5<tout[4]=6`.

**Exercise 10 — Paths.** Do the Euler positions of path `3→1→0→2→5` form a single contiguous interval?

*Answer:* No; positions `[2,1,0,6,7]` are scattered. You cannot use one subtree interval to sum this path.

**Exercise 11 — Rerooting.** Change the root from 0 to 4. Is subtree 1 still `{1,3,4,7,8}`?

*Answer:* No. Under root 4, subtree 1 is `{1,0,2,3,5,6}`. You must use a new Euler tour or rerooting techniques.

**Exercise 12 — Single-vertex tree.** With n=1 and root=0, what are `tin/tout`?

*Answer:* `tin[0]=0`, `tout[0]=1`; subtree size 1.

**Exercise 13 — Edge weights.** If `weight[u]` stores the weight of the edge connecting `parent[u]` to u, which interval gives the sum of **edges entirely inside subtree u**?

*Answer:* `[tin[u]+1,tout[u])`, excluding u's slot because that slot holds the edge entering u from outside the subtree.

**Exercise 14 — Setting a value on the array.** How do you set vertex u to a new value X using a lazy segment tree that supports range add?

*Answer:* Read `old` at `[tin[u],tin[u]+1)`, compute `delta=X−old`, then range-add `delta` to that single-element interval.

**Exercise 15 — Complexity.** With n vertices and q `ADD_SUBTREE`/`SUM_SUBTREE` operations, what is the cost of Euler preprocessing and the lazy segment tree?

*Answer:* O(n) preprocessing, O(log n) per operation, total O(n+q log n), space O(n).

## Summary

**Entry-time Euler traversal** turns each subtree u into **a contiguous half-open interval `[tin[u],tout[u])`** in an array containing each vertex once. The interval length equals the subtree size, and ancestry can be checked in O(1).

After flattening, **choose the array data structure based on query types**: prefix sums for static sums, Fenwick tree for point updates and range sums, and lazy segment tree for **subtree range adds and subtree sums**. On an n-vertex tree with q dynamic queries, Euler + segment tree runs in **O(n+q log n)** time and O(n) space.

Keep three foundational assumptions in mind: **the input is truly a tree, the root and structure stay fixed, and both interval bounds follow the half-open convention consistently**. Path queries, repeated rerooting, or edge modifications are extended problems requiring additional techniques.
