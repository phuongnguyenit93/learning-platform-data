# Uniqueness and Multiple Optimal Spanning Trees

A **minimum spanning tree (MST)** of a **connected, weighted, undirected graph** is a tree using all vertices, having exactly `V−1` edges, and achieving the **minimum total edge weight** among all spanning trees. A graph may have a **unique MST** or **multiple distinct MSTs sharing the same optimal total weight**. Asking about "uniqueness" is not merely asking about the total weight: an algorithm must verify **no other edge set** also forms a spanning tree at that exact optimal cost.

A common misconception is that **equal-weight edges automatically make the MST non-unique**. **Pairwise distinct** edge weights guarantee a unique MST, yet that condition is **sufficient, not necessary**. Conversely, two distinct spanning trees can share the same total weight even if Kruskal or Prim always returns one fixed edge set due to tie-breaking.

This lesson belongs to the **Spanning Trees** group. We will establish precise definitions; use the **cut property** and **cycle property** to explain edge choices; prove the edge-exchange criterion; test uniqueness via **Kruskal processing entire equal-weight groups**; write a standalone **Java 17+** program supporting **parallel edges**, **self-loops**, **negative weights**, and disconnected graphs; distinguish finding one MST, testing for multiple MSTs, and **counting MSTs**; and conclude with an independent brute-force test suite.

**Goals:** state when an MST is unique; recognize tied-weight cases that remain unique; explain why a non-MST edge can swap with a tree-path edge while keeping the sum unchanged; understand graph contraction over lighter edges in Kruskal; implement an algorithm detecting multiple MSTs in `O(E log E)` plus DSU operations; and handle graphs with no spanning tree.

## 1. Problem Model and the Meaning of "Distinct"

Consider an undirected graph `G=(V,E)` with `n=|V|≥1` vertices numbered `0..n−1` and `m=|E|` edges. Each edge `e` joins two endpoints `u,v` with weight `w(e)`; weights may be negative, zero, or positive. In the general model we allow **parallel edges** between the same vertex pair and **self-loops** joining a vertex to itself.

A **spanning tree** `T` satisfies:

1. Contains **all `n` vertices**.
2. Has exactly **`n−1` edges**.
3. **Connected**.
4. **Acyclic**.

Any three compatible structural conditions imply the fourth, yet when testing it is best to check connectivity and acyclicity. The weight of `T` is:

**`W(T)=Σ_{e∈T}w(e)`.**

An **MST** satisfies `W(T)=min_{T' is a spanning tree} W(T')`.

### Multiple MSTs Mean Multiple Optimal **Edge Sets**

If there exist two **distinct** edge sets `T₁≠T₂`, both spanning trees and both achieving the minimum weight, then the graph has **multiple MSTs**. They need not differ in total weight: **tying at the optimal cost** is precisely what creates multiple solutions.

For **parallel edges**, we assign each edge a **unique ID** by input position. Two edges with the same endpoints and weight still count as two distinct edge objects; picking edge ID 0 vs. ID 1 produces two different spanning trees even though the drawn endpoint pairs look identical. If a problem treats duplicate parallel edges as indistinguishable, the solution-counting definition must be adjusted accordingly.

A **self-loop** cannot belong to a spanning tree because it forms a length-one cycle while adding no connectivity. Therefore even a very cheap negative self-loop **never** enters an MST. Conversely, a negative edge joining two distinct components can be completely valid in an MST.

### Graph Connectivity Condition

If `n>1` and the graph is disconnected, **no spanning tree covers all vertices**, so there is **no MST** for the whole graph. The question "is the MST unique or multiple?" **has no subject to evaluate**. One may use a **minimum spanning forest (MSF)** for the connected components, yet that is a different problem and must be stated clearly.

The Java program below returns status **DISCONNECTED** instead of labeling a forest an MST. For **`n=1`**, the spanning tree has one vertex and **zero edges**, total weight 0; that is the unique spanning tree, even if the input contains self-loops.

## 2. Three Key Intuitive Examples

### 2.1. Triangle with All Edges Equal to 2

Given three vertices `0,1,2` and edges with IDs:

- `e₀=(0,1,2)`.
- `e₁=(1,2,2)`.
- `e₂=(0,2,2)`.

Every spanning tree must choose two of the three edges, so each has weight **4**:

| MST | Chosen edges | Total |
|---|---|---:|
| `T₁` | `{e₀,e₁}` | 4 |
| `T₂` | `{e₀,e₂}` | 4 |
| `T₃` | `{e₁,e₂}` | 4 |

There are **3 distinct MSTs**. Kruskal may return `{e₀,e₁}` due to ID order, yet that does not make the MST unique.

### 2.2. Multiple Equal Edges Yet the MST Is Still Unique

Given four vertices with edges:

- `e₀=(0,1,1)`, `e₁=(0,2,1)`, `e₂=(0,3,1)`.
- `e₃=(1,2,3)`, `e₄=(2,3,4)`.

The three weight-1 edges form a star tree connecting all vertices. Optimal total is **3**, and **only tree `{e₀,e₁,e₂}` achieves sum 3**: replacing any weight-1 edge with weight 3 or 4 increases the sum, while adding a new edge without removing an old one creates a cycle.

This example proves: **having equal-weight edges** is not enough to conclude multiple MSTs exist. Those edges must actually offer alternative swaps in the graph.

### 2.3. Two Equal Parallel Edges

Two vertices `0,1`, two distinct edges:

- `e₀=(0,1,5)`.
- `e₁=(0,1,5)`.

