# Path Distances and Weight Sums in Trees

## 1. The Problem and What to Distinguish First

Given a **weighted undirected tree** with `n` vertices where each edge `e` has weight `w(e)`, we receive many queries, each giving two vertices `u,v` and asking for:

1. **Edge-count distance** along the path from `u` to `v`.
2. **Sum of edge weights** along that path.
3. When needed, **listing the vertices** in exact order along the path.
4. If the problem is rooted, possibly the **Lowest Common Ancestor (LCA)** of `u` and `v`.

In a **tree**, there is **exactly one simple path** between any two vertices. Thanks to that uniqueness, we never have to “choose the best path” among many as in Dijkstra or Floyd–Warshall on general graphs. The task is simply to locate the unique path and compute quantities on it quickly.

Example tree:

```text
            0
         4 / \ 2
          1   2
        7/ \-3 / \1
        3   4 5   6
             / \
           0/   \9
           7     8

Exact edge list:
0--1 (4)      0--2 (2)
1--3 (7)      1--4 (-3)
2--5 (5)      2--6 (1)
5--7 (0)      5--8 (9)

Vertices: 9; edges: 8.
```

Simple path from `3` to `8`:

```text
3 -> 1 -> 0 -> 2 -> 5 -> 8

Edge count = 5
Weight sum = 7 + 4 + 2 + 5 + 9 = 27
```

Path from `3` to `4`:

```text
3 -> 1 -> 4

Edge count = 2
Weight sum = 7 + (-3) = 4
```

**Edge-count distance is not the same as weight sum.** Negative or zero weights make the difference even clearer: a path with more edges can have a smaller weight sum.

This lesson progresses from answering one query with DFS/BFS to preprocessing **depth + prefix weight sum from root + LCA via binary lifting**, enabling `O(\log n)` queries instead of walking each path every time. It includes proofs of formulas, handling huge weights, standalone **Java 17** code, reference outputs, cross-check tests, and key variants.

## 2. Data Contract and Tree Definition

### 2.1. What Is an Undirected Tree?

An undirected tree `T=(V,E)` is a **connected** and **acyclic** graph. For `n\ge1`:

\[
|E|=n-1.
\]

The following conditions are equivalent characterizations of a tree:

- Connected and acyclic.
- Connected with `n-1` edges.
- Acyclic with `n-1` edges.

Every pair of vertices has a unique simple path. If two distinct simple paths connected `u,v`, their union would contain a cycle, contradicting acyclicity. If no path existed, the graph would be disconnected. This uniqueness underlies every distance formula in this lesson.

A tree with `n=1` has no edges; the path from vertex `0` to itself is simply `[0]`, with both edge count and weight sum equal to `0`.

### 2.2. Weighted Edges

An undirected edge `\{u,v\}` of weight `w` can be traversed in either direction. Each edge appears once in the physical edge list, while in an **adjacency list** we normally insert two entries:

```text
adj[u].add((v, w))
adj[v].add((u, w))
```

If individual edge weights are `long`, summing many edges can exceed `long` bounds. The Java program in this lesson uses **`BigInteger`** for **prefix sums** and path-sum results while keeping each individual edge weight as `long`.

Weights can be:

- Positive: lengths, travel times, or nonnegative costs in many contexts.
- Zero: `0`.
- Negative: signed gains/costs in the **sum along the unique simple path** model.

**Mathematical note:** with negative weights, “sum of weights on the unique simple path” remains well-defined. However, if a problem asks for a “minimum-cost walk” allowing the same undirected edge to be traversed repeatedly, a negative edge can be traversed back and forth endlessly, driving the sum down without bound. Do not conflate that problem with simple-path sums on a tree.

### 2.3. Always Verify the Input Is Truly a Tree

Checking `m=n-1` alone is insufficient if the graph may be disconnected or contain cycles. For instance, `n=4,m=3` with three edges forming a triangle on `\{0,1,2\}` and vertex `3` isolated has `n-1` edges yet **is not a tree**.

Therefore, the sample implementation checks:

1. `n\ge1` and `root` is valid.
2. Exactly `n-1` edges.
3. All edge endpoints lie in `0..n-1`.
4. Using **DSU (Disjoint Set Union)**, union only distinct components. If `union(u,v)` returns `false`, the edge creates a cycle ⇒ invalid input.
5. After processing all edges, DSU must have **one component**.

This also automatically rejects **self-loops** `u--u` and **parallel edges** forming 2-edge cycles. If the input is a **forest** instead of a single tree, queries must be scoped per component; you cannot ask for the LCA of vertices in different components.

## 3. Simplest Approach: DFS or BFS per Query

If there are few queries, you can find the path from `u` to `v` via DFS/BFS at query time.

Idea:

```text
query(u, v):
    run DFS/BFS from u
    record parent[x] and edge weight leading to x
    reach v
    walk parent links backward from v to u to reconstruct the path
    count edges and sum weights
```

In a connected tree, because the simple path is unique, both DFS and BFS find the **exact same sequence of vertices**, differing only in the order they explore irrelevant branches.

**Complexity:** each query takes `O(n)` worst-case time because the tree has `n-1` edges. Memory for `visited/parent/queue` is `O(n)`. With `q` queries, total time can reach `O(qn)`.

For `n=200\,000` and `q=200\,000`, traversing the entire tree per query is too slow. We need preprocessing to answer queries quickly.

### 3.1. When Printing the Path Is Required

A path can be up to `n-1` edges long. Even using LCA, if a problem asks to **output all vertices on the path**, constructing/printing the output still takes at least:

\[
\Omega(\text{number of vertices on the path}).
\]

You cannot claim printing an `n`-vertex path runs in `O(\log n)` just because LCA is found in `O(\log n)`. Always distinguish **querying a summary value** from **outputting the entire path**.

## 4. Rooting the Tree and Three Core Arrays

Pick any vertex as the **root** (e.g., `root=0`), turning the undirected tree into a parent–child tree solely for computation. Changing the root alters parent links and LCAs, but **does not alter** the true simple path, edge count, or weight sum between any two vertices.

We compute:

- `parent[u]`: direct parent of `u`; by convention here, `parent[root]=root`.
- `depth[u]`: **number of edges** from root to `u`; `depth[root]=0`.
- `prefix[u]`: **sum of edge weights** along the simple path from root to `u`; `prefix[root]=0`.

If `v` is a child of `u` across an edge of weight `w`:

\[
parent[v]=u,
\]

\[
depth[v]=depth[u]+1,
\]

\[
prefix[v]=prefix[u]+w.
\]

These computations complete in a single `O(n)` DFS/BFS pass because each tree edge is used once to discover a child vertex.

### 4.1. Example Table with Root 0

For the tree in Section 1:

| Vertex | Parent | `depth` | `prefix` |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 4 |
| 2 | 0 | 1 | 2 |
| 3 | 1 | 2 | 11 |
| 4 | 1 | 2 | 1 |
| 5 | 2 | 2 | 7 |
| 6 | 2 | 2 | 3 |
| 7 | 5 | 3 | 7 |
| 8 | 5 | 3 | 16 |

Checks:

