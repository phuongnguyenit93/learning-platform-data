# Lowest Common Ancestor (LCA)

## 1. Concept of LCA on a Rooted Tree

Given a **rooted tree** T, a vertex a is called an **ancestor** of vertex v if a lies on the unique path from the root to v. Under the standard convention, **every vertex is an ancestor of itself**. Every non-root vertex v has a unique parent, denoted `parent[v]`.

The **Lowest Common Ancestor (LCA)** of two vertices u and v is the **common ancestor with maximum depth**, i.e., the common ancestor closest to both vertices downward in the tree.

Example tree rooted at 0:

~~~text
              0
           /  |  \
          1   2   3
         / \ / \
        4  5 6  7
          / \  / \
         8   9 10 11
                    |
                   12
~~~

Results:

~~~text
LCA(8,9)   = 5
LCA(8,4)   = 1
LCA(8,10)  = 0
LCA(8,12)  = 0
LCA(10,12) = 7
LCA(12,11) = 11
LCA(3,3)   = 3
LCA(0,12)  = 0
~~~

LCA is useful for computing distances between two vertices, handling path queries, finding the k-th ancestor, finding the k-th vertex on path u→v, handling rerooting queries, and solving many tree algorithm problems.

**Scope:** the definition here applies to a **rooted tree**. In a directed graph with multiple parents, a DAG, or a cyclic graph, you cannot assume the LCA under a DFS tree's parents is an LCA of the original graph. If the input is a **forest of multiple trees**, two vertices in different trees have no true common ancestor.

## 2. Parent, Depth, and Effect of the Root

To compute LCA, choose a root r and traverse the tree:

- `parent[r]=-1`: the root has no parent.
- `depth[r]=0`: depth is the **number of edges** from the root to the vertex.
- If u is the parent of v, then `parent[v]=u` and `depth[v]=depth[u]+1`.
- Every non-root vertex has a unique parent; the sequence `v,parent[v],parent[parent[v]],...` ends at the root.

For the example tree:

~~~text
vertex:   0 1 2 3 4 5 6 7 8 9 10 11 12
parent:  -1 0 0 0 1 1 2 2 5 5  7  7 11
depth:    0 1 1 1 2 2 2 2 3 3  3  3  4
~~~

An **unrooted undirected tree** is a different structure from a rooted tree. Once a root is chosen, parent/ancestor relations are well-defined. Changing the root can change the LCA. However, the **simple path between two vertices** and its edge count do not change when only the root changes.

The two paths `root→u` and `root→v` share a common prefix. The last vertex of that common prefix is precisely `LCA(u,v)`. Going up from u to LCA and then down from LCA to v traces the exact simple path between u and v.

## 3. Simple O(h) Algorithm: Stepping Up One Parent at a Time

When the tree is small or queries are few, `parent` and `depth` suffice:

~~~text
lcaNaive(u,v):
    while depth[u] > depth[v]:
        u = parent[u]

    while depth[v] > depth[u]:
        v = parent[v]

    while u != v:
        u = parent[u]
        v = parent[v]

    return u
~~~

First bring both vertices to the **same depth**, then step up both parents together until they meet.

Example `LCA(10,12)`:

~~~text
depth[10]=3, depth[12]=4
Lift 12 to 11 so both have depth=3
10 and 11 are different
Lift simultaneously: parent[10]=7, parent[11]=7
Meet at 7 => LCA(10,12)=7
~~~

If one vertex is an ancestor of the other, they meet immediately after depth alignment. If `u==v` at the start, `LCA(u,u)=u`—do not step upward and return the parent.

Time is O(h) per query, where h is the tree height. For an n-vertex path tree, h can be n−1, making hundreds of thousands of queries slow. **Binary lifting** solves this by jumping in powers of 2.

## 4. Binary Lifting: Ancestor Jump Table

Define:

~~~text
up[k][v] = ancestor of v exactly 2^k edges up.
~~~

If that ancestor does not exist, use `-1`.

~~~text
up[0][v] = parent[v]              // 1 edge
up[1][v] = ancestor 2 edges up
up[2][v] = ancestor 4 edges up
up[3][v] = ancestor 8 edges up
...
~~~

Table recurrence:

~~~text
mid = up[k-1][v]
up[k][v] = -1 if mid == -1
up[k][v] = up[k-1][mid] otherwise
~~~

Because `2^k = 2^(k-1) + 2^(k-1)`, jumping `2^k` edges is **two jumps of `2^(k-1)`**. This is dynamic programming over jump length.

Example path from vertex 12 to the root:

~~~text
12 -> 11 -> 7 -> 2 -> 0

up[0][12] = 11   // 1 edge
up[1][12] = 7    // 2 edges
up[2][12] = 0    // 4 edges
up[3][12] = -1   // 8 edges, none
~~~

Only **LOG=O(log n)** levels are needed. Compute:

~~~text
LOG=1
while 2^LOG <= n:
    LOG++
~~~

For n=13, LOG=4. For n=1, LOG=1. In Java, use **`1L << LOG`** instead of `1 << LOG` to avoid `int` overflow when n is large.

