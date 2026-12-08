# Subtree Size, Depth, and Distance from Root

In **tree algorithms**, three quantities appear constantly: **subtree size**, **depth**, and **distance from root**. They are often computed in a single DFS/BFS traversal and serve as the foundation for ancestor queries, subtree traversals, tree sums, tree dynamic programming, lowest common ancestor (*LCA*), query aggregation, or *rerooting*.

At first glance, all three quantities seem to describe “where a vertex is in the tree,” yet their meanings are distinct:

- **Depth:** How many **edges** are on the unique path from the root to the vertex?
- **Distance from root:** What is the **total weight** of the edges on the unique path from the root to the vertex?
- **Subtree size:** After choosing a root and parent–child orientation, how many **vertices** lie in the subtree rooted at a vertex, **including that vertex itself**?

This lesson explains the definitions, the tree input precondition, how to build parent–child relationships from undirected edges, the two computation directions (**top-down from root to leaves** and **bottom-up from leaves to root**), an example with zero and negative edge weights, using DFS order to obtain contiguous subtree segments, proofs of correctness and complexity, rerooting, overflow control, a complete **Java 17+** program, and exercises with answers.

## 1. Undirected Trees and Rooted Trees

An **undirected tree** is an undirected graph that is **connected** and **acyclic**. With n≥1 vertices, it has exactly **n−1 edges**; conversely, if a connected undirected graph has n−1 edges, it is a tree. Every pair of vertices in a tree has **exactly one simple path** connecting them.

Seven-vertex tree example:

```text
                0
              /   \
             1     2
            / \     \
           3   4     5
                      \
                       6
```

Undirected edges:

```text
{0,1}, {0,2}, {1,3}, {1,4}, {2,5}, {5,6}
```

Choose vertex **0 as the root**. The edges are then viewed as directed outward from the root:

```text
0 -> 1, 0 -> 2
1 -> 3, 1 -> 4
2 -> 5
5 -> 6
```

**Important:** Choosing a root **does not change the underlying edges of the graph**; it only determines who is the parent and who is the child. If you change the root to 1, you must rebuild parent–child relationships, depth, root distance, and subtree size. A vertex in the same tree can have a very different subtree under two different roots.

### 1.1. Three Conventions to State Clearly

This lesson uses the following conventions:

1. `depth[root]=0`: the root has depth **0 edges**, not 1.
2. `distance[root]=0`: no edges have been traversed, so the total weight is 0.
3. `size[v]` includes **v itself**, so every leaf has `size[leaf]=1`, and the root of an n-vertex tree always has `size[root]=n`.

If a problem uses “depth in number of vertices” or “subtree size excluding the root vertex,” you must adjust the formulas accordingly rather than silently applying a different convention.

### 1.2. Unweighted Trees

For an **unweighted** tree, each edge can be treated as having weight **1**. Then:

```text
distance[v] = depth[v]
```

However, with arbitrary weights, **the two arrays are no longer identical**. Depth always counts edges; distance from root is the sum of weights.

### 1.3. Input Is Undirected Edges, Not Parent–Child Arcs

If the input provides edge pairs `(u,v)` of an undirected tree, you cannot conclude “u is the parent of v” merely because u appears first. When building the adjacency list, you must add **both directions**:

```text
adj[u].add(v)
adj[v].add(u)
```

Only then do you choose root r and traverse to assign `parent[v]`. Storing both directions in the adjacency list allows moving across the undirected tree; parent–child relationships are determined by the **traversal and the chosen root**, not by the input order.

## 2. Definitions of the Three Quantities

Given an undirected tree T with n vertices, choose root r. For each vertex v, denote by `parent[v]` the vertex immediately before v on the simple path from r to v. The root has no parent, stored in code as `parent[r]=-1`.

### 2.1. Depth `depth[v]`

**Depth** is the number of edges on the simple path from r to v:

```text
depth[r] = 0

For each child v of u:
    depth[v] = depth[u] + 1
```

Depth does not depend on edge weights. If reaching v from the root requires traversing three edges, then `depth[v]=3`, even if the three edge weights are [100,0,−5].

Example with the seven-vertex tree from Section 1, root 0:

```text
depth[0]=0
depth[1]=1, depth[2]=1
depth[3]=2, depth[4]=2, depth[5]=2
depth[6]=3
```

### 2.2. Distance from Root `dist[v]`

Each edge `{u,v}` has weight `w(u,v)`. The **unique-path distance from the root** is the sum of weights of all edges on the simple path from r to v:

```text
dist[r] = 0

For each child v of u:
    dist[v] = dist[u] + w(u,v)
```

If every edge has weight 1, the formula reduces to `dist[v]=depth[v]`.

In Java code, use **`long`** for sums and `Math.addExact` for addition to detect 64-bit overflow instead of letting addition silently wrap. If sums can genuinely exceed `long` and exact answers are required, use `BigInteger` or a different data contract.

### 2.3. Subtree Size `size[v]`

The **rooted subtree of v** consists of v and all **descendants** of v in the rooted tree. Its size is the number of vertices in that set:

```text
size[v] = 1 + SUM(size[child])
                over all direct children of v
```

Base case:

```text
If v is a leaf:
    size[v] = 1
```

The **1** counts v itself. Because the subtrees of distinct children are disjoint, their sizes can be summed without double-counting.

Example with root 0:

```text
Subtree(1) = {1,3,4}         => size[1]=3
Subtree(2) = {2,5,6}         => size[2]=3
Subtree(5) = {5,6}           => size[5]=2
Subtree(6) = {6}             => size[6]=1
Subtree(0) = {0,1,2,3,4,5,6} => size[0]=7
```

### 2.4. Comparison Table

| Quantity | Meaning | Root | Leaf | Computation Direction |
| --- | --- | --- | --- | --- |
| `parent[v]` | Parent of v on path from root | −1 | Unique parent | Root → child |
| `depth[v]` | Number of edges from root to v | 0 | Depends on position | Root → child |
| `dist[v]` | Sum of weights from root to v | 0 | Depends on weights | Root → child |
| `size[v]` | Number of vertices in v's subtree, including v | n | 1 | Leaf → parent |

From the table, a helpful mnemonic is: **depth and dist propagate downward**, whereas **size accumulates upward**.

## 3. Weighted Example: Depth Differs from Distance

Use the following seven-vertex tree with edge weights:

```text
                 0
              3 / \ 5
               1   2
             4/ \-2 \0
             3   4   5
                        \7
                         6

Edges:
0--1:  3
0--2:  5
1--3:  4
1--4: -2
2--5:  0
5--6:  7
```

Root r=0:

| Vertex v | parent[v] | depth[v] | dist[v] | size[v] |
| ---: | ---: | ---: | ---: | ---: |
| 0 | −1 | 0 | 0 | 7 |
| 1 | 0 | 1 | 3 | 3 |
| 2 | 0 | 1 | 5 | 3 |
| 3 | 1 | 2 | 7 | 1 |
| 4 | 1 | 2 | 1 | 1 |
| 5 | 2 | 2 | 5 | 2 |
| 6 | 5 | 3 | 12 | 1 |

Points to verify:

- `depth[4]=2` because the path 0→1→4 has **two edges**; `dist[4]=3+(−2)=1`.
- `depth[5]=2` while `dist[5]=5+0=5`.
- `depth[6]=3` while `dist[6]=5+0+7=12`.
- `size[1]=1+size[3]+size[4]=1+1+1=3`.
- `size[2]=1+size[5]=1+2=3`.
- `size[5]=1+size[6]=2`.
- `size[0]=1+size[1]+size[2]=1+3+3=7`.

### Are Negative Weights Allowed in a “Tree”?

Yes, if the problem asks for the **sum of weights on the unique simple path**. A tree still has a unique simple path between any two vertices, so the sum is well-defined even if some weights are negative.

However, in metric theory, the word “distance” usually implies nonnegativity. If an edge has weight −2, `dist[4]=1` is the **total weight from the root**, not necessarily a distance in the metric sense. Furthermore, if **walks** are allowed to traverse a negative-weight undirected edge back and forth repeatedly, the total cost can decrease without bound. Therefore **do not equate** the unique-simple-path sum with the shortest-walk problem allowing repeated edges in an undirected graph with negative weights.

If your problem requires physical distance, travel time, or nonnegative distance, validate `weight≥0` and follow the appropriate domain semantics. The sample code below **allows negative weights** to make the distinction between depth and total weight clear.

## 4. Building a Rooted Tree from an Edge List

A tree is usually given by n−1 undirected edges, without pre-existing parent/child directions. Traverse starting from r to orient the edges:

```text
parent[r] = -1
depth[r] = 0
dist[r] = 0

When moving from u to an unvisited neighbor v:
    parent[v] = u
    depth[v] = depth[u] + 1
    dist[v] = dist[u] + weight(u,v)
```

**You must avoid going back to the parent.** The undirected adjacency list of u contains the edge back to `parent[u]`. If you use recursive DFS without skipping the parent or tracking visited vertices, the function will loop u→parent→u indefinitely.

In addition to checking the parent vertex, maintain a `seen[]` array to detect inputs that are **not a tree**. If you encounter an already visited neighbor that is not the parent, the graph contains a cycle or parallel edge. For a simple tree, this must never happen.

### 4.1. Is Checking Only `n−1` Edges Enough?

**No.** A graph with n vertices and n−1 edges that is **disconnected** can still contain a cycle in another component.

For example, n=4 with three edges:

```text
0--1, 1--2, 2--0
vertex 3 isolated
```

The edge count equals n−1=3, yet the graph contains a triangle and is disconnected. Therefore you must check **connectivity and acyclicity**, or combine the edge-count condition with either property that implies the other:

- n−1 edges + connected ⇒ tree.
- n−1 edges + acyclic ⇒ tree.

The code checks for **exactly n−1 edges** as a fast guard, detects cycles during traversal, and verifies that all n vertices are reached. Never assume every input with n−1 edges is a tree.

### 4.2. Duplicate Edges and Self-Loops

- A **self-loop** `u--u` does not belong to a simple undirected tree and is rejected.
- **Duplicate edges** between the same two vertices are also invalid for a simple tree. With n−1 edges, parallel edges generally create a 2-edge cycle and/or leave another vertex disconnected.
- Do not silently **merge** duplicate edges and continue computing without stating so, because that alters the input. The sample program rejects them via cycle detection or edge-count checks.
- Vertex indices outside `[0,n−1]` are invalid data; do not index arrays hoping Java will handle it for you.

## 5. Two-Pass Order-Based Computation

In practice, all three arrays can be computed with **one downward DFS pass** to produce a parent-before-child order and **one reverse pass** to accumulate sizes.

**Pass 1 — outward from the root:**

- Visit each vertex exactly once.
- Record `parent[v]`, `depth[v]`, and `dist[v]` when v is first discovered.
- Record vertices into an `order` array in traversal order so that **every parent always appears before its children**.

**Pass 2 — back to front:**

- Initialize `size[v]=1` for all v.
- Iterate `order` **from end to start**, skipping the root.
- For each u, add `size[u]` to `size[parent[u]]`.

Pseudocode:

```text
BUILD_ROOTED_TREE(root):
    DFS/BFS from root
    parent[root] = -1
    depth[root] = 0
    dist[root] = 0

    Whenever child v of u is discovered:
        parent[v] = u
        depth[v] = depth[u] + 1
        dist[v] = dist[u] + w(u,v)

    order = visited vertices, parent before child

    for v = 0..n-1:
        size[v] = 1

    for index = n-1 down to 1:
        u = order[index]
        size[parent[u]] += size[u]

    return parent, depth, dist, size
```

**Why is recursion unnecessary for computing `size`?** Because the ordering already guarantees parents precede children, traversing in reverse guarantees **every child and descendant is processed before its parent**. Adding once per parent–child edge suffices.

### 5.1. Can BFS Replace DFS?

**Yes** for computing `parent`, `depth`, `dist`, and `size`. A BFS starting at the root also satisfies the property that parents enter `order` before children, so the reverse pass still accumulates sizes accurately.

However, **you must not directly use BFS order to claim that a subtree's vertices are contiguous**. For instance, in a tree with two large branches, BFS interleaves vertices at the same level from different branches. The contiguous-subtree property in the next section requires genuine **DFS preorder**.

### 5.2. Why Use Iterative DFS for Very Deep Trees?

A path (chain) tree with n vertices, such as 0–1–2–...–(n−1), has depth n−1 when rooted at 0. Recursive Java DFS can exceed the stack limit and throw `StackOverflowError` on large inputs.

Iterative DFS uses `ArrayDeque<Integer>` as a stack; the traversal state lives on the heap, which is typically easier to manage and avoids tying depth n to the **Java call stack**. The code uses iterative DFS to handle long path trees more reliably.

## 6. DFS Preorder and Contiguous Subtree Intervals

A major benefit of using DFS is that every **rooted subtree** occupies **a contiguous segment** in **DFS preorder**.

Let:

- `preorder[]`: vertices in the order they are recorded when DFS begins processing them.
- `pos[v]`: the 0-based index of v in `preorder`.
- `size[v]`: the number of vertices in the subtree of v.

Because DFS completely explores each child branch before moving to the next sibling, the vertices in v's subtree are:

```text
preorder[pos[v] .. pos[v] + size[v] - 1]
```

Expressed as index bounds, this is a **half-open interval**:

```text
[pos[v], pos[v] + size[v])
```

For example, with root 0, if neighbors are sorted by increasing index and DFS visits them in that order:

```text
preorder = [0,1,3,4,2,5,6]
pos     = [0,1,4,2,3,5,6]
            in vertex order v=0..6
```

We have:

```text
Subtree(1):
pos[1]=1, size[1]=3
preorder[1..3] = [1,3,4]

Subtree(2):
pos[2]=4, size[2]=3
preorder[4..6] = [2,5,6]

Subtree(5):
pos[5]=5, size[5]=2
preorder[5..6] = [5,6]
```

### 6.1. Why Does a Subtree Form a Contiguous Segment?

In DFS, once the algorithm begins processing v, it **exhausts all branches of v before returning to v's parent** to visit v's siblings. Therefore no vertex outside v's subtree can appear between vertices of v's subtree in preorder.

The subtree has exactly `size[v]` vertices. The first element of the segment is v at `pos[v]`; thus the entire subtree lies in the segment of length `size[v]`.

**This is a traversal-order-dependent invariant**, not a property of an arbitrary vertex permutation. Switching to BFS or sorting vertices arbitrarily breaks contiguity.

### 6.2. O(1) Ancestor Queries After Preprocessing

Vertex u is an **ancestor of v, including the case u=v**, if and only if:

```text
pos[u] <= pos[v] < pos[u] + size[u]
```

This is an O(1) check once `preorder,pos,size` have been computed.

Example with root 0:

```text
ancestor(1,4) = true  because pos[4]=3 is in [1,4)
ancestor(1,6) = false because pos[6]=6 is not in [1,4)
```

**Note:** This formula is only valid when `pos` is produced by **standard DFS preorder**. If `order` comes from BFS, using `pos+size` for ancestor checks can be wrong.

### 6.3. Connection to Euler Tour and Fenwick/Segment Trees

If each vertex v carries a value `value[v]`, construct the array:

```text
flat[pos[v]] = value[v]
```

Then the sum of values in v's subtree is the range sum:

```text
sum(flat[pos[v] .. pos[v]+size[v]-1])
```

Consequently, you can use **prefix sums** for static data, or a **Fenwick tree (BIT)** or **segment tree** if vertex values change and many subtree queries are needed.

For example, if `value[v]=1` for all vertices, the range sum equals `size[v]`. If values differ, preorder flattening still converts tree queries into array range queries.

**Do not confuse this with an Euler tour that records both entry and exit events.** Here each vertex is recorded **once in preorder**, so `preorder.length=n` and the subtree interval uses `size[v]`.

## 7. Example: Rerooting Changes All Arrays

Consider the same weighted tree from Section 3, now choosing **1** as the new root.

From the new perspective:

```text
                1
              / | \
             0  3  4
              \
               2
                \
                 5
                  \
                   6
```

Arrays in vertex order 0..6:

```text
parent       = [1,-1,0,1,1,2,5]
depth        = [1,0,2,1,1,3,4]
distance     = [3,0,8,4,-2,8,15]
subtreeSize  = [4,7,3,1,1,2,1]
preorder     = [1,0,2,5,6,3,4]
```

Checks:

- From root 1 to 4 via edge 1–4 of weight −2, `dist[4]=−2`.
- From 1 to 6 via 1–0–2–5–6, total weight `3+5+0+7=15`, edge count 4.
- The new root 1 has `size[1]=7`, because the root's subtree always contains the entire tree.
- The subtree of 0 under root 1 is `{0,2,5,6}`, size 4, no longer containing 1,3,4.
- The subtree of 2 remains `{2,5,6}`, size 3.

**Rerooting does not change the total weight on the simple path between any fixed pair of vertices.** For instance, the path 3→4 via 3–1–4 has sum `4+(−2)=2` under every root. Only `dist` values measured from the **chosen root** to the vertices change.

### 7.1. Rerooting Cannot Simply Change `parent[root]`

When changing the root from 0 to 1, you must recompute `parent`, `depth`, `dist`, and `size` for the new structure, or use a proven **reroot DP** formula. Only setting `parent[1]=−1` while keeping the old `size` array will break subtree and ancestor queries.

### 7.2. Subtree Sizes on Both Sides of an Edge

For the current root r, consider a parent–child edge `(u,v)` where u is the parent of v. Cutting this edge splits the tree into two components:

- The side containing v has exactly `size[v]` vertices.
- The side containing u has exactly `n−size[v]` vertices.

This is a powerful property used when counting pairs, analyzing edge deletions, and updating total distances during rerooting.

Example with root 0, edge 0–1:

```text
size[1] = 3
n-size[1] = 7-3 = 4

Remove edge 0--1:
Side 1: {1,3,4}
Side 0: {0,2,5,6}
```

The number of unordered vertex pairs separated by that edge is:

```text
size[1] * (n-size[1]) = 3 * 4 = 12
```

In Java, if n is large, multiplying two `int` values can overflow `int` even though each size fits in `int`; cast to `long` **before multiplying**:

```java
long separatedPairs =
        (long) size[child] * (n - size[child]);
```

## 8. A Useful Extension: Total Distance to All Vertices Under Rerooting

This is a direct application of `subtreeSize`.

Suppose we need to compute:

```text
S[r] = SUM(distance_simple_path(r, v))
       over all vertices v of the tree
```

Once `S[u]` is known at parent u, moving the root from u to child v across an edge of weight w brings every vertex in v's subtree **closer to v than to u by w**, and pushes every vertex outside v's subtree **farther from v than from u by w**.

There are `size[v]` vertices on v's side and `n−size[v]` vertices on u's side. Hence:

```text
S[v] = S[u]
     - size[v] * w
     + (n-size[v]) * w

     = S[u] + (n - 2*size[v]) * w
```

This is the classic **rerooting** formula for the sum of distances in a weighted tree, where “distance” means the **simple-path weight sum**, even when weights are negative.

**Arithmetic condition:** For large n and large w, the product `(n−2*size[v])*w` can overflow `long`. Use `Math.multiplyExact`/`Math.addExact` or `BigInteger` when needed. Never let integer overflow corrupt the result.

### Unweighted Example

For the path 0–1–2–3 with all edge weights 1:

```text
S[0] = 0+1+2+3 = 6
size[1] = 3, n = 4

S[1] = 6 + (4-2*3)*1 = 4
```

Direct check from 1: `1+0+1+2=4`.

**Do not confuse rerooting with changing the root without recomputing quantities.** The formula is proved for the **sum of distances to all vertices**; you cannot blindly infer a formula of the same form for another optimization problem without checking how each quantity changes across an edge.

