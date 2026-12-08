# Rerooting to Compute Results for All Vertices (Rerooting DP on Trees)

**Rerooting (rerooting / rerooting dynamic programming)** is a **tree dynamic programming** technique for computing a quantity for **every vertex when each vertex is treated as the root**, without **re-running the entire algorithm from scratch for each root**.

Typical problem: given an undirected tree of n vertices with unit-length edges, compute for every vertex u:

**F(u) = ∑ dist(u,v)**, where v ranges over **all vertices**.

Running BFS/DFS from every u to compute distance sums costs **O(n²)** on a tree. Rerooting processes the entire tree once to gather subtree information, then **propagates the answer from the current root to each child**. For this problem, all n answers are computed in **O(n)** time.

The technique applies much more broadly than distance sums: **farthest distance from each vertex**, weighted distance sums, DP from both sides of an edge, optimizing over arbitrary branches, and **rerooting problems without simple subtraction** that require prefix/suffix merging across branches.

The core distinction to keep in mind:

- **Subtree DP:** computes contributions only from vertices below when one initial root is fixed.
- **Whole-tree answer:** each vertex is also affected by **vertices outside its subtree**.
- **Rerooting:** pushes outside contributions down into each branch so every vertex can be evaluated as the root without starting over.

## 1. Undirected Trees, Temporary Roots, and Subtrees

A **tree** is a **connected, acyclic** undirected graph. A tree with n≥1 vertices has exactly n−1 edges, and between any two vertices there is a **unique simple path**.

Although the input tree is usually **unrooted**, we can pick an arbitrary vertex as a **temporary root**, such as vertex 1, to define:

- **parent[u]:** parent of u under the temporary root.
- **children[u]:** direct children of u.
- **subtree(u):** u together with all descendants of u.
- **size[u]:** number of vertices in subtree(u).
- **depth[u]:** number of edges from the temporary root to u.

Example seven-vertex tree:

~~~text
           1
         /   \
        2     3
       / \     \
      4   5     6
                 \
                  7

Edges:
(1,2), (1,3), (2,4), (2,5), (3,6), (6,7)
~~~

When the temporary root is 1:

- subtree(2) = {2,4,5}, so **size[2]=3**.
- subtree(3) = {3,6,7}, so **size[3]=3**.
- subtree(6) = {6,7}, so **size[6]=2**.
- Leaves 4, 5, 7 have **size=1**.
- Root 1 has **size[1]=n=7**.

**The temporary root does not change distances between vertices.** It merely gives a parent–child orientation to organize two computational passes. The final value at each vertex must be the quantity for the **entire tree**, not just the subtree under root 1.

### Important Preconditions Before Applying

- The input must be a **tree**, or each component must be handled under an appropriate forest model.
- **Never apply tree formulas mechanically to cyclic graphs**: a single edge may not split the graph into two separate components as in a tree.
- If edges have weights, distance calculations must incorporate edge weights.
- If you only need the answer for **a single fixed root**, one DFS may already suffice; rerooting pays off when **all roots** are needed.

## 2. Recognizing Signs of a Rerooting Problem

Phrasings that commonly suggest rerooting DP:

- "For **each vertex u**, compute the sum of distances to **all other vertices**."
- "Choose a vertex to place a hub so that total distance to all houses is minimized."
- "For **each vertex**, find the farthest distance to any other vertex."
- "If the tree is re-rooted at u, what is the value of a certain tree metric?"
- "Each vertex needs results from **all incident directions**, not just from children of a fixed root."
- "Answer n queries, each asking about a **different root**, on the same static tree."

A quick checklist:

1. Fixing a root r, can you compute **subtree contributions**?
2. When moving the root from u to a neighbor v, can you **update the answer quickly** from known information?
3. If a simple addition/subtraction update does not exist, can you compute the information **outside subtree(v)**?
4. Can every edge be processed a constant number of times instead of re-traversing the whole tree for each root?

If the answers are yes, rerooting can often reduce an O(n²) problem down to O(n).

## 3. Two Passes Over the Tree: General Framework

Many rerooting algorithms structure cleanly into **two passes**.

**Pass 1 — Bottom-up (postorder):**

- Fix a root r.
- Compute each vertex's DP state from its children's DP states.
- Gather subtree(u) information: subtree size, downward distance sum, downward height, etc.
- After this pass, we typically know the answer for **root r**, but not yet for every vertex.

**Pass 2 — Top-down (preorder):**

- Along each parent u → child v edge, push information from u's side to v's side.
- Compute v's full answer from u's answer/state and the contribution of subtree(v).
- Propagate onward to v's children.

High-level pseudocode:

~~~text
root = any vertex
determine parent and order from root

for u in reversed order:
    down[u] = combine information from u's children

all[root] = whole-tree result at root

for u in forward order:
    for each child v of u:
        all[v] = reroot(all[u], down[v], data of edge u-v)

return all[u] for all u
~~~

Here **order** is any ordering where parents precede children (DFS preorder or BFS from the root both satisfy this). Traversing **reversed order** guarantees children are computed before parents; traversing **forward order** guarantees parents are computed before children. Recursion is not required: building `order` once and scanning forward and backward avoids stack overflow on very long path trees.

**Important:** Not every problem has a simple algebraic update like `all[v]=f(all[u],down[v])`. With more complex aggregations, Pass 2 may need the **best information from v's siblings**, or a structure that excludes one branch at a time. Later sections cover both patterns.

## 4. Foundational Problem: Sum of Distances from Every Vertex

Given an n-vertex tree where every edge has length 1, compute:

**answer[u] = ∑ dist(u,x)** over all vertices x.

Since `dist(u,u)=0`, including u itself does not change the sum.