- `prefix[3]=4+7=11`.
- `prefix[4]=4+(-3)=1`.
- `prefix[7]=2+5+0=7`.
- `prefix[8]=2+5+9=16`.

Notice `prefix[4]=1` is **smaller than** `prefix[1]=4` because edge `1--4` has weight `-3`. That is completely valid; never assume `prefix` increases monotonically downward.

### 4.2. Traversal Invariant

When a vertex `u` is dequeued from the BFS queue:

1. `parent[u]` already points to the vertex immediately preceding `u` on the path from the root (with the root pointing to itself).
2. `depth[u]` equals the edge count of the root–`u` path.
3. `prefix[u]` equals the sum of edge weights along the root–`u` path.
4. Vertex `u` has been discovered exactly once.

Because the tree is acyclic, stepping from `u` to an undiscovered neighbor `v` guarantees edge `u--v` lies on the unique path from the root to `v`. Thus the formulas preserve the invariant.

## 5. LCA: Lowest Common Ancestor

**LCA(u,v)** is the **deepest** vertex that is an ancestor of both `u` and `v` in the rooted tree.

Examples in the sample tree rooted at `0`:

```text
LCA(3, 4) = 1
LCA(7, 8) = 5
LCA(3, 8) = 0
LCA(4, 6) = 0
LCA(2, 2) = 2
```

If `u` is an ancestor of `v`, then `LCA(u,v)=u`. If `u=v`, then `LCA(u,u)=u`.

### 5.1. Why Is LCA the Path-Splitting Point?

Let:

\[
a=LCA(u,v).
\]

The simple path from `u` to `v` travels:

1. Upward from `u` along parent links to `a`.
2. Downward from `a` along child links to `v`.

These two segments share no edges and meet only at `a`. If a path from `u` to `v` avoided `a`, it would pass through another common ancestor deeper than `a`, contradicting the definition of LCA.

Hence:

\[
path(u,v)=path(u,a)\ \cup\ path(a,v),
\]

with vertex `a` included **only once** when listing the vertex sequence.

## 6. Edge-Count Distance Formula

With `a=LCA(u,v)`:

- Path from `u` up to `a` has `depth[u]-depth[a]` edges.
- Path from `a` down to `v` has `depth[v]-depth[a]` edges.

Summing both segments:

\[
\boxed{
edgeDistance(u,v)
=depth[u]+depth[v]-2\,depth[LCA(u,v)].
}
\]

This is the **edge count** on the simple path. If all edges have length `1`, it is also the total length.

Examples:

\[
edgeDistance(3,8)
=2+3-2\cdot0=5.
\]

\[
edgeDistance(3,4)
=2+2-2\cdot1=2.
\]

\[
edgeDistance(7,8)
=3+3-2\cdot2=2.
\]

\[
edgeDistance(u,u)=0.
\]

**Caution:** `depth` always counts **edges**, not weight sums. Never assign `depth[child]=depth[parent]+weight` and then plug it into the edge-count formula, because that changes the meaning of `depth`.

### 6.1. Why Return `long` for Edge Count?

Every simple path in a tree has at most `n-1` edges, so for an `int` size `n`, the final answer fits in `int`. However, the intermediate sum `depth[u]+depth[v]` computed in `int` could overflow at extreme sizes.

The Java example uses:

```java
long count = (long) depth[u] + depth[v]
    - 2L * depth[lca];
```

Casting to `long` before adding protects intermediate expressions and clarifies the numeric contract.

## 7. Path Weight-Sum Formula

Again let `a=LCA(u,v)`. Because:

\[
prefix[u]
=prefix[a]+weight(path(a,u)),
\]

we have:

\[
weight(path(u,a))=prefix[u]-prefix[a].
\]

Similarly:

\[
weight(path(a,v))=prefix[v]-prefix[a].
\]

Adding the two segments:

\[
\boxed{
pathSum(u,v)
=prefix[u]+prefix[v]-2\,prefix[LCA(u,v)].
}
\]

This formula mirrors the edge-count formula, substituting **weight prefixes** for depths.

### 7.1. Example with Negative Weights

Compute path `3\to4`:

- `prefix[3]=11`.
- `prefix[4]=1`.
- `LCA(3,4)=1`, `prefix[1]=4`.

Thus:

\[
pathSum(3,4)=11+1-2\cdot4=4.
\]

Direct check: `3\to1` weighs `7`; `1\to4` weighs `-3`. Total `7-3=4`.

### 7.2. Example Passing Through the Root

Compute path `3\to8`:

- `prefix[3]=11`.
- `prefix[8]=16`.
- `LCA(3,8)=0`, `prefix[0]=0`.

\[
pathSum(3,8)=11+16-2\cdot0=27.
\]

The path is `3\to1\to0\to2\to5\to8` with weights `7,4,2,5,9`, summing to `27`.

### 7.3. Example Not Passing Through the Root

Compute `7\to8`:

- `prefix[7]=7`.
- `prefix[8]=16`.
- `LCA(7,8)=5`, `prefix[5]=7`.

\[
pathSum(7,8)=7+16-2\cdot7=9.
\]

Path `7\to5\to8` has weights `0+9=9`. **Merely adding `prefix[7]+prefix[8]` counts the root–`5` segment twice**, giving the wrong answer `23`. You must subtract twice the prefix of the LCA.

### 7.4. Same-Vertex Case

\[
pathSum(u,u)=prefix[u]+prefix[u]-2prefix[u]=0.
\]

This is the **sum of edge weights on an empty path**. If a problem asks for the sum of **vertex values** along the path including `u`, the answer for `(u,u)` must equal that vertex's value, not `0`. Section 13 gives the separate formula.

## 8. Binary Lifting: Finding LCA in O(log n)

If every query walked `parent` links up to the root, a path tree `0-1-2-\cdots-(n-1)` would make queries take `O(n)`.

**Binary lifting (power-of-two ancestor jumping)** stores:

\[
up[k][u]=\text{ancestor }2^k\text{ edges above }u.
\]

The root is set as **its own parent** so lifting past the root never accesses `-1`. Thus `up[k][root]=root`.

### 8.1. Preprocessing the `up` Table

Base case:

\[
up[0][u]=parent[u].
\]

Inductive step:

\[
\boxed{
up[k][u]
=up[k-1][\,up[k-1][u]\,].
}
\]

Taking two consecutive jumps of `2^{k-1}` steps equals taking `2^k` steps.

Choose `LOG` such that `2^{LOG-1}\le n<2^{LOG}` (at least one level is still needed when `n=1`). The table has `LOG` rows and `n` columns.

Example in the sample tree:

```text
parent[8] = 5     => up[0][8] = 5
parent[5] = 2     => up[1][8] = 2  (2 edges up)
parent[2] = 0     => 3 edges up to root 0
```

### 8.2. Lifting the Deeper Vertex

Assume `depth[u]>depth[v]`. First lift `u` by:

\[
\Delta=depth[u]-depth[v].
\]

Decompose `\Delta` into a sum of powers of two and jump along the set bits. For instance, `\Delta=13=8+4+1` needs only three jumps, not thirteen parent steps.

