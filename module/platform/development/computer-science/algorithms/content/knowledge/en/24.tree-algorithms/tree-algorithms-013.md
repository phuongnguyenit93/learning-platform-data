# Building a Virtual Tree from a Subset of Vertices

A **virtual tree** (*auxiliary tree* or *compressed tree of marked vertices*) is a compact tree built from a **subset of marked vertices** on a preprocessed **static rooted tree**. Instead of running an algorithm over all N vertices of the full tree for **every query**, we retain only the important vertices and the **LCAs needed to connect them**. Long paths between consecutive retained vertices are **compressed into single virtual edges**, labeled with the length (or weight sum) of the original path segment.

If a query contains only K marked vertices, the virtual tree has **at most 2K−1 vertices** (where K is the number of **distinct** marked vertices and `K≥1`), regardless of how large N is. This enables efficient solutions for queries where only a small subset of vertices matters per query.

Core idea:

1. Preprocess the rooted tree with DFS to obtain **entry times `tin`**, **exit times `tout`**, **depths `depth`**, and an **LCA** structure.
2. For a query, **deduplicate** and sort the marked vertices by **increasing `tin`**.
3. Add the **LCA of every consecutive pair** of marked vertices in that order. This captures all required branching points without computing LCAs of all pairs.
4. Sort and deduplicate again, then use an **ancestor stack** to connect each vertex to its **nearest ancestor also present in the retained set**.
5. The weight/length of a virtual edge from ancestor p to v is **`depth[v] - depth[p]`** when each original edge has length 1; for weighted trees, use the difference of **root weight sums**.

This lesson explains when to use a virtual tree, the two central invariants, why the vertex count is O(K), proofs for consecutive-LCA closure and stack construction, computations on virtual trees, complexity, and a **standalone Java 17+ program**. Examples cover duplicate query vertices, single-vertex queries, empty sets, and virtual roots differing from the original root.

## 1. Original Problem and Motivation for Tree Compression

Given a connected undirected tree with N vertices, fix a root r. The tree has `N−1` edges, no cycles, and **exactly one simple path** between any two vertices.

Each query supplies a subset of important vertices:

\[
S=\{v_1,v_2,\dots,v_K\}.
\]

We may need:

- The length of the **inclusion-minimal subtree** connecting all vertices in S.
- The sum of distances between **all pairs of vertices** in S.
- A **tree DP** in which only vertices in S supply events or input values.
- Queries on special marked nodes/sources where most of the original tree is irrelevant to the answer.
- A compact structure consisting solely of meeting points of paths among marked vertices.

If each query runs DFS over the entire tree in O(N), Q queries cost O(QN) even when K is small. For `N=200,000` with tens of thousands of queries each containing 5–20 vertices, scanning N per query is impractical.

A **virtual tree** focuses strictly on S and the essential **branching junctions**. Degree-2 intermediate vertices along segments containing no important vertices are omitted and replaced by a compressed edge carrying the exact path length.

A virtual tree never modifies the original tree. It is a **temporary per-query tree**, rebuilt for each query's set S.

### Distinguishing from Easily Confused Concepts

- **Virtual tree:** compressed tree preserving marked vertices and required LCAs, maintaining ancestry and pairwise distances among retained vertices.
- **Minimum Spanning Tree (MST):** selects edges to connect all vertices with minimum total weight in a **possibly cyclic graph**. Virtual trees do not run Kruskal or Prim.
- **Shortest-path tree:** parent tree of shortest paths from a source in a general graph. A virtual tree starts from **an existing tree** where paths are already unique.
- **Arbitrary tree contraction:** careless edge compression can lose path lengths or discard marked vertices inside a segment.
- **Induced subgraph on S:** keeping only original edges with both endpoints in S generally yields a disconnected graph. A virtual tree **adds LCAs outside S** and represents long paths with compressed edges.

## 2. Exact Goal: What to Keep and What to Drop?

For a non-empty set S, consider the **union of the unique paths** between all pairs in S. This union is the unique **inclusion-minimal subtree** containing all vertices of S—often called the *minimal connecting subtree* or *Steiner subtree on a tree*.

In the rooted tree, important vertices fall into two categories:

1. **Terminal / marked vertex**: a vertex appearing in query S.
2. **Branching vertex**: an **LCA** on paths connecting terminals, kept to represent where multiple branches meet.

Remaining vertices are merely degree-2 intermediates along simple paths and do not need individual edges when the task depends only on **lengths**, **weight sums**, or aggregates composable along compressed edges.