## 9. Proof of Correctness

### 9.1. Correctness of `parent`, `depth`, and `dist`

**Invariant:** When discovering a vertex v for the first time from an already discovered/processed vertex u in the tree, we set `parent[v]=u` and populate `depth` and `dist` via the parent→child formulas.

Base case: the root has `parent=−1`, `depth=0`, and `dist=0` by definition.

Inductive step: Because the graph is a **tree**, there is a unique simple path from r to v. If v is first encountered via edge `u--v`, that unique path consists of the path from r to u followed by edge `u--v`. Therefore:

```text
depth[v] = depth[u] + 1
dist[v]  = dist[u] + weight(u,v)
```

If the values at u are correct, the new values at v are also correct. Each vertex is discovered exactly once, so there are no alternative candidate paths causing ambiguity.

### 9.2. Correctness of Subtree Sizes

For a leaf v, there are no children, so `size[v]=1` is exact.

Assume the subtree sizes of all direct children c of u have been computed correctly. Since the children's subtrees are disjoint and together with u form the entire subtree of u:

```text
size[u] = 1 + SUM(size[c])
```

The reverse traversal guarantees each c is processed **before u**, so when accumulating `size[u]`, all children's contributions are already complete. Induction from leaves up to the root shows all sizes are correct.

### 9.3. Correctness of DFS Preorder Intervals

DFS processes u first and **completes all child branches of u** before moving to any vertex outside u's subtree. Hence the vertices in u's subtree appear contiguously. Because there are exactly `size[u]` vertices and u appears at `pos[u]`, the interval is `[pos[u],pos[u]+size[u])`.

When u is an ancestor of v, v lies in that interval. When u is not an ancestor of v, v lies in another branch and falls outside that interval. The position-comparison condition is therefore correct.

### 9.4. Detecting Non-Tree Inputs

The code checks for n−1 edges (for n≥1), no self-loops, and valid vertex indices, then runs DFS from the root. If it encounters an already discovered neighbor that is not `parent`, the input has a cycle or parallel edge, failing the simple-tree requirement. If fewer than n vertices are visited, the graph is disconnected, also failing the tree requirement.

When all checks pass, we have n vertices, n−1 edges, all n vertices reached, and no cycles, so the input is a tree and all formulas above apply accurately.

### 9.5. Termination

Each vertex is pushed onto the stack at most once because `seen[v]` is set immediately upon discovery. The stack holds at most n pending vertices, and each edge is inspected in finite adjacency lists. The reverse pass is a loop of n−1 steps. Hence the algorithm terminates.

## 10. Complexity

Let n be the number of vertices and m the number of edges. For a tree with n≥1, `m=n−1`.

- Building the bidirectional adjacency list: O(n+m) time, O(n+m) space.
- DFS/BFS visiting all vertices and traversing each undirected edge twice: O(n+m).
- Reverse traversal of `order` to compute `size`: O(n).
- Computing `pos[v]` during DFS: O(n).
- Querying `depth[v]`, `dist[v]`, `size[v]`, `parent[v]`, and checking ancestry via `pos,size`: **O(1)**.
- Returning **the list of all vertices in v's subtree** from the preorder segment takes O(size[v]) because it must copy/read `size[v]` vertices.

**Without sorting adjacency lists:** On a tree, the entire preprocessing takes **O(n)** time and **O(n)** space.

**In the Java code below**, each adjacency list is **sorted by increasing neighbor index** so that preorder/stdout is deterministic. Sorting costs:

```text
O(SUM_v degree(v) * log(degree(v)+1))
    <= O(n log n)
```

Thus total preprocessing time in the program has upper bound **O(n log n)**, while the core traversal + size computation remains **O(n)**. Space is **O(n)** on a tree, covering adjacency lists, stack, parent, depth, distance, size, preorder, and position.

**Do not confuse depth with complexity:** A path tree has depth n−1, yet iterative DFS still visits exactly n vertices and n−1 edges, which is O(n) traversal time; the difference is that recursion can overflow the call stack whereas iterative DFS uses a data-structure stack.

## 11. Java 17+: Complete Program with Input Validation

The program uses an **undirected tree with `long` edge weights**. Each edge stores two endpoints and a weight:

```java
record Edge(int u, int v, long weight) {}
```

The output report contains the arrays:

```text
parent[v]      - parent in the rooted tree, -1 for root
depth[v]       - number of edges from root to v
distance[v]    - sum of weights along simple path root->v
subtreeSize[v] - number of vertices in subtree rooted at v
preorder[i]    - i-th vertex in DFS preorder
position[v]    - index where v appears in preorder
```

Two additional queries:

- `isAncestor(u,v)`: uses the preorder interval, including u=v.
- `subtreeVertices(u)`: copies the preorder slice containing all vertices of u's subtree in DFS order.

**Policy for n=0:** Mathematically, some texts define trees only for n≥1. To keep the API uniform over datasets, the code allows an **empty tree by API convention** when n=0, edges is empty, and `root=-1`; all output arrays are then empty. For n≥1, `root` must lie in `0..n−1`.

**Weight policy:** Negative, zero, and positive `long` weights are allowed; `distance` is the simple-path weight sum. Every cumulative addition uses `Math.addExact`; if a value cannot be represented in `long`, `ArithmeticException` is thrown rather than returning an overflowed result. For problems requiring metric distances, add the check `weight≥0` before constructing the tree.

**Ordering policy:** Sort adjacency lists by increasing destination vertex index, then push children onto the stack in **decreasing** order so that LIFO popping visits them in **increasing** index order. This ensures deterministic preorder output while keeping every subtree in a contiguous interval.