**Initialization:** `up[0]` comes from BFS/DFS on the tree. Then for increasing k, compute `up[k][v]` from `up[k-1][v]`. Each level must be completed before computing the next higher level.

Memory is O(n log n); preprocessing is O(n log n). This table answers jump and LCA queries without walking parent links one by one.

## 5. k-th Ancestor Queries

Any k has a unique binary representation, for example:

~~~text
k=5 = 4+1 = 2^2 + 2^0
~~~

To lift v by k edges, perform the `up[bit]` jumps corresponding to the set bits of k.

~~~text
kthAncestor(v,k):
    if k < 0: error
    if k > depth[v]: return -1

    for bit from 0 to LOG-1:
        if bit 'bit' of k is 1:
            v = up[bit][v]
    return v
~~~

Examples:

~~~text
kthAncestor(12,0)=12
kthAncestor(12,1)=11
kthAncestor(12,2)=7
kthAncestor(12,3)=2
kthAncestor(12,4)=0
kthAncestor(12,5)=-1
~~~

**Note:** k=0 returns the vertex itself. For `k>depth[v]`, no ancestor exists at that height; return `-1` **before accessing** any `up[bit][-1]`. For negative k, this lesson throws an invalid-input exception.

One `kthAncestor` query runs in O(log n), not O(k).

## 6. Two Phases to Find LCA in O(log n)

### Phase 1: Equalize Depths

If `depth[u]<depth[v]`, swap u and v. Lift the deeper vertex by `diff=depth[u]-depth[v]` edges:

~~~text
u = kthAncestor(u, diff)

if u == v:
    return u
~~~

If they meet after alignment, one vertex was originally an ancestor of the other.

### Phase 2: Lift Both Together from Highest Level Down to Lowest

When u,v are at the same depth but not equal, iterate k from `LOG-1` down to 0:

~~~text
if up[k][u] != up[k][v]:
    u = up[k][u]
    v = up[k][v]
~~~

Jump only when their ancestors at that level **differ**; that way both vertices remain below the true LCA. If they are equal and we jumped anyway, we might land on the LCA or higher, losing the **lowest** requirement.

After checking all levels, u and v are two distinct vertices sharing the same **immediate parent**, so:

~~~text
return up[0][u]
~~~

Combined pseudocode:

~~~text
lca(u,v):
    if depth[u] < depth[v]:
        swap(u,v)

    u = kthAncestor(u, depth[u]-depth[v])
    if u == v:
        return u

    for k from LOG-1 down to 0:
        if up[k][u] != up[k][v]:
            u = up[k][u]
            v = up[k][v]

    return up[0][u]
~~~

Time is O(log n) for both alignment and simultaneous lifting. On the same preprocessed tree, cost does not grow with the actual path length between u and v.

### Trace of `LCA(8,12)`

`depth[8]=3`, `depth[12]=4`. Lift 12 to 11 so both have `depth=3` with 8. Now consider `(11,8)`.

At level 1, `up[1][11]=2` and `up[1][8]=1` differ; lift to 2 and 1. At level 0, `up[0][2]=up[0][1]=0` are equal; do not jump. Return `up[0][2]=0`.

~~~text
LCA(8,12)=0
~~~

For `LCA(8,9)`: both vertices have the same depth and share direct parent 5. No jump level has distinct ancestors to lift, so return 5.

## 7. Verification Table on the 13-Vertex Tree

Table for selected vertices:

| v | depth | up[0] (1 edge) | up[1] (2 edges) | up[2] (4 edges) |
| --- | ---: | ---: | ---: | ---: |
| 5 | 2 | 1 | 0 | -1 |
| 7 | 2 | 2 | 0 | -1 |
| 8 | 3 | 5 | 1 | -1 |
| 9 | 3 | 5 | 1 | -1 |
| 10 | 3 | 7 | 2 | -1 |
| 11 | 3 | 7 | 2 | -1 |
| 12 | 4 | 11 | 7 | 0 |

Test queries:

~~~text
LCA(8,9)   = 5  // same parent
LCA(8,4)   = 1  // same branch under 1
LCA(8,10)  = 0  // different branches
LCA(10,12) = 7  // same branch under 7
LCA(12,11) = 11 // 11 is an ancestor of 12
LCA(3,3)   = 3  // same vertex
LCA(0,12)  = 0  // root
~~~

**The value of LCA is a vertex ID**, not a depth. To find the distance between two vertices, use the formula in the next section.

If you change the neighbor traversal order in BFS, **`parent/depth` do not change** when the graph is truly a tree with a fixed root, because the path from the root to each vertex is unique. This differs from BFS on general graphs with multiple paths.

## 8. Distance and the k-th Vertex on Path u→v

Let `p=LCA(u,v)`. Path u→v climbs from u to p and descends p→v. Counting in **edges**:

~~~text
distanceEdges(u,v)
    = (depth[u]-depth[p]) + (depth[v]-depth[p])
    = depth[u] + depth[v] - 2*depth[p]
~~~

Examples:

~~~text
distance(8,9)   = 3+3-2*2 = 2
distance(8,12)  = 3+4-2*0 = 7
distance(10,12) = 3+4-2*2 = 3
~~~