### 4.1. Bottom-Up Pass: `size[u]` and `downSum[u]`

Fix temporary root r=1. Define:

- **size[u]** = number of vertices in subtree(u), including u.
- **downSum[u]** = sum of distances from u to all vertices in **subtree(u)**.

For a leaf u:

**size[u]=1**, **downSum[u]=0**.

For a vertex u with children v:

**size[u] = 1 + ∑ size[v]**.

**downSum[u] = ∑ (downSum[v] + size[v])**.

Why add `size[v]`? For every vertex x in subtree(v):

**dist(u,x) = 1 + dist(v,x)**.

Summing over **size[v]** vertices adds **size[v]** extra units to the total. Because child subtrees of u are disjoint and together with u partition subtree(u), the formula is exact.

On the example tree:

| Vertex u | size[u] | downSum[u] |
| ---: | ---: | ---: |
| 4 | 1 | 0 |
| 5 | 1 | 0 |
| 7 | 1 | 0 |
| 6 | 2 | 1 |
| 2 | 3 | 2 |
| 3 | 3 | 3 |
| 1 | 7 | 11 |

Verification:

- downSum[2] = (0+1) from branch 4 + (0+1) from branch 5 = **2**.
- downSum[6] = (0+1) from branch 7 = **1**.
- downSum[3] = downSum[6]+size[6] = 1+2 = **3**.
- downSum[1] = (2+3)+(3+3)=**11**.

Since subtree(root) contains all n vertices, we already have:

**answer[root] = downSum[root] = 11**.

However, **downSum[2]=2 is not answer[2]**: `downSum[2]` omits vertices 1, 3, 6, 7 **outside subtree(2)**. Pass 2 accounts for those outside vertices.

### 4.2. Top-Down Pass: Rerooting from u to Child v

Consider edge (u,v), where v is a child of u under the temporary root.

Removing this edge splits the tree into exactly two components:

- Component containing **v**: has **size[v]** vertices.
- Component containing **u**: has **n − size[v]** vertices.

When moving the origin from u to v:

- For each vertex x inside **subtree(v)**, the distance **decreases by 1**, because v is one edge closer to x than u is.
- For each vertex x **outside subtree(v)**, the distance **increases by 1**, because paths from v to x must pass through u.

Therefore:

**answer[v] = answer[u] − size[v] + (n−size[v])**,

yielding the well-known formula:

**answer[v] = answer[u] + n − 2×size[v]**.

This is not a trick to memorize: it follows directly from **partitioning the tree into the two sides of an edge**.

### 4.3. Tracing the Rerooting Pass

With n=7 and `answer[1]=11`:

| Move from parent to child | size[child] | Formula | Child answer |
| --- | ---: | --- | ---: |
| 1 → 2 | 3 | 11+7−2×3 | **12** |
| 1 → 3 | 3 | 11+7−2×3 | **12** |
| 2 → 4 | 1 | 12+7−2×1 | **17** |
| 2 → 5 | 1 | 12+7−2×1 | **17** |
| 3 → 6 | 2 | 12+7−2×2 | **15** |
| 6 → 7 | 1 | 15+7−2×1 | **20** |

Results in vertex order 1..7:

~~~text
answer = [11, 12, 12, 17, 17, 15, 20]
~~~

Direct check from vertex 2:

~~~text
To vertex:    1  2  3  4  5  6  7
Distance:     1  0  2  1  1  3  4
Sum:          1+0+2+1+1+3+4 = 12
~~~

Vertex 1 has the **smallest distance sum of 11** in this example, making it the best location if every vertex represents equal demand and the objective is to **minimize total distance**.

## 5. Proof of Correctness for Distance Sums

A complete proof relies on two pass invariants.

### Pass 1: Subtree Invariant

**Claim:** After processing u in bottom-up order, `size[u]` and `downSum[u]` equal the vertex count and distance sum from u to all vertices in `subtree(u)`, respectively.

- **Base case:** u is a leaf: subtree has only u; size=1, distance to itself is 0.
- **Induction:** assume the claim holds for every child v of u. The `subtree(v)` sets are disjoint; each distance from u to x∈subtree(v) equals `1+dist(v,x)`. Summing over branches and counting u itself yields the formulas in Section 4.1.

Thus Pass 1 is correct, and `answer[root]=downSum[root]` is the distance sum from the root to all vertices.

### Pass 2: Whole-Tree Invariant

**Claim:** When processing vertex u in parent-before-child order, `answer[u]` already equals the distance sum from u to all vertices in the entire tree.

- **Base case:** holds at the root from Pass 1.
- **Induction:** consider child v of u. Edge (u,v) splits the tree into two components of sizes `size[v]` and `n−size[v]`. Moving from u to v changes the total distance by exactly **−size[v]+(n−size[v])**. Since `answer[u]` is correct, the formula for `answer[v]` is also correct.
- Processing in parent-before-child order guarantees every vertex is computed from a parent whose answer is already finalized.

Thus after both passes, **`answer[u]` is correct for every vertex u**.

The proof relies strictly on **unique paths** and the property that **cutting one edge splits a tree into two components**. If a graph has cycles, we cannot simply claim every vertex on one side becomes closer by 1 when shifting the origin; the formula no longer holds.

## 6. Second Problem: Farthest Vertex from Each Vertex

Define:

**ecc[u] = max dist(u,x)** over all vertices x.

This quantity is called the **eccentricity** of a vertex in the graph. If asked "how many edges away is the farthest vertex from each vertex?", we need `ecc[u]` for every u.

For the example tree:

~~~text
Vertex:        1  2  3  4  5  6  7
ecc[u]:        3  4  3  5  5  4  5
~~~