Save as **`TreeRootMetricsDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public class TreeRootMetricsDemo {
    record Edge(int u, int v, long weight) {}
    record Arc(int to, long weight) {}

    record TreeReport(
            int root,
            int[] parent,
            int[] depth,
            long[] distance,
            int[] subtreeSize,
            int[] preorder,
            int[] position) {

        private void checkVertex(int vertex) {
            if (vertex < 0 || vertex >= parent.length) {
                throw new IllegalArgumentException(
                        "vertex index out of range");
            }
        }

        // "Ancestor" includes the case u == v.
        boolean isAncestor(int u, int v) {
            checkVertex(u);
            checkVertex(v);
            return position[u] <= position[v]
                    && position[v] < position[u]
                                         + subtreeSize[u];
        }

        // Contiguous interval of the subtree in DFS preorder.
        int[] subtreeVertices(int vertex) {
            checkVertex(vertex);
            int from = position[vertex];
            return Arrays.copyOfRange(
                    preorder, from, from + subtreeSize[vertex]);
        }
    }

    static TreeReport analyze(
            int n, List<Edge> edges, int root) {
        if (n < 0) {
            throw new IllegalArgumentException(
                    "n must be nonnegative");
        }
        Objects.requireNonNull(
                edges, "edges must not be null");

        if (n == 0) {
            if (root != -1) {
                throw new IllegalArgumentException(
                        "empty tree must use root -1");
            }
            if (!edges.isEmpty()) {
                throw new IllegalArgumentException(
                        "empty tree has no edges");
            }
            return new TreeReport(
                    -1, new int[0], new int[0],
                    new long[0], new int[0],
                    new int[0], new int[0]);
        }

        if (root < 0 || root >= n) {
            throw new IllegalArgumentException(
                    "root out of range");
        }
        if (edges.size() != n - 1) {
            throw new IllegalArgumentException(
                    "tree must have n - 1 edges");
        }

        List<List<Arc>> adj = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            adj.add(new ArrayList<>());
        }

        for (Edge e : edges) {
            Objects.requireNonNull(
                    e, "edge must not be null");

            if (e.u() < 0 || e.u() >= n
                    || e.v() < 0 || e.v() >= n) {
                throw new IllegalArgumentException(
                        "vertex index out of range");
            }
            if (e.u() == e.v()) {
                throw new IllegalArgumentException(
                        "self-loop is not allowed");
            }

            adj.get(e.u()).add(
                    new Arc(e.v(), e.weight()));
            adj.get(e.v()).add(
                    new Arc(e.u(), e.weight()));
        }

        // Fix DFS order when there are multiple children.
        for (List<Arc> neighbors : adj) {
            neighbors.sort(
                    Comparator.comparingInt(Arc::to));
        }

        int[] parent = new int[n];
        Arrays.fill(parent, -1);
        int[] depth = new int[n];
        long[] distance = new long[n];
        int[] preorder = new int[n];
        int[] position = new int[n];
        boolean[] seen = new boolean[n];

        ArrayDeque<Integer> stack = new ArrayDeque<>();
        seen[root] = true;
        stack.push(root);

        int count = 0;

        while (!stack.isEmpty()) {
            int u = stack.pop();
            position[u] = count;
            preorder[count++] = u;

            List<Arc> neighbors = adj.get(u);

            // Reverse push: popping processes smaller-index
            // neighbors first.
            for (int i = neighbors.size() - 1; i >= 0; i--) {
                Arc a = neighbors.get(i);
                int v = a.to();

                if (v == parent[u]) {
                    continue; // edge back to parent
                }
                if (seen[v]) {
                    throw new IllegalArgumentException(
                            "cycle detected");
                }

                seen[v] = true;
                parent[v] = u;
                depth[v] = Math.addExact(depth[u], 1);
                distance[v] = Math.addExact(
                        distance[u], a.weight());
                stack.push(v);
            }
        }

        if (count != n) {
            throw new IllegalArgumentException(
                    "graph is disconnected");
        }

        int[] subtreeSize = new int[n];
        Arrays.fill(subtreeSize, 1);

        // Parent always precedes child in preorder.
        // Reverse pass aggregates full subtrees into parents.
        for (int i = n - 1; i > 0; i--) {
            int u = preorder[i];
            int p = parent[u];
            subtreeSize[p] = Math.addExact(
                    subtreeSize[p], subtreeSize[u]);
        }

        return new TreeReport(
                root, parent, depth, distance,
                subtreeSize, preorder, position);
    }

    static void show(
            String title, int n, List<Edge> edges, int root) {
        TreeReport r = analyze(n, edges, root);
        System.out.println(title
                + ": parent=" + Arrays.toString(r.parent())
                + ", depth=" + Arrays.toString(r.depth())
                + ", distance=" + Arrays.toString(r.distance())
                + ", subtree=" + Arrays.toString(r.subtreeSize())
                + ", preorder=" + Arrays.toString(r.preorder()));
    }

    public static void main(String[] args) {
        List<Edge> weighted = List.of(
                new Edge(0, 1, 3),
                new Edge(0, 2, 5),
                new Edge(1, 3, 4),
                new Edge(1, 4, -2),
                new Edge(2, 5, 0),
                new Edge(5, 6, 7));

        TreeReport root0 = analyze(7, weighted, 0);
        show("Root 0", 7, weighted, 0);
        System.out.println(
                "Root 0: subtree(1)=" + Arrays.toString(
                        root0.subtreeVertices(1))
                + ", subtree(2)=" + Arrays.toString(
                        root0.subtreeVertices(2)));
        System.out.println(
                "Root 0: ancestor(1,4)="
                        + root0.isAncestor(1, 4)
                + ", ancestor(1,6)="
                        + root0.isAncestor(1, 6));

        show("Root 1", 7, weighted, 1);

        show("Chain", 4, List.of(
                new Edge(0, 1, 2),
                new Edge(1, 2, 0),
                new Edge(2, 3, 9)), 0);

        show("Star root 2", 5, List.of(
                new Edge(2, 0, 1),
                new Edge(2, 1, 2),
                new Edge(2, 3, 3),
                new Edge(2, 4, 4)), 2);

        show("Single", 1, List.of(), 0);
        show("Empty", 0, List.of(), -1);

        try {
            analyze(4, List.of(
                    new Edge(0, 1, 1),
                    new Edge(1, 2, 1)), 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad count: " + ex.getMessage());
        }

        try {
            analyze(4, List.of(
                    new Edge(0, 1, 1),
                    new Edge(1, 2, 1),
                    new Edge(2, 0, 1)), 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Cycle: " + ex.getMessage());
        }

        try {
            analyze(2, List.of(
                    new Edge(0, 0, 1)), 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Self-loop: " + ex.getMessage());
        }

        try {
            analyze(2, List.of(
                    new Edge(0, 2, 1)), 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad endpoint: " + ex.getMessage());
        }

        try {
            analyze(2, List.of(
                    new Edge(0, 1, 1)), 2);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad root: " + ex.getMessage());
        }

        try {
            analyze(3, List.of(
                    new Edge(0, 1, Long.MAX_VALUE),
                    new Edge(1, 2, 1)), 0);
        } catch (ArithmeticException ex) {
            System.out.println(
                    "Overflow: " + ex.getMessage());
        }

        try {
            analyze(0, List.of(), 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad empty root: " + ex.getMessage());
        }

        try {
            analyze(3, List.of(
                    new Edge(0, 1, 1),
                    new Edge(0, 1, 2)), 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Duplicate edge: " + ex.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac TreeRootMetricsDemo.java
java TreeRootMetricsDemo
```

**Exact stdout:**