A spanning tree needs just one edge. Picking `e₀` or `e₁` both give total **5** ⇒ **2 MSTs** by edge ID. In a multigraph, two parallel edges form a cycle of length two in the exchange argument; a temporary DSU must detect this competition.

## 3. Cut Property: When Is an Edge Forced?

A **cut** partitions the vertices into two non-empty sets `S` and `V\S`. An edge **crosses the cut** if one endpoint is in `S` and the other is in `V\S`.

**Cut property:** if an edge `e` has weight **smallest and strictly less than every other edge crossing a cut**, `e` must belong to **every MST**.

Proof by exchange:

1. Suppose an MST `T` does not contain `e`.
2. Adding `e` to `T` creates **a cycle**.
3. The path in `T` between `e`'s endpoints must cross the cut at least once, so the cycle contains an edge `f` in `T` that also crosses the cut.
4. Because `e` is the **unique cheapest** edge across the cut, `w(e)<w(f)`.
5. Replacing `f` with `e` produces a spanning tree lighter than `T`, contradicting `T`'s optimality.

Thus `e` is mandatory in every MST.

### What If Multiple Edges Tie for Lightest Across the Cut?

When `e` merely **ties for smallest**, the cut property tells us there is an MST containing `e` under standard conditions, yet **we cannot conclude every MST must contain `e`**. Nor does it mean all tied edges can simultaneously lie in the same MST: they might form a cycle.

In the triangle with three weight-2 edges: for cut `{0}|{1,2}`, edges `0–1` and `0–2` tie for lightest. Picking either still preserves a path to an MST; neither edge is forced in **all** three MSTs.

In the star example, cut `{1}|{0,2,3}` has edge `0–1` of weight 1 and `1–2` of weight 3; thus `0–1` is uniquely lightest and **mandatory**. Similarly for the other leaves; all three weight-1 edges are simultaneously forced, making the MST unique.

## 4. Cycle Property: Which Edge Cannot Be Chosen?

For any cycle `C`, if edge `e` is the **unique heaviest edge** in `C`, `e` **belongs to no MST**.

Reason: if a spanning tree `T` contained `e`, deleting `e` splits the tree into two parts; because `C` has another path joining `e`'s endpoints without using `e`, some edge `f` on that detour crosses between the two tree parts. Every other edge on `C` is lighter than `e`, so replacing `e` with `f` creates a lighter spanning tree, contradicting optimality.

If **multiple edges tie for heaviest** on a cycle, they cannot be excluded solely via the strict cycle property. Different tied edges may appear in different MSTs.

**Quick comparison:**

- **Unique lightest** edge of a cut ⇒ belongs to **every MST**.
- **Unique heaviest** edge on a cycle ⇒ belongs to **no MST**.
- Tied edges on cuts/cycles ⇒ need further analysis; do not automatically imply multiple MSTs.

### Do Negative Weights Change These Theorems?

No. The proofs rely only on weight comparison order and edge replacement in trees, so they hold for negative, zero, and positive values. Never select a negative self-loop, as it remains a cycle and adds no vertex connectivity.

## 5. Distinct Weights: Sufficient, Not Necessary

**Theorem:** if all edges of a connected undirected graph have **pairwise distinct** weights, the MST is **unique**.

One proof via cuts: run Kruskal. At every step, the chosen edge weighs strictly less than every other remaining edge capable of joining the two sides of the corresponding cut; due to distinct weights, that edge is strictly lightest across the cut and forced in every MST. Repeating for `n−1` edges yields a unique tree.

**Never reverse the implication:**

- "All weights distinct ⇒ unique MST": **true**.
- "Unique MST ⇒ all weights distinct": **false** (e.g., the three-edge weight-1 star).

Many edges may share weights while **none creates an equal-cost exchange**, leaving the MST unique.

### When Equal-Weight Edges Do Not Interact

If two equal-weight edges lie in **different parts of the graph and are both mandatory** to connect vertices, they do not compete with one another. From Kruskal's viewpoint, the equal-weight group after contracting lighter components may still be an **acyclic forest**. That is precisely the criterion implemented in the next section.

## 6. Edge-Exchange Criterion: Testing Directly from One MST

Suppose `T` is **any MST** of a connected graph. For each edge **`e=(u,v)`** not in `T` with **`u≠v`**, there is a **unique simple path** `P_T(u,v)` in `T` joining `e`'s endpoints.

Define:

**`M_T(u,v)=max_{f∈P_T(u,v)} w(f)`.**

Adding `e` to `T` creates a cycle consisting of `e` plus path `P`. Removing an edge `f` on that path restores a spanning tree with weight:

**`W(T−f+e)=W(T)−w(f)+w(e)`.**

Since `T` is already an MST, no replacement can decrease the total. Picking a heaviest `f` on `P` implies:

**`w(e)≥M_T(u,v)`** for every non-MST edge `e`.

This also tests optimality of `T`: if any non-tree edge `e` has `w(e)<M_T(u,v)`, then `T` **cannot be an MST**, because swapping makes the tree lighter.

### Exact Criterion for Uniqueness

Given a verified MST `T`:

- If there exists a non-tree edge `e`, not a self-loop, satisfying **`w(e)=M_T(u,v)`**, then **the MST is not unique**. We can swap `e` for a heaviest edge on `P` to get a different tree with the same sum.
- If **every non-tree edge `e`** satisfies **`w(e)>M_T(u,v)`**, then **`T` is the unique MST**.
- The case `w(e)<M_T(u,v)` proves `T` is **suboptimal**, not merely "multiple MSTs."