In Java, compute intermediate expressions in `long` when sizes are large.

### k-th Vertex on the Path

Using **0-based k**: `k=0` is u, and `k=distanceEdges(u,v)` is v.

Set:

~~~text
p = LCA(u,v)
a = depth[u]-depth[p]
b = depth[v]-depth[p]
total = a+b
~~~

- `k<0` or `k>total`: return `-1`.
- `0≤k≤a`: **`kthAncestor(u,k)`**.
- `a<k≤total`: **`kthAncestor(v,total-k)`**.

Example path from 8 to 12:

~~~text
8 -> 5 -> 1 -> 0 -> 2 -> 7 -> 11 -> 12
k:   0    1    2    3    4    5    6    7
~~~

Hence `kthOnPath(8,12,4)=2`, `kthOnPath(8,12,7)=12`, `kthOnPath(8,12,8)=-1`.

### Properties

~~~text
distanceEdges(u,v) = distanceEdges(v,u)
distanceEdges(u,u) = 0
distanceEdges(u,v) >= 0
~~~

A vertex x lies on the simple path u→v if and only if:

~~~text
distanceEdges(u,x)+distanceEdges(x,v)
    = distanceEdges(u,v)
~~~

This formula serves as a useful oracle when testing `kthOnPath`.

## 9. Rerooted LCA Queries

If the `up` table was built for a fixed root `r0`, you can still find the LCA of u,v under a **new query root r** without rebuilding the table.

Compute three LCAs under root **`r0`**:

~~~text
a = LCA_r0(u,v)
b = LCA_r0(u,r)
c = LCA_r0(v,r)
~~~

Then:

~~~text
LCA_r(u,v) = the vertex with maximum depth_r0 among {a,b,c}.
~~~

This is the **median-node property of the three simple paths** connecting u, v, and r in a tree: the common meeting point of the three paths u↔v, v↔r, and r↔u is precisely LCA(u,v) when rooted at r, and is simultaneously the deepest candidate among the three LCAs computed from root `r0`.

Example from the sample tree:

~~~text
u=8, v=12, newRoot=7

LCA_0(8,12)=0
LCA_0(8,7) =0
LCA_0(12,7)=7

Pick deepest vertex: 7
=> LCA of (8,12) with root=7 is 7
~~~

Try changing the root to 5 when querying `(8,10)`:

~~~text
LCA_0(8,10)=0
LCA_0(8,5) =5
LCA_0(10,5)=0
=> LCA of (8,10) with root=5 is 5
~~~

Three O(log n) queries plus an O(1) deepest selection keeps each rerooted LCA at O(log n).

**Caution:** the formula compares **depths under the preprocessed root**, without recomputing depths for the new root. The number of edges on path u↔v does not change upon rerooting.

## 10. Weighted Trees: LCA Stays the Same

LCA depends only on the **tree structure and root**, not on edge weights. For a weighted tree, additionally store `prefixWeight[v]` as the sum of weights on the path from root to v:

~~~text
prefixWeight[root] = 0

When visiting from parent u to child v across edge of weight w:
    prefixWeight[v] = prefixWeight[u] + w
~~~

With `p=LCA(u,v)`, the sum of weights on the **unique simple path** between u and v is:

~~~text
pathWeight(u,v)
    = prefixWeight[u] + prefixWeight[v]
      - 2*prefixWeight[p]
~~~

Example:

~~~text
0 --(3)-- 1 --(-2)-- 2
           |
          (5)
           |
           3

root=0
prefix[0]=0, prefix[1]=3
prefix[2]=1, prefix[3]=8

LCA(2,3)=1
pathWeight(2,3)=1+8-2*3=3
            = -2+5
~~~

Negative weights do not break the simple-path formula. However, if a problem asks for the **minimum-cost walk** on an undirected graph allowing repeated traversal of negative edges, the cost can go to `-∞`. Distinguish **sum of weights on the unique simple path** from the general shortest-walk problem.

With very large weight bounds, `prefixWeight` and the sum expression can overflow `long`; use `BigInteger` or overflow detection when needed. The Java code below focuses on **unweighted LCA** to illustrate the `up` structure before extending to weight sums.

## 11. Validating Trees, Forests, and Invalid Graphs

An undirected graph with n≥1 is a tree when it is **connected and acyclic**, which is equivalent to **n−1 edges and acyclic**.

Validate inputs before applying binary lifting:

1. n≥1, valid root in `[0,n)`.
2. Exactly n−1 undirected edges.
3. All endpoints in `[0,n)`.
4. No self-loops.
5. No cycles, including 2-edge cycles caused by **parallel edges** in a multigraph.
6. DSU can be used: if `union(u,v)` fails, the edge creates a cycle; when all n−1 edges succeed in unioning, the graph is guaranteed connected.

### When There Are Multiple Trees (Forest)

For a forest, choose a root **separately for each component**, then build `depth/up` and `componentId` for each vertex. When querying:

~~~text
if componentId[u] != componentId[v]:
    return UNDEFINED
else:
    return lcaInsideComponent(u,v)
~~~