The virtual tree is rooted at the **LCA of all terminals** (under the original tree's root r). The virtual root **need not be r** and **need not be a terminal**.

### Information That Must Be Preserved

- Every marked vertex **exists** in the virtual tree.
- Each virtual edge `p→v` represents the **unique downward path** from ancestor p to descendant v in the original tree.
- The sum of virtual edge lengths along the path between two terminals equals **their distance in the original tree**.
- Ancestor relationships among retained vertices remain unchanged.
- All branching junctions needed to connect terminals are preserved via LCAs.

**Never treat a virtual edge as a single real edge from the input.** For example, virtual edge `1→10(2)` may represent two original edges `1–5` and `5–10`. If a problem needs individual original edges or specific intermediate vertices, consult the original tree data rather than only the compressed edge list.

## 3. 16-Vertex Rooted Tree Example

Consider a tree rooted at **0**, vertices `0..15`:

~~~text
0
├── 1
│   ├── 4
│   │   ├── 8
│   │   └── 9
│   └── 5
│       └── 10
├── 2
│   ├── 6
│   │   ├── 11
│   │   └── 12
│   └── 7
│       └── 13
└── 3
    └── 14
        └── 15
~~~

Undirected edges:

~~~text
0-1, 0-2, 0-3,
1-4, 1-5,
4-8, 4-9,
5-10,
2-6, 2-7,
6-11, 6-12,
7-13,
3-14, 14-15
~~~

Consider a marked query set:

\[
S=\{8,9,10,11,13,15\},\qquad K=6.
\]

These are six leaves scattered across different branches. Keeping only them and connecting by ID would lose where branches 8/9 meet or why the distance from 8 to 15 is 6.

### Connecting Subtree of S Before Compression

The union of all paths between terminals must include:

~~~text
0,1,2,3,4,5,6,7,8,9,10,11,13,14,15
~~~

Vertex 12 does not lie on any path between terminals and is dropped. Vertices `3,5,6,7,14` are intermediate nodes that can be compressed along their segments because they are neither terminals nor branching junctions for this query.

### Virtual Tree After Compression

~~~text
0
├── 1 (1 edge)
│   ├── 4 (1)
│   │   ├── 8 (1)
│   │   └── 9 (1)
│   └── 10 (2: 1-5-10)
├── 2 (1)
│   ├── 11 (2: 2-6-11)
│   └── 13 (2: 2-7-13)
└── 15 (3: 0-3-14-15)
~~~

The virtual tree has **10 vertices**:

~~~text
[0,1,4,8,9,10,2,11,13,15]
~~~

Of these, **6 are terminals** (`8,9,10,11,13,15`) and **4 are added LCAs** (`0,1,2,4`). The virtual tree has 9 compressed edges, while the sum of compressed edge lengths is:

\[
1+1+1+1+2+1+2+2+3=\boxed{14}.
\]

The actual minimal connecting subtree in the original tree has **14 edges**. Every pairwise path between terminals retains its exact original length.

### Do Not Confuse 9 and 14

- **9** is the number of edges in the **10-vertex virtual tree**: \(10-1=9\).
- **14** is the total **length of the virtual edges**, equal to the number of original edges in the minimal Steiner subtree connecting S.

If asked how many original edges must be kept to connect S, the answer is **14**, not 9.

## 4. Original Tree Preprocessing: Root, Depth, `tin/tout`, LCA

Choose a **fixed root r** for the original tree. In the example, `r=0`.

Before answering any query S, run DFS to compute:

| Data | Meaning |
|---|---|
| `depth[u]` | Number of edges from r to u |
| `tin[u]` | DFS first-entry timestamp at u |
| `tout[u]` | DFS exit timestamp at u, after finishing its whole subtree |
| `up[j][u]` | Ancestor \(2^j\) edges above u under fixed root, with root's ancestor set to r |
| `LCA(u,v)` | Lowest common ancestor of u,v |
| `isAncestor(u,v)` | Whether u is an ancestor (including `u=v`) of v |

### Ancestry Check via `tin/tout`

When timestamps are incremented **once on every entry and every exit**, we have:

\[
\boxed{
ancestor(u,v)
\iff tin[u]\le tin[v]\ \text{and}\ tout[v]\le tout[u].
}
\]

Intervals **`[tin[u],tout[u]]`** nest cleanly according to subtree structure: a child's interval lies inside its parent's interval, and intervals of different branches are disjoint.

For the 16-vertex tree with the neighbor order from Section 3, DFS *preorder* is:

~~~text
[0,1,4,8,9,5,10,2,6,11,12,7,13,3,14,15]
~~~

Entry timestamps indexed by vertex ID:

~~~text
tin = [0,1,13,25,2,8,14,20,3,5,9,15,17,21,26,27]
~~~

Never conclude u is an ancestor of v merely from `tin[u]<tin[v]`: u may lie in an earlier branch that finished before DFS reached v. You must check **`tout`** or an equivalent subtree-interval representation.

### LCA via Binary Lifting

Set:

\[
up[0][v]=parent[v],\qquad
up[j][v]=up[j-1][up[j-1][v]].
\]

Root r uses `up[j][r]=r` to avoid indexing `-1`.

To compute `LCA(u,v)`:

1. If u is an ancestor of v, return u. If v is an ancestor of u, return v.
2. Iterate j from highest level down to 0, trying jump `up[j][u]`.
3. Take the jump only if the candidate ancestor **is still not an ancestor of v**.
4. After the loop, `up[0][u]` is the LCA.

Each LCA query takes **O(log N)**, with **O(N log N)** preprocessing time and space.

You can also use **Euler Tour + RMQ** for O(1) LCA after O(N log N) Sparse Table preprocessing (or specialized RMQ). That can speed up virtual tree construction in terms of K, while the virtual tree structure itself **stays identical**.

## 5. Step 1: Sort Terminals by `tin`

For query:

~~~text
S = {15,8,11,9,13,10}
~~~

Input order can be arbitrary. The algorithm begins by **validating IDs, deduplicating, and sorting by increasing `tin`**:

~~~text
terminal = [8,9,10,11,13,15]
~~~

In the 16-vertex tree, the timestamps are:

~~~text
tin[8]=3; tin[9]=5; tin[10]=9;
tin[11]=15; tin[13]=21; tin[15]=27
~~~

### Why Use DFS Order?

In DFS preorder, vertices of **every subtree** appear in a contiguous interval. Terminals belonging to the same deep branch sit next to one another before moving to another branch. This lets us find all **branching junctions** simply by taking LCAs of **adjacent** terminals.

Sorting by **vertex ID** provides no such guarantee. IDs `8,9,10` could live in completely unrelated branches under a different numbering; only DFS order turns subtrees into intervals.

### Set or List?

If the query represents a set, duplicate vertices must be **deduplicated** before counting K. For example, `[8,9,9,10]` has **three distinct terminals**, not four. In pairwise terminal counting formulas or the `2K−1` bound, K must be the **distinct** count.

If a problem genuinely treats repeated occurrences as **distinct items/tokens** placed at the same vertex, distinguish **item count** from **distinct vertex count**: the virtual tree is still built from distinct vertex positions, while DP may track **multiplicities/weights** instead of a boolean terminal flag. The code here assumes each ID is a single terminal without multiplicity.

## 6. Step 2: Add LCAs of Consecutive Sorted Terminals

Given `terminal=[s0,s1,...,s(K−1)]` sorted by `tin`, form the additional set:

\[
L=\{LCA(s_i,s_{i+1})\mid 0\le i<K-1\}.
\]

Then:

\[
U=S\cup L.
\]

**Do not compute LCAs for all \(\binom K2\) pairs**: only the **K−1** adjacent pairs are needed.

In our example:

| Adjacent terminal pair by `tin` | LCA |
|---|---:|
| 8,9 | 4 |
| 9,10 | 1 |
| 10,11 | 0 |
| 11,13 | 2 |
| 13,15 | 0 |

After adding, sorting by `tin`, and deduplicating:

~~~text
U = [0,1,4,8,9,10,2,11,13,15]
~~~

The virtual root is **0**. Vertices `4,1,0,2` were not marked initially, yet are needed to hold where branches meet.

### Why Are Adjacent-Pair LCAs Sufficient?

Terminals inside any subtree form **a contiguous segment in DFS order**. Consider any required branching vertex x on paths connecting S—meaning x has terminals in at least two distinct child subtrees of x, or x itself is a terminal.

If two child subtrees of x both contain terminals, then in the `tin`-sorted terminal list there is **a boundary between two branch blocks**: the last terminal of the earlier branch sits immediately before the first terminal of the next branch. The LCA of those two adjacent terminals is precisely **x**. Thus every essential branching point appears in S or in L.

LCAs of **non-adjacent pairs** never introduce a new essential branching vertex. The same LCA can appear from multiple pairs, which deduplication handles cleanly.

That is why **DFS-order adjacent-pair LCA closure** suffices to build the canonical virtual tree.

### Virtual Vertex Count Bound

With K distinct terminals:

- Start with K vertices.
- Inspect `K−1` adjacent pairs.
- Each pair adds at most one new LCA.

Hence:

\[
\boxed{|U|\le K+(K-1)=2K-1\qquad(K\ge1).}
\]

For `K=1`, no LCAs are added and the virtual tree has 1 vertex. For `K=0`, the virtual tree is empty by the code's convention.

**This is an upper bound, not always tight.** Many LCAs may coincide or already belong to S; for instance, if all terminals lie on a single ancestor chain, no new branching vertices are added.

## 7. Step 3: Building Virtual Edges Using an Ancestor Stack

After Step 2, `U` is **sorted by increasing `tin`**. Because `U` contains all required LCAs, every vertex (except the virtual root) has a **nearest ancestor also in `U`**. We connect each vertex to that nearest ancestor.

Stack algorithm:

~~~text
buildVirtualTree(terminals):
    unique terminals sorted by tin
    if terminals empty:
        return empty tree

    nodes = copy(terminals)
    for i = 0 .. terminals.size-2:
        nodes.add(LCA(terminals[i], terminals[i+1]))
    sort nodes by tin, remove duplicates

    stack = empty
    virtualEdges = empty

    for v in nodes:
        while stack not empty
              and not isAncestor(stack.top, v):
            stack.pop()

        if stack is empty:
            virtualRoot = v
        else:
            p = stack.top
            virtualEdges.add(p, v, depth[v]-depth[p])

        stack.push(v)

    return virtualRoot, nodes, virtualEdges, terminals
~~~

The stack maintains the **currently open ancestor chain** among retained virtual-tree vertices. When encountering v in a new branch, vertices from the finished branch are no longer ancestors of v and get popped. The remaining stack top is v's **nearest ancestor in U**.

### Trace on U in the Example

~~~text
U = [0,1,4,8,9,10,2,11,13,15]
~~~

| New vertex v | Stack after popping non-ancestors | Added virtual edge | Length |
|---:|---|---|---:|
| 0 | [] | Virtual root 0 | — |
| 1 | [0] | 0→1 | 1 |
| 4 | [0,1] | 1→4 | 1 |
| 8 | [0,1,4] | 4→8 | 1 |
| 9 | [0,1,4] | 4→9 | 1 |
| 10 | [0,1] | 1→10 | 2 |
| 2 | [0] | 0→2 | 1 |
| 11 | [0,2] | 2→11 | 2 |
| 13 | [0,2] | 2→13 | 2 |
| 15 | [0] | 0→15 | 3 |

After each row, the algorithm **pushes v**. The virtual edges in generation order are:

~~~text
[0->1(1), 1->4(1), 4->8(1), 4->9(1), 1->10(2),
 0->2(1), 2->11(2), 2->13(2), 0->15(3)]
~~~

Edges are oriented **from ancestor to descendant** under the original tree's fixed root. The original edges are undirected; virtual edge orientation simply reflects parent–child order for running DP.

### Crucial Invariant When Scanning U

Before processing a new vertex v:

- The stack forms a chain of previously visited vertices in U that can still be ancestors of upcoming vertices.
- Popped vertices cannot be v's virtual parent because they are **not ancestors of v**.
- If v is not the first vertex, at least one ancestor always remains on the stack, because the **overall LCA of all terminals is already in U** and all essential branching junctions were added.
- The remaining top of the stack is v's **deepest ancestor in U**.
- Every non-root vertex v receives exactly one parent, and that parent has strictly smaller depth, so no cycles can form.

Consequently, for `M=|U|` vertices, exactly **`M−1` virtual edges** are created, forming a connected tree.

## 8. Computing Compressed Edge Length / Weight

For a virtual edge `p→v`, p is an **ancestor** of v in the original tree. On an unweighted tree:

\[
\boxed{len(p,v)=depth[v]-depth[p].}
\]

Examples:

- `1→10`: original path `1–5–10`, so \(len=3-1=2\).
- `2→11`: original path `2–6–11`, so \(len=3-1=2\).
- `0→15`: original path `0–3–14–15`, so \(len=3-0=3\).

Every virtual edge has length **at least 1**, because U is deduplicated and `v ≠ p`.

If the original tree has edge weights \(w\), precompute:

\[
rootSum[x]=\sum_{e\text{ on path }r\leadsto x} w(e).
\]

When p is an ancestor of v, the compressed weight is:

\[
\boxed{weight(p,v)=rootSum[v]-rootSum[p].}
\]

**Do not use \(depth[v]-depth[p]\) for arbitrary weights**, because depth only counts edges. If the tree has negative edges, `rootSum` differences still represent **unique-path sums** accurately; however, when speaking of a “minimum-weight subtree,” clarify the objective: the *inclusion-minimal subtree connecting terminals* is unique, whereas allowing extra negative branches to lower total cost is a different optimization problem.

### Distance Preservation

For any two vertices `a,b ∈ U`, the unique path between them in the virtual tree consists of compressed edges representing **disjoint** segments along the original `a↔b` path. Therefore:

\[
\boxed{dist_{virtual}(a,b)=dist_{original}(a,b)}
\]

when each virtual edge carries the exact length/weight sum of its compressed segment.

Since every terminal lies in U, distances between **all terminal pairs** are preserved.

A virtual tree **does not store intermediate vertices directly**: if you need to output every vertex along an original path, decompress using parent/LCA information from the original tree.

## 9. Two Queries: Virtual Root Need Not Equal Original Root

**Large query:**

~~~text
S = {8,9,10,11,13,15}
Original root = 0
Virtual root = 0
Virtual nodes = [0,1,4,8,9,10,2,11,13,15]
~~~

**Small query with duplicate input vertices:**

~~~text
input = [10,9,8,9]
deduplicated terminals by tin = [8,9,10]
LCA(8,9)=4
LCA(9,10)=1

U = [1,4,8,9,10]
virtual root = 1
virtual edges = [1->4(1),4->8(1),4->9(1),1->10(2)]
~~~

In the second query, **0 does not need to appear** in the virtual tree: every chosen vertex lies inside subtree 1. Always forcing 0 into every query still keeps vertex count `O(K+1)`, yet the result is no longer the **minimal compressed tree**; DP might process an extra segment and deviate from this lesson's contract.

Total compressed edge length for the small query:

\[
1+1+1+2=5.
\]

Pairwise terminal distances:

~~~text
dist(8,9)  = 2
dist(8,10) = 4
dist(9,10) = 4
Sum of three pairs = 10
~~~

**Single-terminal query** `{12}`: U contains only vertex 12, virtual root=12, no edges, total length 0.

**Empty-terminal query** `{}`: demo returns an **empty virtual tree** with `root=-1` and no edges. ID `-1` is a **nonexistence sentinel**, not a valid root vertex.

## 10. One Application: Edge Count of Minimal Connecting Subtree

For an unweighted original tree with unit-cost edges, to count the **original edges** in the inclusion-minimal subtree containing all terminals S, simply compute:

\[
\boxed{\text{answer}=\sum_{(p,v)\in E_{virtual}} (depth[v]-depth[p]).}
\]

In the large example, the answer is **14**. For one terminal, the answer is 0; for the empty set, by convention it is also 0.

Why is each compressed edge summed once?

- Each virtual edge corresponds to an original path segment from a retained ancestor to a retained descendant.
- The virtual tree keeps all branching points and terminals, so the compressed segments of **two distinct virtual edges** share no original edges.
- The union of those segments is precisely the minimal connecting subtree for all terminals.

Thus the sum of compressed edge lengths equals the **original edge count of the path union**, without going back to the N-vertex tree per query.

### Weighted-Edge Case

Replace `depth` with `rootSum` to get the **total weight of the inclusion-minimal connecting subtree**:

\[
\sum_{(p,v)\in E_{virtual}}(rootSum[v]-rootSum[p]).
\]

If weights are nonnegative, the inclusion-minimal subtree also has minimum total weight among all connected subtrees containing S (adding nonnegative edges cannot lower the sum). With negative weights, **minimizing total weight when extra branches are permitted** is a different problem; use this formula only when the goal is genuinely the weight sum **over the union of terminal paths**.

## 11. Advanced Application: Sum of Distances Between All Terminal Pairs

Suppose a query has K distinct terminals and asks for:

\[
Ans=\sum_{\{a,b\}\subseteq S} dist(a,b).
\]

Computing LCA/distance separately for every pair takes \(O(K^2)\) queries, too slow for large K. A virtual tree solves it via **one bottom-up DP pass** in `O(|U|)=O(K)` after construction.

Root the virtual tree. For each vertex v, let `cnt[v]` be the number of terminals in the **virtual subtree of v** (counting v if v is a terminal). Consider a virtual edge `p→v` of length L. There are:

\[
cnt[v]\cdot(K-cnt[v])
\]

**unordered terminal pairs** whose two endpoints lie on **opposite sides of this edge**. Every path connecting such a pair must traverse the original path segment represented by this compressed edge, so the edge contributes:

\[
\boxed{L\cdot cnt[v]\cdot(K-cnt[v])}
\]

to the all-pairs distance sum. Summing over all virtual edges:

\[
\boxed{
Ans=\sum_{(p,v)\in E_{virtual}}
len(p,v)\,cnt[v]\,(K-cnt[v]).
}
\]

**Do not divide by 2** when using the unordered-pair formula across edges above. Each pair `(a,b)` is counted once at each edge along its path; summing by edge equals summing by pair.

### DP Trace on the Large Virtual Tree

S has 6 terminals: `8,9,10,11,13,15`. We obtain:

| Virtual edge | len | Terminals below (`cnt`) | Pairs crossing edge | Contribution |
|---|---:|---:|---:|---:|
| 0→1 | 1 | 3 | 3·3=9 | 9 |
| 1→4 | 1 | 2 | 2·4=8 | 8 |
| 4→8 | 1 | 1 | 1·5=5 | 5 |
| 4→9 | 1 | 1 | 5 | 5 |
| 1→10 | 2 | 1 | 5 | 10 |
| 0→2 | 1 | 2 | 8 | 8 |
| 2→11 | 2 | 1 | 5 | 10 |
| 2→13 | 2 | 1 | 5 | 10 |
| 0→15 | 3 | 1 | 5 | 15 |
| **Total** | | | | **80** |

Directly summing all 15 pairwise distances among the 6 terminals also gives **80**. Yet DP on the virtual tree runs in O(K) even as pairs grow quadratically as \(K^2\).

### DP Processing Order

Because virtual edges are generated in **DFS preorder of virtual vertices**, every edge from parent to child appears **before** edges from child to descendants. Thus we can process the **edge list in reverse** to accumulate `cnt` from leaves upward.

More generally, you can build an adjacency list of the virtual tree and run DFS/postorder. In the Java program below, edges emitted while scanning U by `tin` guarantee **parents always precede children**, so iterating edges in reverse is valid.

**Overflow note:** pair counts scale as \(K^2\); multiplying by length can overflow `long` if N and K are huge. The code uses `Math.multiplyExact` and `Math.addExact` to **throw an explicit error** rather than returning a wrapped sum.

## 12. Java 17+: Tree Preprocessing and Per-Query Virtual Tree Construction

The complete **`VirtualTreeSubsetDemo.java`** program below:

- Validates the input is an **undirected tree with `N≥1` vertices and `N−1` edges**, using DSU to reject cycles, self-loops, and invalid edges.
- Uses **iterative DFS with stack frames** to compute `tin/tout`, `depth`, and `up[j][v]`, avoiding Java call-stack overflow on deep path trees.
- Answers LCA via **Binary Lifting** in O(log N).
- Per query, allocates only O(K) structures: deduplicated terminals, added LCAs, virtual edges, and the ancestor stack. **Never allocates a length-N visited array per query**.
- Each virtual edge stores **parent, child, and compressed segment length**. Returned lists are unmodifiable via `List.copyOf`.
- Handles empty sets, single vertices, and invalid terminal IDs.
- Demonstrates Steiner edge-count sum and **DP for all-pairs marked-vertex distance sum**.

Save with exact filename **`VirtualTreeSubsetDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class VirtualTreeSubsetDemo {
    record VirtualEdge(int from, int to, int length) {
        @Override
        public String toString() {
            return from + "->" + to + "(" + length + ")";
        }
    }

    record VirtualTree(
        int root,
        List<Integer> nodes,
        List<Integer> terminals,
        List<VirtualEdge> edges
    ) {}

    static final class DSU {
        final int[] parent;
        final int[] size;

        DSU(int n) {
            parent = new int[n];
            size = new int[n];
            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
            }
        }

        int find(int x) {
            while (parent[x] != x) {
                parent[x] = parent[parent[x]];
                x = parent[x];
            }
            return x;
        }

        boolean unite(int a, int b) {
            a = find(a);
            b = find(b);
            if (a == b) {
                return false;
            }
            if (size[a] < size[b]) {
                int tmp = a;
                a = b;
                b = tmp;
            }
            parent[b] = a;
            size[a] += size[b];
            return true;
        }
    }

    static final class Frame {
        final int vertex;
        final int parent;
        int nextNeighbor;

        Frame(int vertex, int parent) {
            this.vertex = vertex;
            this.parent = parent;
        }
    }

    static final class TreeToolkit {
        final int n;
        final int root;
        final int levels;
        final List<List<Integer>> graph;
        final int[][] up;
        final int[] depth;
        final int[] tin;
        final int[] tout;
        int timer = 0;

        TreeToolkit(int n, int[][] edges, int root) {
            if (n < 1) {
                throw new IllegalArgumentException("n must be positive");
            }
            if (root < 0 || root >= n) {
                throw new IllegalArgumentException("invalid root");
            }
            Objects.requireNonNull(edges, "edges");
            if (edges.length != n - 1) {
                throw new IllegalArgumentException("tree requires n-1 edges");
            }

            this.n = n;
            this.root = root;
            this.graph = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                graph.add(new ArrayList<>());
            }

            DSU dsu = new DSU(n);
            for (int[] edge : edges) {
                if (edge == null || edge.length != 2
                        || edge[0] < 0 || edge[0] >= n
                        || edge[1] < 0 || edge[1] >= n
                        || edge[0] == edge[1]) {
                    throw new IllegalArgumentException("invalid tree edge");
                }
                int u = edge[0];
                int v = edge[1];
                if (!dsu.unite(u, v)) {
                    throw new IllegalArgumentException(
                        "graph contains a cycle"
                    );
                }
                graph.get(u).add(v);
                graph.get(v).add(u);
            }

            int log = 1;
            while ((1L << log) <= n) {
                log++;
            }
            this.levels = log;
            this.up = new int[levels][n];
            this.depth = new int[n];
            this.tin = new int[n];
            this.tout = new int[n];
            Arrays.fill(tin, -1);

            preprocess();
        }

        // Entry/exit timestamps and binary lifting without recursion.
        private void preprocess() {
            ArrayDeque<Frame> stack = new ArrayDeque<>();
            tin[root] = timer++;
            up[0][root] = root;
            for (int j = 1; j < levels; j++) {
                up[j][root] = root;
            }
            stack.push(new Frame(root, -1));

            while (!stack.isEmpty()) {
                Frame frame = stack.peek();
                List<Integer> neighbors = graph.get(frame.vertex);

                if (frame.nextNeighbor == neighbors.size()) {
                    tout[frame.vertex] = timer++;
                    stack.pop();
                    continue;
                }

                int v = neighbors.get(frame.nextNeighbor++);
                if (v == frame.parent) {
                    continue;
                }
                if (tin[v] != -1) {
                    throw new IllegalStateException("cycle during DFS");
                }

                depth[v] = depth[frame.vertex] + 1;
                up[0][v] = frame.vertex;
                for (int j = 1; j < levels; j++) {
                    up[j][v] = up[j - 1][up[j - 1][v]];
                }

                tin[v] = timer++;
                stack.push(new Frame(v, frame.vertex));
            }
        }

        private void checkVertex(int v) {
            if (v < 0 || v >= n) {
                throw new IllegalArgumentException("invalid terminal");
            }
        }

        boolean isAncestor(int u, int v) {
            return tin[u] <= tin[v] && tout[v] <= tout[u];
        }

        int lca(int u, int v) {
            checkVertex(u);
            checkVertex(v);
            if (isAncestor(u, v)) {
                return u;
            }
            if (isAncestor(v, u)) {
                return v;
            }

            for (int j = levels - 1; j >= 0; j--) {
                int candidate = up[j][u];
                if (!isAncestor(candidate, v)) {
                    u = candidate;
                }
            }
            return up[0][u];
        }

        long distance(int u, int v) {
            int ancestor = lca(u, v);
            return (long) depth[u] + depth[v]
                - 2L * depth[ancestor];
        }

        VirtualTree buildVirtualTree(int... requested) {
            Objects.requireNonNull(requested, "requested");
            if (requested.length == 0) {
                return new VirtualTree(
                    -1, List.of(), List.of(), List.of()
                );
            }

            List<Integer> sorted = new ArrayList<>();
            for (int v : requested) {
                checkVertex(v);
                sorted.add(v);
            }
            sorted.sort(Comparator.comparingInt(v -> tin[v]));

            List<Integer> terminals = new ArrayList<>();
            for (int v : sorted) {
                if (terminals.isEmpty()
                        || terminals.get(terminals.size() - 1) != v) {
                    terminals.add(v);
                }
            }

            List<Integer> allNodes = new ArrayList<>(terminals);
            for (int i = 0; i + 1 < terminals.size(); i++) {
                allNodes.add(lca(terminals.get(i), terminals.get(i + 1)));
            }
            allNodes.sort(Comparator.comparingInt(v -> tin[v]));

            List<Integer> nodes = new ArrayList<>();
            for (int v : allNodes) {
                if (nodes.isEmpty() || nodes.get(nodes.size() - 1) != v) {
                    nodes.add(v);
                }
            }

            ArrayDeque<Integer> stack = new ArrayDeque<>();
            List<VirtualEdge> virtualEdges = new ArrayList<>();

            for (int v : nodes) {
                while (!stack.isEmpty()
                        && !isAncestor(stack.peek(), v)) {
                    stack.pop();
                }
                if (!stack.isEmpty()) {
                    int p = stack.peek();
                    virtualEdges.add(
                        new VirtualEdge(p, v, depth[v] - depth[p])
                    );
                }
                stack.push(v);
            }

            return new VirtualTree(
                nodes.get(0),
                List.copyOf(nodes),
                List.copyOf(terminals),
                List.copyOf(virtualEdges)
            );
        }

        long steinerEdgeCount(VirtualTree tree) {
            long answer = 0L;
            for (VirtualEdge edge : tree.edges()) {
                answer = Math.addExact(answer, edge.length());
            }
            return answer;
        }

        long markedPairDistanceSum(VirtualTree tree) {
            int k = tree.terminals().size();
            if (k < 2) {
                return 0L;
            }

            Map<Integer, Long> count = new HashMap<>();
            for (int node : tree.nodes()) {
                count.put(node, 0L);
            }
            for (int terminal : tree.terminals()) {
                count.put(terminal, 1L);
            }

            long answer = 0L;
            // Each parent edge is created before descendant edges.
            for (int i = tree.edges().size() - 1; i >= 0; i--) {
                VirtualEdge edge = tree.edges().get(i);
                long c = count.get(edge.to());
                long pairs = Math.multiplyExact(c, (long) k - c);
                long contribution = Math.multiplyExact(
                    (long) edge.length(), pairs
                );
                answer = Math.addExact(answer, contribution);
                count.put(
                    edge.from(),
                    Math.addExact(count.get(edge.from()), c)
                );
            }
            return answer;
        }
    }

    public static void main(String[] args) {
        int[][] edges = {
            {0, 1}, {0, 2}, {0, 3},
            {1, 4}, {1, 5},
            {4, 8}, {4, 9}, {5, 10},
            {2, 6}, {2, 7},
            {6, 11}, {6, 12}, {7, 13},
            {3, 14}, {14, 15}
        };

        TreeToolkit toolkit = new TreeToolkit(16, edges, 0);
        VirtualTree large = toolkit.buildVirtualTree(
            15, 8, 11, 9, 13, 10
        );

        System.out.println("DFS entry timestamps: "
            + Arrays.toString(toolkit.tin));
        System.out.println("Terminals (sorted): " + large.terminals());
        System.out.println("Virtual nodes: " + large.nodes());
        System.out.println("Virtual root: " + large.root());
        System.out.println("Virtual edges: " + large.edges());
        System.out.println("Virtual edge count: " + large.edges().size());
        System.out.println("Original Steiner subtree edge count: "
            + toolkit.steinerEdgeCount(large));
        System.out.println("Marked-pair distance sum: "
            + toolkit.markedPairDistanceSum(large));
        System.out.println("Distance(8,15): "
            + toolkit.distance(8, 15));
        System.out.println("Distance(11,13): "
            + toolkit.distance(11, 13));

        VirtualTree local = toolkit.buildVirtualTree(10, 9, 8, 9);
        System.out.println("Local terminals: " + local.terminals());
        System.out.println("Local root: " + local.root());
        System.out.println("Local edges: " + local.edges());
        System.out.println("Local pair sum: "
            + toolkit.markedPairDistanceSum(local));

        VirtualTree single = toolkit.buildVirtualTree(12);
        System.out.println("Singleton: root=" + single.root()
            + ", edges=" + single.edges());

        VirtualTree empty = toolkit.buildVirtualTree();
        System.out.println("Empty set: root=" + empty.root()
            + ", nodes=" + empty.nodes());

        try {
            toolkit.buildVirtualTree(16);
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid terminal rejected: "
                + ex.getMessage());
        }

        try {
            new TreeToolkit(4, new int[][] {
                {0, 1}, {1, 2}, {2, 0}
            }, 0);
        } catch (IllegalArgumentException ex) {
            System.out.println("Cyclic input rejected: "
                + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac VirtualTreeSubsetDemo.java
java VirtualTreeSubsetDemo
~~~

**Exact stdout of the example:**

~~~text
DFS entry timestamps: [0, 1, 13, 25, 2, 8, 14, 20, 3, 5, 9, 15, 17, 21, 26, 27]
Terminals (sorted): [8, 9, 10, 11, 13, 15]
Virtual nodes: [0, 1, 4, 8, 9, 10, 2, 11, 13, 15]
Virtual root: 0
Virtual edges: [0->1(1), 1->4(1), 4->8(1), 4->9(1), 1->10(2), 0->2(1), 2->11(2), 2->13(2), 0->15(3)]
Virtual edge count: 9
Original Steiner subtree edge count: 14
Marked-pair distance sum: 80
Distance(8,15): 6
Distance(11,13): 4
Local terminals: [8, 9, 10]
Local root: 1
Local edges: [1->4(1), 4->8(1), 4->9(1), 1->10(2)]
Local pair sum: 10
Singleton: root=12, edges=[]
Empty set: root=-1, nodes=[]
Invalid terminal rejected: invalid terminal
Cyclic input rejected: graph contains a cycle
~~~

### Walkthrough by Stage

**One-time preprocessing.** `TreeToolkit` validates the graph as a tree via DSU and builds the undirected adjacency list. `preprocess` uses DFS stack frames, recording `tin` on entry and `tout` on exit, while populating `depth` and `up` as each vertex is discovered. This avoids deep recursion on long path trees.

**Original root vs. virtual root.** `TreeToolkit.root` is the fixed root for ancestry and LCA. `VirtualTree.root` is the overall LCA of the terminals **for a single query**. For `[8,9,10]`, the virtual root is 1 even though the original root stays 0.

**Deduplicate terminals before adding LCAs.** `terminals` is sorted by `tin` with no duplicates. This guarantees O(K) size and ensures `cnt*(K-cnt)` counts **distinct terminal pairs** accurately.

**Add only adjacent LCAs.** The loop `for (i+1<terminals.size())` adds `K−1` LCAs. After sorting and deduplicating a second time, `nodes` holds the entire virtual vertex set.

**Ancestor stack.** Each v is processed once. Inside `while`, vertices no longer ancestors of v are popped. If the stack is non-empty, the virtual parent is the stack top and the compressed edge has length `depth[v]-depth[p]`. Because `allNodes` already includes all necessary LCAs, the whole list forms **one tree**, not a forest.

**DP without scanning N vertices per query.** `markedPairDistanceSum` uses a `HashMap` sized only to the **virtual tree's vertices**. It iterates generated edges in reverse to accumulate terminal counts from leaves upward; each edge contributes `len*c*(K-c)`. Not allocating or clearing length-N arrays per query is critical when N is huge, K is small, and Q is large.

**Arithmetic checks.** Distance sums can grow large; `Math.multiplyExact`/`Math.addExact` report overflow instead of returning unreliable `long` values.

### Returned Values and Cross-Query Isolation

`VirtualTree` contains only `root`, `nodes`, `terminals`, and `edges`, all wrapped via `List.copyOf`. No global visited state is mutated across queries. Two consecutive `buildVirtualTree(...)` calls never need to clean up old virtual edge lists.

`TreeToolkit` retains all preprocessed data for the original tree. If the original graph changes edges or changes root, **never reuse** an old toolkit for LCAs on the altered tree; rebuild or use a dedicated dynamic algorithm.

## 13. Proof of Correctness: From LCA Closure to Compressed Tree

This can be split into four lemmas.

### 13.1. Every Terminal Is Retained

We initialize U with the entire set of distinct terminals. Adding LCAs only appends vertices; sorting and deduplicating never removes distinct elements. Thus every terminal belongs to U.

### 13.2. Set U Contains All Essential Branching Junctions

In DFS preorder, terminals within any subtree are contiguous in `tin` order. An essential branching vertex x arises when terminals appear in two or more branches below x. At the boundary between two branch blocks of terminals, there is an **adjacent** pair of terminals whose LCA is precisely x. Since we add LCAs of all adjacent pairs, x belongs to U.

If x itself is a terminal, x was already included from the start. Hence neither terminals nor essential branching vertices are lost when compressing paths.

### 13.3. The Stack Connects Each Vertex to Its Nearest Ancestor in U

Scan U in increasing `tin` order. When processing v, all previously seen vertices that are not ancestors of v cannot be v's parent; they are popped. Ancestors of v form a chain from the root to v discovered in increasing depth, so the remaining stack top is v's **deepest ancestor in U**.

Because U contains the LCA of all branching groups, the overall root of U precedes all other vertices and stays on the stack whenever needed. Every non-root vertex receives one parent, creating no cycles since each parent is a strict ancestor of strictly smaller depth.

### 13.4. Compressed Edges Preserve Paths

Each virtual edge `p→v` replaces the unique path from p to v in the original tree. No other vertex of U lies strictly between p and v; otherwise that deeper intermediate vertex would be v's nearest ancestor instead of p.

The virtual edges partition the union of terminal-connecting paths into path segments without omitting links between branching points. The sum of compressed segment lengths along the path between any two terminals equals the sum of corresponding original segments.

**Conclusion:** the virtual tree contains all terminals, links them with the exact needed ancestor hierarchy, has at most `2K−1` vertices, and preserves pairwise distances.

## 14. Full Complexity Analysis

Let N be the original tree's vertex count, K the query's input ID count, and k the number of **distinct** terminals after deduplication, with \(k\le K\).

### Original Tree Preprocessing

| Task | Time | Space |
|---|---:|---:|
| Validate tree via DSU, build adjacency list | O(N α(N)) (N−1 edges) | O(N) |
| DFS for `tin/tout/depth` | O(N) | O(N) |
| Fill Binary Lifting `up` | **O(N log N)** | **O(N log N)** |
| Pairwise LCA | **O(log N)** | O(1) extra space |

DSU amortized overhead is nearly linear; the O(N log N) cost of the `up` table typically dominates preprocessing.

### Building One Query's Virtual Tree

- Validate K IDs and sort by `tin`: **O(K log K)**.
- Deduplicate: O(K).
- Compute `k−1` LCAs, each O(log N): **O(k log N)**.
- Append LCAs, sort at most `2k−1` vertices: **O(k log k)**.
- Second deduplication: O(k).
- Stack scan connecting edges: **O(k)**, as each vertex is pushed once and popped at most once.

Total per query using Binary Lifting:

\[
\boxed{O(K\log K+k\log N)}
\]

with **O(K)** temporary memory beyond the preprocessed original tree data.

When K is already distinct, this is commonly written:

\[
\boxed{O(K\log K+K\log N)}.
\]

If LCA runs in O(1) via preprocessed Euler-RMQ, query build time becomes **O(K log K)** due to sorting.

### DP on the Virtual Tree

The virtual tree has `M≤2k−1` vertices and `M−1` edges. Traversing it to sum compressed edges or all-pairs terminal distances takes **O(M)=O(k)** time and O(k) temporary memory for `cnt`.

### Total Across Q Queries

For queries of sizes `K1,...,KQ`:

\[
O\left(N\log N+
\sum_{i=1}^{Q}(K_i\log K_i+K_i\log N)\right)
\]

using Binary Lifting and linear post-build DP. This is far smaller than \(O(QN)\) whenever each \(K_i\) is much smaller than N.

**Important:** if you only need a few isolated LCAs, building a virtual tree is unnecessary. It shines when each query involves **many related vertices** requiring structural computation or DP among them.

## 15. Edge Cases to Pin Down in Specifications

| Situation | Correct Rule |
|---|---|
| `K=0` | Return empty virtual tree; demo uses `root=-1`, empty nodes/edges |
| `K=1` | Keep only that terminal, no LCAs added, no edges |
| Repeated terminal | Deduplicate before building and before counting pairs if input denotes a **set** |
| One terminal is an ancestor of another | Already in U; no duplicate copy needed |
| All terminals lie on one long branch | Virtual tree can be a compressed path |
| Virtual root is not original root | Normal; do not force original root into the tree |
| Original root is a terminal | Virtual root equals original root when root is in S |
| All original vertices are terminals | Virtual tree can contain all N vertices and `N−1` real edges |
| Original tree is a star | LCA of leaves is the center; virtual tree holds marked leaves and center |
| Original tree is a path | Terminals have sequential ancestry; few or no new LCAs |
| Tree root changes | Must re-preprocess under new root or use dedicated rerooting techniques |
| Cyclic graph | Not a tree; standard LCA/virtual tree does not apply directly |
| Disconnected graph | Forest; handle per component and define cross-component query behavior |
| Weighted edges | Store `rootSum`; compressed lengths follow weight sums if summing weights |
| Input ID outside `0..N-1` | Throw error; never index out of bounds |
| Very large N | Account for `up` table RAM, adjacency lists, and Java array limits |
| Repeated consecutive queries | Never let marks/edges from one query leak into the next |
| Repeated identical terminal ID | In the set model, it is **one vertex**, not forming a pair with itself |

### When a Query Spans Multiple Trees of a Forest

A forest has no shared root and no paths between distinct components. You cannot compress it into **a single true virtual tree** containing terminals from multiple components unless a dummy super-root is added by custom convention.

A clean valid approach is: group terminals by `componentId`, build **one virtual tree per group**, and obtain a virtual forest. If the problem states “terminals must be connected,” return **no solution** when terminals span multiple components. The code here rejects forests upfront so no ambiguity arises.

## 16. Common Mistakes When Building Virtual Trees

1. **Sorting terminals by ID** instead of `tin`, making adjacent LCAs miss branching junctions.
2. **Not deduplicating terminals**, miscounting K, emitting duplicate nodes, or miscomputing pair counts.
3. **Computing LCAs of all \(K^2\) pairs** when only `K−1` adjacent pairs in `tin` order are needed.
4. **Skipping LCA addition**, leaving terminals in separate branches with no meeting vertex in U.
5. **Adding LCAs but forgetting the second sort of U**, feeding non-DFS order to the stack.
6. **Forgetting to deduplicate LCAs**, creating zero-length self-edges or non-tree structures.
7. **Using `tin[u]<tin[v]` instead of `isAncestor`**, failing when vertices sit in different branches.
8. **Testing ancestry by depth alone**, when vertices at different or equal levels can belong to separate branches.
9. **Not popping finished-branch vertices** before processing the next v, attaching v to a virtual parent in the wrong branch.
10. **Popping the shared root and treating the next node as a new root**, disconnecting the virtual tree.
11. **Connecting each vertex directly to its LCA with the previous terminal** without checking whether that LCA is the nearest ancestor in U.
12. **Setting virtual edge lengths to 1** even though the original path between virtual parent and child spans multiple edges.
13. **Using `depth[v]-depth[p]` for arbitrary edge weights**, forgetting `rootSum` on weighted trees.
14. **Counting virtual edges instead of original edges** when asked for Steiner subtree size.
15. **Collapsing repeated terminals into one node while still counting K as raw list length**, without storing per-node multiplicities in DP.
16. **Using `cnt*(K-cnt)/2` per edge**, wrongly halving when unordered pairs are already counted once.
17. **Running DP top-down before children's `cnt` values are ready**, yielding incomplete totals.
18. **Keeping a length-N `visited/marked` array and clearing all N entries per query**, destroying the O(K) advantage.
19. **Using a global virtual adjacency list without clearing or query-versioning**, leaking old edges into later queries.
20. **Treating virtual edges as real input edges**, printing wrong original paths or miscounting real edges.
21. **Using LCA rooted at A with `tin/tout` rooted at B**, making ancestry and LCA addition inconsistent.
22. **Not validating the input is a tree**, running virtual tree construction directly on cyclic graphs.
23. **Ignoring LCA preprocessing time/memory**, mistaking O(K) query build for zero-cost setup.
24. **Not ensuring U includes all necessary LCAs**, causing the stack pass to produce multiple virtual roots.
25. **Using `int` for all-pairs terminal distance sums** when totals can exceed 32-bit bounds.
26. **Confusing “inclusion-minimal connecting subtree” with minimum total weight when negative branches exist**, leading to false claims about weights.

## 17. Testing and Independent Oracle

To test virtual tree construction on small trees, inspect structural invariants rather than only total weight:

1. **Every terminal** appears exactly once in U.
2. `|U|<=2K−1` when `K≥1`.
3. The virtual tree has **`|U|−1` edges**, each non-root vertex having one parent.
4. For every virtual edge `p→v`, p is a **strict ancestor** of v and `depth[v]>depth[p]`.
5. No other vertex of U lies **strictly between p and v** along the ancestor path.
6. Every path between terminals in the virtual tree sums to `distOriginal(u,v)` computed via LCA on the original tree.
7. The sum of virtual edge `len` values equals the edge count of the **original path union** connecting terminals.
8. All-pairs DP total matches direct summation \(\sum_{i<j}dist(s_i,s_j)\) for small K.
9. For `K=0,1` and duplicate terminals, results follow conventions without index errors.
10. Run multiple queries back-to-back and re-run the first query; outputs must not change due to stale state.

### Original-Tree Terminal-Union Oracle

For small K, iterate over each terminal pair and mark the **original edges** on their unique path (tracing upward via parents and LCA). The union of marked edges is the exact minimal subtree connecting S. Count edges in that union and compare against the sum of virtual edge `len`s.

This oracle is slower than virtual trees yet straightforward to trust on small graphs, ideal for randomized testing. Pairwise terminal distance sums can likewise be checked directly via LCA to verify the DP.

### Counterexample Test for “Skipping LCA Addition”

In the tree:

~~~text
    0
   / \
  1   2
 /     \
3       4
~~~

If terminals are `{3,4}` and you keep only `[3,4]`, neither is an ancestor of the other, so no **ancestor–descendant** edge can connect them. You must add `LCA(3,4)=0`, forming:

~~~text
0 -> 3 (2 original edges)
0 -> 4 (2 original edges)
~~~

Both compressed edges preserve `dist(3,4)=4`. LCA 0 cannot be omitted even though it is not in the terminal set.

## 18. Self-Check Exercises

**Exercise 1 — Duplicate terminals.** For input `[10,9,8,9]` on the example tree, what is distinct K?

*Answer:* **3** terminals: `8,9,10`. The virtual tree does not create two copies of vertex 9.

**Exercise 2 — Adjacent LCAs.** With `tin`-sorted terminals `[8,9,10]`, which LCAs must be added?

*Answer:* `LCA(8,9)=4` and `LCA(9,10)=1`. U becomes `[1,4,8,9,10]` in `tin` order.

**Exercise 3 — Virtual root.** Why does the virtual tree of `[8,9,10]` have root 1 instead of 0?

*Answer:* Because 1 is the **LCA of all three terminals**, and every path among them stays inside subtree 1. Including 0 is redundant.

**Exercise 4 — Compressed length.** How many original edges does virtual edge `1→10` represent?

*Answer:* **2**, along original path `1–5–10`, or `depth[10]−depth[1]=3−1`.

**Exercise 5 — Size bound.** With `K=6` distinct terminals, what is the maximum number of vertices in the virtual tree?

*Answer:* **`2K−1=11`**; the example needed only **10**.

**Exercise 6 — Sort order.** Why can't sorting by `tin` be replaced by sorting by ascending vertex ID?

*Answer:* Because terminals of a subtree form a **contiguous interval in DFS order**, with no such guarantee under arbitrary vertex IDs. The adjacent-LCA proof relies on that contiguity.

**Exercise 7 — Ancestor stack.** When the next vertex lies in a different branch, what must happen before adding an edge?

*Answer:* Continuously pop stack vertices that are **not ancestors** of the new vertex. The remaining top is the nearest virtual parent.

**Exercise 8 — Minimal subtree.** The large virtual tree has 9 compressed edges, yet how many original edges are in the union connecting all terminals?

*Answer:* **14**, the sum of virtual edge lengths, not the count of virtual edges.

**Exercise 9 — Pair sum.** For a virtual edge of length 2 with 1 of `K=6` terminals below it, how much does that edge contribute to the sum of distances over all unordered pairs?

*Answer:* \(2\cdot1\cdot(6-1)=10\).

**Exercise 10 — DP formula.** Why is the terminal-pair distance sum computed as \(len\cdot cnt\cdot(K-cnt)\)?

*Answer:* Every pair with one endpoint below the edge and one outside crosses that edge; there are `cnt*(K-cnt)` such pairs, each traversing the entire compressed segment length.

**Exercise 11 — Single-vertex case.** For `S={12}`, how many vertices/edges does the virtual tree have, and what is its root?

*Answer:* **1 vertex**, **0 edges**, virtual `root=12`.

**Exercise 12 — Empty query.** If S is empty, how can an API represent it?

*Answer:* As in the demo: `root=-1`, empty node/edge lists. This is an API convention for an **empty query**, not a valid tree root.

**Exercise 13 — Weighted tree.** If virtual parent p is an ancestor of v in a weighted original tree, how is the compressed edge weight computed?

*Answer:* Use **`rootSum[v]-rootSum[p]`**. Never use `depth[v]-depth[p]` when edge lengths vary.

**Exercise 14 — Tree modification.** Can you update an original edge and continue using old `tin/tout/up`?

*Answer:* **No** if tree topology changes; DFS order and ancestor relationships can change, requiring rebuilding or specialized dynamic structures.

**Exercise 15 — Multiple queries.** Why shouldn't you clear a `marked[N]` array after every query when K is tiny?

*Answer:* Clearing all N entries costs **O(N)** per query, losing the O(K) speedup. Use the virtual tree's node list, an O(K) `HashMap`, or a version/timestamp array clearing only touched vertices.

**Exercise 16 — Sum check.** For `S={8,9,10}`, what is the sum of the three pairwise terminal distances?

*Answer:* \(dist(8,9)+dist(8,10)+dist(9,10)=2+4+4=\boxed{10}\).

**Exercise 17 — Minimality.** If you drop a non-terminal vertex that is the LCA of two terminal-containing branches, can you still form the compressed tree with the same ancestor–descendant edges?

*Answer:* You cannot preserve the exact branch junction using the same ancestor–descendant edges if that LCA is omitted. It must remain as a junction node unless a more complex equivalent representation is used.

**Exercise 18 — Time.** With K distinct terminals and O(log N) Binary Lifting LCA, how many LCA calls are needed to add branching points?

*Answer:* **`K−1` calls**, not \(K(K-1)/2\). Total build time is \(O(K\log K+K\log N)\).

**Summary:** When only a small subset S of a rooted tree is needed per query, **sort terminals by `tin`**, add **LCAs of adjacent pairs**, deduplicate, and use an **ancestor stack** to construct the virtual tree. The virtual tree has at most **`2K−1` vertices**, each edge representing an ancestor–descendant path segment; compressed lengths equal `depth[child]-depth[parent]` (or `rootSum` differences when weighted). This preserves ancestry and distances among terminals, enabling O(K) DP instead of scanning O(N) vertices per query.
