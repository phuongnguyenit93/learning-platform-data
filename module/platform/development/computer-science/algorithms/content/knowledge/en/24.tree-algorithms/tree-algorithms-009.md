# Tree Center, Centroid, and Balancing Criteria

In **tree algorithms**, the phrase “middle vertex” can refer to very different objects. The **tree center** minimizes the farthest distance to any vertex; the **tree centroid** minimizes the size of the largest remaining component after removing one vertex; the **tree median** minimizes the **sum** of distances to all vertices. On some symmetric trees they coincide, but on unbalanced trees, **the center and centroid often differ**. Choosing the wrong criterion solves *a different problem* than the one actually asked.

This lesson belongs to the **Tree Algorithms** section of Computer Science Algorithms. We will define each objective function, find centers via **diameter** or **leaf peeling**, find centroids via **subtree sizes**, compute distance sums via **rerooting DP**, prove their properties, handle 1- and 2-vertex trees and weighted trees, analyze O(n) complexity, and verify with a **Java 17+** program producing deterministic output and checking **300 test trees** against an independent brute-force oracle.

## 1. What Is a Tree and What Are the Assumptions?

An **undirected tree** has n vertices, n−1 edges, and is **connected and acyclic**. Between any two vertices u,v there is **exactly one simple path**. For the main algorithms in this lesson:

- n is a **positive integer**, with vertex IDs `0..n−1`.
- Each **undirected** edge has length **1 unit** in the unweighted model.
- Each vertex counts as **one unit of mass/size** when balancing by vertex count.
- Distance `dist(u,v)` is the number of edges on the unique u–v path.
- Removing vertex v also removes all edges incident to v; the remainder may split into multiple **connected components**.
- The Java program **rejects n=0, missing edges, disconnected graphs, self-loops, and duplicate edges violating tree structure**; a single-vertex tree n=1 is completely valid.

Edges with **length weights** other than 1 change distances and can move the center, yet **do not automatically change the vertex-count centroid**. If each vertex carries its own **weight/demand**, the mass-balanced centroid definition changes accordingly. Those variants are covered separately later.

## 2. Tree Center — Minimizing the Farthest Distance

For a vertex v, define **eccentricity**:

`ecc(v) = max_{u∈V} dist(v,u)`

The **tree radius** is `R = min_{v∈V} ecc(v)`. The vertices achieving R are the **tree centers**.

The center answers questions such as:

- Where should **one service station** be placed so the farthest customer travels **the fewest steps**?
- Which **root** minimizes the height (maximum edge depth) of the rooted tree?
- If information broadcasts from a root, taking one time unit per edge in parallel along all branches, where should it start to finish earliest?

The center optimizes the **worst case** (the farthest node); it does not directly care how many vertices lie on branches close to the source.

**6-vertex path example:**

~~~text
0 -- 1 -- 2 -- 3 -- 4 -- 5
~~~

The values `ecc(v)` are `[5,4,3,3,4,5]`. The radius is **3**, so there are **two centers `[2,3]`**. The diameter has length **5 edges**. With 5 vertices instead of 6, the unique center is vertex 2, radius 2, diameter 4.

### Properties of the Center with Unweighted Edges

For a tree with **diameter D** (maximum distance between two vertices):

`radius = ceil(D/2)`

The number of vertex centers is **one or two**:

- D **even**: the center is the single middle vertex of a diameter.
- D **odd**: the centers are the two adjacent vertices straddling the middle of a diameter.

**One vertex:** D=0, center `[0]`, radius 0.

**Two vertices:** D=1, both vertices are centers, radius 1.

Note: the formulas above assume **every edge has length 1** and centers must be **vertices**. If a facility can be placed **in the middle of an edge**, or edges have varying lengths, the continuous center problem is interpreted differently.

## 3. Tree Centroid — Minimizing the Largest Remaining Branch After Removal

Removing vertex v from the tree splits the remainder into connected components, one toward each neighbor of v. Define:

`largest(v) = max{size(C): C is a component of T−v}`

For a single-vertex tree, removing the vertex leaves no components; by convention `largest(v)=0`.

A **tree centroid** is a vertex v that **minimizes `largest(v)`**. A stronger characterization, especially handy in code:

> v is a centroid **if and only if** every remaining component after removing v has **at most n/2 vertices**.

Since component sizes are integers, this can also be written `largest(v) ≤ floor(n/2)`. Thus the goal is not minimizing **depth**, but minimizing the **largest branch by vertex count**.

Centroids are ideal for:

- Choosing a split point so **each subproblem has at most half the vertices**.
- Building **centroid decomposition**: pick a centroid, remove it, and recurse on each remaining component.
- Balancing workload when each vertex represents a unit-cost task.
- Picking a “representative” that minimizes the largest side after splitting.

In any tree with n≥1 and equal vertex weights, there exist **one or two centroids**. If there are two, they are **adjacent**, and removing the edge between them splits the tree into two sides of **n/2 vertices** each. Two centroids can occur only when n is **even**.

### 6-Vertex Path Example

~~~text
0 -- 1 -- 2 -- 3 -- 4 -- 5
~~~

Remove 2: leaves `{0,1}` of size 2 and `{3,4,5}` of size 3, so `largest(2)=3`.

Remove 3: leaves `{0,1,2}` of size 3 and `{4,5}` of size 2, so `largest(3)=3`.

Remove 1: right side `{2,3,4,5}` has size 4, so `largest(1)=4`.

Hence **centroids are `[2,3]`**, matching the centers on this path. However, that does not mean the two concepts always coincide.

## 4. “Broom” Example: Center and Centroid Differ

Use a 10-vertex tree consisting of a 6-vertex path `0−1−2−3−4−5` and **four leaves attached to 0**: `6,7,8,9`:

~~~text
       6
       |
       0 -- 1 -- 2 -- 3 -- 4 -- 5
      /|\
     7 8 9

Edges:
(0,1),(1,2),(2,3),(3,4),(4,5),
(0,6),(0,7),(0,8),(0,9)
~~~

### Finding the Center by Farthest Distance

The path from any leaf `6,7,8,9` to vertex 5 has **6 edges**, so diameter `D=6`. The middle vertex on that path is **2**, hence:

~~~text
center = [2]
diameter = 6
radius = 3
~~~