If you add a **super-root** connecting all roots of the forest, vertices in different trees will have the super-root as their LCA, even though the super-root does not exist in the original forest. You must translate that answer back to “no true LCA.”

### When There Are Cycles or Multi-Parent Directed Graphs

BFS/DFS can produce a **spanning tree**, but LCA on that spanning tree is not a natural solution for the original graph with multiple paths. On a DAG with multiple parents, LCA may not even be unique; if a problem actually gives a DAG, it requires its own definition rather than reusing a DFS tree's `parent` table.

The Java code below **rejects non-tree inputs** rather than silently returning answers from an arbitrary traversal-dependent spanning tree.

## 12. Euler Tour + RMQ and Tarjan Offline LCA

Binary lifting is not the only approach.

### Euler Tour + Range Minimum Query

Run DFS on the tree, recording each vertex on entry **and upon returning to the parent**, creating an Euler sequence of **2n−1** elements. Store the corresponding depth for each element.

Example:

~~~text
    0
   / \
  1   2

Euler:  [0,1,0,2,0]
Depth:  [0,1,0,1,0]
~~~

Let `first[v]` be the **first occurrence index** of v in Euler. For u,v, the LCA is the vertex with **minimum depth** in the Euler slice between `first[u]` and `first[v]`. This is an **RMQ (Range Minimum Query)**.

RMQ can be solved with:

- **Segment Tree:** O(n) preprocessing, O(log n) query, O(n) memory.
- **Sparse Table:** O(n log n) preprocessing, O(1) query, O(n log n) memory.
- More complex specialized RMQ structures can achieve O(n) preprocessing and O(1) query.

**Do not confuse Euler Tour for LCA with once-per-vertex preorder.** You must **record the parent on every upward return**, otherwise the RMQ property on first occurrences does not hold.

### Tarjan Offline LCA

When all Q queries are known in advance, **Tarjan's offline LCA** algorithm uses DFS and DSU:

- When DFS enters a vertex, create its DSU set and record `ancestor[find(u)]=u`.
- After finishing a child subtree v of u, `union(u,v)` and set `ancestor[find(u)]=u`.
- Once both endpoints of a query have been fully processed (marked BLACK), `ancestor[find(other)]` gives the LCA.

Total time is typically `O((n+Q) α(n))` with path-compressed DSU. This is an **offline** algorithm, unlike binary lifting which acts as an API answering arbitrary queries immediately after preprocessing.

**Do not confuse Tarjan offline LCA with Tarjan SCC** for directed graphs; they solve completely different problems.

### Choosing an Approach

| Method | Preprocessing | Per Query | Memory |
| --- | --- | --- | --- |
| Parent walk | O(n) | O(h) | O(n) |
| Binary lifting | O(n log n) | O(log n) | O(n log n) |
| Euler + Segment Tree | O(n) | O(log n) | O(n) |
| Euler + Sparse Table | O(n log n) | O(1) | O(n log n) |
| Tarjan offline | O((n+Q) α(n)) for the batch | No independent online queries | O(n+Q) |

For a static tree with many online queries, binary lifting is usually easy to implement and extend to `kthAncestor`/`kthOnPath`.

## 13. Java 17 – Standalone Binary Lifting Program

The program uses DSU to verify the input is truly **an undirected tree**, iterative BFS to determine `parent/depth` and the jump table, and then exposes:

- `lca(u,v)`
- `kthAncestor(v,steps)`
- `distanceEdges(u,v)`
- `kthOnPath(u,v,k)`, 0-based k
- `lcaWithRoot(u,v,newRoot)`, without rebuilding `up`
- `depthOf(v)`