We cannot simply write **`ecc[child] = ecc[parent]+n−2×size[child]`**: that formula is for **distance sums**, not maximum distances.

We need both the **farthest downward distance** and the **farthest distance going outside the subtree**.

### 6.1. `down[u]` — Farthest Distance Inside the Subtree

Define **`down[u]`** as the maximum number of edges from u to any vertex in `subtree(u)`. Selecting u itself is allowed, so `down[u]≥0`.

For a leaf: **`down[u]=0`**.

For u with children v:

**down[u] = max(0, max(1 + down[v]))**.

Each child branch gives a candidate `1+down[v]`. The base 0 represents staying at u.

### 6.2. `up[u]` — Farthest Distance Outside the Subtree

Define **`up[u]`** as the maximum distance from u to any vertex **not in `subtree(u)`**. When no vertices exist outside `subtree(u)` (true at the root), set **`up[root]=−1`** as a sentinel since all real distances are nonnegative.

Consider a child v of u. From v, to reach a vertex outside `subtree(v)`, the first step must go up to u. From there, three possibilities arise:

1. Stop at **u itself**: **1** edge from v.
2. Continue to a vertex **outside `subtree(u)`**: total **1 + up[u]**.
3. Enter the subtree of **a sibling w≠v**: total **1 + (1 + down[w])**, i.e., **2 + down[w]**.

Thus:

**up[v] = 1 + max(0, up[u], max_{w child of u, w≠v}(1 + down[w]))**.

If there are no siblings, the max over siblings is empty and omitted. The **0** ensures stopping at u itself is considered; `up[root]=−1` never produces a false candidate larger than 0.

Finally:

**ecc[u] = max(down[u], up[u])**.

Every vertex other than u lies either inside `subtree(u)` or outside it; these two values cover both groups.

### 6.3. Why Not Scan All Siblings Every Time?

If at each vertex u, for **each child v**, we loop over **all siblings of v** to find the tallest remaining branch, a high-degree vertex costs **O(deg(u)²)**. A star tree has a vertex of degree n−1, degrading that approach to **O(n²)**.

Two ways to optimize this:

- Track the **tallest and second-tallest branches**, handling ties properly. When processing child v, use the best branch **other than v**.
- More generally, build **prefix/suffix** aggregates over the list of branch contributions, giving the combined value of all branches **except v** in O(1).

The Java code below tracks the **top two values** because the combination operation here is max.

## 7. Handling Ties in the Tallest and Second-Tallest Branches

Suppose at vertex u, each child v contributes:

**branch[v] = 1 + down[v]**.

We scan the children and maintain:

- **best1:** largest branch value.
- **best2:** second-largest branch value across **two distinct child candidates**, which may equal `best1`.
- **bestChild:** child vertex that produced `best1`.

When computing `up[v]`:

- If v is `bestChild`, the best sibling contribution is **best2**.
- If v is not `bestChild`, use **best1**.

### Handling Ties Is Mandatory

Suppose u has two children a, b with:

~~~text
branch[a] = 5
branch[b] = 5
~~~

When excluding branch a, branch b still achieves **5**. If code tracks only **two distinct numeric values** (5 and something strictly smaller), or discards all branches equal to the max, it will compute `up[a]` incorrectly.

The two stored values must be the **two best branches by occurrence**, not two strictly distinct numbers. Update rule:

~~~text
if value > best1:
    best2 = best1
    best1 = value
    bestChild = v
else if value > best2:
    best2 = value
~~~

When `value == best1`, the second branch still sets `best2=best1`. If there is no sibling branch, `best2` keeps the sentinel **−1**; the `up[v]` formula still works cleanly thanks to the candidate 0 representing vertex u itself.

## 8. Java 17+: Computing Distance Sums and Farthest Distances for Every Vertex

The program below runs **two rerooting computations** on the same unweighted tree:

1. **Distance sums:** one pass for `size` and `downSum`, one pass applying `answer[child]=answer[parent]+n−2*size[child]`.
2. **Maximum distances:** one pass for `downHeight`, one pass for `up` using the top two branches; finally `ecc=max(downHeight,up)`.