```text
Root 0: parent=[-1, 0, 0, 1, 1, 2, 5], depth=[0, 1, 1, 2, 2, 2, 3], distance=[0, 3, 5, 7, 1, 5, 12], subtree=[7, 3, 3, 1, 1, 2, 1], preorder=[0, 1, 3, 4, 2, 5, 6]
Root 0: subtree(1)=[1, 3, 4], subtree(2)=[2, 5, 6]
Root 0: ancestor(1,4)=true, ancestor(1,6)=false
Root 1: parent=[1, -1, 0, 1, 1, 2, 5], depth=[1, 0, 2, 1, 1, 3, 4], distance=[3, 0, 8, 4, -2, 8, 15], subtree=[4, 7, 3, 1, 1, 2, 1], preorder=[1, 0, 2, 5, 6, 3, 4]
Chain: parent=[-1, 0, 1, 2], depth=[0, 1, 2, 3], distance=[0, 2, 2, 11], subtree=[4, 3, 2, 1], preorder=[0, 1, 2, 3]
Star root 2: parent=[2, 2, -1, 2, 2], depth=[1, 1, 0, 1, 1], distance=[1, 2, 0, 3, 4], subtree=[1, 1, 5, 1, 1], preorder=[2, 0, 1, 3, 4]
Single: parent=[-1], depth=[0], distance=[0], subtree=[1], preorder=[0]
Empty: parent=[], depth=[], distance=[], subtree=[], preorder=[]
Bad count: tree must have n - 1 edges
Cycle: cycle detected
Self-loop: self-loop is not allowed
Bad endpoint: vertex index out of range
Bad root: root out of range
Overflow: long overflow
Bad empty root: empty tree must use root -1
Duplicate edge: cycle detected
```

### 11.1. Explanation of Test Results

**Root 0:** `parent`, `depth`, and `distance` match the table in Section 3. When DFS visits neighbors in ascending order, `preorder` is `[0,1,3,4,2,5,6]`, so `subtree(1)=[1,3,4]` and `subtree(2)=[2,5,6]` are contiguous segments.

**Root 1:** Changing the root reduces `subtreeSize[0]` from 7 to 4 and increases `subtreeSize[1]` from 3 to 7; `distance[4]` becomes −2 because direct edge 1–4 has negative weight. All arrays are still computed on the **same six original edges**.

**Chain:** Path 0–1–2–3 has depths increasing 0,1,2,3 and sizes decreasing 4,3,2,1. Edge 1–2 has weight 0 so `dist[1]=dist[2]=2` even though depth increases by 1.

**Star root 2:** Center 2 is the root with four direct children; every child has `depth=1` and `size=1`, while `size[2]=5`. Distances from the root are the individual edge weights.

**Single:** A single-vertex tree with root 0 has `size=1`, `depth=0`, and `distance=0`.

**Empty:** By API convention, n=0 uses `root=-1` and no edges; all arrays are empty. There are no valid vertex queries on an empty tree.

**Bad count:** n=4 with only two edges cannot be a connected four-vertex tree.

**Cycle:** n=4 with three edges forming a triangle among 0,1,2 and vertex 3 isolated. Even though the edge count equals n−1, it is still not a tree; DFS detects the cycle.

**Self-loop:** Edge 0–0 is rejected, because a simple undirected tree has no self-loops.

**Bad endpoint/root:** Checks for out-of-range vertex indices, preventing invalid array accesses.

**Overflow:** A path summing to `Long.MAX_VALUE+1` does not fit in `long`; `Math.addExact` throws `ArithmeticException` instead of overflowing to a negative number. When sums larger than `long` are needed, switch to `BigInteger` from the start of the design.

**Bad empty root:** Root 0 cannot be chosen when n=0; the code only permits `root=-1` for empty input.

**Duplicate edge:** Two copies of edge 0–1 are detected as a non-simple-tree structure rather than being counted as two separate child branches.

### 11.2. Why Sorting Neighbors Is Not Required for Numerical Results

Neighbor ordering only determines the **DFS preorder**, not parent–child relationships in a tree with a fixed root: because the **simple path from the root to each vertex is unique**, v's parent must still be the vertex immediately preceding v on that path.

Therefore, when changing adjacency ordering while keeping the tree and root unchanged:

- `parent`, `depth`, `distance`, and `subtreeSize` **do not change**;
- `preorder` and `position` may change;
- the property “every subtree is a preorder segment” still holds if DFS is implemented properly;
- the actual interval corresponding to a subtree may shift to a different position in `preorder`.

The code sorts neighbors so that **stdout and examples match deterministically**, not to make the mathematical formulas hold.

## 12. Edge Cases and Safety Requirements

### 12.1. Very Deep Path Trees

The depth of the deepest vertex can be n−1. Standard recursive DFS easily hits `StackOverflowError` for large n. Iterative DFS with `ArrayDeque` avoids deep Java call-stack usage proportional to n.

In a path tree of n=100,000, the maximum degree is 2 and DFS runs in O(n). In a star tree of n=100,000, the root has nearly n children; the explicit stack may hold O(n) pending vertices, which still stays within the O(n) memory bound.

### 12.2. Trees with Zero-Weight Edges

If an edge has w=0, `dist[child]=dist[parent]` while `depth[child]=depth[parent]+1`. Never use `dist[child]>dist[parent]` to identify children or use distance as a substitute for depth.

### 12.3. Trees with Negative-Weight Edges

Simple-path sums can be negative. If an application requires a “metric distance” or algorithms relying on distance monotonicity, you must validate nonnegative weights.

In particular, inferring “a deeper vertex is farther from the root” from `dist` is false when edges can be negative or zero; even with distinct positive weights, depth does not dictate total-weight order.

### 12.4. Integer Overflow

Depth does not exceed n−1 and subtree size does not exceed n; for any n that fits an allocatable Java `int`-indexed array, both values fit in `int`.

Conversely, path weight sums can exceed `int` or `long`. You must choose an appropriate type for `distance`. In the code, `Math.addExact` is used for `long` so numeric range errors are caught explicitly.

Counting pairs across an edge has the form `size*(n−size)`, so cast to `long` **before multiplying**, even though `size` is an `int`. For huge n or combinatorics problems, `BigInteger` may be required.

### 12.5. Disconnected Trees: Actually a Forest

A **forest** is an acyclic undirected graph that **may have multiple components**. A forest does not have a single root for all vertices unless dummy edges are added.

If a problem gives a forest, you must choose **one root per component** and run the algorithm on each component; each root then has `parent=-1`, `depth=0`, `distance=0`, and `size` equal to its component's size. Never traverse from a single root and assume unvisited vertices with default `depth=0` have been computed.

