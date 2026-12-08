# Negative Weights, Parallel Edges, and Tied Weights

## 1. Why Do These Three Cases Matter for Spanning Trees?

A **minimum spanning tree (MST)** is a tree using all vertices of a **connected undirected graph**, with no cycles, having the **minimum total edge weight** among all spanning trees of that graph.

In introductory examples, edge weights are usually positive and each pair of vertices has at most one edge. Yet the spanning tree problem **requires neither assumption**:

- **Negative weights:** may represent savings, rewards, or offset costs. Kruskal and Prim **remain correct** with negative weights.
- **Duplicate records / parallel edges:** multiple input records may share the same endpoints; we must know whether they represent **distinct physical edges** or **duplicate records** of the same edge. When true parallel edges exist, algorithms still pick by weight without creating cycles.
- **Multiple edges with equal weight (ties):** an algorithm may pick one of several valid choices. **The minimum total value stays unchanged**, while **the selected edge set can differ**.

More important than sorting syntax, finding the right MST requires separating three questions:
1. **Which edges are allowed in a spanning tree?** Selected edges must form no cycles, including self-loops or parallel edges joining already-connected vertices.
2. **How is an edge set's weight computed?** The sum can be negative, zero, or positive; never keep only positive edges or skip negative edges blindly.
3. **When two edges tie in weight, which one is picked?** A tie-breaking rule is needed for reproducible output, yet never confuse **deterministic output** with a **unique MST**.

This lesson uses **Kruskal + Disjoint Set Union (DSU/Union-Find)** for a full Java 17 implementation, compares with Prim, proves correctness via the **cut property and exchange argument**, and verifies independently via brute force on small graphs.

## 2. Spanning Tree, Spanning Forest, and Weight Definitions

Given an undirected graph \(G=(V,E,w)\) with `n` vertices and `m` **uniquely ID'd edges**; \(w(e)\) is the weight of edge `e`, possibly negative. Vertices are numbered `0..n−1`.

A **spanning tree** `T` of a connected graph must satisfy:
- Cover **all vertices** of `G`.
- Connected.
- Acyclic.
- Have exactly **`n−1` edges** if `n≥1`.

Value of a tree:

\[
w(T)=\sum_{e\in T}w(e).
\]

An MST is a spanning tree with the **smallest** sum \(w(T)\), not a tree with the individually smallest edge everywhere and not a shortest-path tree from one source.

### Disconnected Graphs

If a graph has `c` connected components, **no single spanning tree covers the entire graph** when `c>1`. Instead, a **minimum spanning forest (MSF)** contains one MST per original component. The number of selected edges is:

\[
\boxed{|F|=n-c.}
\]

It is not an arbitrary forest: every connected component **must have all of its vertices connected together**; thus you cannot pick an empty forest merely because total `0` is "cheaper" than a forest with positive edges.

For `n=0`, by convention the empty forest has `c=0`, total weight 0, and no spanning tree over a nonexistent vertex set. For `n=1`, the spanning tree has one vertex and **zero edges**, total 0, even if a negative self-loop exists on that vertex.

### Negative Weights Cause No Difficulty for the Definition

A tree can have a negative sum. Example with three vertices `0,1,2`:

~~~text
0 --(-3)-- 1 --(0)-- 2
 \                 /
  ------(4)--------
~~~

The best spanning tree picks weights `−3` and `0`, total **`−3`**. No transformation or condition requires \(w(e)\ge0\). What is mandatory is choosing enough edges to connect all vertices **without forming cycles**.

Nor should every negative edge be taken automatically. If three negative edges form a cycle, a spanning tree still picks only two edges to join the three vertices, even though taking all three gives a more negative sum: a three-edge cycle is **not a tree**.

## 3. Three Data Cases Easily Confused

### 3.1. Duplicate Records vs. Parallel Edges

Suppose an undirected input contains two lines:

~~~text
ID 0: (0,1,5)
ID 1: (1,0,5)
~~~

They share the same unordered endpoints and weight. There are two interpretations:

- If these are **two records of the same physical link**, the system may **canonicalize and deduplicate repeated records** during data cleaning if specified.
- If these are **two independent parallel edges**, they are two edges **with distinct IDs**. A spanning tree can pick one of them; **it cannot pick both**, since they join vertices already in the same component and form a length-2 cycle in the multigraph model.

For the **optimal MST/MSF value** on an undirected graph, removing true duplicates having the **same endpoints and same weight** does not alter the minimum cost. However, doing so **can change the number of distinct MST solutions by edge ID**, change result IDs, and lose input source info. Never deduplicate automatically when a problem requires handling or counting individual physical edges.

### 3.2. Parallel Edges with Different Weights

~~~text
ID 0: (5,6,-1)
ID 1: (5,6, 3)
~~~

To connect vertex 5 and vertex 6 in a spanning tree, edge `−1` is better than edge `3`. Kruskal scanning ascending picks `−1` while the two vertices are still in disjoint sets; edge `3` later forms a cycle and is skipped.