**Save the entire code to `LcaBinaryLiftingDemo.java`:**

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class LcaBinaryLiftingDemo {

    // DSU just validates that input is a tree.
    private static final class Dsu {
        private final int[] parent;
        private final int[] size;

        Dsu(int n) {
            parent = new int[n];
            size = new int[n];
            for (int v = 0; v < n; v++) {
                parent[v] = v;
                size[v] = 1;
            }
        }

        int find(int x) {
            while (parent[x] != x) {
                parent[x] = parent[parent[x]];
                x = parent[x];
            }
            return x;
        }

        boolean union(int a, int b) {
            int ra = find(a);
            int rb = find(b);
            if (ra == rb) {
                return false;
            }
            if (size[ra] < size[rb]) {
                int tmp = ra;
                ra = rb;
                rb = tmp;
            }
            parent[rb] = ra;
            size[ra] += size[rb];
            return true;
        }
    }

    static final class Lca {
        private final int n;
        private final int log;
        private final int[] depth;
        private final int[][] up;

        Lca(int n, int[][] edges, int root) {
            if (n <= 0) {
                throw new IllegalArgumentException(
                        "n must be positive");
            }
            if (root < 0 || root >= n) {
                throw new IllegalArgumentException(
                        "root out of range");
            }
            Objects.requireNonNull(edges, "edges");
            if (edges.length != n - 1) {
                throw new IllegalArgumentException(
                        "expected n-1 edges");
            }

            List<List<Integer>> graph = new ArrayList<>();
            for (int v = 0; v < n; v++) {
                graph.add(new ArrayList<>());
            }

            Dsu dsu = new Dsu(n);
            for (int[] edge : edges) {
                if (edge == null || edge.length != 2) {
                    throw new IllegalArgumentException(
                            "invalid edge");
                }
                int u = edge[0];
                int v = edge[1];
                if (u < 0 || u >= n || v < 0 || v >= n) {
                    throw new IllegalArgumentException(
                            "vertex out of range");
                }
                if (u == v || !dsu.union(u, v)) {
                    throw new IllegalArgumentException(
                            "graph must be a tree");
                }
                graph.get(u).add(v);
                graph.get(v).add(u);
            }

            // n-1 edges and acyclic implies connected.
            this.n = n;
            int levels = 1;
            while ((1L << levels) <= n) {
                levels++;
            }
            this.log = levels;
            this.depth = new int[n];
            Arrays.fill(depth, -1);
            this.up = new int[log][n];
            for (int[] level : up) {
                Arrays.fill(level, -1);
            }

            // Iterative BFS: no deep recursion.
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            depth[root] = 0;
            queue.addLast(root);

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (int v : graph.get(u)) {
                    if (depth[v] != -1) {
                        continue;
                    }
                    depth[v] = depth[u] + 1;
                    up[0][v] = u;
                    queue.addLast(v);
                }
            }

            for (int k = 1; k < log; k++) {
                for (int v = 0; v < n; v++) {
                    int mid = up[k - 1][v];
                    up[k][v] =
                            mid == -1 ? -1 : up[k - 1][mid];
                }
            }
        }

        private void checkVertex(int v) {
            if (v < 0 || v >= n) {
                throw new IllegalArgumentException(
                        "vertex out of range");
            }
        }

        int depthOf(int v) {
            checkVertex(v);
            return depth[v];
        }

        int kthAncestor(int v, int steps) {
            checkVertex(v);
            if (steps < 0) {
                throw new IllegalArgumentException(
                        "steps must be nonnegative");
            }
            if (steps > depth[v]) {
                return -1;
            }
            for (int bit = 0; bit < log; bit++) {
                if (((steps >>> bit) & 1) != 0) {
                    v = up[bit][v];
                }
            }
            return v;
        }

        int lca(int u, int v) {
            checkVertex(u);
            checkVertex(v);

            if (depth[u] < depth[v]) {
                int tmp = u;
                u = v;
                v = tmp;
            }
            u = kthAncestor(u, depth[u] - depth[v]);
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

        long distanceEdges(int u, int v) {
            int p = lca(u, v);
            return (long) depth[u] + depth[v]
                    - 2L * depth[p];
        }

        // k=0 denotes u; k=total denotes v.
        int kthOnPath(int u, int v, long k) {
            int p = lca(u, v);
            long upCount = (long) depth[u] - depth[p];
            long downCount = (long) depth[v] - depth[p];
            long total = upCount + downCount;

            if (k < 0 || k > total) {
                return -1;
            }
            if (k <= upCount) {
                return kthAncestor(u, (int) k);
            }
            return kthAncestor(v, (int) (total - k));
        }

        // Query under newRoot while up/depth stay rooted at 0.
        int lcaWithRoot(int u, int v, int newRoot) {
            checkVertex(newRoot);
            int a = lca(u, v);
            int b = lca(u, newRoot);
            int c = lca(v, newRoot);
            int best = a;
            if (depth[b] > depth[best]) {
                best = b;
            }
            if (depth[c] > depth[best]) {
                best = c;
            }
            return best;
        }
    }

    public static void main(String[] args) {
        int[][] edges = {
                {0,1}, {0,2}, {0,3},
                {1,4}, {1,5}, {2,6}, {2,7},
                {5,8}, {5,9}, {7,10}, {7,11}, {11,12}
        };
        Lca tree = new Lca(13, edges, 0);

        int[] depths = new int[13];
        for (int v = 0; v < 13; v++) {
            depths[v] = tree.depthOf(v);
        }
        System.out.println("depth = " + Arrays.toString(depths));
        System.out.println("LCA(8,9) = " + tree.lca(8, 9));
        System.out.println("LCA(8,4) = " + tree.lca(8, 4));
        System.out.println("LCA(8,10) = " + tree.lca(8, 10));
        System.out.println("LCA(8,12) = " + tree.lca(8, 12));
        System.out.println("LCA(10,12) = " + tree.lca(10, 12));
        System.out.println("LCA(12,11) = " + tree.lca(12, 11));
        System.out.println("LCA(3,3) = " + tree.lca(3, 3));

        System.out.println("distance(8,9) = " +
                tree.distanceEdges(8, 9));
        System.out.println("distance(8,12) = " +
                tree.distanceEdges(8, 12));
        System.out.println("distance(10,12) = " +
                tree.distanceEdges(10, 12));

        System.out.println("ancestor(12,0) = " +
                tree.kthAncestor(12, 0));
        System.out.println("ancestor(12,2) = " +
                tree.kthAncestor(12, 2));
        System.out.println("ancestor(12,4) = " +
                tree.kthAncestor(12, 4));
        System.out.println("ancestor(12,5) = " +
                tree.kthAncestor(12, 5));

        System.out.println("path(8,12,k=0) = " +
                tree.kthOnPath(8, 12, 0));
        System.out.println("path(8,12,k=4) = " +
                tree.kthOnPath(8, 12, 4));
        System.out.println("path(8,12,k=7) = " +
                tree.kthOnPath(8, 12, 7));
        System.out.println("path(8,12,k=8) = " +
                tree.kthOnPath(8, 12, 8));

        System.out.println("reroot 7: LCA(8,12) = " +
                tree.lcaWithRoot(8, 12, 7));
        System.out.println("reroot 5: LCA(8,10) = " +
                tree.lcaWithRoot(8, 10, 5));

        Lca singleton = new Lca(1, new int[0][2], 0);
        System.out.println("singleton LCA(0,0) = " +
                singleton.lca(0, 0));
        System.out.println("singleton ancestor(0,1) = " +
                singleton.kthAncestor(0, 1));

        try {
            new Lca(3, new int[][]{{0,1}, {1,1}}, 0);
        } catch (IllegalArgumentException ex) {
            System.out.println("self-loop input: " +
                    ex.getMessage());
        }
        try {
            new Lca(3, new int[][]{{0,1}}, 0);
        } catch (IllegalArgumentException ex) {
            System.out.println("bad edge count: " +
                    ex.getMessage());
        }
        try {
            tree.kthAncestor(12, -1);
        } catch (IllegalArgumentException ex) {
            System.out.println("negative step: " +
                    ex.getMessage());
        }
        try {
            tree.lca(8, 13);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid vertex: " +
                    ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac LcaBinaryLiftingDemo.java
java LcaBinaryLiftingDemo
~~~

**Exact stdout:**

~~~text
depth = [0, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4]
LCA(8,9) = 5
LCA(8,4) = 1
LCA(8,10) = 0
LCA(8,12) = 0
LCA(10,12) = 7
LCA(12,11) = 11
LCA(3,3) = 3
distance(8,9) = 2
distance(8,12) = 7
distance(10,12) = 3
ancestor(12,0) = 12
ancestor(12,2) = 7
ancestor(12,4) = 0
ancestor(12,5) = -1
path(8,12,k=0) = 8
path(8,12,k=4) = 2
path(8,12,k=7) = 12
path(8,12,k=8) = -1
reroot 7: LCA(8,12) = 7
reroot 5: LCA(8,10) = 5
singleton LCA(0,0) = 0
singleton ancestor(0,1) = -1
self-loop input: graph must be a tree
bad edge count: expected n-1 edges
negative step: steps must be nonnegative
invalid vertex: vertex out of range
~~~

**Reading the output:** the 13-vertex tree has 12 edges, validated by DSU. BFS from root 0 yields the printed depths. Ancestor of 12 at k=4 is the root, and k=5 exceeds the root so `-1`. Path 8→12 has 7 edges / 8 vertices; index k=4 is vertex 2. Both reroot queries return the correct LCA under the new root without altering the `up` table. Singleton n=1 is valid for a single-vertex tree. Self-loops and wrong edge counts are rejected.

**API limitations:** n must be positive; this solver handles a single tree, not a forest; root and all endpoints use indices `0..n-1`. Dynamic edge additions/removals after preprocessing are not supported. The private `Dsu` only validates input and does not participate in answering LCA. Iterative BFS avoids `StackOverflowError` from recursive DFS on very deep trees.

## 14. Proof of Correctness

### Ancestor Table `up` Is Correct

For k=0, `up[0][v]=parent[v]` is accurate from BFS rooted at `root`. Assume `up[k-1][v]` is the ancestor `2^(k-1)` edges up. Composing two such steps gives the ancestor `2^k` edges up, or `-1` if the intermediate step does not exist. By induction, `up` is correct for all k,v.

### `kthAncestor` Is Correct

Any `k≤depth[v]` is represented as the sum of powers of 2 at its set bits. Each jump traverses a parent-directed path segment, so composing the jumps climbs exactly k edges. If `k>depth[v]`, no ancestor exists at that distance and `-1` is returned.

### Depth Alignment Preserves LCA

Assume `depth[u]≥depth[v]`. If `p=LCA(u,v)`, then `depth[p]≤depth[v]`. Lifting u by `depth[u]-depth[v]` edges does not climb above p, so the LCA of the new pair remains p. If `u==v` after alignment, the result is the lowest common ancestor.

### Simultaneous Lifting Does Not Overshoot LCA

Once u,v have the same depth and differ, they lie in distinct branches below p. Only when `up[k][u]!=up[k][v]` do both vertices jump; this keeps them in distinct branches strictly below p. After iterating through all k downward, no 1-edge jump keeps their ancestors distinct. Then u,v are still distinct but share parent p. Returning `up[0][u]` yields the exact LCA.

### Termination

BFS sets `depth` upon enqueuing, processing each vertex once because the input is a tree; `up` has finitely many `LOG` levels. Queries inspect at most `O(LOG)` levels, so the algorithm always terminates.

LCA correctness does not depend on weights because ancestor structure does not use edge weights.

## 15. Time and Memory Complexity

Let n be the number of vertices, q the number of queries, and h the tree height.

| Operation | Time | Auxiliary Space |
| --- | --- | --- |
| Build tree adjacency list | O(n) | O(n) |
| Validate tree via DSU | O(n α(n)) amortized | O(n) |
| BFS for parent/depth | O(n) | O(n) for queue and depth |
| Build `up` table | O(n log n) | O(n log n) |
| Single `lca` | O(log n) | O(1) extra |
| Single `kthAncestor` | O(log n) | O(1) extra |
| Single `distanceEdges` | O(log n) | O(1) extra |
| Single `kthOnPath` | O(log n) | O(1) extra |
| Single `lcaWithRoot` | O(log n), three LCAs | O(1) extra |

Total for q LCA queries after one preprocessing pass is **O(n log n + q log n)** time and **O(n log n)** space. In the table, `α(n)` is the inverse Ackermann function of DSU, which grows extremely slowly.

### Memory Estimates

The `up` table contains roughly `n×LOG` `int` elements.

- n=100000, LOG≈17: about 1.7 million `int`s, **6.8 MB** raw data.
- n=1000000, LOG≈20: about 20 million `int`s, **80 MB** raw data.

The figures above exclude `ArrayList<Integer>`, boxing, queue, DSU, and JVM array overheads. For large n, evaluate actual heap limits.

With few queries, O(h) per query may suffice and save memory. With many static queries needing O(1), Euler Tour + Sparse Table is an alternative. If all queries are known upfront, Tarjan offline LCA may be considered.

## 16. Common Pitfalls

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Root unspecified | Ancestor relation ambiguous | Pick root per problem |
| Treating ancestor as excluding self | `LCA(u,u)` wrong | State convention explicitly |
| `depth(root)=1` mixed with 0-based formulas | Edge-count formula off | Use `depth(root)=0` consistently |
| Mixing `parent[root]=root` and `-1` | Jumping past root fails | One convention throughout |
| Allocating `LOG` short by one level | Cannot jump full deep tree | Base on n with `1L` shift |
| Indexing `up[k][v]` when `mid=-1` | Negative index error | Check `mid` first |
| Swapping `up[v][k]` and `up[k][v]` | Wrong ancestor lookup | Fix index order |
| Not aligning depths of both vertices | Wrong LCA | Align before simultaneous lift |
| Forgetting `u==v` check after alignment | Returns parent or too-high ancestor | Return u immediately |
| Jumping when `up[k][u]==up[k][v]` | May overshoot LCA | Jump only when different |
| Not checking `steps>depth` | Indexes `-1` | Return `-1` before jumping |
| Using 1-based k for k-th vertex on path | Off by one position | `k=0` is u |
| Returning depth instead of vertex ID | Wrong output type/meaning | Return vertex ID |
| Computing distance as depth difference only | Wrong across branches | Use LCA in formula |
| Using `int` for large intermediate sums | Overflow | Cast to `long` properly |
| Using old-root LCA for a new query root | Wrong ancestor | Deepest of three LCAs |
| Running LCA on a cyclic graph | Wrong semantics | Validate tree first |
| Not separating forest components | Bogus common ancestor | Return UNDEFINED |
| Euler Tour recording preorder only | RMQ fails | Record parent on return too |
| Confusing Tarjan SCC with Tarjan offline LCA | Wrong algorithm | Distinguish scopes |

### Note on Self-Pointing Root

Some implementations set `parent[root]=root` and all `up` levels of the root to `root` itself. That works if every operation consistently adopts “jumping past root stays at root.” However, this lesson uses **`-1`** for nonexistent ancestors. Mixing the two conventions causes bugs in `kthAncestor` and LCA; stick to one convention.

## 17. Property-Based Testing and Independent Oracle

To avoid depending on the same implementation when testing, write **`lcaNaive`** stepping up parent links as an oracle for small trees. Compare every pair `(u,v)` against binary lifting LCA.

Properties that must always hold:

- **Symmetry:** `LCA(u,v)=LCA(v,u)`.
- **Reflexivity:** `LCA(u,u)=u`.
- `LCA(u,v)` must be an ancestor of both u and v.
- No common ancestor has depth greater than `depth[LCA]`.
- If u is an ancestor of v, `LCA(u,v)=u`.
- `LCA(root,v)=root`.
- `depth[LCA(u,v)]≤min(depth[u],depth[v])`.
- `distanceEdges(u,v)=distanceEdges(v,u)`, and `distanceEdges(u,u)=0`.
- `kthAncestor(v,0)=v`.
- `kthAncestor(v,depth[v])=root`.
- `kthAncestor(v,depth[v]+1)=-1`.
- `kthOnPath(u,v,0)=u`.
- `kthOnPath(u,v,distanceEdges(u,v))=v`.
- `lcaWithRoot(u,v,r)` equals the LCA computed by **actually preprocessing the tree again under root r**.

### Test Trees

| Shape | Key Verification |
| --- | --- |
| Single-vertex tree | `LCA(0,0)=0` |
| Star tree | Two distinct leaves have `LCA=root` |
| Path tree | `LCA(i,j)` with endpoint root is the vertex closer to root |
| Balanced tree | LCAs appear at multiple depths |
| Two vertices in same branch | One can be ancestor of the other |
| Two different branches | LCA is at the branching vertex |
| One deep branch, one shallow branch | Tests depth alignment |
| Reroot to a leaf | LCA can change |
| Self-loop | Not a tree |
| n−1 edges with a cycle | Not a tree |
| Isolated vertex with n>1 | Not a single tree |
| Negative steps or out-of-range ID | Throws error or follows contract |

### Random Tree Generation

You can generate a valid tree by connecting each v from 1 to `n-1` to a random vertex in `[0,v-1]`. Each new vertex gets one edge to the already-built part, guaranteeing connectivity and acyclicity.

Then:

1. Shuffle edge order and swap endpoints since edges are undirected.
2. Pick a random root and build `up`.
3. Compare LCA of all pairs against `lcaNaive`.
4. Check `kthAncestor` with a k-step parent loop.
5. Check `kthOnPath` by explicitly building the `u→LCA→v` path on small trees.
6. Pick a new root r and compare the three-LCA formula against an oracle with `parent/depth` rooted at r.
7. Test a large-n path tree to ensure iterative BFS avoids `StackOverflowError`.

### Relabeling Test

Relabel vertices via a permutation, transforming endpoints and root accordingly. After mapping outputs back to the original labels, LCAs and distances must preserve exact structural relationships even though numeric IDs changed.

## 18. Practice Exercises

1. Build `parent/depth` by hand for the 13-vertex tree. Compute `LCA(8,9)`, `LCA(8,10)`, `LCA(10,12)`, `LCA(12,11)`.
2. Build `up[0]`, `up[1]`, `up[2]` for all vertices. Explain `up[2][12]=0` as two 2-edge jumps.
3. Trace `LCA(8,12)` step by step: align depths, then check decreasing k levels.
4. Run `lcaNaive` and binary lifting on a long path tree. Compare the cost of a distant query.
5. Write `isAncestor(a,v)` using `kthAncestor(v,depth[v]-depth[a])` when `depth[a]≤depth[v]`.
6. Write `distanceEdges(u,v)` using LCA. Verify `distanceEdges(8,12)=7`.
7. Write `kthOnPath` with 0-based k; test k=0, k=L, and out-of-range values.
8. Reroot the sample tree at 7, construct the new parents by hand, and verify `LCA(8,12)=7`.
9. Reroot query to 5 and compute `LCA(8,10)` without rebuilding `up`.
10. Assign both positive and negative edge weights to a tree, and compute `prefixWeight` and `pathWeight`. Distinguish simple paths from shortest walks.
11. Draw the Euler Tour (2n−1 elements) of a small tree, compute `first[v]`, and use RMQ for LCA.
12. Implement forest LCA with `componentId`; return `-1` when two vertices belong to different trees.
13. Use DSU to validate an input with n−1 edges that contains a self-loop or parallel edge.
14. Implement Tarjan offline LCA for a fixed list of queries; compare with binary lifting.
15. Generate many small random trees and compare all LCA queries against the step-by-step parent oracle.
16. On an n=100000 path tree rooted at 0, prove `LCA(i,j)=min(i,j)`.
17. Implement Sparse Table on Euler Tour and measure query time when many static queries are issued.
18. For a DAG with multiple parents, give an example proving the LCA of one DFS tree does not reflect the full graph.
19. Estimate the memory of `up` when n=1000000 and LOG=20; suggest alternatives if heap space is tight.
20. Relabel vertices with a permutation and map LCAs back to original labels to verify structural invariance.

## 19. Summary and Application Checklist

When facing an LCA problem:

- Is the input truly **a rooted tree**? Validate n, edges, root, and cycles.
- Could it be a **forest**? Two vertices in different trees have no true common ancestor.
- Does the convention treat a vertex as an ancestor of itself? Is `depth(root)=0` or `1`?
- Are there many queries? Few queries can walk parents; many queries use binary lifting.
- Does `up[k][v]` have enough levels and store `-1` when an ancestor does not exist?
- Did you align depths first, then lift simultaneously from highest bit to lowest **only when ancestors differ**?
- If `u==v` after alignment, did you return u immediately?
- Does distance use LCA rather than just the depth difference?
- Is the k-th vertex on a path consistently 0-based?
- Does a rerooted query take the deepest of the three LCAs under the preprocessed root?
- For weighted edges, compute simple-path sums via `prefixWeight`; check overflow if needed.
- Did you test n=1, self-loops, bad edges, path trees, star trees, and out-of-range queries?
- Did you cross-check against `lcaNaive` and tree invariants on small trees?

**Conclusion:** LCA is the **deepest common ancestor of two vertices in a rooted tree**. Binary lifting precomputes ancestors at distances 1,2,4,8,... edges; after **O(n log n)** preprocessing, each LCA or k-th ancestor query runs in **O(log n)**. Combining LCA with depth lets you compute distances, the k-th vertex on a path, and rerooted queries quickly. Correctness relies on the input truly being a tree and using all root/parent/depth conventions consistently.