**The current program accepts only a single tree** (or an empty tree by convention) and does not automatically turn a forest into a tree. Rejecting inputs without n−1 edges is intentional.

### 12.6. Multiple Rerooting Queries

For a single rerooting query, re-running `analyze` takes O(n log n) in this sorted version, which is completely reasonable for moderate n.

If there are many rerooting queries and only **one specific quantity** is needed, you can apply a reroot DP formula, LCA with binary lifting, or tailored preprocessing to answer quickly. You must clearly identify the query type: there is no single O(1) formula that simultaneously returns `parent`, `depth`, `distance`, and `subtreeSize` for every vertex under every root without storing suitable information.

### 12.7. Do Not Confuse Preorder Position with Vertex Name

`position[v]` is an index into the `preorder` array; it is **not** the vertex ID and does **not** necessarily equal v. For example, with root 0:

```text
preorder = [0,1,3,4,2,5,6]
position[2] = 4
position[3] = 2
```

Querying a subtree using `preorder[v..v+size[v])` instead of `preorder[position[v]..position[v]+size[v])` fails whenever DFS order differs from vertex ID order.

## 13. Common Mistakes

1. **Counting depth from 1 when the problem specifies root depth 0.** Lock down the convention.
2. **Confusing depth with distance when edge weights are not 1.** Depth counts edges; distance sums weights.
3. **Giving a leaf `size=0`.** When size includes the vertex itself, a leaf must have `size=1`.
4. **Forgetting the `+1` in the size formula.** `size[v]=1+Σsize[child]`.
5. **Adding parent's size to child instead of child's size to parent.** Sizes propagate from leaves up to the root.
6. **Computing size in parent-before-child order without children's values.** Must use postorder or reverse parent-before-child order.
7. **Adding undirected edges to the adjacency list in only one direction.** You cannot traverse properly from an arbitrary root.
8. **Failing to skip the edge back to the parent in DFS.** Causes infinite loops or false cycle detection.
9. **Not marking `seen` when encountering a child.** Can push the same vertex multiple times on invalid input.
10. **Assuming n−1 edges guarantees a tree.** There could be a cycle in one component and an isolated vertex.
11. **Failing to check for self-loops.** Simple trees have no `u--u` edges.
12. **Not handling duplicate edges.** Can create multi-edge cycles or miscount size by treating two copies as two children.
13. **Calling any acyclic graph a tree.** If disconnected, it is a forest, not a single tree.
14. **Using BFS order to claim every subtree is contiguous.** Only standard DFS preorder guarantees a contiguous segment.
15. **Using `pos[v]=v` instead of the index in `preorder`.** Fails when DFS order does not match vertex numbering.
16. **Taking `size[v]` as the number of descendants excluding v without subtracting 1.** True descendant count excluding v is `size[v]−1`.
17. **Thinking subtree size is independent of the root.** Rerooting changes parent–child directions and sizes.
18. **Only changing `root` in the result without recomputing arrays.** `parent/depth/dist/size` become inconsistent.
19. **Believing a deeper vertex always has a larger `dist`.** Zero or negative edges are counterexamples.
20. **Treating simple-path sums with negative edges as a finite shortest-walk distance.** Traversing a negative edge back and forth in an undirected graph can lower the sum indefinitely if repetition is allowed.
21. **Using `int` to sum large weights.** Need `long` or `BigInteger` with overflow checks.
22. **Allowing `long` addition to overflow silently.** Use `Math.addExact` or prove bounds.
23. **Multiplying `size*(n−size)` in `int`.** Cast to `long` before multiplying.
24. **Computing the u↔v path as `dist[u]+dist[v]` while forgetting to subtract twice `dist[lca]`.** The shared path from the root is counted twice.
25. **Using the LCA formula without checking intermediate overflow.** May need `Math.addExact`/`BigInteger`.
26. **Recursing on a long path tree without accounting for the Java stack limit.** Use iterative DFS.
27. **Taking a child branch and assuming it contains all vertices below the same depth.** Subtrees are defined by ancestor relationships, not depth equality.
28. **Confusing the number of edges in a subtree with the number of vertices.** A subtree of `size[v]` vertices has `size[v]−1` edges.
29. **Thinking neighbor sorting affects sizes or distances in a tree with a fixed root.** It only affects DFS order.
30. **Not validating bounds of `root` and endpoints.** Causes out-of-bounds array accesses.
31. **Forgetting to handle the root specially in the reverse accumulation loop.** The root has no parent, so you cannot add `size[root]` to `parent[-1]`.
32. **Confusing an undirected algorithmic tree with a binary search tree.** Algorithmic trees here do not restrict vertices to at most two children or BST keys.
33. **Treating distance from the root as all-pairs distance.** Between u and v, you need the unique path or LCA.
34. **Using an Euler tour that records vertices multiple times while applying the once-per-vertex preorder size formula.** The two representations have different indices.
35. **Not deciding how to handle `n=0`.** The code uses `root=-1` by convention; many problems allow only `n≥1`.
36. **Returning report arrays directly and mutating them externally.** Arrays inside a Java record are mutable references; if an immutable API is required, use defensive copying.
37. **Not testing outputs on multiple tree shapes.** Must test paths, stars, single-vertex, rerooting, zero weights, negative weights, and invalid inputs.

## 14. Exercises with Answers

**Exercise 1.** In a tree rooted at r, define `depth[v]`, `distance[v]`, and `subtreeSize[v]`.

**Answer:** `depth` is the number of edges r→v; `distance` is the sum of edge weights along the simple path r→v; `subtreeSize` is the number of vertices in the subtree rooted at v, including v.

**Exercise 2.** For an unweighted tree where every edge has weight 1, what is the relationship between `depth` and `distance`?

**Answer:** `distance[v]=depth[v]` for all vertices v, because the number of edges equals the sum of unit weights 1.

**Exercise 3.** A tree rooted at 0 has edges 0–1, 0–2, 1–3, 1–4, 2–5, 5–6. What are the subtree sizes of vertices 1, 2, 5, and 0?

**Answer:** `size[1]=3`, `size[2]=3`, `size[5]=2`, and `size[0]=7`.

**Exercise 4.** In the weighted tree from Section 3, what are the depth and distance of vertex 4 under root 0?

**Answer:** `depth=2`, `distance=3+(−2)=1`. The two quantities differ.

**Exercise 5.** Under root 0, what are `depth[6]` and `distance[6]`?

**Answer:** `depth=3`; `distance=5+0+7=12`.

**Exercise 6.** If we reroot at 1, what is the subtree size of vertex 0?

**Answer:** The subtree of 0 consists of `{0,2,5,6}`, so `size[0]=4`.

**Exercise 7.** If we reroot at 1, what is the distance from the root to vertex 4?