To avoid `StackOverflowError` on very long path trees, the code **avoids recursive DFS**. It scans from the root to build a **parent-before-child** order, then walks that array backward for bottom-up evaluation. Input and printed vertex labels are **1..n**; internal Java arrays use **0..n−1** indexing.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class RerootingTreeDpDemo {

    record Result(int[] subtreeSizes, long[] distanceSums,
                  int[] eccentricities) {}

    // vertices: 1..n; every edge is {u,v}.
    static Result solve(int n, int[][] edges) {
        Objects.requireNonNull(edges, "edges");
        if (n <= 0 || edges.length != n - 1) {
            throw new IllegalArgumentException("Expected a nonempty tree");
        }

        List<List<Integer>> graph = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            graph.add(new ArrayList<>());
        }

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException("Invalid edge");
            }
            int u = edge[0] - 1;
            int v = edge[1] - 1;
            if (u < 0 || u >= n || v < 0 || v >= n || u == v) {
                throw new IllegalArgumentException("Invalid vertex");
            }
            graph.get(u).add(v);
            graph.get(v).add(u);
        }

        // Establish parent and an order with parent before child.
        int[] parent = new int[n];
        Arrays.fill(parent, -2);           // -2 = unvisited
        int[] order = new int[n];
        parent[0] = -1;                     // vertex 1 is a temporary root
        order[0] = 0;
        int visited = 1;

        for (int head = 0; head < visited; head++) {
            int u = order[head];
            for (int v : graph.get(u)) {
                if (v == parent[u]) {
                    continue;
                }
                if (parent[v] != -2) {
                    throw new IllegalArgumentException("Cycle or duplicate edge");
                }
                parent[v] = u;
                order[visited++] = v;
            }
        }

        if (visited != n) {
            throw new IllegalArgumentException("Disconnected graph");
        }

        int[] size = new int[n];
        long[] downSum = new long[n];
        int[] downHeight = new int[n];

        // Pass 1: children are processed before their parent.
        for (int k = n - 1; k >= 0; k--) {
            int u = order[k];
            size[u] = 1;
            for (int v : graph.get(u)) {
                if (parent[v] != u) {
                    continue;
                }
                size[u] += size[v];
                downSum[u] += downSum[v] + size[v];
                downHeight[u] = Math.max(
                        downHeight[u], 1 + downHeight[v]);
            }
        }

        long[] distanceSum = new long[n];
        distanceSum[0] = downSum[0];

        int[] up = new int[n];
        Arrays.fill(up, -1);                // no outside node for root

        // Pass 2: parent is processed before its children.
        for (int k = 0; k < n; k++) {
            int u = order[k];

            int best1 = -1;
            int best2 = -1;
            int bestChild = -1;
            for (int v : graph.get(u)) {
                if (parent[v] != u) {
                    continue;
                }
                int branch = 1 + downHeight[v];
                if (branch > best1) {
                    best2 = best1;
                    best1 = branch;
                    bestChild = v;
                } else if (branch > best2) {
                    best2 = branch;
                }
            }

            for (int v : graph.get(u)) {
                if (parent[v] != u) {
                    continue;
                }

                // Moving the root over an edge.
                distanceSum[v] = distanceSum[u]
                        + (long) n - 2L * size[v];

                // Best path via parent or another sibling subtree.
                int sibling = (v == bestChild) ? best2 : best1;
                up[v] = 1 + Math.max(
                        0, Math.max(up[u], sibling));
            }
        }

        int[] eccentricity = new int[n];
        for (int i = 0; i < n; i++) {
            eccentricity[i] = Math.max(downHeight[i], up[i]);
        }

        return new Result(size, distanceSum, eccentricity);
    }

    public static void main(String[] args) {
        int[][] edges = {
                {1, 2}, {1, 3}, {2, 4},
                {2, 5}, {3, 6}, {6, 7}
        };

        Result result = solve(7, edges);
        System.out.println("Subtree sizes (root=1): "
                + Arrays.toString(result.subtreeSizes()));
        System.out.println("Distance sums: "
                + Arrays.toString(result.distanceSums()));
        System.out.println("Eccentricities: "
                + Arrays.toString(result.eccentricities()));

        int minVertex = 0;
        for (int i = 1; i < 7; i++) {
            if (result.distanceSums()[i]
                    < result.distanceSums()[minVertex]) {
                minVertex = i;
            }
        }
        System.out.println("Min total distance: vertex "
                + (minVertex + 1)
                + " (" + result.distanceSums()[minVertex] + ")");

        int minEccentricity = Integer.MAX_VALUE;
        List<Integer> centers = new ArrayList<>();
        for (int i = 0; i < 7; i++) {
            int e = result.eccentricities()[i];
            if (e < minEccentricity) {
                minEccentricity = e;
                centers.clear();
            }
            if (e == minEccentricity) {
                centers.add(i + 1);
            }
        }
        System.out.println("Min eccentricity: "
                + minEccentricity + " at vertices " + centers);

        Result single = solve(1, new int[][] {});
        System.out.println("Single vertex: sums="
                + Arrays.toString(single.distanceSums())
                + ", eccentricities="
                + Arrays.toString(single.eccentricities()));
    }
}
~~~

Save as **RerootingTreeDpDemo.java**, compile, and run with **JDK 17 or later**:

~~~bash
javac RerootingTreeDpDemo.java
java RerootingTreeDpDemo
~~~

**Exact output:**

~~~text
Subtree sizes (root=1): [7, 3, 3, 1, 1, 2, 1]
Distance sums: [11, 12, 12, 17, 17, 15, 20]
Eccentricities: [3, 4, 3, 5, 5, 4, 5]
Min total distance: vertex 1 (11)
Min eccentricity: 3 at vertices [1, 3]
Single vertex: sums=[0], eccentricities=[0]
~~~

### Notable Design Points

- **`solve`** validates n≥1, exactly n−1 edges, and vertex indices in [1,n]. After building adjacency lists, scanning with the parent array detects duplicate edges/cycles and disconnected graphs rather than silently applying tree formulas to invalid data.
- **`order`** is constructed in-place as an array-backed queue; each vertex appears once and **every parent precedes its children**.
- Traversing **reverse `order`** computes `size`, `downSum`, and `downHeight` for each vertex after its children finish.
- Traversing **forward `order`** processes each parent u and pushes answers to child v without re-invoking `solve` per vertex.
- **`distanceSum`** uses **`long`**, because on a path tree the distance sum can reach **n(n−1)/2**, overflowing `int` for large n.
- **`downHeight`, `up`, and `eccentricity`** use `int` because edge-count distances in an n-vertex tree never exceed n−1, provided n fits in Java array limits.
- **`best1, best2`** track candidates from **two distinct child branches**; tied maximum heights are handled accurately.
- **`up[root]=−1`** indicates "no vertex outside `subtree(root)`". Other vertices include candidate 0 for the parent itself, preventing negative results.
- The two result arrays mean different things: **`distanceSums`** minimizes total distance (tree median/centroid style), whereas **`eccentricities`** minimizes farthest distance (tree center style); the optimal vertices can differ.

**Total cost:** building adjacency list O(n), building order O(n), postorder pass O(n), preorder pass O(n); overall **O(n) time and O(n) space** for an n-vertex tree. This improves on running BFS/DFS n times, which takes O(n²) on a tree.