After lifting, both vertices have the same depth.

### 8.3. Finding the Branching Point

- If both vertices **coincide** after lifting, that vertex is the LCA.
- If they differ, iterate `k` from largest down to `0`.
- If `up[k][u]\ne up[k][v]`, both remain in distinct branches after climbing `2^k` steps; lift both without **overshooting the LCA**.
- Afterward, `u` and `v` are two children in different branches right below the LCA; the answer is `up[0][u]`.

Pseudocode:

```text
lca(u, v):
    if depth[u] < depth[v]:
        swap(u, v)

    u = raise(u, depth[u] - depth[v])

    if u == v:
        return u

    for k = LOG-1 down to 0:
        if up[k][u] != up[k][v]:
            u = up[k][u]
            v = up[k][v]

    return up[0][u]
```

Each query inspects at most `O(\log n)` levels. Once LCA is known, edge count and weight sum require only constant-time arithmetic (or bit-length-dependent arithmetic with `BigInteger`).

## 9. Proof of Correctness of Binary Lifting LCA

### 9.1. `up` Table Invariant

Proof by induction on `k`:

- `k=0`: `up[0][u]=parent[u]` is the ancestor 1 step up (or root for root).
- Assume `up[k-1][u]` is the ancestor after `2^{k-1}` steps (or root if clamped at root).
- Taking another `2^{k-1}` steps from `up[k-1][u]` reaches the ancestor after `2^k` total steps, matching `up[k][u]`.

Hence the jump table is accurate.

### 9.2. Equalizing Depths Invariant

Assume `u` is deeper than `v`. The original LCA of the pair lies at depth **no greater than** `depth[v]`. Lifting `u` by the depth difference cannot overshoot the LCA: if `v` is an ancestor, it stops right at `v`; otherwise `u` stays inside its own branch below the LCA.

Thus equalizing depths **does not change** the target LCA.

### 9.3. Simultaneous-Lifting Invariant

Once both vertices share the same depth and remain distinct, they lie in separate branches below the LCA.

If `up[k][u]\ne up[k][v]`, their ancestors `2^k` steps up still differ. Because all ancestors **at or above the LCA** are shared, neither vertex has reached the LCA yet. Both can safely lift by `2^k` steps without passing the LCA.

If their ancestors are equal, jumping that level would place both at or above the LCA; the algorithm **does not jump**.

After all levels finish, the two vertices are still distinct yet have the same direct parent. That parent is the **lowest common ancestor**.

### 9.4. Path Sum via LCA

Every simple path `u\rightsquigarrow v` splits into two edge-disjoint segments `u\rightsquigarrow LCA` and `LCA\rightsquigarrow v`. Prefix differences compute each segment's weight sum because prefixes measure totals from the root on the same tree.

Adding both prefix differences yields:

\[
prefix[u]-prefix[a]+prefix[v]-prefix[a]
=prefix[u]+prefix[v]-2prefix[a].
\]

This completes the proof of the path-sum formula, without relying on weights being nonnegative.

## 10. Full Example: Multiple Query Types on One Tree

For the 9-vertex tree from Section 1, root `0`:

| Query `u,v` | LCA | Edge Count | Weight Sum | Vertex Path |
|---|---:|---:|---:|---|
| `(3,4)` | 1 | 2 | 4 | `3→1→4` |
| `(3,8)` | 0 | 5 | 27 | `3→1→0→2→5→8` |
| `(7,8)` | 5 | 2 | 9 | `7→5→8` |
| `(4,6)` | 0 | 4 | 4 | `4→1→0→2→6` |
| `(2,2)` | 2 | 0 | 0 | `2` |
| `(0,8)` | 0 | 3 | 16 | `0→2→5→8` |

Details for row `(4,6)`:

```text
4 -> 1 -> 0 -> 2 -> 6
Weights: -3, 4, 2, 1
Edge count: 4
Sum: -3+4+2+1=4
```

Although the sum equals `4`, matching the edge count `4` is pure coincidence. For `(3,8)`, edge count is `5` while the sum is `27`.

### What If the Root Changes?

If you pick root `5` instead of `0`:

- `parent`, `depth`, `prefix`, and `LCA` may all change.
- However, **the path `3\rightsquigarrow8`**, its edge count **5**, and its sum **27** remain identical.
- `prefix[u]+prefix[v]-2prefix[LCA]` still holds because all three prefixes are computed **consistently from the same new root**.

Never mix `prefix` computed under root `0` with an LCA computed under root `5`: the components would no longer share a reference frame.

## 11. Complete Java 17+: LCA, Edge Count, Weight Sum, and Explicit Path

The program below uses **iterative BFS** to root the tree, avoiding deep recursion and `StackOverflowError` on path trees. It builds an **ancestor jump table**, answers queries in `O(\log n)`, and provides a separate method returning the path's vertex sequence in `O(\text{path length})`.

Contract:

- `n\ge1`; vertices numbered `0` to `n-1`.
- Edge list has `n-1` items forming **a valid undirected tree**.
- Edges carry `long` weights, which may be negative, zero, or very large.
- `root` is a valid vertex.
- Query `(u,v)` must lie in `0..n-1`.
- Weight sums use `BigInteger`, avoiding overflow across many edges.
- `Query` returns `lca`, `edgeCount` (`long`), and `weightSum`.
- `pathVertices` is optional; outputting the path costs time proportional to the number of emitted vertices.

Save the entire program in **`TreePathQueriesDemo.java`**:

```java
import java.math.BigInteger;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Deque;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public final class TreePathQueriesDemo {
    private TreePathQueriesDemo() {
    }

    public record Edge(int u, int v, long weight) {
    }

    private record Arc(int to, long weight) {
    }

    public record Query(
            int lca,
            long edgeCount,
            BigInteger weightSum) {
    }

    // Validate that the input is a tree, not an arbitrary graph.
    private static final class DSU {
        final int[] parent;
        final int[] size;
        int components;

        DSU(int n) {
            parent = new int[n];
            size = new int[n];
            components = n;
            Arrays.fill(size, 1);
            for (int i = 0; i < n; i++) {
                parent[i] = i;
            }
        }

        int find(int x) {
            if (parent[x] != x) {
                parent[x] = find(parent[x]);
            }
            return parent[x];
        }

        boolean union(int a, int b) {
            int x = find(a);
            int y = find(b);
            if (x == y) {
                return false;
            }
            if (size[x] < size[y]) {
                int tmp = x;
                x = y;
                y = tmp;
            }
            parent[y] = x;
            size[x] += size[y];
            components--;
            return true;
        }
    }

    public static final class TreeIndex {
        private final int n;
        private final int log;
        private final int[] depth;
        private final int[][] up;
        private final BigInteger[] prefix;

        public TreeIndex(int n, List<Edge> edges, int root) {
            Objects.requireNonNull(edges, "edges");
            if (n < 1 || root < 0 || root >= n) {
                throw new IllegalArgumentException(
                    "n must be positive and root must exist"
                );
            }
            if (edges.size() != n - 1) {
                throw new IllegalArgumentException(
                    "a tree requires exactly n-1 edges"
                );
            }

            List<List<Arc>> adj = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                adj.add(new ArrayList<>());
            }

            DSU dsu = new DSU(n);
            for (Edge e : edges) {
                Objects.requireNonNull(e, "edge");
                int u = e.u(), v = e.v();

                if (u < 0 || u >= n || v < 0 || v >= n) {
                    throw new IllegalArgumentException(
                        "edge endpoint out of range"
                    );
                }
                if (!dsu.union(u, v)) {
                    throw new IllegalArgumentException(
                        "cycle or parallel edge in input"
                    );
                }

                adj.get(u).add(new Arc(v, e.weight()));
                adj.get(v).add(new Arc(u, e.weight()));
            }
            if (dsu.components != 1) {
                throw new IllegalArgumentException(
                    "input is disconnected"
                );
            }

            this.n = n;
            int levels = 1;
            while ((1L << levels) <= n) {
                levels++;
            }
            this.log = levels;

            depth = new int[n];
            Arrays.fill(depth, -1);
            up = new int[log][n];
            prefix = new BigInteger[n];

            Deque<Integer> queue = new ArrayDeque<>();
            queue.addLast(root);
            depth[root] = 0;
            up[0][root] = root;
            prefix[root] = BigInteger.ZERO;

            // Avoid recursion: prevents stack overflow on deep trees.
            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (Arc arc : adj.get(u)) {
                    int v = arc.to();
                    if (depth[v] != -1) {
                        continue;
                    }
                    depth[v] = depth[u] + 1;
                    up[0][v] = u;
                    prefix[v] = prefix[u].add(
                        BigInteger.valueOf(arc.weight())
                    );
                    queue.addLast(v);
                }
            }

            for (int k = 1; k < log; k++) {
                for (int u = 0; u < n; u++) {
                    up[k][u] =
                        up[k - 1][up[k - 1][u]];
                }
            }
        }

        private void checkVertex(int u) {
            if (u < 0 || u >= n) {
                throw new IllegalArgumentException(
                    "query vertex out of range"
                );
            }
        }

        // Lift u by 'steps' edges via bits.
        private int raise(int u, int steps) {
            int bit = 0;
            while (steps != 0) {
                if ((steps & 1) != 0) {
                    u = up[bit][u];
                }
                steps >>>= 1;
                bit++;
            }
            return u;
        }

        public int lca(int u, int v) {
            checkVertex(u);
            checkVertex(v);

            if (depth[u] < depth[v]) {
                int tmp = u;
                u = v;
                v = tmp;
            }

            u = raise(u, depth[u] - depth[v]);
            if (u == v) {
                return u;
            }

            for (int k = log - 1; k >= 0; k--) {
                if (up[k][u] != up[k][v]) {
                    u = up[k][u];
                    v = up[k][v];
                }
            }
            return up[0][u];
        }

        public Query query(int u, int v) {
            int a = lca(u, v);

            long edgesOnPath =
                (long) depth[u] + depth[v]
                - 2L * depth[a];

            BigInteger total = prefix[u]
                .add(prefix[v])
                .subtract(prefix[a].shiftLeft(1));

            return new Query(a, edgesOnPath, total);
        }

        // Cost O(vertices on path): use when printing the path.
        public List<Integer> pathVertices(int u, int v) {
            int a = lca(u, v);
            List<Integer> left = new ArrayList<>();
            List<Integer> right = new ArrayList<>();

            for (int x = u; x != a; x = up[0][x]) {
                left.add(x);
            }
            left.add(a);

            for (int x = v; x != a; x = up[0][x]) {
                right.add(x);
            }
            Collections.reverse(right);
            left.addAll(right);
            return List.copyOf(left);
        }
    }

    // Independent oracle: BFS to build the true path from s to t.
    // Used only for testing; does not rely on up[]/prefix[].
    private static List<Integer> bfsPath(
            int n, List<Edge> edges, int s, int t) {
        List<List<Integer>> adj = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            adj.add(new ArrayList<>());
        }
        for (Edge e : edges) {
            adj.get(e.u()).add(e.v());
            adj.get(e.v()).add(e.u());
        }

        int[] parent = new int[n];
        Arrays.fill(parent, -1);
        Deque<Integer> queue = new ArrayDeque<>();
        queue.addLast(s);
        parent[s] = s;

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            for (int v : adj.get(u)) {
                if (parent[v] == -1) {
                    parent[v] = u;
                    queue.addLast(v);
                }
            }
        }

        if (parent[t] == -1) {
            throw new AssertionError(
                "disconnected input in BFS oracle"
            );
        }

        List<Integer> path = new ArrayList<>();
        for (int x = t; x != s; x = parent[x]) {
            path.add(x);
        }
        path.add(s);
        Collections.reverse(path);
        return List.copyOf(path);
    }

    // Sum along a BFS path: look up the actual edge between each pair.
    private static BigInteger bfsPathWeight(
            List<Edge> edges, List<Integer> path) {
        BigInteger total = BigInteger.ZERO;
        for (int i = 1; i < path.size(); i++) {
            int a = path.get(i - 1);
            int b = path.get(i);
            boolean found = false;

            for (Edge e : edges) {
                if ((e.u() == a && e.v() == b)
                        || (e.u() == b && e.v() == a)) {
                    total = total.add(
                        BigInteger.valueOf(e.weight())
                    );
                    found = true;
                    break;
                }
            }
            if (!found) {
                throw new AssertionError(
                    "BFS path uses a missing edge"
                );
            }
        }
        return total;
    }

    // Independent LCA oracle: intersect root->u and root->v paths.
    private static int naiveLca(
            int n, List<Edge> edges, int root,
            int u, int v) {
        List<Integer> ru = bfsPath(n, edges, root, u);
        List<Integer> rv = bfsPath(n, edges, root, v);
        int answer = root;

        for (int i = 0;
                i < Math.min(ru.size(), rv.size()); i++) {
            if (!ru.get(i).equals(rv.get(i))) {
                break;
            }
            answer = ru.get(i);
        }
        return answer;
    }

    private static void show(
            String label, TreeIndex index,
            int u, int v) {
        Query q = index.query(u, v);
        System.out.println(
            label + ": lca=" + q.lca()
            + " edges=" + q.edgeCount()
            + " weight=" + q.weightSum()
            + " path=" + index.pathVertices(u, v)
        );
    }

    public static void main(String[] args) {
        List<Edge> example = List.of(
            new Edge(0, 1, 4),
            new Edge(0, 2, 2),
            new Edge(1, 3, 7),
            new Edge(1, 4, -3),
            new Edge(2, 5, 5),
            new Edge(2, 6, 1),
            new Edge(5, 7, 0),
            new Edge(5, 8, 9)
        );

        TreeIndex index = new TreeIndex(9, example, 0);
        show("Main 3->4", index, 3, 4);
        show("Main 3->8", index, 3, 8);
        show("Main 7->8", index, 7, 8);
        show("Main 4->6", index, 4, 6);
        show("Main 2->2", index, 2, 2);
        show("Main 0->8", index, 0, 8);

        TreeIndex single =
            new TreeIndex(1, List.of(), 0);
        show("Single 0->0", single, 0, 0);

        List<Edge> huge = List.of(
            new Edge(0, 1, Long.MAX_VALUE),
            new Edge(1, 2, Long.MAX_VALUE)
        );
        TreeIndex large = new TreeIndex(3, huge, 0);
        show("Long.MAX_VALUE twice", large, 0, 2);

        List<Edge> negativeExtreme = List.of(
            new Edge(0, 1, Long.MIN_VALUE),
            new Edge(1, 2, -5)
        );
        TreeIndex neg =
            new TreeIndex(3, negativeExtreme, 0);
        show("Long.MIN_VALUE plus -5", neg, 0, 2);

        boolean cycleRejected = false;
        try {
            new TreeIndex(3, List.of(
                new Edge(0, 1, 1),
                new Edge(0, 1, 2)
            ), 0);
        } catch (IllegalArgumentException expected) {
            cycleRejected = true;
        }
        System.out.println(
            "Cycle/multi-edge rejected: " + cycleRejected
        );

        boolean invalidVertexRejected = false;
        try {
            index.query(3, 9);
        } catch (IllegalArgumentException expected) {
            invalidVertexRejected = true;
        }
        System.out.println(
            "Invalid vertex rejected: "
            + invalidVertexRejected
        );

        // Cross-check: 400 random trees, 12 queries per tree.
        Random random = new Random(319L);
        int checked = 0;

        for (int trial = 0; trial < 400; trial++) {
            int n = 1 + random.nextInt(20);
            int root = random.nextInt(n);
            List<Edge> edges = new ArrayList<>();

            // Connect each vertex v>0 to one earlier vertex.
            for (int v = 1; v < n; v++) {
                int parent = random.nextInt(v);
                long weight = random.nextInt(41) - 20L;
                edges.add(new Edge(v, parent, weight));
            }

            TreeIndex tree = new TreeIndex(n, edges, root);

            for (int q = 0; q < 12; q++) {
                int u = random.nextInt(n);
                int v = random.nextInt(n);

                List<Integer> expectedPath =
                    bfsPath(n, edges, u, v);
                BigInteger expectedSum =
                    bfsPathWeight(edges, expectedPath);
                int expectedLca =
                    naiveLca(n, edges, root, u, v);

                Query got = tree.query(u, v);
                if (got.lca() != expectedLca
                        || got.edgeCount()
                            != expectedPath.size() - 1L
                        || !got.weightSum().equals(expectedSum)
                        || !tree.pathVertices(u, v)
                            .equals(expectedPath)) {
                    throw new AssertionError(
                        "Mismatch at trial=" + trial
                        + " query=" + q
                    );
                }
            }
            checked++;
        }

        System.out.println(
            "Random BFS comparisons: " + checked
        );
    }
}
```