From vertex 2, leaves attached to 0 are 3 edges away, and vertex 5 is also 3 edges away. From vertex 0, vertex 5 is 5 edges away, so 0 cannot be a distance center.

### Finding the Centroid by Remaining Vertex Counts

Remove **0**: the path branch `{1,2,3,4,5}` has 5 vertices, and the four leaves `{6},{7},{8},{9}` each have 1 vertex. The largest branch is **5**.

Remove **1**: the 0 side with four leaves has 5 vertices; `{2,3,4,5}` has 4 vertices. The largest branch is also **5**.

Remove **2**: the left side `{0,1,6,7,8,9}` has **6 vertices**, and the right side `{3,4,5}` has 3 vertices. Since 6>5, 2 is **not a centroid**.

Result:

~~~text
centroids = [0,1]
minimumLargestComponent = 5
~~~

**Contrast:** **center is `[2]`**, **centroids are `[0,1]`**. Vertex 2 balances endpoint **distance**, yet removing 2 leaves a branch with **6/10** of all vertices, failing to balance **size**.

### Total Distance Gives Yet Another Criterion

If we place a service at 0, the sum of distances to all vertices is:

`0+1+2+3+4+5+1+1+1+1 = 19`

At 1, the sum is also **19**. At 2, the sum is **21**.

Thus **tree medians are `[0,1]`** with minimum total distance **19**. On a tree where every vertex has equal demand and every edge has positive length, **the median set by total distance coincides with the vertex-mass centroid set**; that is a separate theorem and **does not** match the center minimizing maximum distance.

## 5. Three Optimization Criteria Often Confused

| Question to Solve | Objective at Vertex v | Name | Technique |
| --- | --- | --- | --- |
| How far is the farthest vertex from v? | `max_u dist(v,u)`, minimize | **Tree center / 1-center** | Diameter, BFS/DFS, leaf peeling |
| Remove v; how large is the largest remaining branch? | `max size(component of T−v)`, minimize | **Centroid** | Subtree-size DFS |
| What is the total distance from v to all vertices? | `Σ_u dist(v,u)`, minimize | **Median / 1-median** | Rerooting; matches centroid under unit demand |
| Pick root to minimize maximum height? | `max depth_root(u)`, minimize | **Tree center** | Diameter, leaf peeling |
| Pick root to minimize largest child subtree? | `max(size(child subtree))`, minimize | **Not always centroid** | Must account for parent-side component when rerooting |
| Divide-and-conquer so every part after removing root ≤n/2? | Upper bound on component size | **Centroid** | Centroid decomposition |

**Warning on “largest subtree”:** if you only examine downward branches in a tree with a fixed root, you will miss the **parent-side** component of the vertex under evaluation. To evaluate `largest(v)` properly when **removing v**, you must include **`n−subtreeSize[v]`**.

**No criterion is inherently “better” than another.** If the problem minimizes worst-case latency, center is right; if it splits into roughly equal halves, centroid is right; if it minimizes total service travel, median is right.

## 6. Finding Centers via Two (or Three) BFS Sweeps: Diameter

On an **unweighted** tree, use the diameter property:

1. Pick any vertex s (e.g., 0), run BFS to find a farthest vertex from s, called a.
2. Run BFS from a to find a vertex b farthest from a; `dist(a,b)` is the **diameter D**.
3. You can backtrack parents from b to a to extract a diameter path and pick its **one or two middle vertices** as centers.
4. Or run one more BFS from b to get `distA[v]` and `distB[v]`, and compute:

`ecc(v) = max(distA[v], distB[v])`

Then collect all v with minimum `ecc`. The two-array approach also yields **the eccentricity of every vertex**, useful for extra queries or per-vertex reporting.

### Why Does Picking Farthest Twice Find a Diameter?

In a tree, there is a unique simple path between every pair of vertices. Any vertex a farthest from s is an endpoint of **some diameter**; then a vertex b farthest from a is the opposite endpoint of a diameter. This is a special property of **trees**, not true for arbitrary graphs with cycles.

Given endpoints a and b of a diameter, every vertex v satisfies:

`ecc(v)=max(dist(v,a),dist(v,b))`

Because if some vertex x were farther from v than both diameter endpoints, projecting the paths onto the `a–b` diameter and extending into x's branch would construct a path strictly longer than D, contradicting diameter maximality. The two diameter endpoints suffice to determine every vertex's eccentricity.

Consequently, picking the middle of a diameter minimizes the larger of the two distances to its endpoints, achieving radius `ceil(D/2)` for unit-length edges.

### Pseudocode

~~~text
FUNCTION TREE_CENTERS_BY_DIAMETER(tree)
    a <- farthestVertex(BFS(tree, source=0))
    fromA <- BFS(tree, source=a)
    b <- farthestVertex(fromA)
    fromB <- BFS(tree, source=b)

    D <- fromA.distance[b]
    radius <- +infinity
    centers <- []

    FOR v IN 0..n-1:
        ecc <- max(fromA.distance[v], fromB.distance[v])
        IF ecc < radius:
            radius <- ecc
            centers <- [v]
        ELSE IF ecc == radius:
            APPEND v TO centers

    RETURN D, radius, centers
END FUNCTION
~~~

BFS on an n-vertex tree with n−1 edges takes **O(n)** per sweep, so three sweeps remain O(n) time and O(n) space. There is no need to run BFS from **every** vertex, which would take O(n²) on large trees.

### When Must You Not Use Two Edge-Count BFS Sweeps Directly?

- If the problem measures **distance by total edge length** (weighted edges), FIFO BFS no longer sums weights. Because a tree has a **unique path**, use DFS/tree traversal accumulating **nonnegative** weights along the path; Dijkstra is unnecessary for single-source distances on a known tree.
- If there are **negative weights**, distances are no longer a standard metric and diameter/center properties must be restated; this lesson's algorithms do not apply.
- If the graph is **not a tree**, two BFS sweeps are not guaranteed to find the diameter of a general graph.
- If centers are allowed **inside an edge**, the optimal point may not be a vertex; define the continuous search domain appropriately.

## 7. Finding Centers by Layer-by-Layer Leaf Peeling

There is a very intuitive way to find **unweighted tree centers**: repeatedly remove all current **leaves** simultaneously — vertices of degree 1 (for n=1, the single vertex is itself the center) — until **one or two vertices** remain.