## 9. Distance-Sum Formulas with Weighted Edges

Now suppose each edge (u,v) has length **length(u,v)** instead of always 1. Each vertex still has unit demand 1. Define:

**answer[u] = ∑ weightedDist(u,x)**.

Bottom-up pass:

**downSum[u] = ∑ (downSum[v] + size[v] × length(u,v))**.

When rerooting across the edge from u down to v:

- Every x in `subtree(v)` gets closer by **length(u,v)**.
- Every x outside gets farther by **length(u,v)**.

Hence:

**answer[v] = answer[u] + (n − 2×size[v]) × length(u,v)**.

**`size[v]`** still counts vertices only, independent of edge weights. Edge weights only scale how much distances increase or decrease.

### Weighted-Edge Example

~~~text
       1
      / \
    (2) (3)
    /     \
   2       3

length(1,2)=2; length(1,3)=3
~~~

With three vertices and equal demand:

- answer[1] = dist(1,2)+dist(1,3)=2+3=**5**.
- size[2]=size[3]=1.
- answer[2]=5+(3−2×1)×2=**7**; direct check: dist(2,1)=2, dist(2,3)=5 → 7.
- answer[3]=5+(3−2×1)×3=**8**; direct check: 3+5=8.

The formula holds when distance is the sum of weights along the unique path; when "length" carries its usual geometric meaning, assuming **nonnegative** edge weights preserves distance intuition.

### When Vertices Have Demand Weights

Suppose each vertex x has weight **demand[x]≥0** (e.g., population) and the objective is:

**cost[u] = ∑ demand[x] × dist(u,x)**.

Bottom-up pass stores:

**subDemand[u] = demand[u] + ∑ subDemand[v]**,

**subCost[u] = ∑ (subCost[v] + subDemand[v] × length(u,v))**.

Let **totalDemand = ∑ demand[x]**. The rerooting formula becomes:

**cost[v] = cost[u] + (totalDemand − 2×subDemand[v]) × length(u,v)**.

To see why, simply replace "each vertex contributes 1" with "each vertex contributes `demand[x]`" when tallying increases and decreases.

Using the three-vertex tree above with `demand=(1,2,4)`:

- cost[1] = 1×0 + 2×2 + 4×3 = **16**.
- totalDemand=7, subDemand[2]=2, subDemand[3]=4.
- cost[2] = 16+(7−2×2)×2=**22**.
- cost[3] = 16+(7−2×4)×3=**13**.

If every vertex is a candidate facility site, minimizing **demand-weighted distance sum** can pick a different vertex than minimizing unweighted distance sum. Use a sufficiently wide numeric type, since `demand × length` summed over many vertices can overflow `long` if input bounds are huge.

## 10. General Rerooting: Not Every Merge Operation Has Subtraction

The distance-sum formula is simple because rerooting splits contributions across the two sides and gives an exact difference. However, many problems use aggregation operations like **max**, **min**, **product**, or **multi-field DP records** without a clean inverse operation.

For example, when computing `ecc[u]`, knowing the **max over all branches** is not enough to determine the max after **excluding one branch** if that branch happens to be the largest. You need `best2` or prefix/suffix data.

### 10.1. Directed Edge-Message Thinking

For an undirected edge u—v, imagine two messages:

- **msg(u→v)**: state from **u's side** sent to v's side when edge u—v is cut.
- **msg(v→u)**: state from **v's side** sent to u's side.

Each message summarizes only the vertices in the component on the **sending side** after cutting the edge. To compute `msg(u→v)`, vertex u combines **messages from all neighbors except v**, adds u's own contribution, and lifts across edge (u,v) if edge traversal adjusts coordinates or weights.

This viewpoint fixes a classic rerooting bug: **never send v's own information back to v**. If `msg(u→v)` aggregates all neighbors of u without excluding v, `subtree(v)` feeds back into itself and gets **double-counted**.

### 10.2. Branch-Merging Monoid

Suppose there is a binary merge operation **⊕** on branch states satisfying:

- **Associativity:** (a⊕b)⊕c = a⊕(b⊕c).
- **Identity element e:** e⊕a = a⊕e = a.

This algebraic structure is known as a **monoid**. The operation **need not be commutative**; if neighbor order matters, keep that order consistent. Common examples:

- Sum of counts: ⊕ is addition, e=0.
- Max: ⊕ is max, e is a "no-contribution" identity, typically −∞ or a properly handled sentinel.
- Min: ⊕ is min, e=+∞.
- Multi-field tuple: combine fields according to appropriate rules while preserving associativity and base cases.

For a vertex u with neighbor branch contributions **a₀,a₁,...,a_{d−1}**, sending a message to neighbor i requires:

**a₀ ⊕ ... ⊕ a_{i−1} ⊕ a_{i+1} ⊕ ... ⊕ a_{d−1}**.

Rescanning all branches for **each i** takes O(d²) at that vertex. Prefix/suffix arrays exclude any single branch in O(1) after O(d) preprocessing.

## 11. Prefix/Suffix Aggregates to Exclude One Branch in O(1)

Given contribution array **a[0..d−1]** at vertex u:

Build prefix aggregates:

**prefix[0] = e**,

**prefix[i+1] = prefix[i] ⊕ a[i]**.

Build suffix aggregates:

**suffix[d] = e**,

**suffix[i] = a[i] ⊕ suffix[i+1]**.

To exclude branch i:

**without[i] = prefix[i] ⊕ suffix[i+1]**.

To form the message from u to neighbor i, combine `without[i]` with **u's own base state** and apply the **edge-lifting function** if states measured at u differ from states measured at the other endpoint.