If only the **MST cost** is needed with no edge-ID constraints, retaining only the **minimum weight** per undirected vertex pair reduces data; yet when edge counts, solution multiplicity, or physical IDs matter, preserve original edges and semantics.

### 3.3. Equal Weights with Different Endpoints

Consider a square with weight-1 edges:

~~~text
0 --1-- 1
|       |
1       1
|       |
3 --1-- 2
~~~

Removing any one edge of the cycle yields a 3-edge spanning tree summing to 3. There are **multiple distinct MSTs** sharing the same weight. You cannot expect Kruskal to return the same edge-ID set across tie permutations without an explicit sorting policy.

**Having equal weights does not imply multiple MSTs must exist.** A simple path `0--1--2` with both edges weight 1 still has only **one** spanning tree: both edges are mandatory.

### 3.4. Self-Loops

An edge `(u,u,w)` joins a vertex to itself. It **does not connect two distinct components** and, if included, creates a cycle by itself. Thus **a self-loop never belongs to a spanning tree**, even if `w` is `−100` or `−1,000,000`.

Negative edges never permit violating acyclicity. A greedy rule that takes "all negative edges" fails immediately on negative self-loops and negative-edge cycles.

## 4. Kruskal Does Not Require Non-Negative Weights

**Kruskal** inspects **all undirected edges in ascending weight order**, adding an edge only if it connects **two distinct components** of the current forest.

Implementation:

~~~text
kruskal(n, edges):
    sort edges by (weight ascending, normalized endpoints, edge ID)
    dsu = n singleton sets
    selected = []
    total = 0

    for each edge e=(u,v,w):
        if dsu.find(u) == dsu.find(v):
            continue              // Forms a cycle or self-loop.

        dsu.union(u,v)
        selected.add(e)
        total += w

    return selected, total, dsu.componentCount
~~~

To make example results **reproducible**, we choose the sort key:

\[
\boxed{(w(e),\min(u,v),\max(u,v),ID(e))}
\]

ascending. This is **tie-breaking for display**, not a mandatory mathematical condition to find an MST.

**Kruskal's core depends only on weight comparisons**, not on `w≥0`:
- Negative edges are inspected before zero and positive edges.
- If a negative edge connects two disjoint components, picking it helps reduce the total.
- If a negative edge closes a cycle, **it must be skipped**, however tempting its negative value looks.
- Parallel edges joining already-connected vertices are rejected by DSU.
- When weights tie, a secondary ordering key simply picks one deterministic solution.

### Why Not Apply Dijkstra's Weight-Sign Premise?

**Dijkstra** for shortest paths finalizes distances relying on **non-negative edges**. **Kruskal/Prim** for spanning trees use the **cut property** and acyclic structure, so they **do not need non-negative weights**. Never carry constraints from **shortest paths** over to **spanning trees**.

The two objectives differ: shortest paths between vertices need not lie in an MST; an MST does not guarantee shortest paths by weight between every vertex pair.

## 5. DSU Guarantees Acyclicity

**Disjoint Set Union (DSU, Union-Find)** maintains connected components of the selected edge forest.

Two operations:
- **`find(x)`:** returns the representative of the component containing `x`.
- **`union(u,v)`:** if the two representatives differ, merges them and returns true; if equal, returns false.

When Kruskal inspects edge `(u,v)`:
- If `find(u)!=find(v)`, there is currently no path in the forest from `u` to `v`. Adding the edge **cannot create a cycle**; union succeeds and component count decreases by one.
- If `find(u)==find(v)`, the forest already has a path from `u` to `v`. Adding the edge would form a cycle (self-loops fall here too), so **skip the edge**.

DSU typically uses:
- **Path compression:** shortens parent chains on each `find`.
- **Union by size/rank:** attaches the smaller tree to the larger tree.

With both optimizations, amortized time for `find`/`union` is nearly constant, specifically **`O(α(n))`**, where `α` is the extremely slowly growing inverse Ackermann function.

**Do not carelessly substitute DFS `visited` for DSU.** Each Kruskal edge is tested against a continually merging forest; DSU checks efficiently whether two endpoints share a component.

## 6. Why Kruskal Is Correct Despite Negative Weights and Ties

### 6.1. Cut Property

A **cut** partitions vertices into two non-empty sets `A` and `V\A`. An edge **crosses the cut** if it has one endpoint in `A` and the other in `V\A`.

In a connected graph, consider an already-chosen **acyclic** edge set `A0` contained in at least one MST. If edge `e` is a lightest edge crossing a cut **not crossed by any edge of `A0`**, then `e` is a **safe edge**: there exists an MST containing both `A0` and `e`.

At the moment Kruskal inspects `e` joining two distinct DSU components, choose the cut to be **the DSU component containing one endpoint of `e`** and the rest. Already-chosen edges do not cross that cut. Since edges are examined in non-decreasing weight order, `e` is a lightest edge capable of connecting that component to the outside at that moment.

### 6.2. Exchange Argument