The problem here is computing the center of an **undirected tree**, not merely finding leaves of a rooted tree.

~~~text
FUNCTION CENTERS_BY_LEAF_PEELING(tree)
    IF n <= 2:
        RETURN all vertices

    degree[v] <- number of neighbors of v
    queue <- all vertices with degree[v] <= 1
    remaining <- n

    WHILE remaining > 2:
        layerSize <- queue.size()
        REPEAT layerSize TIMES:
            u <- queue.popFront()
            mark u removed
            remaining <- remaining - 1

            FOR neighbor v of u:
                IF v is not removed:
                    degree[v] <- degree[v] - 1
                    IF degree[v] == 1:
                        queue.pushBack(v)

    RETURN vertices not removed
END FUNCTION
~~~

**Crucial:** remove **an entire layer of leaves simultaneously** each round. If you peel one leaf and immediately treat a newly exposed degree-1 neighbor as removable in **the same round** without tracking `layerSize`, you can peel too deep from one side and return the wrong center.

### Why Does Leaf Peeling Work?

Every longest path in a tree with at least two vertices starts and ends at **leaves**. Simultaneously removing all leaves shrinks the length of every remaining longest path by **two edges** per round while the tree is nontrivial, preserving the **middle** of the diameters. Thus the middle vertex (or vertices) of the original diameter stays at the center after every round.

When only one or two vertices remain, they are the centers. Time complexity is **O(n)** because each vertex enters the queue at most once and each edge updates degrees a constant number of times.

**Leaf-peeling centers and diameter-based centers must yield the exact same vertex set.** This makes a strong cross-check because the two algorithms are organized completely differently.

## 8. Finding Centroids Using Subtree Sizes

Choose **any root**, typically vertex 0. Traverse the tree to build `parent[v]` and a children-before-parent processing order. Define:

`subtreeSize[v] = 1 + Σ subtreeSize[child]`

over direct children in the tree rooted at 0.

When **removing v**, the remaining components are:

- Each direct child subtree c of v, with `subtreeSize[c]` vertices.
- If v is not the root, the **parent-side remainder**, with `n−subtreeSize[v]` vertices.

Therefore:

`largest(v)=max(n−subtreeSize[v], max_{child c} subtreeSize[c])`

For the root, `n−subtreeSize[root]=0`, so the formula still holds.

### Postorder / Reverse-Order Pseudocode

~~~text
parent[root] = NONE
order = traversal order from root

subtreeSize[v] = 1 for all v

FOR v IN reverse(order) EXCEPT root:
    subtreeSize[parent[v]] += subtreeSize[v]

FOR v IN all vertices:
    largest[v] = n - subtreeSize[v]
    FOR child c of v:
        largest[v] = max(largest[v], subtreeSize[c])

bestBalance = min(largest)
centroids = all v with largest[v] == bestBalance
~~~

One DFS/BFS builds `parent` and `order`, one reverse pass computes subtree sizes, and one edge pass computes `largest`: **O(n)** time and space.

### Why Does an n/2-Balanced Vertex Always Exist?

Start at any vertex v. If removing v leaves a component with **more than n/2 vertices**, step to the neighbor entering that large component. After moving from v to w, the **previous side** shrinks from v's perspective, while w's other branches lie inside the old branch and are strictly smaller than it. One can show the largest component size decreases strictly on each move. Since the tree is finite, you must stop at a vertex with no component `>n/2`, i.e., a centroid.

Another proof using `largest(v)`: if removing v leaves a component of size `>n/2`, that component is **uniquely** the only one that can exceed `n/2`. Stepping into that large component reduces the maximum side and never steps backward, since the side just left has `<n/2` vertices.

### Why Are There at Most Two Centroids?

If two distinct vertices u and v both satisfy the `≤n/2` condition for every component after removal, they must be **adjacent**, and edge `u–v` must split the tree into two sides of exactly `n/2` vertices each. If they were more than one edge apart, the components separated along their connecting path would impose incompatible bounds requiring each side to be `≤n/2`.

Hence the **vertex-count** centroid set has:

- One vertex in every tree with odd n.
- One or two vertices when n is even.
- When there are two, they are adjacent.

**Broom n=10 example:** `bestBalance=5`, with two centroids `[0,1]`. This demonstrates an exact half split.

## 9. Rerooting to Compute Distance Sums and Medians

Another criterion is:

`sumDist(v) = Σ_{u∈V} dist(v,u)`

A **tree median** minimizes `sumDist(v)`. Running BFS from each v separately takes O(n²). On a tree, we can compute sums for **all v in O(n)** via **rerooting DP**.

### Total Distance at the Initial Root

Pick root 0 and run one traversal to compute `depth[v]=dist(0,v)`. Then:

`sumDist(0) = Σ depth[v]`

### Rerooting Transition Across One Edge

Suppose c is a child of p under the initial root, and let `s=subtreeSize[c]`.

When moving the root from p to c:

- There are **s vertices** inside c's subtree: their distance **decreases by 1**.
- There are **n−s vertices** outside c's subtree: their distance **increases by 1**.

Therefore:

`sumDist(c) = sumDist(p) − s + (n−s) = sumDist(p) + n−2s`

In Java, store total distances in `long` because O(n²) sums can overflow `int` for large n.

### Pseudocode

~~~text
sumDist[root] = sum(depth[v] for every vertex v)

FOR each parent-before-child vertex c except root:
    p = parent[c]
    s = subtreeSize[c]
    sumDist[c] = sumDist[p] + n - 2*s

minimumSum = min(sumDist)
medians = all v with sumDist[v] == minimumSum
~~~

Iterating in parent-before-child order ensures `sumDist[p]` is ready when computing `sumDist[c]`. Each edge is processed once, totaling **O(n)**.

### Why Do Medians Match Centroids When Every Vertex Has Mass 1?

Along edge `p–c`, the sign of the difference is:

`sumDist(c)−sumDist(p)=n−2s`

If `s>n/2`, moving toward c **strictly decreases the total distance**, so p cannot be optimal. If `s<n/2`, moving toward c **increases** total distance. Only when `s=n/2` do both sides tie.

Thus a vertex minimizes total distance precisely when **no side has more than n/2 vertices** — the centroid condition. When two adjacent centroids exist, their total distances are equal.

Conclusion:

> **On a tree with demand 1 at every vertex, medians = vertex-count centroids.** The tree center can differ from both.

This still holds when **edge lengths are positive yet non-uniform**, provided demand remains 1 at every vertex. Crossing an edge of length `L>0` yields difference `L·(n−2s)`; the sign does not change. If **vertex weights differ**, replace n and s with **total mass** rather than raw vertex counts.

## 10. Comparison on Familiar Tree Shapes

| Shape | Center | Centroid | Median |
| --- | --- | --- | --- |
| 5-vertex path 0–1–2–3–4 | `[2]` | `[2]` | `[2]` |
| 6-vertex path 0–1–2–3–4–5 | `[2,3]` | `[2,3]` | `[2,3]` |
| 6-vertex star, hub joined to 5 leaves | `[0]` if 0 is hub | `[0]` | `[0]` |
| 1-vertex tree | `[0]` | `[0]` | `[0]` |
| 2-vertex tree | `[0,1]` | `[0,1]` | `[0,1]` |
| 10-vertex “broom”, 4 leaves at 0 | `[2]` | `[0,1]` | `[0,1]` |

Why is hub 0 the centroid of the 6-vertex star? Removing the hub leaves 5 single-vertex components, so `largest(0)=1`; removing a leaf leaves 5 connected vertices, so `largest(leaf)=5`. The hub is also the center because it is 1 edge from every leaf, whereas leaves are 2 edges from each other.

On path trees, middle vertices simultaneously minimize worst-case distance and split vertex count in half. Asymmetric branching breaks that coincidence.

## 11. Weighted Trees: Clarify What Is Being Balanced

### 11.1. Edge Weights as Lengths

If edge `(u,v)` has length `L>0`, distance is the **total length along the unique path**. In that case, the **distance center** can shift compared to the unweighted tree.

**Example:** four-vertex path:

~~~text
0 --(2)-- 1 --(7)-- 2 --(1)-- 3
~~~

The diameter by total length is **10**. Vertex eccentricities:

~~~text
ecc(0)=10
ecc(1)=8
ecc(2)=9
ecc(3)=10
~~~

If the center must be a **vertex**, the center is **1** with radius **8**. If the center may lie **inside an edge**, the optimal point sits on edge `1–2`, **3 length units** from 1, balancing both ends of the diameter with radius **5**.

The **vertex-count centroids** of this four-vertex path remain **`[1,2]`**, since removing 1 or 2 leaves two sides of two vertices; edge lengths do not change vertex counts.

The **unit-demand length medians** are also `[1,2]` with minimum total distance **17**. Crossing an edge of length L changes the rerooting formula to:

`sumDist(c) = sumDist(p) + L·(n−2·subtreeSize[c])`

Since `L>0` preserves sign, the median set still equals the vertex-count centroid set.

**If zero-length edges exist:** many vertices can tie in eccentricity or total distance; the theorem “at most 1 or 2 centers” may no longer hold. If negative lengths exist, metric properties above fail. The Java demo **solves only unweighted trees**.

### 11.2. Vertex Weights as Mass/Demand

Suppose each vertex u has mass `mass[u]>0`. Define:

`totalMass=Σ mass[u]`

After removing v, each remaining component's mass is the sum of `mass` of vertices in that component (excluding the removed `mass[v]`). To balance remaining mass, define `largestMass(v)` as the maximum component mass left after removing v.

Under the standard **weighted centroid** definition using half the **initial total mass** (including `mass[v]`), we seek v such that no component after removing v has mass **greater than `totalMass/2`**. This is also the condition minimizing **demand-weighted total distance**:

`weightedSum(v)=Σ_u mass[u]·dist(v,u)`

Rerooting across edge `p–c` of length `L>0`, letting `subtreeMass[c]` be total demand on c's side, gives:

`weightedSum(c)−weightedSum(p) = L·(totalMass−2·subtreeMass[c])`

**Subtle note:** with non-uniform vertex masses, “minimizing **`largestMass` after removing v**” need not coincide with “all components `≤ totalMass/2`” or with **weighted median**, because **v's own mass** is removed and can be huge. Read carefully whether the problem asks for **minimax remaining component size**, **minimax remaining component mass**, or **minimum demand-weighted service sum**.

Example: 3-vertex path `A–B–C` with masses `[100,1,1]`:

- Remove A: remaining `B–C` has mass **2**, so `largestMass(A)=2`.
- Remove B: A and C have masses **100** and **1**, so `largestMass(B)=100`.
- Remove C: `A–B` has mass **101**, so `largestMass(C)=101`.

Here A both minimizes `largestMass` after removal and is the weighted median, yet that coincidence **is not a general theorem for arbitrary weights**. When a problem defines weighted centroid via the **half-total inequality**, distinguish it from “minimizing the heaviest remaining piece” if that objective is used instead.

### 11.3. What If Edge Lengths or Demands Change Over Time?

On dynamic trees—when edges are added/removed or masses/lengths change—the target metrics must be re-evaluated. The simple O(n) algorithms in this lesson target **static trees** and do not automatically handle large-scale online updates. Frequent dynamic queries may require advanced dynamic data structures or targeted recomputation.

## 12. Centroid Decomposition: Divide and Conquer Using Centroids

Centroids are valuable because removing one leaves every component with at most `n/2` vertices. Repeating this recursively on each component yields:

~~~text
CENTROID_DECOMPOSITION(component):
    IF component is empty:
        RETURN

    c <- a centroid of component
    mark c as decomposition root of component

    FOR each connected component part after removing c:
        CENTROID_DECOMPOSITION(part)
        connect decomposition root(part) under c
~~~

Each recursive step halves subproblem sizes, so the **decomposition tree depth is O(log n)**. If each level scans all vertices in the component to find a centroid, total build time is typically **O(n log n)**, with O(n) auxiliary space beyond stack/metadata (depending on organization).

**Do not confuse centroid decomposition with “rooting the tree once at a centroid.”** Centroid decomposition **recomputes a new centroid for each component after removing previous centroids**, constructing a new hierarchy tree to support dynamic distance/marking queries. A single centroid gives only one split.

**Also do not substitute a center for a centroid to guarantee half-size parts.** On the broom tree, center 2 leaves a 6/10 branch, violating the `n/2` decomposition bound.

## 13. Java 17+: Solving All Three Criteria in O(n)