Compile and run with **JDK 17 or later**, saving the file as UTF-8:

```bash
javac -encoding UTF-8 TreePathQueriesDemo.java
java TreePathQueriesDemo
```

**Exact stdout:**

```text
Main 3->4: lca=1 edges=2 weight=4 path=[3, 1, 4]
Main 3->8: lca=0 edges=5 weight=27 path=[3, 1, 0, 2, 5, 8]
Main 7->8: lca=5 edges=2 weight=9 path=[7, 5, 8]
Main 4->6: lca=0 edges=4 weight=4 path=[4, 1, 0, 2, 6]
Main 2->2: lca=2 edges=0 weight=0 path=[2]
Main 0->8: lca=0 edges=3 weight=16 path=[0, 2, 5, 8]
Single 0->0: lca=0 edges=0 weight=0 path=[0]
Long.MAX_VALUE twice: lca=0 edges=2 weight=18446744073709551614 path=[0, 1, 2]
Long.MIN_VALUE plus -5: lca=0 edges=2 weight=-9223372036854775813 path=[0, 1, 2]
Cycle/multi-edge rejected: true
Invalid vertex rejected: true
Random BFS comparisons: 400
```

### 11.1. Why Does the Root Point to Itself?

A tree has one root; for that root, no “true parent” exists. However, `up[k][root]=root` ensures every ancestor jump uses a valid array index, even when lifting more steps than the actual depth.

If `-1` were used for the root's parent, you would have to guard continuously against indexing `up[k][-1]`. Either approach works when implemented carefully; this example chooses **self-pointing root** for simplicity.

### 11.2. Why Use Iterative BFS?

A path tree can have depth near `n`. Recursive DFS in Java can throw `StackOverflowError` when `n` is very large. BFS uses `ArrayDeque` with a `while` loop, independent of Java call-stack depth.

Even with BFS, `parent/depth/prefix` are still exact because a tree has a **unique path from the root to every vertex**. DFS is not required to build the parent tree.

### 11.3. Why Validate with DSU First?

If the input contains a cycle, there can be **multiple simple paths** between two vertices. Then `pathSum` is no longer unique unless a path-selection rule is specified. If the input is disconnected, the LCA of two vertices in different components **does not exist**.

Checking `n-1` edges + `DSU.union` finding no cycles + one component ensures the data is strictly a **tree**. The code rejects parallel edges and self-loops that form cycles rather than silently picking one DFS spanning tree and answering as if it were the unique path of the input graph.

### 11.4. Why Are Queries O(log n) While Path Reconstruction Is Not?

`query(u,v)` only:

1. Finds `LCA(u,v)` using `O(\log n)` jumps.
2. Computes `edgeCount` from depths.
3. Computes `weightSum` from prefixes.

It does not walk the vertices on the path. By contrast, `pathVertices(u,v)` must append `u,parent[u],...` up to LCA and descend to `v`. Hence it takes **`O(\ell+1)`** time and space for a path of `\ell` edges, in addition to `O(\log n)` for LCA.

**Never call all of `show` `O(\log n)`**, because `show` invokes both `query` and full path reconstruction/printing.

### 11.5. `BigInteger` Bounds

Each edge weight is `long`, while prefixes and returned sums are `BigInteger` so summing valid `long` weights never overflows.

Example:

\[
Long.MAX\_VALUE + Long.MAX\_VALUE
=18446744073709551614,
\]

which exceeds `Long.MAX_VALUE` yet is represented exactly.

Similarly:

\[
Long.MIN\_VALUE-5=-9223372036854775813.
\]

If a problem supplies only `int` weights and guarantees sums fit in `long`, you can use `long prefix[]` to reduce overhead; just prove the bound before dropping `BigInteger`.

## 12. Exact Complexity

Let `n` be the number of vertices, `q` the number of queries, and `\ell` the number of edges on a printed path.

| Operation | Time | Auxiliary Space |
|---|---|---|
| Validate tree via DSU | `O(n\alpha(n))` | `O(n)` |
| Build adjacency list | `O(n)` on a tree since `m=n-1` | `O(n)` |
| BFS rooting, depth/prefix | `O(n)` traversal | `O(n)` |
| Build jump table `up` | `O(n\log n)` | `O(n\log n)` |
| Compute one `LCA(u,v)` | `O(\log n)` | `O(1)` beyond table |
| Return edge count and weight sum | `O(\log n)` including LCA | `O(1)` for formula |
| Output path vertices | `O(\log n+\ell+1)` | `O(\ell+1)` for list |
| `q` value-only queries | `O(n\log n+q\log n)` | `O(n\log n)` |