**Note on self-loops:** `e=(u,u)` forms no valid exchange cycle with another tree edge; path `P_T(u,u)` is empty. **Skip self-loops** in the `M_T` check.

### Proof of "No Equality ⇒ Unique"

Suppose for every non-tree edge `e`, `w(e)>M_T(e)`. Take any edge `f` of `T`. Removing `f` splits the tree into two parts `S` and `V\S`. Every non-tree edge crossing this cut has `f` on its path `P_T(e)`. Hence for each of them:

`w(e)>M_T(e)≥w(f)`.

Thus `f` is the **unique lightest edge across the cut** (since `T` itself has only `f` crossing this fundamental cut). By the cut property, `f` belongs to **every MST**. Every `f` in `T` is forced, so every MST must contain the exact edge set `T`; `T` is unique.

**The equality direction** uses direct edge replacement and needs no complex theorem: when `w(e)=w(f)`, the new tree `T'=T−f+e` has sum `W(T)` and differs from `T` by edge ID.

### Constructing a Second MST Witness

You can proceed as follows:

1. Run Kruskal to get an MST `T` and mark chosen edge IDs.
2. For each non-tree edge `e=(u,v)` (skipping self-loops), find the unique path from `u` to `v` in `T`.
3. Find an edge `f` of **maximum weight** along that path.
4. If `w(e)=w(f)`, return both trees: `T` and `T−f+e`.

Finding paths with BFS/DFS per non-tree edge takes **`O(V)`** per `e`, **`O(EV)`** total after building the MST. With many queries, **LCA/binary lifting** can preprocess the tree to query max path weight in `O(log V)` per `e`, bringing checking time to **`O((V+E)log V)`** after tree construction.

**However:** if only a boolean "unique or not" is needed, there is a faster and cleaner check directly inside Kruskal: examine **each entire equal-weight edge group simultaneously**.

## 7. Kruskal and the Tie-Breaking Order Problem

**Kruskal** sorts edges in ascending weight order. Initially each vertex is its own component in **DSU/Union-Find**. For each edge `e=(u,v)`, if the endpoints lie in different components, add `e` to the forest and merge them; if already in the same component, skip `e` as cycle-forming.

By the cut property, Kruskal returns an MST when the graph is connected, taking mainly `O(E log E)` for sorting plus near-linear DSU operations.

### Why Is Kruskal's Output Only "One MST"?

When edges share the same weight, sorting may break ties by:

- Edge ID;
- input order;
- endpoint order;
- sorting behavior when a comparator returns 0.

A fixed choice lets the program print a **reproducible** tree, yet gives no proof that **no other choice exists**. In the equal-weight triangle, an ID comparator always picks `e₀` then `e₁`, yet `e₂` can freely replace `e₀` or `e₁` without changing the sum.

### Dangerous Mistake: Does `union=false` Mean "Multiple MSTs"?

No. An edge skipped by Kruskal may have been rejected because it is **strictly heavier**. For example, triangle `1,2,3`: Kruskal picks `1` and `2`; edge `3` has endpoints already connected so `union=false`, yet swapping it in increases the sum. The MST is still unique.

Even when an equal-weight edge is inspected after DSU has already unioned other edges **in the same weight group**, looking at an isolated `union=false` is still insufficient unless you distinguish it from edges already joined by **strictly lighter weight groups**. To test uniqueness, you must snapshot the DSU state **before** processing the entire weight-`w` group.

## 8. Equal-Weight Edge-Group Criterion

This checks for multiple MSTs directly inside Kruskal without path-max queries.

Suppose all edges of weight **less than `w`** have been processed. The main DSU now represents the connected components achievable using only edges of weight `<w`. Temporarily **contract each main-DSU component into a super-vertex**.

Consider all edges of weight **exactly `w`**:

- If both endpoints are already in the **same main-DSU component**, discard the edge from group `w`'s contracted graph: its endpoints are already connected by cheaper edges. This edge creates no equal-cost alternative in an MST.
- If the endpoints belong to **different main-DSU components**, add an edge between the corresponding super-vertices.
- Keep **each original edge with its own ID**, including parallel edges; never deduplicate these edges.

The resulting multigraph is called **`H_w` — the contracted multigraph of equal-weight edges after contracting lighter edges**.

### Key Theorem

For a connected original graph:

**The MST is unique ⇔ for every weight group `w`, the multigraph `H_w` is acyclic.**

Equivalently, **if there exists a weight group `w` where `H_w` contains a cycle, then multiple MSTs exist**.

Here cycles in a **multigraph** include **two parallel edges** connecting the same pair of super-vertices. Self-loops or edges whose endpoints already lie in the same lighter component do not count as competing edges in `H_w`.

### Why Do Cycles in `H_w` Cause Multiple MSTs?

Within a weight-`w` group, Kruskal must pick enough edges to connect the vertices of each connected component of `H_w` without creating cycles. Every edge in the group has the **exact same weight**, so:

- If `H_w` is a forest, every edge in it must be chosen to achieve the group's connectivity before moving to heavier weights; there is no alternative choice.
- If `H_w` contains a cycle, we can pick **different spanning forests** within the same connected component of the group, each using the same number of edges and same total weight `w · edge_count`. Those choices can all be extended across heavier weight groups into distinct MSTs.

This is the exact same edge-exchange principle executed **simultaneously by weight level**, without needing to build the whole tree first and query paths.