The standalone program implements:

- `Tree`: validates an undirected tree, requiring `n≥1` and `n−1` edges, no self-loops, and connectivity verified by traversal. This simultaneously rejects duplicate edges that break tree structure.
- `bfs`: edge-count distances from a source, finding the farthest vertex.
- `analyze`: three BFS sweeps for diameter, radius, and centers; subtree sizes for centroids; rerooting for medians.
- `peelCenters`: layer-by-layer leaf peeling, independent of the diameter method.
- `verifySmall`: runs BFS from **every vertex** to brute-force eccentricity and distance sums, and also **removes every vertex and recounts** the largest component size; compares against the linear algorithms.
- `randomCrossCheck`: verifies **300 small trees** generated with a fixed random seed.
- `main`: prints results for 6 sample trees, demonstrates `center ≠ centroid` on the broom tree, and tests invalid non-tree input.

**File:** `TreeCenterCentroidDemo.java`

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public class TreeCenterCentroidDemo {
    static final class Tree {
        final int n;
        final List<List<Integer>> adj = new ArrayList<>();

        Tree(int n, int[][] edges) {
            Objects.requireNonNull(edges, "edges");
            if (n < 1 || edges.length != n - 1) {
                throw new IllegalArgumentException(
                        "Tree needs n>=1 and n-1 edges");
            }
            this.n = n;
            for (int v = 0; v < n; v++) {
                adj.add(new ArrayList<>());
            }

            for (int[] edge : edges) {
                if (edge == null || edge.length != 2) {
                    throw new IllegalArgumentException("Invalid edge");
                }
                int u = edge[0], v = edge[1];
                if (u < 0 || u >= n || v < 0 || v >= n || u == v) {
                    throw new IllegalArgumentException(
                            "Invalid endpoint/self-loop");
                }
                adj.get(u).add(v);
                adj.get(v).add(u);
            }

            // Connected + exactly n-1 undirected edges = a tree.
            boolean[] seen = new boolean[n];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            queue.add(0);
            seen[0] = true;
            int reached = 0;

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                reached++;
                for (int v : adj.get(u)) {
                    if (!seen[v]) {
                        seen[v] = true;
                        queue.addLast(v);
                    }
                }
            }
            if (reached != n) {
                throw new IllegalArgumentException(
                        "Disconnected or cyclic graph");
            }
        }
    }

    record BfsData(int farthest, int[] distance) {}

    static BfsData bfs(Tree tree, int source) {
        int n = tree.n;
        int[] dist = new int[n];
        Arrays.fill(dist, -1);
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        queue.addLast(source);
        dist[source] = 0;
        int farthest = source;

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            if (dist[u] > dist[farthest]) {
                farthest = u;
            }
            for (int v : tree.adj.get(u)) {
                if (dist[v] == -1) {
                    dist[v] = dist[u] + 1;
                    queue.addLast(v);
                }
            }
        }
        return new BfsData(farthest, dist);
    }

    record Metrics(
            int diameter,
            int radius,
            List<Integer> centers,
            List<Integer> peeledCenters,
            List<Integer> centroids,
            int bestBalance,
            List<Integer> medians,
            long minimumDistanceSum,
            int[] eccentricity,
            int[] largestAfterRemoval,
            long[] distanceSums) {}

    static List<Integer> peelCenters(Tree tree) {
        int n = tree.n;
        int[] degree = new int[n];
        boolean[] removed = new boolean[n];
        ArrayDeque<Integer> leaves = new ArrayDeque<>();

        for (int v = 0; v < n; v++) {
            degree[v] = tree.adj.get(v).size();
            if (degree[v] <= 1) {
                leaves.addLast(v);
            }
        }

        int remaining = n;
        while (remaining > 2) {
            int layer = leaves.size();

            for (int i = 0; i < layer; i++) {
                int u = leaves.removeFirst();
                removed[u] = true;
                remaining--;

                for (int v : tree.adj.get(u)) {
                    if (!removed[v] && --degree[v] == 1) {
                        leaves.addLast(v);
                    }
                }
            }
        }

        List<Integer> centers = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            if (!removed[v]) {
                centers.add(v);
            }
        }
        return List.copyOf(centers);
    }

    static Metrics analyze(Tree tree) {
        int n = tree.n;

        int a = bfs(tree, 0).farthest();
        BfsData fromA = bfs(tree, a);
        int b = fromA.farthest();
        BfsData fromB = bfs(tree, b);
        int diameter = fromA.distance()[b];

        int[] eccentricity = new int[n];
        int radius = Integer.MAX_VALUE;
        for (int v = 0; v < n; v++) {
            eccentricity[v] = Math.max(
                    fromA.distance()[v], fromB.distance()[v]);
            radius = Math.min(radius, eccentricity[v]);
        }

        List<Integer> centers = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            if (eccentricity[v] == radius) {
                centers.add(v);
            }
        }

        // Parent-before-child order (BFS root=0), no recursion.
        int[] parent = new int[n];
        int[] depth = new int[n];
        int[] order = new int[n];
        Arrays.fill(parent, -1);
        order[0] = 0;
        int count = 1;

        for (int i = 0; i < count; i++) {
            int u = order[i];
            for (int v : tree.adj.get(u)) {
                if (v == parent[u]) {
                    continue;
                }
                parent[v] = u;
                depth[v] = depth[u] + 1;
                order[count++] = v;
            }
        }

        int[] subtreeSize = new int[n];
        Arrays.fill(subtreeSize, 1);
        for (int i = n - 1; i > 0; i--) {
            int u = order[i];
            subtreeSize[parent[u]] += subtreeSize[u];
        }

        int[] largest = new int[n];
        int bestBalance = Integer.MAX_VALUE;

        for (int u = 0; u < n; u++) {
            int biggest = n - subtreeSize[u];
            for (int v : tree.adj.get(u)) {
                if (parent[v] == u) {
                    biggest = Math.max(biggest, subtreeSize[v]);
                }
            }
            largest[u] = biggest;
            bestBalance = Math.min(bestBalance, biggest);
        }

        List<Integer> centroids = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            if (largest[v] == bestBalance) {
                centroids.add(v);
            }
        }

        long sumAtRoot = 0L;
        for (int d : depth) {
            sumAtRoot += d;
        }

        long[] sums = new long[n];
        sums[0] = sumAtRoot;
        for (int i = 1; i < n; i++) {
            int v = order[i];
            sums[v] = sums[parent[v]]
                    + (long) n - 2L * subtreeSize[v];
        }

        long minimumSum = Long.MAX_VALUE;
        for (long s : sums) {
            minimumSum = Math.min(minimumSum, s);
        }

        List<Integer> medians = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            if (sums[v] == minimumSum) {
                medians.add(v);
            }
        }

        return new Metrics(diameter, radius,
                List.copyOf(centers), peelCenters(tree),
                List.copyOf(centroids), bestBalance,
                List.copyOf(medians), minimumSum,
                eccentricity, largest, sums);
    }

    // Slow oracle: remove each vertex and measure the largest component.
    static int bruteLargestPiece(Tree tree, int removed) {
        boolean[] seen = new boolean[tree.n];
        seen[removed] = true;
        int largest = 0;

        for (int start = 0; start < tree.n; start++) {
            if (seen[start]) {
                continue;
            }
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            queue.addLast(start);
            seen[start] = true;
            int size = 0;

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                size++;
                for (int v : tree.adj.get(u)) {
                    if (!seen[v]) {
                        seen[v] = true;
                        queue.addLast(v);
                    }
                }
            }
            largest = Math.max(largest, size);
        }
        return largest;
    }

    static void verifySmall(Tree tree, Metrics m) {
        int n = tree.n;
        int bestRadius = Integer.MAX_VALUE;
        int bestBalance = Integer.MAX_VALUE;
        long bestSum = Long.MAX_VALUE;
        int bruteDiameter = 0;

        int[] ecc = new int[n];
        int[] big = new int[n];
        long[] sums = new long[n];

        for (int v = 0; v < n; v++) {
            int[] d = bfs(tree, v).distance();
            for (int x : d) {
                ecc[v] = Math.max(ecc[v], x);
                sums[v] += x;
                bruteDiameter = Math.max(bruteDiameter, x);
            }
            big[v] = bruteLargestPiece(tree, v);
            bestRadius = Math.min(bestRadius, ecc[v]);
            bestBalance = Math.min(bestBalance, big[v]);
            bestSum = Math.min(bestSum, sums[v]);
        }

        List<Integer> centers = new ArrayList<>();
        List<Integer> centroids = new ArrayList<>();
        List<Integer> medians = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            if (ecc[v] == bestRadius) centers.add(v);
            if (big[v] == bestBalance) centroids.add(v);
            if (sums[v] == bestSum) medians.add(v);
        }

        if (bruteDiameter != m.diameter()
                || bestRadius != m.radius()
                || bestBalance != m.bestBalance()
                || bestSum != m.minimumDistanceSum()
                || !centers.equals(m.centers())
                || !centers.equals(m.peeledCenters())
                || !centroids.equals(m.centroids())
                || !medians.equals(m.medians())
                || !medians.equals(centroids)
                || !Arrays.equals(ecc, m.eccentricity())
                || !Arrays.equals(big, m.largestAfterRemoval())
                || !Arrays.equals(sums, m.distanceSums())) {
            throw new AssertionError("Tree metric mismatch");
        }
    }

    static void show(String label, Tree tree) {
        Metrics m = analyze(tree);
        verifySmall(tree, m);
        System.out.println(label
                + " diameter=" + m.diameter()
                + " radius=" + m.radius()
                + " centers=" + m.centers()
                + " peeled=" + m.peeledCenters()
                + " centroids=" + m.centroids()
                + " largest=" + m.bestBalance()
                + " medians=" + m.medians()
                + " sum=" + m.minimumDistanceSum());
    }

    static void randomCrossCheck() {
        Random random = new Random(2026L);

        for (int test = 0; test < 300; test++) {
            int n = 1 + random.nextInt(12);
            int[][] edges = new int[n - 1][2];

            // Generate tree: connect each new vertex v to an old vertex < v.
            for (int v = 1; v < n; v++) {
                edges[v - 1][0] = v;
                edges[v - 1][1] = random.nextInt(v);
            }

            Tree tree = new Tree(n, edges);
            verifySmall(tree, analyze(tree));
        }
        System.out.println("randomCrossCheck=PASS (300 trees)");
    }

    public static void main(String[] args) {
        show("broom", new Tree(10, new int[][]{
            {0,1}, {1,2}, {2,3}, {3,4}, {4,5},
            {0,6}, {0,7}, {0,8}, {0,9}
        }));

        show("path5", new Tree(5, new int[][]{
            {0,1}, {1,2}, {2,3}, {3,4}
        }));

        show("path6", new Tree(6, new int[][]{
            {0,1}, {1,2}, {2,3}, {3,4}, {4,5}
        }));

        show("star6", new Tree(6, new int[][]{
            {0,1}, {0,2}, {0,3}, {0,4}, {0,5}
        }));

        show("single", new Tree(1, new int[0][2]));
        show("pair", new Tree(2, new int[][]{{0,1}}));

        try {
            new Tree(4, new int[][]{
                {0,1}, {1,0}, {2,3}
            });
            throw new AssertionError("Expected invalid tree");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidGraph=rejected");
        }

        randomCrossCheck();
    }
}
~~~