**Answer:** **−2**, because the simple path 1→4 is the single edge of weight −2.

**Exercise 8.** Why must subtree sizes be accumulated from children to parent?

**Answer:** The subtree of a parent is the union of the parent itself and the subtrees of each child. Children's sizes must be known first to apply `1+Σsize[child]`.

**Exercise 9.** Can BFS replace DFS to compute `size`?

**Answer:** Yes. BFS still puts parents before children, so traversing BFS order in reverse can accumulate sizes. However, BFS order **does not necessarily** group each subtree into a contiguous segment.

**Exercise 10.** If `preorder=[0,1,3,4,2,5,6]`, `pos[2]=4`, and `size[2]=3`, which vertices belong to subtree 2?

**Answer:** The slice `preorder[4..6]=[2,5,6]`.

**Exercise 11.** With root 0, is vertex 1 an ancestor of vertex 6?

**Answer:** No. `pos[1]=1,size[1]=3`, so subtree 1's interval is `[1,4)`. `pos[6]=6` lies outside the interval.

**Exercise 12.** By the convention in this lesson, is a vertex an ancestor of itself?

**Answer:** **Yes**, because the `isAncestor` query uses the non-strict ancestor relation **including the vertex itself**. If strict ancestry (distinct from itself) is required, add `u!=v`.

**Exercise 13.** A tree has n vertices. What is the subtree size of the root?

**Answer:** **n**, because every vertex belongs to the root's subtree.

**Exercise 14.** A tree has n vertices, and we cut a parent u–child v edge. How many vertices are on each side?

**Answer:** `size[v]` and `n−size[v]`.

**Exercise 15.** With n=7 and `size[v]=3`, how many unordered pairs lie on opposite sides of that parent–child edge?

**Answer:** `3×(7−3)=12` pairs. In Java, cast to `long` before multiplying.

**Exercise 16.** A path tree 0–1–2–3 is rooted at 0; compute `depth` and `size`.

**Answer:** `depth=[0,1,2,3]`, `size=[4,3,2,1]`.

**Exercise 17.** A star tree has n=5, rooted at its center. What are `depth` and `size` of each leaf?

**Answer:** Every leaf has `depth=1` and `size=1`; the center has `depth=0` and `size=5`.

**Exercise 18.** There are n=4 vertices and three edges forming a triangle on 0,1,2, with vertex 3 isolated. Is this a tree?

**Answer:** No. Even though it has n−1 edges, the graph contains a cycle and is disconnected.

**Exercise 19.** For path 0–1–2–3 with weights `[2,0,9]`, what is the distance from root 0 to 3?

**Answer:** `2+0+9=11`, while `depth=3`.

**Exercise 20.** Why does the `distance` array need `long` when weights are large `int` values?

**Answer:** The sum of multiple weights can exceed `int`. However, `long` also has limits; use `Math.addExact`/`BigInteger` or prove an upper bound on the sum.

**Exercise 21.** If a tree has negative-weight edges, is `dist[root→v]` still a shortest-walk distance?

**Answer:** Not necessarily. It is the sum of the **unique simple path**. A walk could repeat a negative edge back and forth and decrease the cost without lower bound; do not interpret it as shortest walk if repeated edges are permitted.

**Exercise 22.** Give the reroot formula for the sum of distances to all vertices when moving the root from u to child v across an edge of weight w.

**Answer:** `S[v]=S[u]+(n−2*size[v])*w`, where `size[v]` is computed under the current root in which u is the parent of v. Use a numeric type wide enough for the multiplication and addition.

**Exercise 23.** On the unweighted path 0–1–2–3, `S[0]=6` and `size[1]=3`. What is `S[1]`?

**Answer:** `6+(4−2×3)×1=4`.

**Exercise 24.** Why must the DFS order used to flatten subtrees finish each branch completely before moving to a sibling?

**Answer:** Because only when every vertex's descendants appear contiguously can a subtree be represented by the interval `[pos[v],pos[v]+size[v])`. Level-order BFS can interleave other branches.

**Exercise 25.** For an empty tree n=0, what root does the code use and what does it return?

**Answer:** By the API convention, `root=−1` and the edge list is empty; it returns empty arrays. Many mathematical definitions accept only n≥1, so check problem requirements.

**Exercise 26.** If you need to query the sum of vertex values in any subtree and update individual vertex values many times, how do you do it?

**Answer:** Use preorder DFS to flatten `flat[pos[v]]=value[v]`. Subtree v corresponds to a contiguous segment; use a Fenwick tree or segment tree for fast point updates and range sums.

## 15. Quick Reference

| Question | Formula or Structure |
| --- | --- |
| Root | `parent[r]=−1, depth[r]=0, dist[r]=0` |
| Depth | `depth[v]=depth[parent[v]]+1` |
| Total weight from root | `dist[v]=dist[parent[v]]+w(parent[v],v)` |
| Subtree size | `size[v]=1+Σsize[child]` |
| Leaf | `size[leaf]=1` |
| Root's subtree size | `size[root]=n` |
| DFS subtree interval | `[pos[v],pos[v]+size[v])` in preorder |
| Ancestor check u→v | `pos[u]≤pos[v]<pos[u]+size[u]` |
| Removing parent–child edge | Two sides have `size[child]` and `n−size[child]` vertices |
| Pairs separated across edge | `size[child]×(n−size[child])` |
| Reroot total distance | `S[v]=S[u]+(n−2size[v])×w(u,v)` |
| Preprocessing without sorting | O(n) on a tree with adjacency lists |
| Preprocessing with neighbor sorting | O(n log n) upper bound, O(n) space |
| Very deep trees | Iterative DFS avoids Java call-stack overflow |
| Potentially large total weight | `long` + `Math.addExact` or `BigInteger` |

## Conclusion

The three quantities **subtree size, depth, and distance from root** all begin by choosing **a clear root** and orienting the undirected edges as parent–child. Traversing outward from the root sets:

```text
depth[root] = 0
distance[root] = 0

depth[child] = depth[parent] + 1
distance[child] = distance[parent] + weight
```

Traversing backward from leaves to parents sets:

```text
size[v] = 1 + SUM(size[child])
```

Ordering vertices in **DFS preorder** also turns every subtree into **a contiguous array segment**, enabling efficient ancestor checks, sum queries, and Fenwick/segment tree operations. These formulas hold because a tree has **a unique simple path between any two vertices** and the subtrees of direct children are disjoint.

Before applying them, verify that the graph is truly a tree, distinguish depth from total weight, state the **inclusive-vertex** size convention explicitly, recompute or use a proved reroot DP when changing roots, and guard against overflow when weights are large. This forms the foundational toolkit for mastering more advanced tree algorithms.