Suppose `T` is an MST containing the already-selected edges, yet missing `e`. Adding `e` to `T` creates exactly one cycle. That cycle must contain another edge `f` that also crosses the cut under consideration.

Since `e` is **a lightest edge across the cut**, \(w(e)\le w(f)\). Replacing `f` with `e` yields a new spanning tree:

\[
T'=T-\{f\}+\{e\},
\]

with:

\[
w(T')=w(T)-w(f)+w(e)\le w(T).
\]

Because `T` is already optimal, `T'` is also optimal and contains `e`. Thus we can extend Kruskal's chosen set **without losing the ability to reach an MST**.

**Weight signs never appear in the proof.** The inequality `w(e)≤w(f)` holds whether both are negative, zero, or positive. On a tie `w(e)==w(f)`, we have **two different choices that can both be optimal**.

### 6.3. When the Graph Is Disconnected

Apply the proof inside each connected component of the original graph. With no edges between distinct components, a single spanning tree cannot exist; Kruskal produces an MST for **each component**, i.e., an **MSF**.

When the algorithm finishes after inspecting all edges, no edge connects two DSU sets belonging to the same original connected component. Had such an edge existed, it would have been inspected and unioned successfully while the sets were disjoint. Thus the forest has exactly `n−c` edges and spans each component completely.

**Conclusion:** Kruskal sorting weights ascending + skipping cycle-forming edges returns a valid MST/MSF, even with negative weights, parallel edges, and weight ties.

## 7. Difference Between One MST and All MSTs

With equal-weight edges, **multiple distinct MSTs** may exist. Kruskal **does not list all of them**: it returns **one** MST per its tie-breaking policy.

- If all edges have **distinct weights**, a connected graph has a **unique** MST (ignoring self-loops does not invalidate this property).
- If equal weights exist, the MST **may or may not be unique**. Equal-weight edges on a path can all be mandatory; ties inside cycles typically create multiple options.
- If parallel edges share endpoints and weight yet have **distinct IDs**, swapping which ID is chosen may count as two distinct MSTs by **physical edge identity**. Comparing only **vertex-pair sets** without IDs might treat them as the same result; "distinct" must be defined clearly.
- A deterministic sorting policy **does not prove the MST is unique**. It merely picks one reproducible solution for the same input.

**Picking an arbitrary edge among tied weights still works to find one MST**, because every accepted edge is a lightest edge across a compatible cut and creates no cycles. Yet if the goal is **counting or listing all MSTs**, equal-weight groups must be processed with a dedicated algorithm; simply shuffling tie-breakers and hoping to enumerate all solutions is unreliable.

### Mandatory vs. Optional Edges

- **Mandatory (critical) edges** appear in every MST.
- **Optional edges** appear in some MSTs, though not all.
- **Excluded (never-used) edges** appear in no MST.

Tied weights alone do not decide which category an edge belongs to. One must analyze cuts/cycles and whether equal-weight edges can substitute for one another. For instance, a sole weight-1 edge between two vertices is mandatory; two parallel weight-1 edges can substitute for each other.

## 8. Comprehensive Example with Negative, Parallel, Tied, Loop, and Isolated Cases

Consider an undirected graph with **8 vertices `0..7`**, with edges numbered by **position in the input list**:

| ID | Input edge | Weight | Meaning |
|---:|---|---:|---|
| 0 | (0,1) | −4 | Negative edge joining 0 and 1 |
| 1 | (1,0) | −4 | Reversed-endpoint record, distinct ID |
| 2 | (1,2) | −2 | Negative edge in triangle |
| 3 | (0,2) | −2 | Ties with ID 2 |
| 4 | (2,3) | 1 | Weight tie with ID 5 |
| 5 | (1,3) | 1 | Weight tie with ID 4 |
| 6 | (3,4) | 2 | Ties with ID 7 |
| 7 | (2,4) | 2 | Ties with ID 6 |
| 8 | (0,4) | 10 | Expensive shortcut |
| 9 | (0,0) | −100 | Negative self-loop, **invalid in tree** |
| 10 | (2,2) | −100 | Another negative self-loop |
| 11 | (5,6) | −1 | Second component |
| 12 | (5,6) | 3 | Costlier parallel edge |

Vertex **7 is isolated**. Original connected components:
- Cluster A: `{0,1,2,3,4}`.
- Cluster B: `{5,6}`.
- Cluster C: `{7}`.

So **`c=3`** and a spanning forest must select \(n-c=8-3=5\) edges.

### 8.1. Kruskal Order with Tie-Break `(w,minEnd,maxEnd,ID)`

Edges are examined in ID order:

~~~text
9, 10, 0, 1, 3, 2, 11, 5, 4, 7, 6, 12, 8
~~~

Both negative self-loops `−100` at the front of the list **are skipped**, since `find(0)==find(0)` and `find(2)==find(2)`.

| Meaningful step | Edge | Action | Reason |
|---|---|---|---|
| Start | #9 (0,0,−100) | Skip | Self-loop |
| Start | #10 (2,2,−100) | Skip | Self-loop |
| 1 | #0 (0,1,−4) | **Select** | Joins two disjoint sets |
| 2 | #1 (1,0,−4) | Skip | Endpoints already in same set |
| 3 | #3 (0,2,−2) | **Select** | Adds 2 to `{0,1}` |
| 4 | #2 (1,2,−2) | Skip | Cycle `0–1–2–0` |
| 5 | #11 (5,6,−1) | **Select** | Connects 5 and 6 |
| 6 | #5 (1,3,1) | **Select** | Adds 3 to Cluster A |
| 7 | #4 (2,3,1) | Skip | Already in Cluster A |
| 8 | #7 (2,4,2) | **Select** | Adds 4 to Cluster A |
| Remaining | #6, #12, #8 | Skip | Create cycles inside respective clusters |

Selected edges in order:

~~~text
#0:0-1@-4
#3:0-2@-2
#11:5-6@-1
#5:1-3@1
#7:2-4@2
~~~

Total:

\[
-4+(-2)+(-1)+1+2=\boxed{-4}.
\]

**The resulting forest has 3 components and no graph-wide spanning tree.** It is an **MSF** summing to `−4`, not "an MST of three trees" in the sense of one shared spanning tree.

### 8.2. Are There Other Optimal Solutions?

Yes. For example, inside Cluster A:
- Pick `#2 (1,2,−2)` instead of `#3 (0,2,−2)`.
- Pick `#4 (2,3,1)` instead of `#5 (1,3,1)`.
- Pick `#6 (3,4,2)` instead of `#7 (2,4,2)`, provided chosen edges still form a tree.

Another solution uses edge IDs **`[0,2,4,6,11]`**, still summing to:

\[
-4-2+1+2-1=-4.
\]

Both solutions achieve the same minimum sum; the Java algorithm picks the set dictated by its published tie-breaker. Not every arbitrary combination of tied edges forms a tree: you must verify **acyclicity and full vertex spanning**.

### 8.3. Two Types of "Duplicates" in the Same Example

Edges `#0` and `#1` share the same endpoints and weight. If they are **two physical links**, picking `#0` vs `#1` yields two distinct ID-based solutions. If `#1` is merely a **duplicate input record**, the system may canonicalize and remove it beforehand, though cleaning should be logged if data auditing is required.

Edges `#11` and `#12` share the same endpoints yet **differ in weight**: they are not "identical duplicates" and cannot be blindly collapsed as duplicate records. For MST cost, `#11` is cheaper; `#12` can never beat `#11` when just joining `5` and `6`.

## 9. Java 17+ Program: Kruskal with Edge IDs and DSU

The standalone code implements:
- **`long` weights that can be negative**, including `−100` on self-loops.
- **Undirected input edges**, regardless of endpoint order in input.
- Each edge carries an **ID by input row index**, without dropping parallel edges.
- Normalizes endpoints to **min/max** solely for consistent sorting and printing.
- Sorts ascending by **weight, `u`, `v`, ID** using a safe comparator without subtraction.
- Uses **DSU path compression + union by size** to prevent cycles.
- Accumulates total with **`Math.addExact`** to detect `long` overflow, even for negative sums.
- Returns a **minimum spanning forest** when disconnected; separately reports **whether a graph-wide spanning tree exists**.
- Runs boundary cases: all edges tied, only parallel edges, negative self-loops, isolated vertices, empty graph, single vertex.

Save as **`MstSpecialWeightsDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public final class MstSpecialWeightsDemo {
    private MstSpecialWeightsDemo() {
    }

    private record Edge(int id, int u, int v, long weight) {
    }

    public record Result(
            long totalWeight,
            int components,
            List<String> chosenEdges,
            boolean hasSpanningTree) {
    }

    private static final class Dsu {
        private final int[] parent;
        private final int[] size;
        private int components;

        Dsu(int n) {
            parent = new int[n];
            size = new int[n];
            components = n;

            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
            }
        }

        int find(int x) {
            while (parent[x] != x) {
                parent[x] = parent[parent[x]]; // Path compression.
                x = parent[x];
            }
            return x;
        }

        boolean union(int x, int y) {
            int rootX = find(x);
            int rootY = find(y);

            if (rootX == rootY) {
                return false; // Cycle or self-loop.
            }

            if (size[rootX] < size[rootY]) {
                int tmp = rootX;
                rootX = rootY;
                rootY = tmp;
            }

            parent[rootY] = rootX;
            size[rootX] += size[rootY];
            components--;
            return true;
        }

        int componentCount() {
            return components;
        }
    }

    public static Result minimumSpanningForest(
            int vertexCount, long[][] inputEdges) {
        if (vertexCount < 0 || inputEdges == null) {
            throw new IllegalArgumentException("Invalid graph");
        }

        Edge[] edges = new Edge[inputEdges.length];

        for (int id = 0; id < inputEdges.length; id++) {
            long[] row = inputEdges[id];

            if (row == null || row.length != 3) {
                throw new IllegalArgumentException(
                        "Each edge requires u, v, weight");
            }

            long u = row[0];
            long v = row[1];
            long w = row[2];

            if (u < 0 || v < 0
                    || u >= vertexCount || v >= vertexCount) {
                throw new IllegalArgumentException(
                        "Vertex out of range");
            }

            // Undirected graph: normalize endpoints.
            int a = (int) Math.min(u, v);
            int b = (int) Math.max(u, v);
            edges[id] = new Edge(id, a, b, w);
        }

        Arrays.sort(edges, Comparator
                .comparingLong(Edge::weight)
                .thenComparingInt(Edge::u)
                .thenComparingInt(Edge::v)
                .thenComparingInt(Edge::id));

        Dsu dsu = new Dsu(vertexCount);
        long total = 0L;
        List<String> chosen = new ArrayList<>();

        for (Edge edge : edges) {
            if (!dsu.union(edge.u(), edge.v())) {
                continue;
            }

            total = Math.addExact(total, edge.weight());
            chosen.add("#" + edge.id() + ":"
                    + edge.u() + "-" + edge.v()
                    + "@" + edge.weight());
        }

        int components = dsu.componentCount();
        boolean hasTree = vertexCount > 0 && components == 1;

        return new Result(
                total, components, List.copyOf(chosen), hasTree);
    }

    private static void show(
            String label, int n, long[][] edges) {
        Result r = minimumSpanningForest(n, edges);
        System.out.println(label
                + ": total=" + r.totalWeight()
                + ", components=" + r.components()
                + ", edges=" + r.chosenEdges());
    }

    public static void main(String[] args) {
        long[][] mainEdges = {
                {0, 1, -4}, {1, 0, -4},
                {1, 2, -2}, {0, 2, -2},
                {2, 3, 1}, {1, 3, 1},
                {3, 4, 2}, {2, 4, 2},
                {0, 4, 10},
                {0, 0, -100}, {2, 2, -100},
                {5, 6, -1}, {5, 6, 3}
        };

        Result main = minimumSpanningForest(8, mainEdges);
        System.out.println("Main: total=" + main.totalWeight()
                + ", components=" + main.components()
                + ", edges=" + main.chosenEdges());
        System.out.println("Main spanning tree: "
                + main.hasSpanningTree());

        long[][] square = {
                {0, 1, 1}, {1, 2, 1},
                {2, 3, 1}, {3, 0, 1},
                {0, 2, 1}
        };

        Result equal = minimumSpanningForest(4, square);
        System.out.println("Square: total=" + equal.totalWeight()
                + ", components=" + equal.components()
                + ", edges=" + equal.chosenEdges());
        System.out.println("Square spanning tree: "
                + equal.hasSpanningTree());

        show("Parallel", 2, new long[][] {
                {0, 1, 5}, {1, 0, 5}
        });

        show("Negative and loop", 2, new long[][] {
                {0, 0, -10}, {0, 1, -5}, {0, 1, -5}
        });

        show("Only isolated", 3, new long[][] {});
        show("Empty", 0, new long[][] {});
        show("Single self-loop", 1, new long[][] {
                {0, 0, -3}
        });

        show("Unique weights", 3, new long[][] {
                {0, 1, -3}, {1, 2, 0}, {0, 2, 4}
        });
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac -encoding UTF-8 MstSpecialWeightsDemo.java
java MstSpecialWeightsDemo
~~~

**Exact stdout:**

~~~text
Main: total=-4, components=3, edges=[#0:0-1@-4, #3:0-2@-2, #11:5-6@-1, #5:1-3@1, #7:2-4@2]
Main spanning tree: false
Square: total=3, components=1, edges=[#0:0-1@1, #4:0-2@1, #3:0-3@1]
Square spanning tree: true
Parallel: total=5, components=1, edges=[#0:0-1@5]
Negative and loop: total=-5, components=1, edges=[#1:0-1@-5]
Only isolated: total=0, components=3, edges=[]
Empty: total=0, components=0, edges=[]
Single self-loop: total=0, components=1, edges=[]
Unique weights: total=-3, components=1, edges=[#0:0-1@-3, #1:1-2@0]
~~~

### 9.1. Why Keep IDs While Still Normalizing `u` and `v`?

Each input row gets its own `ID=0,1,...`. In an **undirected** graph, rows `(0,1,w)` and `(1,0,w)` connect the same vertex pair; normalizing `u=min` and `v=max` merely ensures consistent sorting and display.

**IDs are never erased or blurred.** They distinguish two parallel edges if those are genuinely independent links. On equal weights, ID is the final tie-breaker after the two endpoints.

### 9.2. Why Are Negative Self-Loops Still Skipped?

When inspecting `u==v`, DSU sees `find(u)==find(v)` and `union` returns false. This check is unrelated to the sign of `w`. Thus self-loops `−100` and `−10` never enter the resulting forest, despite appearing very early due to large negative weights.

### 9.3. Why Can the Total Weight Be Negative?

After each successful union, the edge weight is added with `Math.addExact`. Negative entries like `−4`, `−2`, and `−1` decrease the sum; that is completely valid under **minimizing total weight**, with no clamping of negative values to 0.

`Math.addExact` catches sums exceeding `long` range. If inputs produce totals outside `long`, use `BigInteger` or appropriate arithmetic rather than letting positive/negative overflow corrupt results.

### 9.4. Meaning of `hasSpanningTree`

The program defines:
- `n>0` and `components==1` → the graph has a spanning tree; for `n=1`, the empty-edge tree on one vertex is a spanning tree.
- `components>1` → no single spanning tree covers **the whole** graph; the result is an MSF.
- `n=0` → returns an empty forest and sets `hasSpanningTree=false` per demo API convention.

Never confuse a **valid MSF** of a disconnected graph with "algorithm failure." The algorithm fully optimized within every component.

### 9.5. Comparator and Reproducibility

`Arrays.sort` uses `Comparator.comparingLong` followed by `int` keys. Never use subtraction `w1−w2` for a comparator because large negative/positive `long` weights can overflow and break ordering.

If you change secondary keys, **the MST sum stays right** while the list of chosen IDs within tied-weight groups may change. A Java `PriorityQueue` is unnecessary in Kruskal because we sort all edges once and iterate through them.

## 10. Changing Tie Order Can Change the Tree, Not the Total

In the main example, edge `#3 (0,2,−2)` is inspected before `#2 (1,2,−2)` because endpoint pair `(0,2)` is smaller than `(1,2)`. After picking `#3`, `#2` closes a cycle and is skipped.

Swapping the order of those two `−2` edges could pick `#2` instead of `#3` while keeping the total at `−4`. Likewise, weight-1 and weight-2 edges admit multiple choices forming an optimal forest.

This illustrates two concepts:

**Value correctness:** every valid Kruskal output must achieve the same optimal total.

**Edge-list determinism:** if unit tests compare exact edge IDs, you must pin down all four:
- Undirected edge convention (normalizing endpoints).
- Ascending weight sort order.
- Tie-breaking keys among equal-weight edges.
- Edge-ID assignment convention in input.

Never write a unit test demanding one exact edge set when the specification asks only for **the optimal value** or **any MST**.

When a problem asks for the **second-best MST**, **MST count**, **all MSTs**, or **uniqueness**, those are advanced requirements; you cannot deduce everything from a single Kruskal pass alone.

## 11. Comparing Kruskal and Prim Under Negative or Equal Weights

**Prim** grows one tree from a starting vertex: at each step it selects a lightest edge joining a chosen vertex to an unchosen vertex. The cut property also proves Prim correct **even with negative edges**.

| Feature | Kruskal | Prim |
|---|---|---|
| Strategy | Pick edges in globally ascending weight order | Grow a tree via lightest frontier edge |
| Main structures | Edge sort + DSU | Priority queue + in-tree vertex flags |
| Negative weights | Valid | Valid |
| Equal weights | Multiple MSTs possible; tie-break | Multiple MSTs possible; tie-break |
| Parallel edges | DSU rejects cycle-forming edges | Picks best crossing edge; skips edges to visited vertices |
| Self-loops | `DSU.union(u,u)` returns false | Adds no new vertex, ignored |
| Disconnected | Naturally builds MSF over all edges | Must restart Prim from every unvisited vertex to build MSF |

**Warning:** with Prim, never run only from vertex 0 and claim you have a spanning forest for **all** components. On a disconnected graph, a single-source Prim run touches only vertex 0's component.

When implementing Prim with `PriorityQueue`, stale edge/key entries may sit in the queue. You need in-tree checks and proper update policies. That is a mechanism of **Prim**, not a reason to forbid negative weights.

### Why Shouldn't You Arbitrarily "Add a Constant to Remove Negative Weights"?

For a connected graph with `n` vertices, **every spanning tree has exactly `n−1` edges**. Adding the same constant `C` to **every edge** increases every spanning tree's weight by exactly \((n-1)C\), preserving the relative order of spanning tree costs.

Similarly, in a graph with `c` components, every **full spanning forest** has `n−c` edges, so adding a constant to every edge adds \((n-c)C\) to every MSF's sum. Mathematically this is a **valid transformation** as long as structure is unchanged and no numeric overflow occurs.

Still, Kruskal/Prim **do not need** this shift; adding `C` can cause integer overflow and obscure original data. Never use weight shifting to "patch" an algorithm that is actually broken in its cycle checks.

## 12. Complexity

Let `n` be the vertex count and `m` be the undirected edge count **including parallel edges and self-loops**.

In Java:
1. Validate and normalize each edge: **`O(m)`**.
2. Sort edges by `(weight, endpoints, ID)`: **`O(m log m)`**.
3. Initialize DSU: **`O(n)`**.
4. Scan `m` edges, each performing `find`/`union` in amortized **`O(α(n))`**: total **`O(mα(n))`**.
5. Record chosen edges and accumulate total: `O(n)`, since an MSF selects at most `n−c≤n−1` edges for `n≥1`.

Total time:

\[
\boxed{O(m\log m+m\alpha(n)+n).}
\]

For `m≥2` and sufficiently large graphs, sorting usually dominates; commonly written **`O(m log m)`** plus DSU cost.

Memory:
- Copy of edge array for sorting: `O(m)`.
- DSU `parent`/`size`: `O(n)`.
- Selected edge list: `O(n)`.
- Total **`O(m+n)`**, excluding temporary library sort buffer if JVM internals are counted closely.

**Negative weights do not alter complexity.** Duplicate and parallel edges increase `m`, raising sort/scan time; DSU still rejects cycle-forming edges in nearly constant amortized time.

## 13. Independent Verification via Brute Force on Small Edge Counts

To check Kruskal for small `n`, **enumerate all edge subsets** and find the minimum spanning forest cost directly from the definition.

First compute the original component count \(c\) of `G` **ignoring weights**. An edge subset `F` is a valid spanning forest when:
1. `F` contains only edges from the input graph.
2. `F` is acyclic (DSU checks while iterating `F`).
3. `F` has exactly \(n-c\) edges.
4. Components in `F` **match the original connected components** (checkable via component count equaling `c` together with acyclicity and `F⊆E`).

For each valid `F`, compute total weight. The **minimum value** across all valid `F` is the oracle answer.

~~~text
baseComponents = countComponents(G ignoring weights)
best = +INF

for every subset F of edge IDs:
    if size(F) != n - baseComponents:
        continue

    dsu = new DSU(n)
    total = 0
    valid = true

    for each edge e in F:
        if not dsu.union(e.u, e.v):
            valid = false      // Cycle, including self-loop.
            break
        total += e.weight

    if valid and dsu.componentCount == baseComponents:
        best = min(best, total)

compare(best, kruskalTotal)
~~~

With 13 edges in the main example, there are at most \(2^{13}=8192\) subsets to check — small enough as a test reference. This method grows exponentially in **`m`** and cannot be used on large inputs.

**Important:** brute force must **retain edge IDs** if the data is a multigraph. Stripping "duplicate-endpoint rows" before running the oracle can skew ID-based MST counts, even when the optimal value happens not to change.

### Verifying Invariants Directly on Output

- Each chosen edge has a valid ID, appearing at most once.
- No chosen edge has `u==v`.
- Chosen edges form no cycles; every DSU `union` succeeds.
- Chosen edge count equals **`n−components`**.
- Sum of chosen edge weights **equals `totalWeight`**, even when negative.
- If `hasSpanningTree=true` and `n>0`, `selected` has `n−1` edges.
- If `n=0`, the result is an empty forest per convention.
- Reordering input edges **never changes the optimal total**; chosen IDs/edges under ties may vary.

## 14. Common Mistakes

1. **Forbidding negative weights by confusing with Dijkstra.** Kruskal and Prim work with negative weights; proofs rely on cuts.
2. **Picking all negative edges first and dropping positive ones later.** Can create negative cycles and cease to be a spanning tree.
3. **Picking a negative self-loop because it is cheapest.** Self-loops always create cycles and connect no two vertices.
4. **Deduplicating all edges sharing endpoints without inspecting weights.** If one costs 5 and another −1, dropping the cheaper one breaks the MST.
5. **Deduplicating records completely when counting solutions by ID.** Loses distinct physical edge choices.
6. **Treating `(u,v)` and `(v,u)` as different edge types in undirected graphs** when deduplicating records; endpoints must be normalized.
7. **Confusing duplicate input records with true parallel edges.** Data-cleaning rules must follow input semantics.
8. **Not checking cycles with DSU before adding an edge.** A second parallel edge forms a length-2 cycle.
9. **Sorting only by weight while tests demand one exact ID set** without defining tie-breaking. Use deterministic rules or test validity/total.
10. **Believing equal-weight edges guarantee multiple MSTs.** Many graphs still have a unique MST.
11. **Believing a tie-breaking comparator creates a mathematically unique MST.** It merely chooses one deterministic solution.
12. **Subtracting `long` weights in a comparator**, risking overflow and misordering negative/positive edges.
13. **Initializing `total` to 0 and clamping away negative totals**, breaking minimization with negative edges.
14. **Ignoring disconnected graphs** and claiming a graph-wide spanning tree exists. Return an MSF or report no global MST.
15. **Stopping Kruskal at `n−1` edges even when disconnected.** With `c>1`, the MSF has only `n−c` edges; scan all edges or know `c` first.
16. **Treating an empty forest as an optimal MSF simply because its sum is smaller than a full forest.** An MSF must span every original component.
17. **Treating endpoints of negative edges specially.** Edge cost decides sort order, whereas DSU decides acceptance.
18. **Confusing minimum spanning tree with shortest-path tree.** The two problems optimize different objectives.
19. **Failing to handle `n=1` edge case.** A single-vertex spanning tree has 0 edges and total 0, even with self-loops.
20. **Using `int` for totals when weights can be large/negative**, risking overflow; use `long` with `Math.addExact`/`BigInteger`.
21. **Keeping input edge orientation while tie-breaking inconsistently.** Normalize min/max for undirected graphs.
22. **Dropping edge IDs when multiple identical edges exist** and wanting to reconstruct or verify exact chosen edges.
23. **Testing only connected graphs with distinct positive weights.** Misses nearly all bugs involving negatives, parallels, ties, and forests.
24. **Treating a negative MST total as an error.** A negative value is completely valid if the chosen weights sum negative.

## 15. Cases Worth Testing

| Input | What to verify |
|---|---|
| Three vertices with weights `−3, 0, 4` | MST uses `−3` and `0`, total `−3` |
| Two vertices with two equal-weight edges | Picks exactly one; total equals that weight |
| Two vertices with edges `−1` and `3` | Picks `−1` edge |
| Self-loop of weight `−100` | Never selected |
| Triangle of three negative edges | Picks only two edges, never the full cycle |
| Square of weight-1 edges | Multiple MSTs, each with 3 edges, total 3 |
| A path with equal-weight edges | Can still have a unique MST |
| Edgeless graph with `n=3` | MSF has 3 single-vertex trees, 0 edges, total 0 |
| Empty graph `n=0` | 0 components, 0 edges; no spanning tree per API convention |
| One vertex with negative self-loop | MST has one vertex, 0 edges, total 0 |
| Cluster with negative edges + isolated vertex | MSF optimal per component, no shared MST |
| Permuted input line order | Total unchanged; IDs may change |
| Multiple equal-weight edges in a cycle | Selected edges depend on tie-breaking, total must match |
| Edge sum exceeding `long` range | Overflow detected, never returns wrapped total |

When possible, verify Kruskal against **two independent oracles**: **Prim** on the same data and **brute force** on very small graphs. Compare totals and forest validity without forcing matching ID lists under ties.

### Quick Reasoning Questions

**Question 1.** Does Kruskal require all weights to be non-negative?

**Answer:** No. It only needs weight comparison order and safe-edge selection across cuts. Negative edges are valid.

**Question 2.** If a self-loop weighing `−100` appears first in the sorted list, must it be picked?

**Answer:** No. Both endpoints are the same vertex, so `DSU.union(u,u)` cannot connect two components; self-loops never belong to a tree.

**Question 3.** Two parallel edges `u--v` have weights `−2` and `5`; which can be chosen first?

**Answer:** Kruskal inspects `−2` first and picks it if `u,v` are still in disjoint components. Edge `5` is later skipped because they are already connected.

**Question 4.** Can two identical parallel edges both enter an MST simultaneously?

**Answer:** No, if they connect the same two vertices in an undirected graph. Once one connects the two DSU sets, the other forms a cycle and is skipped.

**Question 5.** If all four edges of a square have weight 1, what is the MST total?

**Answer:** 3, because three edges are needed to connect four vertices and each costs 1. Multiple edge sets sum to 3.

**Question 6.** If two edges have the same weight, is the MST guaranteed non-unique?

**Answer:** No. A path graph has exactly `n−1` edges, so every edge is mandatory even if weights tie.

**Question 7.** In the 8-vertex, 3-component example, how many edges does the MSF have?

**Answer:** `n−c=8−3=5`; the optimal total is `−4`.

**Question 8.** What ensures Kruskal returns the same ID-based output across runs?

**Answer:** Fixing the sort key (weight, normalized endpoints, ID), consistent edge-ID numbering, and consistent parallel-edge handling.

**Question 9.** Is running Prim from one vertex on a disconnected graph enough to find an MSF?

**Answer:** No. You must restart on remaining unvisited components or write a loop covering every vertex.

**Question 10.** Can records with the same `u,v,w` be deduplicated before computing the MST value?

**Answer:** If they are purely duplicate cost/connectivity records, **the optimal value** stays unchanged. Never do so when edge IDs and physical solution counts are part of the problem.

**Question 11.** Why use `Math.addExact` for `long` total weight?

**Answer:** To catch when the sum overflows `long`. Overflow can flip negative to positive or vice versa, causing inaccurate cost reporting.

**Question 12.** If a lightest edge crossing a cut weighs `−7`, does the exchange argument still hold?

**Answer:** Yes. We only need `−7≤w(f)`; replacing `f` with a no-heavier edge never increases the total. Negative signs do not affect the reasoning.

**Takeaway:** Minimum spanning trees require **connecting each component fully without cycles**. **Negative weights do not break Kruskal/Prim**. **Parallel edges and duplicate records** must be interpreted by ID and data semantics; **self-loops are always excluded**. **Equal-weight edges can produce multiple MSTs**, so distinguish **optimal value**, **solution uniqueness**, and **tie-breaking rules for deterministic output**.