Simple max example:

~~~text
Branch contributions at u:
a = [4, 7, 7, 2]

Exclude branch 0: max([7,7,2]) = 7
Exclude branch 1: max([4,7,2]) = 7
Exclude branch 2: max([4,7,2]) = 7
Exclude branch 3: max([4,7,7]) = 7
~~~

Two branches tie at max=7. Prefix/suffix still returns **7** after excluding **one** of those two branches, without mistakenly removing all branches equal to 7.

### Pseudocode for Rerooting Across All Neighbors

~~~text
# contribution(v -> u) is v's side information,
# already lifted to u's perspective.

for u in top-down order:
    neighbors = adjacency list of u
    a[i] = contribution(neighbors[i] -> u)

    prefix[0] = identity
    for i = 0..d-1:
        prefix[i+1] = merge(prefix[i], a[i])

    suffix[d] = identity
    for i = d-1..0:
        suffix[i] = merge(a[i], suffix[i+1])

    answer[u] = finish(merge(base(u), prefix[d]))

    for i = 0..d-1:
        allExceptI = merge(prefix[i], suffix[i+1])
        stateAtU = merge(base(u), allExceptI)
        message(u -> neighbors[i]) =
            liftAcrossEdge(stateAtU, edge(u, neighbors[i]))
~~~

**This pseudocode illustrates the message-combining step**, not a standalone Java program. A complete two-pass implementation must ensure messages from **children** are computed in the bottom-up pass and the message from the **parent** to u is passed down properly in the top-down pass. When building a general solver, do not assume all incoming messages already exist upfront.

If `merge` is non-commutative, preserve a consistent **ordering of contributions** when placing `base(u)`, computing `answer[u]`, and computing leave-one-out messages. Putting `base(u)` first in the pseudocode is one specific convention, not a universal contract for all problems.

### Cost

At each vertex of degree d:

- Building contribution array: O(d).
- Building prefix/suffix: O(d).
- Computing d leave-one-out values: O(d).
- Finalizing u's state: O(d) or better.

In a tree, the sum of all degrees is **2(n−1)**. Hence total work is **O(∑deg(u)) = O(n)** if `merge`, `lift`, and `finish` are O(1). Storage for adjacency lists, states, and temporary prefix/suffix arrays during processing is **O(n)**.

Do not claim O(n) for every rerooting algorithm without checking **`merge` cost**: if each state is a large set and merging copies everything, total complexity can be higher.

## 12. Multi-Field State Example: `(count, distanceSum)`

Rerooting can be viewed as **summarizing a tree component**. For each component observed from a vertex u, store the pair:

**State = (count, distanceSum)**,

where `count` is the number of vertices in the component and `distanceSum` is the sum of distances from u to all vertices in that component.

Two **disjoint** components measured from u merge via:

**merge((c₁,s₁), (c₂,s₂)) = (c₁+c₂, s₁+s₂)**.

The state of **vertex u itself** is **(1,0)**. If a message from v's side is expressed relative to v and edge (u,v) has length w, lifting that contribution to u gives:

**lift((c,s),w) = (c, s + c×w)**.

At u, combining **(1,0)** with all lifted contributions from u's neighbors produces:

- `count = n`;
- `distanceSum` = total distance from u to the entire tree.

This design has the benefit of reusing the general **all-directions combination** pattern. The `answer[v]=answer[u]+n−2*size[v]` formula is a **special algebraic shortcut** for distance sums with unit edge weights; when learning new rerooting problems, the message-passing template helps design harder recurrences.

### Distinguishing `base` and `identity`

- **base(u)=(1,0)**: represents vertex u itself.
- **identity=(0,0)**: represents an empty component, used for branch merging.
- Lifting across an edge of length w adds **c×w** only for c vertices; for c=0, `lift(identity,w)` remains `identity`.

Distinguishing the **merge identity** from the **vertex base contribution** is critical. Treating `(1,0)` as the identity would spuriously inject virtual vertices on every merge and corrupt `count`.

## 13. Similar Problems and Choosing the Right DP Style

| Target at each vertex u | Branch info needed | Suitable rerooting technique |
| --- | --- | --- |
| Sum of distances to all vertices | size, downSum, total at root | Root-shift formula with `n−2*size` |
| Edge-weighted distance sum | size, weighted downSum | Add `(n−2*size)×edgeLength` |
| Demand-weighted distance sum | subDemand, subCost, totalDemand | Add `(totalDemand−2*subDemand)×length` |
| Farthest distance to any vertex | downHeight, up, max branch excluding one child | Top two maxes or prefix/suffix |
| Combined contribution of branches excluding one child | Per-edge state | Leave-one-out prefix/suffix |
| Subtree DP needing whole-tree results per root | Subtree DP and outside-subtree info | Two passes propagating contributions |
| Queries using custom merge operations | State tailored to merge | Design merge/lift/base and prove correctness |

**Not every problem in this table shares the same formula.** Start by asking "if edge u—v is cut, what quantities summarize the two resulting sides?" and derive the recurrence for those quantities.

### Connection to Tree Diameter

For unweighted trees, an alternative way to find **`ecc[u]` for all u** is:

1. Start from an arbitrary vertex, run BFS to find one endpoint `a` of a diameter.
2. Run BFS from `a` to find the other diameter endpoint `b`; record `distA[u]`.
3. Run BFS from `b` to record `distB[u]`.
4. For an unweighted tree, **`ecc[u] = max(distA[u],distB[u])`**.

This is also O(n) and concise specifically for **farthest distance**. However, it relies on special properties of **tree diameter**; `down/up` rerooting is more general and extends naturally to states needing other metrics. Do not infer from the diameter-endpoints trick that every tree aggregation can be solved with two BFS runs.