### Detecting Cycles in `H_w` with a Temporary DSU

For each weight-`w` edge group:

1. Keep the **main DSU** untouched, reflecting only groups with weight `<w`.
2. Use the main DSU to look up representatives for both endpoints of each edge in group `w`.
3. If the representatives differ, add the representative pair to `H_w`'s edge list.
4. **Coordinate-compress** the representatives appearing in the group into temporary indices `0..k−1`.
5. Create a **fresh temporary DSU** solely for `H_w`.
6. For each edge in `H_w`, if `temp.union(a,b)` returns **false**, this edge closes a cycle ⇒ **multiple MSTs exist**.
7. **Only after checking the entire group**, iterate over the real weight-`w` edges and `union` them into the **main DSU** to continue Kruskal.

The critical rule is **never union into the main DSU before mapping all representative pairs in the same weight group**. Doing so early could make a later edge appear "already connected by lighter edges" when it was actually connected only by an equal-weight edge whose competition we needed to test.

## 9. Tracing Weight Groups on Examples

### 9.1. Equal-Weight Triangle

At `w=2`, the main DSU has connected no vertices yet. `H_2` has three super-vertices `0,1,2` and three edges:

`0−1, 1−2, 0−2`.

Temporary DSU:

- `union(0,1)` ⇒ true.
- `union(1,2)` ⇒ true.
- `union(0,2)` ⇒ false: cycle detected.

Result: **MULTIPLE**. The main DSU then proceeds with normal Kruskal, picking two edges for one concrete MST.

### 9.2. Star with Three Weight-1 Edges

In group `w=1`, `H_1` is the three edges:

`0−1, 0−2, 0−3`.

All temporary DSU unions succeed, no cycles: it is a tree. The main DSU picks all three edges, connecting all four vertices.

When reaching `w=3` or `4`, endpoints of `1−2` and `2−3` already lie **in the same component of lighter edges**, so they never enter `H_3` or `H_4`. No group contains a cycle ⇒ **UNIQUE**.

### 9.3. Two Parallel Edges

Two edges with distinct IDs both join `0` and `1` with weight 5. In `H_5` there are **two parallel edges**, and:

- temporary union of first edge ⇒ true.
- temporary union of second edge ⇒ false.

Result: **MULTIPLE**. Collapsing pair `(0,1)` before running the temporary DSU would **erase the information** that two distinct edge choices exist and falsely report unique.

### 9.4. Cycle of Equal-Weight Edges Plus Heavy Diagonal

Given square:

`e₀=(0,1,1)`; `e₁=(1,2,1)`; `e₂=(2,3,1)`; `e₃=(3,0,1)`,

and diagonal `e₄=(0,2,3)`.

Group `w=1` contains a 4-edge cycle ⇒ multiple MSTs. Each MST picks **three of the four edges**, total **3**, giving four MSTs from the four ways to omit one cycle edge. The weight-3 diagonal creates no extra optimal MST. The algorithm can still return edge IDs `[0,1,2]` as one MST to print.

## 10. Why Is the Weight-Group Check Correct?

We prove this via Kruskal's invariant and the cut property.

**Invariant after processing all edges `<w`:** the main DSU groups exactly the connected components of the subgraph containing only edges of weight `<w`. Even though Kruskal skipped some cycle-forming edges, every edge lighter than `w` was examined; every edge joining distinct components merged them. Thus the DSU captures exact reachability using lighter edges.

**Role of group `w`:** after contracting components lighter than `w`, all edges available to connect these super-vertices without raising the weight threshold lie in `H_w`. To achieve an MST, we must use the minimum number of edges to connect each connected component of `H_w` into one component before considering heavier edges. That means choosing a **spanning forest** of `H_w`.

**If `H_w` is a forest:** it has no redundant edges; connecting all super-vertices within each component at threshold `w` requires taking **all** of its edges. There is no choice at weight `w`.

**If `H_w` contains a cycle:** we can omit a different edge on the cycle, forming distinct forests that achieve the exact same connectivity with the same total weight. Subsequent weight groups only "see" that the super-vertices are connected, regardless of which equal-weight edges were used, so each choice extends to a distinct MST with the same sum.

Induction over weight groups `w` shows the MST is unique precisely when **no group contains a cycle**. If the original graph is **disconnected**, the same check determines uniqueness of a **minimum spanning forest**, yet this lesson's program intentionally reports **DISCONNECTED** because no graph-wide MST exists.

### Do Not Reuse One Temporary DSU Across Groups