### Run on JDK 17 or Later

~~~bash
javac TreeCenterCentroidDemo.java
java TreeCenterCentroidDemo
~~~

**Exact expected output** (lists use Java's default formatting):

~~~text
broom diameter=6 radius=3 centers=[2] peeled=[2] centroids=[0, 1] largest=5 medians=[0, 1] sum=19
path5 diameter=4 radius=2 centers=[2] peeled=[2] centroids=[2] largest=2 medians=[2] sum=6
path6 diameter=5 radius=3 centers=[2, 3] peeled=[2, 3] centroids=[2, 3] largest=3 medians=[2, 3] sum=9
star6 diameter=2 radius=1 centers=[0] peeled=[0] centroids=[0] largest=1 medians=[0] sum=5
single diameter=0 radius=0 centers=[0] peeled=[0] centroids=[0] largest=0 medians=[0] sum=0
pair diameter=1 radius=1 centers=[0, 1] peeled=[0, 1] centroids=[0, 1] largest=1 medians=[0, 1] sum=1
invalidGraph=rejected
randomCrossCheck=PASS (300 trees)
~~~

### Explanation of Printed Fields

- `diameter`: edge count of the longest path between two vertices.
- `radius`: minimum possible farthest distance from a vertex; for unit edges, equals `ceil(diameter/2)`.
- `centers`: minimax-distance vertices found from both diameter endpoints.
- `peeled`: vertices remaining after layer-by-layer leaf peeling; must match `centers` exactly.
- `centroids`: vertices minimizing the vertex count of the largest remaining component after removal.
- `largest`: optimal largest-component size at centroids.
- `medians`: vertices minimizing the sum of distances to all vertices.
- `sum`: minimum distance sum at medians.

On **broom**, `centers=[2]` and `centroids=[0,1]` differ, whereas `medians=[0,1]` matches centroids. On **path6**, all three sets equal `[2,3]`; that is not a general property.

### Independent Verification in the Program

`verifySmall` does not take the fast algorithm's diameter/centroid/median outputs as an oracle. It:

1. Runs BFS from **every vertex** to compute eccentricities, distance sums, and diameter by maximizing distance over all pairs.
2. **Removes each vertex** (simulated by marking it blocked) and runs BFS over the remainder to measure the largest component size.
3. Finds the `argmin` over the brute-force tables.
4. Compares every value and vertex list against the linear-time analysis, while also verifying peeled centers and median/centroid equality.

Because n≤12 across the 300 random trees, the O(n²) oracle is plenty fast. Any mismatch throws `AssertionError`; if all match, it prints `PASS`.

### Regarding Non-Tree Inputs

With n=4 and edges `(0,1),(1,0),(2,3)`, the list has **n−1=3 edges**, yet the graph is **disconnected** and has a duplicate edge `0–1`. The constructor detects that only 2 vertices are reachable from 0 and throws `IllegalArgumentException`. This illustrates why checking **only n−1 edges is insufficient** to verify a tree: connectivity (or acyclicity) must also be checked.

## 14. Complexity of the Entire Pipeline

For n vertices and n−1 edges:

| Step | Time | Auxiliary Space |
| --- | ---: | ---: |
| Build adjacency lists and check connectivity | O(n) | O(n) |
| BFS for diameter endpoints + eccentricity array | O(n) | O(n) |
| Layer-by-layer leaf peeling | O(n) | O(n) |
| Rooted traversal order and subtree sizes | O(n) | O(n) |
| Compute `largest(v)` and centroid list | O(n) | O(n) |
| Reroot to compute `sumDist` for all vertices | O(n) | O(n) |
| **Combined main algorithms** | **O(n)** | **O(n)** |
| Brute-force `verifySmall` on one small tree | O(n²) | O(n) per run |

**Do not confuse:** the program runs `verifySmall` and 300 tests in demo mode; that is **testing**, not part of the O(n) cost of solving a single tree. When using `analyze` or `peelCenters` on large inputs, do not run the O(n²) oracle on every input.

**Recursion depth:** the code uses BFS/array-order instead of recursive DFS, so it cannot hit call-stack overflow on long path trees from n nested Java calls. In exchange, it uses O(n) auxiliary arrays.

## 15. Common Mistakes

1. **Calling the centroid the center** without checking definitions: minimax farthest distance and minimax largest component differ.
2. **Seeing center and centroid coincide on paths/stars and assuming they always coincide**, refuted by the broom counterexample.
3. **Computing eccentricity as total distance** instead of farthest distance.
4. **Computing centroid by minimum height** instead of largest remaining component size after removal.
5. **Forgetting the parent-side piece `n−subtreeSize[v]`** when evaluating a non-root vertex in DFS.
6. **Finding only one centroid and assuming there can never be two**; even-length paths have two adjacent centroids.
7. **Thinking odd n can have two vertex-count centroids**, contradicting the exact `n/2` split property.
8. **Using diameter/leaf-peeling on cyclic graphs** without verifying the tree assumption.
9. **Peeling leaves without tracking layer boundaries**, skewing the center.
10. **Counting edges in a path as the number of vertices**, off by 1.
11. **Forgetting `n=1`**, causing an empty leaf-peeling queue or broken subtree formulas.
12. **Assuming `n=0` has a natural center**; it needs a separate input contract.
13. **Failing to initialize distance/visited** before BFS, revisiting or skipping vertices.
14. **Letting DFS walk back to the parent endlessly** in an undirected adjacency list.
15. **Accumulating `subtreeSize` in parent-before-child order**, when children-before-parent (reverse order) is needed.
16. **Computing rerooted `sumDist` before `sumDist[parent]` is computed**; must go parent before child.
17. **Using `int` for distance sums on large n**, risking overflow.
18. **Forgetting to multiply by edge length L** when rerooting a weighted tree.
19. **Using edge-count BFS to compute distances with edge weights 2,7,1**, solving the wrong metric.
20. **Assuming 0-length edges still guarantee 1 or 2 centers**; many vertices can tie in eccentricity.
21. **Conflating vertex masses with edge lengths**, corrupting mass balance or distance-sum formulas.
22. **Assuming minimizing largest remaining mass after removal under arbitrary weights always equals weighted median**, ignoring the definition and the removal of the vertex's own mass.
23. **Building centroid decomposition using centers** and expecting every subproblem to be `≤n/2`.
24. **Forgetting every path between two vertices in a tree is unique**, leading to unnecessary Dijkstra/heaps just to sum edge weights.
25. **Failing to check connectivity** given `n−1` edges, admitting a cycle in one component and an isolated vertex elsewhere.
26. **Treating leaf-peeling centers as centroids** just because both can be framed around “removing leaves”; they optimize different criteria.
27. **Applying the two-sweep diameter property to general graphs** without proof.
28. **Evaluating an O(n²) test run and calling the whole algorithm O(n)**, confusing test-oracle mode with production solving.
29. **Keeping only one centroid when a problem requires listing all optimal points**; ties require returning both.
30. **Not testing center/centroid on an asymmetric tree**, missing the most important distinction.

## 16. Exercises with Solutions

**Exercise 1.** What quantity does the tree center minimize? **Answer:** the **maximum** distance from the chosen vertex to any other vertex, i.e., eccentricity.

**Exercise 2.** What quantity does the centroid minimize? **Answer:** the size of the **largest** connected component remaining after removing that vertex, counting each vertex as one unit.

**Exercise 3.** What does the tree median minimize? **Answer:** the **sum** of distances from the chosen vertex to all vertices (or demand-weighted sum if specified).

**Exercise 4.** What are the diameter and radius of path `0–1–2–3–4`? **Answer:** `D=4`, `R=2`, center `[2]`.

**Exercise 5.** How many centers does path `0–1–2–3–4–5` have? **Answer:** two, `[2,3]`, since `D=5` is odd.

**Exercise 6.** On the six-vertex path, if vertex 2 is removed, how many vertices are in the largest component? **Answer:** 3, namely `{3,4,5}`.

**Exercise 7.** Why are there at most two centroids? **Answer:** two centroids, if they exist, must be adjacent, and the edge between them splits exactly `n/2` vertices onto each side.

**Exercise 8.** What are the center and centroid of an `n=1` tree? **Answer:** both are the sole vertex; `radius=0`, `largest` after removal=0.

**Exercise 9.** On the 10-vertex broom tree, what is the center? **Answer:** `[2]`, since the farthest distance from 2 is 3.

**Exercise 10.** On the same tree, what are the centroids? **Answer:** `[0,1]`, since removing either leaves a largest component of size 5; removing 2 leaves a branch of size 6.

**Exercise 11.** What is the minimum total distance on the broom tree? **Answer:** 19, achieved at 0 and 1.

**Exercise 12.** Must we run BFS from every vertex to find the centers? **Answer:** no; two diameter endpoints found via a few BFS sweeps give every vertex's eccentricity in O(n).

**Exercise 13.** Why peel leaves layer by layer? **Answer:** to simultaneously trim both ends of every longest path, preserving the middle of the diameters.

**Exercise 14.** Why does removing a vertex with `subtreeSize[v]=4` in a 10-vertex tree leave a parent-side component of size 6? **Answer:** because the complement outside v's subtree contains `n−4=6` vertices.

**Exercise 15.** Given `n=10` and child c with `subtreeSize[c]=7`, by how much does `sumDist` change when moving the root from parent to c? **Answer:** `10−2·7=−4`, so the sum decreases by 4.

**Exercise 16.** When do medians and centroids coincide? **Answer:** on a tree where each vertex has equal demand and edges have positive length, the set minimizing total distance equals the set balanced by vertex count.

**Exercise 17.** In weighted path `0–(2)–1–(7)–2–(1)–3`, which vertex is the center if forced to sit on a vertex? **Answer:** 1, with eccentricity 8.

**Exercise 18.** On the same weighted path, if placement inside an edge is allowed, what is the minimum radius? **Answer:** 5, at the midpoint by length of the diameter 10.

**Exercise 19.** If only edge lengths change while vertex counts on every side stay fixed, do vertex-count centroids change? **Answer:** no, because `largest(v)` counts vertices, not lengths.

**Exercise 20.** Why does centroid decomposition have depth O(log n)? **Answer:** each time a centroid is chosen and removed, every remaining subcomponent has at most half as many vertices as the previous component.

**Exercise 21.** If a graph has n=6 and exactly 5 edges yet is disconnected, is it guaranteed to be a tree? **Answer:** no; you must verify connectivity/acyclicity.

**Exercise 22.** If a vertex has child neighbors with `subtreeSize` `[2,3,1]` and 4 vertices on the parent side, what is `largest(v)`? **Answer:** 4, taking the max over all sides after removing v.

**Exercise 23.** If a path contains 0-length edges, is the vertex center still guaranteed to have only 1 or 2 vertices? **Answer:** no; multiple vertices connected by 0-length edges can tie for the radius.

**Exercise 24.** Why does the program use `long` for `sumDist`? **Answer:** total distance is O(n²) on long path trees, which can exceed `int` bounds.

**Exercise 25.** To place one station minimizing **worst-case travel time**, should you pick a center or a centroid? **Answer:** a center under the time metric, not necessarily a centroid.

**Exercise 26.** To split work into groups so the **largest group** after removing a coordinator is `≤n/2`, what should you pick? **Answer:** a tree centroid.

**Exercise 27.** If n is even yet every branch after removing one vertex has fewer than `n/2` vertices, can there be two centroids? **Answer:** no; two centroids occur only when an edge splits the tree into two exact `n/2` halves.

**Exercise 28.** Can rerooting compute `sumDist` for all vertices in O(n)? **Answer:** yes, via `sumDist(child)=sumDist(parent)+n−2·subtreeSize[child]` on unit-edge trees.

## 17. Criterion Selection and Implementation Checklist

1. **Is the input truly an undirected tree?** Is it connected with exactly `n−1` edges?
2. **Does the problem ask for farthest distance, largest remaining branch, or total distance?** Pick center, centroid, or median accordingly.
3. **Is distance measured in unit edges or weighted lengths?** Never use BFS under the wrong metric.
4. **Must the location be a vertex, or can it lie inside an edge?** For continuous centers, the answer can lie on an edge.
5. **When computing centroids, did you include the parent side `n−subtreeSize[v]`?**
6. **Did you examine all children of every vertex when computing largest remaining component?**
7. **Have you handled `n=1`, `n=2`, and the possibility of two centers or two centroids?**
8. **Does leaf peeling preserve exact layer boundaries?**
9. **If finding centers via diameter, did you run BFS from both endpoints and take the max of both distances?**
10. **Are `subtreeSize` values accumulated bottom-up in reverse order?**
11. **Does rerooting `sumDist` iterate parent-before-child and use `long` for sums?**
12. **If vertex masses are uneven, did you clarify mass-based vs. count-based balance?**
13. **If the problem needs centroid decomposition, do you recompute a centroid for each subcomponent after removal?**
14. **Have you cross-checked diameter centers against leaf peeling, centroids against brute-force removal, and medians against all-sources BFS on small trees?**
15. **Have you tested path trees, stars, the asymmetric broom, and single-vertex trees?**
16. **Did you separate the O(n) complexity of the main algorithm from the O(n²) test oracle?**

**Summary:** the **center** minimizes *farthest distance*; the **centroid** minimizes *largest branch after vertex removal*; the **median** minimizes *total distance*. Centers are found via **diameter/leaf peeling**; centroids via **subtree sizes**, always counting the parent side; total distances via **rerooting**. On unit trees with uniform demand, medians coincide with centroids, whereas **centers need not coincide with centroids**.