## 14. Common Rerooting Traps

1. **Confusing `downSum[u]` with `answer[u]`.** `downSum` only covers `subtree(u)` under the fixed root, whereas `answer` covers the entire tree.
2. **Misidentifying the two sides of edge u—v.** When v is u's child, v's side has `size[v]` vertices and the other side has `n−size[v]`.
3. **Flipping the sign in the distance-sum transition.** Moving u→v brings `subtree(v)` closer and moves the outside farther, so it is **`+n−2*size[v]`**, not **`−n+2*size[v]`**.
4. **Using `size[u]` instead of `size[v]`.** The side that gets closer when rerooting across parent–child edge (u,v) is `subtree(v)`.
5. **Computing `size` wrong on deep trees.** Children must be processed before parents, i.e., postorder or reversed `order`.
6. **Re-running DFS per vertex despite having a rerooting formula.** For large n, this degrades to O(n²).
7. **Forgetting parent-side influence in `ecc[u]`.** Using only `downHeight` underestimates distances to vertices outside `subtree(u)`.
8. **Re-scanning all siblings for every child when taking max.** High-degree vertices can cause O(n²); use `best1/best2` or prefix/suffix.
9. **Failing when two branches tie for the max.** Removing one max branch while another tied max branch remains must still keep that max value.
10. **Including branch v inside `msg(u→v)`.** Sending v's data back to v causes double counting or self-dependency.
11. **Assuming every merge operator has subtraction.** Max/min lack simple inverses; exclude branches with proper structures.
12. **Using unbounded recursive DFS.** An n-vertex path tree has O(n) depth, risking `StackOverflowError` in Java.
13. **Using `int` for distance sums on long trees.** Values around n² can overflow `int`; use `long` or wider types as needed.
14. **Forgetting edge weights in one of the two passes.** With `length=w`, add `w×size[v]` bottom-up and `w×(n−2*size[v])` when rerooting.
15. **Confusing vertex demands with vertex counts.** If vertices have demands, use `subDemand` instead of `size`.
16. **Not validating that the input is a tree.** Graphs with cycles, duplicate edges, or multiple components do not obey the same formulas.
17. **Assuming `n=1` has no answer.** On a single-vertex tree, both distance sum and eccentricity are 0.
18. **Mixing edge-count distance with vertex-count distance.** This lesson uses **edge counts**; if a problem counts vertices along paths, adjust conventions.
19. **Assuming every merge operation is commutative.** Prefix/suffix only requires associativity; non-commutative merges must preserve order.
20. **Failing to separate `identity` from `base`.** The "empty" identity differs from a single vertex's own contribution in many DPs.
21. **Storing persistent prefix/suffix arrays globally without checking memory.** Keep memory O(n) overall or allocate per-vertex temporarily; avoid accidental quadratic structures.
22. **Confusing minimizing distance sum with minimizing maximum distance.** Those are distinct objectives; do not assume the same vertex optimizes both without proof.

## 15. Complexity Analysis and Special Cases

### One BFS/DFS Per Root

On an n-vertex tree with n−1 edges, one BFS/DFS takes **O(n)**. Repeating for n roots takes:

**n × O(n) = O(n²)**.

At n=100,000, this is usually infeasible.

### Two-Pass Rerooting

- Building adjacency list: O(n).
- Building `parent` and `order`: O(n).
- Bottom-up subtree DP pass: O(n).
- Top-down propagation pass: O(n).
- Total edge work across both directions: O(n).

Total time **O(n)** and space **O(n)** for adjacency lists, `order`, `parent`, and DP arrays. Recursion would add O(h) call stack where h is tree height; the Java version uses loops and the `order` array instead of recursion.

### Path Tree

~~~text
1 - 2 - 3 - 4 - 5
~~~

Distance totals:

~~~text
Vertex:        1  2  3  4  5
Dist sum:     10  7  6  7 10
Ecc:           4  3  2  3  4
~~~

The middle vertex has minimum distance sum 6 and minimum eccentricity 2. On a path tree of length n, the distance sum at an endpoint is `n(n−1)/2`, illustrating why `long` is needed.

### Star Tree

~~~text
    2
    |
3 - 1 - 4
    |
    5
~~~

- Vertex 1 has distance sum **4** and eccentricity **1**.
- Each leaf has distance sum **1+3×2=7** and eccentricity **2**.

Vertex 1 has high degree, making this an effective test case for catching O(deg²) sibling scans and bugs when branches have **equal height**.

### Single-Vertex Tree

For n=1, there are no edges. `size[1]=1`, `downSum[1]=answer[1]=downHeight[1]=ecc[1]=0`; `up[root]` stays at its sentinel. No rerooting transitions to children occur, and the result remains valid.

### Non-Static Trees

If the problem performs many **edge insertions/deletions** and queries answers after every update, O(n) rerooting from scratch per update can be too slow. You must evaluate dynamic tree structures like link-cut trees or another design suited to the operation and constraints. Never assume static rerooting supports O(1) edge updates.

## 16. Brute-Force Testing on Small Trees

Rerooting correctness can be verified automatically with a simple, slow baseline:

1. For each vertex u, run **BFS** on the unweighted tree.
2. From `dist[v]`, compute **`sumDist[u] = ∑dist[v]`**.
3. Compute **`ecc[u] = max dist[v]`**.
4. Compare the brute-force results against both rerooting arrays.

On small trees, **O(n²)** cost is completely acceptable as a **testing oracle**. In production on large trees, use only the O(n) rerooting solver.

Recommended test suite cases:

| Case | What to verify |
| --- | --- |
| n=1 | Sum and ecc are both 0; no edges read |
| 2-vertex tree | Both sums equal 1, ecc equals 1 |
| Even/odd length paths | Symmetric results; centers match |
| Star tree | Tied tallest branches; `best2` works |
| Skewed tree like 7-vertex example | `up` propagates across multiple levels |
| Small random trees | Rerooting matches per-root BFS |
| Duplicate edges, self-loops, out-of-range vertices | Reject invalid input instead of returning bogus values |
| Disconnected graph | Reject because it is not a single tree |
| Very large n, path tree | No stack overflow when using iterative order |
| Weighted lengths and demands | Match weighted path sums on small n |

For distance sums, there is also a useful global invariant:

**∑_u answer[u] = 2 × ∑_{unordered pairs {u,v}} dist(u,v)**.

Every unordered vertex pair contributes its distance **twice** across the sum of all roots—once when u is root, once when v is root. This invariant provides a sanity check, though it does **not replace** per-vertex verification.

## 17. Self-Check Questions and Exercises

**Question 1.** In the seven-vertex tree from Section 1, how many vertices are in `subtree(6)` and what is `downSum[6]`?  
**Answer:** `subtree(6)={6,7}`, so `size[6]=2` and `downSum[6]=1`.

**Question 2.** If `answer[1]=11`, n=7, and `size[3]=3`, what is `answer[3]`?  
**Answer:** `11+7−2×3=`**12**.

**Question 3.** Why do vertices in `subtree(v)` become closer by one edge when rerooting from u to v?  
**Answer:** The unique path from u to any x in `subtree(v)` passes through edge u—v before reaching x. Starting at v removes that edge.

**Question 4.** An n-vertex star tree has center c and n−1 leaves. What are the distance sums from the center and from a leaf?  
**Answer:** Center equals **n−1**. A leaf has distance 1 to the center plus 2 to each of the n−2 other leaves, giving **2n−3**.

**Question 5.** For n=5 on path 1—2—3—4—5, what is the distance sum at vertex 3?  
**Answer:** `2+1+0+1+2=`**6**.

**Question 6.** For `ecc[u]`, why is keeping only `downHeight[u]` insufficient?  
**Answer:** The farthest vertex may lie outside `subtree(u)`, reachable via the parent; `up[u]` is needed.

**Question 7.** If u has two children a, b both with `branch=5`, when computing `up[a]`, what is the best sibling branch?  
**Answer:** Still **5** from b; do not treat the max branch as gone.

**Question 8.** With edge u—v of length w and v as child of u, how does the distance-sum formula change?  
**Answer:** **`answer[v] = answer[u] + (n−2×size[v])×w`**.

**Question 9.** If each vertex x has `demand[x]`, what replaces `n` and `size[v]` in the rerooting formula?  
**Answer:** Replace `n` with **`totalDemand`**, and `size[v]` with **`subDemand[v]`**.

**Question 10.** With `merge=max`, why can't you compute the combined total and "subtract branch v's contribution" as in addition?  
**Answer:** Max has no inverse subtraction to recover the max of the remaining elements. You must track the second largest or use prefix/suffix aggregates.

**Question 11.** At a vertex with d neighbors, if you recompute each leave-one-out value by scanning the other d−1 branches, what is the cost?  
**Answer:** O(d²). Prefix/suffix handles all branches in O(d) when merge is O(1).

**Question 12.** Why does rerooting generally take two passes instead of just bottom-up from leaves to root?  
**Answer:** The bottom-up pass only captures subtree contributions. The top-down pass brings outside-subtree information to compute whole-tree results at every vertex.

**Question 13.** If a problem only asks for the distance sum from a single vertex, is rerooting necessary?  
**Answer:** No. One O(n) BFS/DFS from that vertex suffices on an unweighted tree.

**Question 14.** If a graph contains a cycle, can `size[v]` directly determine which side gets closer when rerooting?  
**Answer:** No. Removing an edge on a cycle does not split the graph into two components, so the `n−2*size` argument does not directly apply.

### Extension Exercises

1. Implement **edge-weighted distance sums** for all vertices, returning `long[]`, and verify against per-root DFS on small n.
2. Given `demand[x]` at each vertex, compute **demand-weighted cost** for every candidate site; find all optimal vertices.
3. Implement `ecc[u]` rerooting using **prefix/suffix max** instead of `best1/best2`, and compare against the tree-diameter endpoints method.
4. Build a **message-passing** framework with `State=(count,sumDistance)`, `merge/lift/base`, and verify each message covers only **one side of an edge**.
5. On a path tree of `n=100,000`, verify that the iterative-order implementation needs no deep recursion and distance sums use `long`.

## 18. Key Takeaways

**Rerooting DP** is not "pick a new root and rerun DFS n times." It is a technique for **reusing information** across adjacent roots:

- **Pick a temporary root**, establish `parent` and traversal order.
- **Bottom-up pass** computes states for each subtree.
- **Top-down pass** propagates whole-tree or outside-subtree information.
- Unweighted distance sums: **`answer[v] = answer[u] + n − 2×size[v]`**.
- Edge length w and vertex demands: **`cost[v] = cost[u] + (totalDemand−2×subDemand[v])×w`**.
- Farthest distance: **`ecc[u] = max(down[u],up[u])`**, making sure to **exclude the current child branch** when propagating `up`.
- For non-invertible merges, use **top two branches** or **prefix/suffix** to exclude one contribution in O(1).
- On static trees with O(1) merges, two passes compute answers for **all vertices in O(n) time and O(n) space**.

The most important mental model is that **every edge splits the tree into two sides**, and when shifting the root from one endpoint to the other, you must combine **contributions from both sides** without letting a branch's own information loop back into itself.