Group `w`'s temporary DSU simulates cycles **among current components** using only edges of weight `w`. For the next group `w'`, a fresh temporary DSU must be created; reusing old state would create false cross-group cycles. The main DSU is the opposite: it must persist across groups to record connections built from lighter edges.

## 11. Complete Java 17+: Kruskal Checking Uniqueness

The program below returns one of three statuses:

- **UNIQUE:** the graph is connected and has only one MST by edge ID.
- **MULTIPLE:** the graph is connected and has multiple MSTs; the program still returns **one** concrete optimal edge set.
- **DISCONNECTED:** no spanning tree exists for all `n` vertices; `weight=none`, `edgeIds=[]`.

**Implementation features:**

- Takes vertex count `n≥1` and undirected `Edge(u,v,weight)` records. Each edge gets an ID by argument position.
- Sorts ascending by weight using `Long.compare`, breaking ties by ID via `Integer.compare` for stable output.
- Main DSU selects edges of one MST; temporary DSU only checks cycles within `H_w`.
- Uses `HashMap` to compress main-DSU representatives into temporary indices per group.
- **Does not deduplicate** parallel edges; self-loops are skipped because both endpoints share one component.
- Uses `BigInteger` to sum weights without `long` overflow, even with large negative weights.
- Rejects `n≤0`, null edges array, null entries, or out-of-range endpoints with `IllegalArgumentException`.
- For `n=1`, the MST is the empty edge set with weight 0 and is unique.

Save as **`UniqueMstDemo.java`**:

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class UniqueMstDemo {
    private record Edge(int u, int v, long weight) {}
    private record IndexedEdge(int id, int u, int v, long weight) {}

    private enum Status {
        UNIQUE, MULTIPLE, DISCONNECTED
    }

    private record Result(
            Status status,
            BigInteger totalWeight,
            List<Integer> edgeIds) {}

    private static final class DSU {
        final int[] parent;
        final int[] size;
        int components;

        DSU(int n) {
            parent = new int[n];
            size = new int[n];
            components = n;
            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
            }
        }

        int find(int v) {
            while (parent[v] != v) {
                parent[v] = parent[parent[v]];
                v = parent[v];
            }
            return v;
        }

        boolean union(int a, int b) {
            a = find(a);
            b = find(b);
            if (a == b) {
                return false;
            }
            if (size[a] < size[b]) {
                int temp = a;
                a = b;
                b = temp;
            }
            parent[b] = a;
            size[a] += size[b];
            components--;
            return true;
        }
    }

    // Assign a compact ID to a component representative.
    private static int compact(
            Map<Integer, Integer> map, int representative) {
        Integer existing = map.get(representative);
        if (existing != null) {
            return existing;
        }
        int next = map.size();
        map.put(representative, next);
        return next;
    }

    static Result solve(int n, Edge... inputEdges) {
        if (n <= 0 || inputEdges == null) {
            throw new IllegalArgumentException("Invalid graph size/edges");
        }

        List<IndexedEdge> edges = new ArrayList<>();
        for (int id = 0; id < inputEdges.length; id++) {
            Edge e = inputEdges[id];
            if (e == null || e.u() < 0 || e.u() >= n
                    || e.v() < 0 || e.v() >= n) {
                throw new IllegalArgumentException(
                        "Invalid undirected edge");
            }
            edges.add(new IndexedEdge(
                    id, e.u(), e.v(), e.weight()));
        }

        // Never compare long weights by subtraction: it may overflow.
        edges.sort(Comparator
                .comparingLong(IndexedEdge::weight)
                .thenComparingInt(IndexedEdge::id));

        DSU main = new DSU(n);
        BigInteger total = BigInteger.ZERO;
        List<Integer> selected = new ArrayList<>();
        boolean unique = true;
        int i = 0;

        while (i < edges.size()) {
            int j = i + 1;
            long weight = edges.get(i).weight();
            while (j < edges.size()
                    && edges.get(j).weight() == weight) {
                j++;
            }

            // IMPORTANT: main DSU is still the state from weights < w.
            Map<Integer, Integer> compressed = new HashMap<>();
            List<int[]> projected = new ArrayList<>();
            for (int k = i; k < j; k++) {
                IndexedEdge e = edges.get(k);
                int rootU = main.find(e.u());
                int rootV = main.find(e.v());
                if (rootU == rootV) {
                    continue; // Already joined with cheaper edges.
                }
                int a = compact(compressed, rootU);
                int b = compact(compressed, rootV);
                projected.add(new int[] {a, b});
            }

            // Detect cycles in the contracted SAME-WEIGHT multigraph.
            DSU temporary = new DSU(compressed.size());
            for (int[] pair : projected) {
                if (!temporary.union(pair[0], pair[1])) {
                    unique = false;
                }
            }

            // Only NOW update the main DSU using this weight group.
            for (int k = i; k < j; k++) {
                IndexedEdge e = edges.get(k);
                if (main.union(e.u(), e.v())) {
                    selected.add(e.id());
                    total = total.add(
                            BigInteger.valueOf(e.weight()));
                }
            }

            i = j;
        }

        if (main.components != 1) {
            return new Result(
                    Status.DISCONNECTED, null, List.of());
        }
        return new Result(
                unique ? Status.UNIQUE : Status.MULTIPLE,
                total, List.copyOf(selected));
    }

    private static void show(String name, int n, Edge... edges) {
        Result result = solve(n, edges);
        String weight = result.totalWeight() == null
                ? "none" : result.totalWeight().toString();
        System.out.println(name + ": status=" + result.status()
                + ", weight=" + weight
                + ", edgeIds=" + result.edgeIds());
    }

    public static void main(String[] args) {
        show("Unique ties", 4,
                new Edge(0, 1, 1), new Edge(0, 2, 1),
                new Edge(0, 3, 1), new Edge(1, 2, 3),
                new Edge(2, 3, 4));

        show("Equal triangle", 3,
                new Edge(0, 1, 2), new Edge(1, 2, 2),
                new Edge(0, 2, 2));

        show("Parallel", 2,
                new Edge(0, 1, 5), new Edge(0, 1, 5));

        show("Equal square", 4,
                new Edge(0, 1, 1), new Edge(1, 2, 1),
                new Edge(2, 3, 1), new Edge(3, 0, 1),
                new Edge(0, 2, 3));

        show("Disconnected", 4,
                new Edge(0, 1, 1), new Edge(2, 3, -2));

        show("Negative weights", 3,
                new Edge(0, 1, -5), new Edge(1, 2, -2),
                new Edge(0, 2, 4));

        show("Self loop", 2,
                new Edge(0, 0, -100), new Edge(0, 1, 3));

        show("One vertex", 1,
                new Edge(0, 0, -7));
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac UniqueMstDemo.java
java UniqueMstDemo
~~~

**Exact stdout output:**

~~~text
Unique ties: status=UNIQUE, weight=3, edgeIds=[0, 1, 2]
Equal triangle: status=MULTIPLE, weight=4, edgeIds=[0, 1]
Parallel: status=MULTIPLE, weight=5, edgeIds=[0]
Equal square: status=MULTIPLE, weight=3, edgeIds=[0, 1, 2]
Disconnected: status=DISCONNECTED, weight=none, edgeIds=[]
Negative weights: status=UNIQUE, weight=-7, edgeIds=[0, 1]
Self loop: status=UNIQUE, weight=3, edgeIds=[1]
One vertex: status=UNIQUE, weight=0, edgeIds=[]
~~~

### Explaining Each Line

**Unique ties:** three equal weight-1 edges form a star, with no equal-value edges able to swap in while keeping a spanning tree. Unique MST of total 3, IDs `[0,1,2]`.

**Equal triangle:** three weight-2 edges form a cycle; omitting any one leaves a spanning tree of total 4. Kruskal picks the first two IDs, yet **3** optimal trees exist.

**Parallel:** two edges share endpoints and weight yet have distinct IDs. Picking ID 0 or ID 1 both yield weight 5 ⇒ multiple MSTs.

**Equal square:** four weight-1 edges form a cycle, each tree picking three edges. The weight-3 diagonal is too heavy for any MST, so optimal total is 3 with multiple MSTs.

**Disconnected:** two separate components cannot form one tree covering all four vertices; no MST exists so `weight=none`, even though Kruskal internally picks two forest edges.

**Negative weights:** edges `−5` and `−2` connect all three vertices for total `−7`; the remaining weight-4 edge has no equal-cost swap. Unique MST.

**Self loop:** edge `0–0` despite weight `−100` adds no tree connectivity; edge `0–1` of weight 3 is the unique MST. The self-loop is completely skipped in the contracted graph.

**One vertex:** a single vertex with a negative self-loop still has only the empty-edge spanning tree of total 0.

### Four Key Design Points in the Code

1. **IDs assigned by input order.** Parallel edges keep distinct IDs; `edgeIds` lists edges accepted by Kruskal in weight-traversal order, not necessarily ascending by ID.
2. **Main DSU reflects only lighter edges during group `w`'s check.** First map all representatives and projected edges, then run temporary DSU, and finally union into the main DSU.
3. **Temporary DSU catches multigraph cycles.** A failed union in the projected graph ⇒ a weight group has equal-cost forest alternatives.
4. **DISCONNECTED status takes priority.** If no MST exists, never output UNIQUE/MULTIPLE based solely on a spanning-forest flag.

## 12. Complexity Analysis of the Program

With `n` vertices and `m` edges:

- Build indexed edge list: **`O(m)`**.
- Sort edges by `(weight, ID)`: **`O(m log m)`** comparisons.
- Every edge is inspected once when building its weight group's projected graph, and once when unioning into the main DSU.
- Total `find`/`union` operations across main and temporary DSUs: **`O(m·α(n))`**, where `α` is the extremely slowly growing inverse Ackermann function. Each group's super-vertex count never exceeds `n`.
- Compressing representatives via `HashMap` takes **`O(1)` expected** per operation ⇒ **`O(m)` expected** total. We do not claim every `HashMap` lookup is worst-case `O(1)` under adversarial hashing.
- `BigInteger` weight additions occur once per selected edge, at most `n−1` times; each addition depends on bit length, preventing `long` overflow.

Complexity under standard arithmetic and expected hashing is:

**Time `O(m log m + m·α(n) + n)`; space `O(n+m)`.**

When `m=0`, initializing DSU still takes `O(n)` time and space. In simple graphs, `m≤n(n−1)/2`; in **multigraphs**, `m` can be larger due to parallel edges.

An approach using path traversal on an MST for every non-tree edge can take `O(mn)` if each path uses a separate DFS. Preprocessing paths with LCA for path-max can improve efficiency, though parallel edge IDs and disconnected graphs still require care.

### Why Don't We Need the Sum Before Concluding Multiple MSTs?

Cycle detection in `H_w` relies purely on **equal-weight choice relationships**, needing no total sum computation. The program computes uniqueness alongside building an MST and sum for verification; the uniqueness flag itself could share the sorted edge order and main DSU without `BigInteger` if only a boolean were needed.

## 13. How Can a Second Optimal Spanning Tree Be Constructed?

Knowing **MULTIPLE** answers whether multiple MSTs exist, yet sometimes problems ask to **print two distinct trees**. The main code prints one tree and a status, as outputting a witness takes one extra step.

An easy-to-prove approach:

1. Obtain `T` from Kruskal and record chosen edge IDs.
2. Inspect each **edge `e` not in `T`**, skipping self-loops.
3. Find the path `P_T(u,v)` on the tree.
4. Find a heaviest edge `f` on that path.
5. If `w(e)=w(f)`, build `T'=T−f+e` and print both ID lists.