These complexities assume standard fixed-width arithmetic. With `BigInteger`, additions/subtractions and result objects also incur cost proportional to the bit-length of the sums. In exercises with `long`-bounded edge weights and practical `n`, this cost is typically small, though one should not claim strict constant time for arbitrary-precision integers.

### Memory Note

The `up[LOG][n]` table holds roughly `n\lfloor\log_2n\rfloor` `int` elements, which can become large for huge `n`. Binary lifting pays off for many queries, whereas for a single query, direct DFS/BFS is simpler and lighter.

## 13. Important Variant: Sum of Vertex Values Instead of Edge Weights

Many problems say “sum of weights along the path,” where weights may reside on:

- **Edges**: use the edge-prefix formula proved above.
- **Vertices**: use a slightly different formula because the **LCA itself is a vertex on the path**.

If each vertex `u` has value `value[u]`, define:

\[
vertexPrefix[u]
=\sum_{x\text{ on path from root to }u}value[x],
\]

**including both root and `u`**. With `a=LCA(u,v)`, the sum of vertex values on path `u\rightsquigarrow v` is:

\[
\boxed{
vertexPathSum(u,v)
=vertexPrefix[u]+vertexPrefix[v]
-2\,vertexPrefix[a]+value[a].
}
\]

Why add `value[a]` back?

Both prefixes include the entire segment from root down to `a`. Subtracting `vertexPrefix[a]` twice removes the contribution of **`a` itself** completely. Since vertex `a` must be counted **once** on path `u\rightsquigarrow v`, we add `value[a]` back.

### 13.1. Vertex-Value Example

Consider the three-vertex tree `0--1--2` with vertex values:

```text
value[0] = 5
value[1] = 7
value[2] = -2

root=0
vertexPrefix[0]=5
vertexPrefix[1]=12
vertexPrefix[2]=10
```

The sum of vertex values on path `1\to2` is `7+(-2)=5`.

By the formula:

\[
12+10-2\cdot12+7=5.
\]

Mistakenly using the **edge** formula without `+value[LCA]` yields `-2`, missing vertex `1`'s value.

For query `(u,u)`:

\[
vertexPathSum(u,u)=value[u],
\]

unlike the **edge weight sum** from `u` to itself, which is always `0`.

### 13.2. Counting Vertices Instead of Edges

If you need the **number of vertices** on a simple path:

\[
\boxed{vertexCount(u,v)=edgeDistance(u,v)+1.}
\]

For instance, path `3\to1\to4` has **2 edges** but **3 vertices**. Query `(u,u)` has **0 edges** and **1 vertex**.

## 14. Other Queries and When Prefix Formulas Are Insufficient

### 14.1. Sum Is an Additive Operation

Weight sum satisfies:

\[
sum(A\cup B)=sum(A)+sum(B)
\]

for disjoint edge sets `A,B`. That is why we can take prefixes from the root and **subtract the shared segment**.

However, if a query asks for the **maximum/minimum edge** on a path, prefix subtraction such as:

```text
maxPrefix[u] + maxPrefix[v] - 2 * maxPrefix[LCA]
```

**is meaningless**. `max` has no inverse operation like addition does. You must maintain a binary lifting table of **min/max over `2^k` jumps**, or use another technique.

Example:

```text
maxUp[k][u] = heaviest edge on segment from u up to up[k][u]
maxUp[k][u] = max(
    maxUp[k-1][u],
    maxUp[k-1][up[k-1][u]]
)
```

While lifting both vertices to find LCA, simultaneously merge the `max` aggregates of the jumped segments. Max/min queries run in `O(\log n)` after `O(n\log n)` preprocessing.

### 14.2. Path XOR

If integer weights are combined via **XOR**, XOR satisfies `x\oplus x=0`. Thus defining `xorPrefix[u]` as the XOR of edge weights from root to `u` gives:

\[
\boxed{pathXor(u,v)=xorPrefix[u]\oplus xorPrefix[v].}
\]

There is no need to XOR the LCA separately, because every edge on the root–LCA segment appears twice and cancels out under XOR. This is specific to XOR, **not** arithmetic sums.

### 14.3. Weighted Metric Distance

If all edges have **nonnegative** weights, the simple-path weight sum can be treated as a **weighted shortest-path distance** because a tree has only one simple path, and detours cannot lower the sum.

If all edges are strictly **positive**, it satisfies positivity for distinct vertices. If weight `0` edges exist, two distinct vertices can have “weighted distance” `0`, giving only a **pseudometric** under some definitions.

If negative edges exist, path sum remains algebraically well-defined but **is no longer a metric**; never apply theorems requiring nonnegative distances or the standard metric triangle inequality.

## 15. What If Edge Weights Change Over Time?

The Java code in Section 11 handles a **static tree**: edges and weights do not change after preprocessing.

Suppose the weight of edge `e` changes from `w` to `w+\Delta`. Once the tree is rooted, pick the child endpoint `child` of that edge. Every vertex in the **subtree of `child`** has its root prefix increased by `\Delta`; vertices outside that subtree stay unchanged.

Thus updating one edge affects an **entire subtree**, not just its two endpoints.

### 15.1. Do Not Update Only the Two Endpoints' Prefixes

If you update only `prefix[child]` without updating all descendants' prefixes, queries passing through lower edges will return wrong answers. Nor can you continue using stale prefixes without a dynamic update structure.

### 15.2. Euler Tour + Fenwick/Segment Tree for Edge Updates

On a rooted tree, build an **entry-time DFS Euler order** so that every subtree occupies a **contiguous range** `[tin[u],tout[u])` under the one-entry-per-vertex convention.

Changing edge `parent[child]--child` by `+\Delta` adds `\Delta` to the root-prefix of **every vertex in `child`'s subtree**. You can:

- Use a **lazy segment tree** for **range add** on the subtree interval and **point query** at `tin[u]`.
- Or use a **Fenwick tree over a difference array** for range add and point query.

To query a path sum:

\[
dynamicPrefix(u)+dynamicPrefix(v)
-2dynamicPrefix(LCA(u,v)).
\]

If the tree structure **does not change**, binary lifting LCA still works. Updating/reading dynamic prefixes via Fenwick/segment tree takes `O(\log n)`, keeping path sum queries at roughly `O(\log n)` plus LCA.

**Requirement:** identify the proper child vertex under the root, maintain `\Delta` accurately, and remember that `tin/tout` follows the **Euler subtree-interval convention**, not an unadjusted two-timestamp-per-vertex tour.

### 15.3. HLD for Dynamic Path Queries

**Heavy-Light Decomposition (HLD)** breaks tree paths into `O(\log n)` contiguous segments on a base array. Using a segment tree to maintain sum/min/max and weight updates, path queries typically run in `O(\log^2 n)`.

HLD is helpful when:

- Vertex or edge weights are updated frequently.
- Queries ask for min/max or general segment aggregates, not just sums.
- Diverse dynamic path operations are needed.

If you only query distance/sum on a **static tree**, binary lifting + prefix is simpler than HLD.

## 16. Trees Changing Structure: When Other Techniques Are Needed

Changing an edge weight **differs** from **adding/removing an edge**. If tree topology changes, precomputed `parent/depth/LCA` can become invalid.

For example, deleting edge `1--4` and adding `4--6`:

- Paths from `4` to many vertices change.
- Depth and parent of `4` can change.
- Old prefixes of `4` and vertices in its branch no longer match the new tree.
- Precomputed LCAs cannot be blindly reused.

For continuous dynamic **link/cut** queries, advanced structures like a **link-cut tree** or Euler-tour tree are needed where supported. If topology changes are very rare, rebuilding preprocessing after each change can be simple and valid.

Never assume a static LCA algorithm automatically supports arbitrary dynamic updates.

## 17. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Confusing edge count with weight sum | `depth` is not weight prefix | Keep `depth[]` and `prefix[]` separate |
| Running Dijkstra on a tree just to find the simple path | No need to search among multiple paths; extra implementation cost | BFS/DFS or LCA + prefix on trees |
| Treating `u\to v` and `v\to u` as two physical edges of an undirected tree | Miscounts edges; triggers false cycle errors | One input edge, two adjacency entries |
| Failing to verify input is a tree | Tree-parent formulas can miss paths or pick arbitrary cycles | Check `n-1`, acyclic, connected |
| Ignoring self-loops or parallel edges during validation | Can accept cyclic graphs | Validate every physical edge with DSU |
| Forgetting `n=1` | Accesses nonexistent edge/parent | Self-pointing root; `query(0,0)` gives 0 edges, sum 0 |
| Writing `depth[child]=depth[parent]+weight` | `depth` loses edge-count meaning | Always add `1` per edge to `depth` |
| Forgetting `prefix[root]=0` | All path sums can be wrong | Initialize explicitly at root |
| Mixing `prefix` rooted at A with LCA rooted at B | Two inconsistent reference frames | Preprocess and query under one root |
| Forgetting to subtract `2*prefix[LCA]` | Counts root–LCA segment twice | Use standard edge-weight formula |
| Mixing vertex-weight and edge-weight formulas | Drops `LCA` vertex value | For vertex weights, add back `value[LCA]` |
| Using `int` for large weights or huge depth sums | Can overflow | `BigInteger` for sums, `long` for counting |
| Using `long` for sums without problem bounds | Summing many edges can overflow | Use `BigInteger` or `Math.addExact` |
| Using `up[k][u]` before lower levels are built | Wrong jump table | Compute `up[0]` first, then `k=1..LOG-1` |
| Jumping at level `k` when ancestors already match | May overshoot LCA | Lift only when `up[k][u]!=up[k][v]` |
| Failing to bring both vertices to the same depth | Symmetric lifting breaks | Lift deeper vertex first |
| Using `parent[root]=-1` without guarding jumps | Can index `up[-1]` | Self-pointing root or explicit bounds checks |
| Believing reconstructing the full path is `O(\log n)` | Must emit `\ell+1` vertices | Separate value query API from path reconstruction |
| Calling negative-edge simple-path sums a metric | Violates nonnegativity | Distinguish simple-path sum from shortest walk |
| Using static prefixes with weight updates | Whole subtree prefixes go stale | Euler tour + Fenwick/segment tree or rebuild |
| Reusing old LCA after link/cut | Structural change breaks parent tree | Rebuild or use dynamic tree structure |
| Applying prefix-sum subtraction to max/min | Max/min lack inverse subtraction | Store min/max on binary lifting jumps or HLD |
| Checking only a few examples without comparing actual paths | Lifting bugs may go unnoticed | Generate random trees/queries and cross-check with BFS |
| Not validating `u/v` before querying | Out-of-bounds array access | Validate `0\le u,v<n` |

## 18. Independent Testing: BFS as an Oracle for the LCA Formula

Good tests must **not reuse the formula under test** to derive expected answers.

In the sample program, the `bfsPath` oracle never touches `up[]`, `depth[]`, or `prefix[]`. It inspects only the input edges to find the path from `u` to `v` via BFS. Since the input is a tree, that path is the unique simple path.

For each query pair:

1. Run BFS to construct the expected vertex list.
2. **Count edges** in the list: `expectedEdgeCount=path.size()-1`.
3. Compute the **actual weight sum** over consecutive edges in the list.
4. Find LCA independently by building `root\to u` and `root\to v` via BFS and taking the **last shared vertex in their prefix**.
5. Compare all three results against `TreeIndex.query(u,v)`.
6. Compare the vertex list against `TreeIndex.pathVertices(u,v)`.

### 18.1. Generating Guaranteed-Valid Random Trees

A simple way to build an `n`-vertex tree:

```text
for v = 1 .. n-1:
    pick random parent in [0, v-1]
    add undirected edge (parent, v) with random weight
```

Each vertex `v>0` connects to a smaller-indexed vertex, so every vertex has a path to `0`, there are `n-1` edges, and no cycles form. Then choose a random **query root**, not necessarily `0`.

To expose sign and prefix bugs, include negative, `0`, and positive weights, and vary weights across branches near the LCA rather than setting all weights to `1`.

### 18.2. Mandatory Edge Cases

```text
1 vertex, no edges: query(0,0) => edges=0, weight=0
2 vertices, 1 edge: path has exactly 1 edge
Path tree: LCA of two vertices is the shallower one
Star tree: LCA of two distinct leaves is the center if rooted at center
Balanced tree: LCA can be deeper than root
Same vertex: u==v => edges=0, weight=0
One vertex is an ancestor of the other
Two distinct branches meeting at root
Path containing zero-weight edges
Path containing negative-weight edges
Sum exceeding Long.MAX_VALUE or below Long.MIN_VALUE
Root at a leaf instead of vertex 0
Parallel edges, self-loops, cycles: must be rejected
Invalid query vertex: must be rejected
```

### 18.3. Property-Based Checks

For any edge weights (including negative) on a **static tree**:

\[
edgeDistance(u,v)=edgeDistance(v,u),
\]

\[
pathSum(u,v)=pathSum(v,u),
\]

\[
edgeDistance(u,u)=0,
\]

\[
pathSum(u,u)=0.
\]

If `x` lies on the simple path from `u` to `v`, then:

\[
edgeDistance(u,v)
=edgeDistance(u,x)+edgeDistance(x,v),
\]

\[
pathSum(u,v)
=pathSum(u,x)+pathSum(x,v).
\]

With nonnegative edge weights, the triangle inequality also holds for weight sums. With negative weights, **do not** assume standard metric inequalities.

If you change the root without changing tree topology or weights, **LCA can change**, while `edgeDistance` and `pathSum` must stay identical. That is a strong test for catching inconsistent prefix computations.

### 18.4. Testing 400 Trees as in the Program

The Java code in `main` generates **400 trees** of sizes `1..20` with random roots and weights in `[-20,20]`. Each tree runs **12 query pairs**, totaling **4,800 cross-checked queries**:

- LCA against the prefix intersection of two BFS paths from the root.
- Edge count against `path.size()-1`.
- Weight sum against summing each actual edge along the BFS path.
- Path vertex list against the BFS oracle.

Finite testing **does not replace the proof** in Section 9, but it effectively catches bugs in bit lifting, parent links, weight mixing, and path reconstruction.

## 19. Practice Exercises with Solutions

**Exercise 1 — Edge count.** In the sample tree, compute `edgeDistance(3,8)` and `edgeDistance(7,8)`.

*Answer:* `5` and `2`.

**Exercise 2 — Sum with negative weights.** Why is `pathSum(3,4)=4` even though one branch has prefix sum `11`?

*Answer:* `LCA=1`, so `11+1-2\cdot4=4`. The path has weights `7` and `-3`, summing to `4`.

**Exercise 3 — LCA.** In the sample tree rooted at `0`, find `LCA(3,4)`, `LCA(7,8)`, and `LCA(4,6)`.

*Answer:* `1`, `5`, and `0`, respectively.

**Exercise 4 — Depth.** If `depth[3]=2`, `depth[8]=3`, and `depth[LCA(3,8)]=0`, how many edges are on the path?

*Answer:* `2+3-0=5`.

**Exercise 5 — Single vertex.** A tree has only one vertex `0`. How many edges and what weight sum does path `0\to0` have?

*Answer:* Zero edges, sum `0`; if asked for the number of **vertices**, the answer is `1`.

**Exercise 6 — Not in the same tree.** A forest has two components, with `u` in component A and `v` in component B. Can you apply the shared LCA formula above?

*Answer:* No. There is no path between `u,v` and no LCA in a single tree; return `NO_PATH` or handle per component if the problem specifies a forest.

**Exercise 7 — Rerooting.** If you change the root from `0` to `5`, do the simple path and weight sum between `3,8` change?

*Answer:* No; still `5` edges and sum `27`. New `LCA`, `parent`, `depth`, and `prefix` may change, yet give the same path results when used consistently.

**Exercise 8 — Vertex values.** Given `value[0]=5,value[1]=7,value[2]=-2` on tree `0--1--2`, what is the sum of vertex values on path `1\to2`?

*Answer:* `5`. Formula: `vertexPrefix[1]+vertexPrefix[2]-2vertexPrefix[1]+value[1]=5`.

**Exercise 9 — Max on a path.** Can you return the heaviest edge on a path using `maxPrefix[u]+maxPrefix[v]-2maxPrefix[LCA]`?

*Answer:* No. `max` has no inverse subtraction like arithmetic addition; store `maxUp[k][u]` or use HLD/segment tree.

**Exercise 10 — Edge weight update.** Parent–child edge `p--c` increases its weight by `\Delta`. Which `prefix[x]` values must increase?

*Answer:* `prefix[x]` for **every vertex in the subtree rooted at `c`** under the current root; vertices outside that subtree are unchanged.

**Exercise 11 — Why `BigInteger`?** Two edges on a path both have weight `Long.MAX_VALUE`. What is the sum?

*Answer:* `18446744073709551614`, which exceeds signed `long`. Use `BigInteger` or overflow checks and appropriate bounds.

**Exercise 12 — Reconstructing the path.** Why can `pathVertices(u,v)` take `O(n)` even though `LCA(u,v)` takes `O(\log n)`?

*Answer:* It must emit every vertex on the path. On a path tree, the path can contain up to `n` vertices, so output size alone is `\Omega(n)`.

**Exercise 13 — Path XOR.** Given `xorPrefix[u]` as the XOR of edge weights from root to `u`, write the XOR formula for path `u\to v`.

*Answer:* `xorPrefix[u] ^ xorPrefix[v]`. Edges on the root–LCA segment appear twice and cancel under XOR.

**Exercise 14 — Proving path uniqueness.** Why is there only one simple path between any two distinct vertices in a tree?

*Answer:* Connectivity guarantees at least one path. If two distinct simple paths existed, their union would contain a cycle, contradicting acyclicity.

**Exercise 15 — Design for many queries.** A problem gives a static tree with large `n` and `q`; each query asks for edge count and weight sum. What should you use?

*Answer:* Root the tree once, compute `depth[]` and `prefix[]`, and build `up[][]` for binary lifting LCA. Preprocessing is `O(n\log n)`, and each query is `O(\log n)`.

## 20. Checklist for “Path Distance / Weight Sum” Problems

1. Is the input guaranteed to be a **tree**, or could it be a general graph/forest? Did you check `n-1`, connectivity, and acyclicity?
2. **Are weights on edges or on vertices?** The two prefix formulas differ at the LCA.
3. Does the problem ask for **edge count, vertex count, weight sum, min/max, or XOR**? Do not mix those quantities.
4. If there is **only one query**, `O(n)` DFS/BFS may suffice. With **many queries**, consider LCA.
5. Is the chosen root valid? Which `parent[root]` convention is used?
6. Have `depth[root]=0` and `prefix[root]=0` been initialized?
7. When moving from parent `u` to child `v`, did you set `depth[v]=depth[u]+1` and `prefix[v]=prefix[u]+w`?
8. Is `up[k][u]` built in increasing `k` order with `up[0]` correct?
9. Does LCA bring both vertices to the **same depth** first?
10. Does the edge-count formula subtract **`2depth[LCA]`**?
11. Does the edge-sum formula subtract **`2prefix[LCA]`**?
12. Can sums be negative or exceed `long`? Did you choose an adequate type and addition strategy?
13. For `u=v`, do edge queries return `0` while vertex-value queries return `value[u]`?
14. Are there **weight updates** or **link/cut** operations after preprocessing? If so, do static arrays remain valid?
15. Is **printing the full path** required? If so, include the emitted vertices in the complexity.
16. Have you cross-checked against an **independent BFS**, including path trees, star trees, roots other than `0`, zero/negative weights, and extreme values?

## Summary

In a **weighted undirected tree**, there is **exactly one simple path** between any two vertices. Root the tree to compute `depth[u]` (edge count from root), `prefix[u]` (edge weight sum from root), and `LCA(u,v)`.

With `a=LCA(u,v)`:

\[
\boxed{
edgeDistance(u,v)=depth[u]+depth[v]-2depth[a].
}
\]

\[
\boxed{
pathSum(u,v)=prefix[u]+prefix[v]-2prefix[a].
}
\]

- Binary lifting builds `up[k][u]` in **`O(n\log n)`** and answers LCA in **`O(\log n)`**.
- Edge weight sums can be **negative or exceed `long`**; use a wide enough type such as `BigInteger`.
- To count **vertices**, use `edgeDistance+1`. To sum **vertex values**, add `value[LCA]` back in the prefix formula.
- If **printing the entire path**, add `O(\ell)` time for `\ell` edges; if weights or topology change, update preprocessing or use an appropriate dynamic data structure.

**Distinguishing edge counts, edge weights, and vertex values; understanding why LCA splits the path into two segments; and computing prefixes consistently from one root are the three keys to answering tree path queries accurately and efficiently.**