**Triangle example:** `T={e₀,e₁}`, non-tree edge `e₂` connects `0–2`. The tree path is `0–1–2`, having two weight-2 edges. Picking `f=e₀` yields `T'={e₁,e₂}`, distinct from `T` with the same total 4.

**Parallel example:** `T={e₀}`, non-tree edge `e₁` connects `0–1`. The tree path is `e₀` of weight 5, so swapping `e₀` for `e₁` gives another MST of total 5.

### Another MST Is Not a "Strictly Second-Best Total MST"

When multiple MSTs tie at the optimal total, "a second tree in solution order" can still have the **exact same sum** as the first. Asking for a **strictly second-best MST (second distinct cost)** is a different problem: you seek the **smallest weight strictly greater than optimal**, not just a zero-delta exchange.

When tied MSTs exist, sometimes finding the smallest strictly larger total requires replacing an edge that is **not the maximum** on the tree path (to get a positive delta when the maximum yields delta 0). Hence never use the MULTIPLE status as a substitute for a strict second-best MST solver.

## 14. Counting MSTs vs. Testing Whether Multiple Exist

Asking **"are there multiple MSTs?"** only asks whether the count is **1 or greater than 1**. Asking **"exactly how many MSTs exist?"** is harder and can yield huge numbers.

Examples:

- Triangle with three equal edges: **3 MSTs**.
- Square with four equal edges, ignoring heavy diagonal: **4 MSTs**.
- Two equal-weight parallel edges joining two vertices: **2 MSTs**.
- Star of three forced weight-1 edges: **1 MST**.

Weight-group extension idea: at each `w`, after contracting lighter edges, for each connected component of `H_w` we must select a spanning tree of that component. **The number of optimal forest choices at that level** equals the product of spanning-tree counts across components in `H_w`. Multiplying these counts across all weight groups `w` gives the MST count of a connected graph.

To count spanning trees of a **multigraph** exactly, use the **Matrix–Tree theorem** (a cofactor of the Laplacian matrix); parallel edges must be counted with their **multiplicity** in the matrix. This is a more advanced algorithm, costlier than cycle checking and requiring arbitrary-precision integers or exact determinants when counts are huge.

**Never compute the MST count as `2^k` just because `k` groups have ties/cycles.** A triangle cycle has 3 spanning trees, not 2, and cycles can share edges and constrain one another.

## 15. Minimum Spanning Forests and Disconnected Graphs

If a graph has `c>1` connected components, no spanning tree covers all `n` vertices. Yet Kruskal still builds a **minimum spanning forest** with `n−c` edges: within each connected component, it picks a minimum spanning tree of that component.

When a problem asks for an **MSF**:

- We need to determine whether the optimal forest is unique by edge ID.
- The exact same criterion of **cycles in `H_w`** applies across components, though the result means **uniqueness of the MSF**, not MST.
- Total weight is the sum of minimum spanning tree weights of each component.
- An alternative spanning tree in any component creates an **alternative MSF** with the same sum.

The demo code intentionally does not masquerade an MSF as an MST: after processing all edges, if `main.components!=1`, it returns status **DISCONNECTED**, with no MST weight or edge list.

**For `n=1`**, the forest/tree consists of the single vertex and is a valid MST by lesson convention; for `n=0`, the program rejects input since the lesson fixes `n≥1`.

## 16. Exact Testing via Spanning-Tree Brute Force

A good test suite must be **independent of Kruskal**. On small graphs, `n≤6` and `m≤10`, enumerate all edge subsets of size `n−1`. For each subset:

1. Create a fresh DSU.
2. Insert each edge; if inserting an edge finds both endpoints already in the same component, the subset has a cycle ⇒ discard.
3. After `n−1` edges, accept only if all vertices are connected.
4. Compute exact total weight (including negatives).
5. Track the **minimum sum**, and **count how many distinct edge sets by ID** achieve that sum.

Oracle outcome:

- **No valid subset exists:** status DISCONNECTED.
- Exactly **one** subset hits the min: UNIQUE.
- **At least two** subsets hit the min: MULTIPLE.

Compare oracle output against the weight-group algorithm, including optimal sum and validity of returned `edgeIds`. Detecting multiple MSTs using the exact same Kruskal implementation is not an independent enough oracle to catch tie-handling bugs.

### Concrete Test Results

| Data | Optimal | MST count | Status |
|---|---:|---:|---|
| Star with multiple weight-1 edges | 3 | 1 | UNIQUE |
| Triangle with all edges weight 2 | 4 | 3 | MULTIPLE |
| Two parallel weight-5 edges | 5 | 2 | MULTIPLE |
| Square weight 1, diagonal 3 | 3 | 4 | MULTIPLE |
| Two separate components | No MST | 0 | DISCONNECTED |
| Three vertices, edges `−5, −2, 4` | −7 | 1 | UNIQUE |
| Self-loop `−100` and connecting edge 3 | 3 | 1 | UNIQUE |
| One vertex with self-loop `−7` | 0 | 1 | UNIQUE |

### Property-Based and Random Testing

Randomly generate `n` in `1..6`, `m` in `0..10`, arbitrary endpoints (including `u=v`), integer weights in `−8..8`. Allow parallel edges and equal weights, since that is precisely where algorithms tend to fail.

For each graph:

- Run **Kruskal + weight-group check**.
- Enumerate all size-`(n−1)` edge subsets to find exact MST cost and count.
- Verify that if the algorithm returns UNIQUE, the oracle finds one tree; if MULTIPLE, count `≥2`; if DISCONNECTED, the oracle finds zero trees.
- Verify that when an MST exists, the algorithm's `edgeIds` contains **`n−1` distinct IDs**, is acyclic, connected, and sums to the optimal value.
- Permute input edge order: **status** and **optimal sum** must stay unchanged, even if chosen IDs/edges change.
- Increasing the weight of an edge skipped as heavy does not necessarily change status; changing it to tie a path edge's weight can trigger multiple MSTs. This test is sensitive to equality boundary bugs.

This suite catches bugs missed by weight-only checks: an algorithm might compute **the right MST total** yet wrongly return **UNIQUE** when an equal-weight cycle exists.

## 17. Common Mistakes

1. **Seeing two equal weights and reporting multiple MSTs:** without an equal-cost swap, the MST remains unique.
2. **Seeing all distinct weights yet skipping connectivity checks:** disconnected graphs have no MST, so they cannot be called unique MSTs.
3. **Treating Kruskal's fixed output as proof of uniqueness:** tie-breaking merely picks one solution.
4. **Seeing `union=false` in the main DSU and reporting multiple MSTs:** the rejected edge may be **heavier**, not competing at optimality.
5. **Unioning into the main DSU before finishing the equal-weight group:** destroys the connectivity snapshot of **strictly lighter edges**.
6. **Not creating a fresh temporary DSU per weight group:** creates false cross-group cycles.
7. **Not skipping edges whose endpoints are already connected by lighter weights:** those edges are not equal-cost options joining super-vertices.
8. **Deduplicating parallel edges:** can erase multiple MSTs that differ by edge ID.
9. **Treating a self-loop as joining two components:** self-loops never belong to a spanning tree.
10. **Comparing weights by subtracting `long`s:** differences can overflow and corrupt edge sorting.
11. **Summing large totals in `long` without proven bounds:** can overflow; use `BigInteger` or check bounds.
12. **Forgetting `n=1`:** an edgeless tree on one vertex is a unique MST.
13. **Assuming `n=0` is an MST under this program's API:** this API explicitly rejects `n≤0`.
14. **Confusing one edge's weight with the MST total:** multiple trees can share the same total with different edge IDs.
15. **Checking non-tree edge `e` against the min on `T`'s path instead of max:** the right formula needs `M_T(u,v)=max w(f)`.
16. **Not skipping self-loops during path-exchange checks:** `path(u,u)` is empty with no edge to swap.
17. **Ignoring `w(e)<maxPath` while claiming `T` is optimal:** a lighter tree than `T` exists.
18. **Counting MSTs by counting `union=false` occurrences:** `union=false` only detects **a cycle**, not the spanning tree count.
19. **Assuming chosen edge IDs are always ascending:** code picks by `(weight, ID)`, not global ID order.
20. **Using MULTIPLE status to answer "strictly second-best MST"**: that requires a different cost problem.
21. **Claiming from the cut property that "several tied lightest edges ⇒ all are mandatory"**: only **strictly lightest** guarantees inclusion in every MST per the stated theorem.
22. **Forgetting multigraphs have 2-edge parallel cycles:** temporary DSU catches them on the second union.
23. **Calling a spanning forest of a disconnected graph an MST:** return a forest only when the problem asks for MSF.
24. **Computing MST count by naively multiplying choices across overlapping cycles:** exact counting requires analyzing `H_w` by component, e.g., with Matrix–Tree.

## 18. Pre-Submission Checklist

- Does the problem ask for one **MST**, checking **uniqueness**, outputting **two MSTs**, or **counting MSTs**?
- Is the graph **undirected** and **connected**? If not, are MST and MSF properly distinguished?
- Do parallel edges have distinct IDs and count as distinct choices?
- Are self-loops excluded from all spanning trees?
- Do you know **distinct weights are sufficient but not necessary** for a unique MST?
- Do cut/cycle properties use **unique lightest** and **unique heaviest** accurately?
- Given an MST `T`, do you understand the criterion `w(e)=maxPathWeight_T(u,v)` for each non-tree edge `e`?
- When checking via Kruskal, are edges sorted ascending with an **overflow-safe** comparator?
- When inspecting group `w`, does the main DSU reflect **only edges lighter than `w`**?
- Are lighter components contracted while keeping **all equal-weight edges** joining distinct super-vertices?
- Is a **fresh** temporary DSU created for each weight group `w`, and does it catch parallel-edge cycles?
- Does the main DSU union **only after the whole group is checked**?
- Does DISCONNECTED status take precedence before reporting UNIQUE/MULTIPLE?
- Does an output MST have `n−1` edges, connectivity, acyclicity, and optimal sum?
- Can total weight overflow integers? Is a suitable numeric type used?
- If two trees are needed, can a second tree be built via an **equal-weight edge exchange**?
- If counting MSTs is asked, is it separated from the boolean check and handled via `H_w` components?
- Has it been cross-checked against **brute-forcing all small spanning trees** for uniqueness, not just total weight?

**Conclusion:** MST uniqueness does not depend simply on whether "duplicate weights exist," but on whether **equal-cost edges can be exchanged while preserving an optimal spanning tree**. Given an MST `T`, equality **`w(e)=max_{f∈P_T(e)}w(f)`** for a non-tree edge is proof of a second MST. In Kruskal, the exact same phenomenon appears as **cycles in the contracted multigraph of each equal-weight group after contracting lighter-edge components**. Checking the entire equal-weight group before unioning into the main DSU yields an algorithm nearly matching standard Kruskal in cost; results must clearly separate **UNIQUE**, **MULTIPLE**, and **DISCONNECTED**.
