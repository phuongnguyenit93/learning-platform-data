# Cycle Property and Removable Edges in Spanning Trees

## 1. Problem Setup: Which Edge Can Be Removed Without Breaking the MST?

Given a weighted undirected graph. We want to keep all vertices connected using an edge set of minimum total weight. That is the **Minimum Spanning Tree (MST)** problem.

A natural thought is: **if we see a cycle, we can drop one edge and still preserve connectivity**. However, we must distinguish two very different goals:

1. **Keeping the graph connected:** removing any single edge on a cycle never destroys connectivity.
2. **Keeping the optimal MST weight:** you cannot arbitrarily pick an edge on a cycle to remove. You must rely on **weights**, specifically the **cycle property**.

Example of a weighted triangle:

```text
0 ---1--- 1
 \       /
  9     2
   \   /
     2

Edges: 0--1 (1), 1--2 (2), 0--2 (9).
```

Removing any single edge keeps all three vertices connected. Yet:

- Removing weight **9**: keeps edges **1** and **2**, MST sum equals **3**.
- Removing weight **1**: keeps edges **2** and **9**, sum equals **11**; the graph stays connected, but **no longer has a spanning tree of weight 3**.
- Removing weight **2**: keeps edges **1** and **9**, sum equals **10**, also suboptimal.

Thus, "an edge lies on a cycle" is the condition for **removing without losing connectivity**; to **remove without increasing the optimal spanning tree weight**, a stronger result is required.

This lesson presents the definitions, the cycle theorem, the exchange-argument proof, its connection to the cut property, Kruskal, and **reverse-delete** (deleting edges from heaviest to lightest). A complete **Java 17** program compares MST construction methods and verifies against brute force.

## 2. Exact Definitions: Spanning Tree and MST

Consider an undirected graph `G=(V,E)` with `n=|V|\ge1`. Each physical edge `e` has endpoints `u,v` and weight `w(e)`.

A **spanning tree** is an edge set `T\subseteq E` such that:

- Every vertex in `V` is retained.
- The graph `(V,T)` is **connected**.
- The graph `(V,T)` is **acyclic**.

Equivalently, when `n\ge1`, an undirected graph is a tree if it is connected and has exactly **`n-1` edges**. Hence every spanning tree uses **exactly `n-1` edges**.

Weight of a spanning tree:

\[
W(T)=\sum_{e\in T}w(e).
\]

A **minimum spanning tree** is a spanning tree `T^*` satisfying:

\[
W(T^*)=\min_{\substack{T\subseteq E\\(V,T)\text{ is a tree}}}W(T).
\]

**Existence condition:** the undirected graph must be connected (ignoring self-loops since loops connect no additional vertices). If the graph is disconnected, there is no **single MST for all of `V`**. We can find a **Minimum Spanning Forest (MSF)** per component, though we must name the problem accurately.

### Still Valid Scenarios

- **Negative weights:** MST remains meaningful; proofs rely only on weight comparisons, never requiring positive weights.
- **Equal weights:** there can be **multiple distinct MSTs** sharing the same optimal sum.
- **Parallel edges:** two physical edges both connecting `u,v` remain **two distinct edges**, capable of forming a cycle of length two in a multigraph.
- **Self-loops:** edge `u--u` is a cycle of length one and **belongs to no spanning tree**, regardless of weight.
- **Single vertex `n=1`:** the empty spanning tree is valid, with total weight `0`. Any self-loops are ignored.
- **Directed graphs:** undirected MST does not apply verbatim. Problems on **arborescences / directed spanning trees** have their own definitions and algorithms.

In this lesson, an **edge ID** is the edge's index in the input list. Two parallel edges always have distinct IDs; never collapse them into a single boolean edge.

## 3. Relationship Between Cycles and Bridges: When Does Removing an Edge Preserve Connectivity?

A **cycle** in an undirected graph is a closed walk using distinct edges, visiting distinct vertices except start/end in the simple-cycle sense. In a multigraph, two parallel edges form a cycle of length two; a self-loop is a cycle of length one.

A **bridge** is an edge whose deletion **increases** the number of connected components of the graph.

### Theorem 1: An Edge Is Removable for Connectivity If and Only If It Is Not a Bridge

For a physical edge `e=\{u,v\}` of an undirected graph:

\[
\boxed{G-e\text{ has no more components than }G
\iff e\text{ lies on a cycle}.}
\]

If `G` is initially connected, this can be written concisely:

\[
\boxed{G-e\text{ remains connected}
\iff e\text{ lies on a cycle}.}
\]

### Proof of "Lies on a Cycle ⇒ Removable"

Suppose `e=\{u,v\}` lies on a cycle `C`. The remainder of `C` (excluding `e`) still provides a path from `u` to `v` using other edges.

Any path in the graph using `e` can replace the step across `e` with the detour along `C-e`. Consequently, after removing `e`, any previously connected vertices remain connected. The component count does not increase.

**Self-loops:** `u=v`; deleting a loop does not affect travel between distinct vertices, so it is always removable.

### Proof of "Removable ⇒ Lies on a Cycle"

Suppose deleting `e=\{u,v\}` leaves `u` and `v` still connected by some path in `G-e`. That path together with edge `e` forms a cycle containing `e`.

If `u=v`, `e` itself is a self-loop, considered a cycle of length one.

Thus both directions hold.

### Distinction from Deleting an Edge from a Tree

**Every edge of a tree is a bridge within that tree itself**. Because a tree has no cycles, deleting an edge splits the tree into two components.

An edge `e` may lie on a cycle in the **original graph `G`** and be removable from `G` while preserving connectivity, yet if `e` is already inside a **spanning tree `T`**, you cannot just delete `e` from `T` and claim you still have a spanning tree. To replace `e`, you must add another edge joining the two components of `T-e`.

This is where the **exchange** property comes in.

## 4. Cycle Property of MST: How Can the Heaviest Edge Be Excluded?

Consider a cycle `C` of a weighted undirected graph. Let `e` be **an edge of maximum weight on `C`**:

\[
w(e)=\max_{f\in C}w(f).
\]

We must distinguish **unique heaviest** from **tied for heaviest**.

### Theorem 2A — Unique Heaviest: Belongs to No MST

If `e` has weight **strictly greater than every other edge** in **some cycle `C`**, then:

\[
\boxed{e\text{ appears in no MST}.}
\]

Only **one cycle** where `e` is the **unique** heaviest edge is needed; we do not need to check every cycle in the graph.

Example: triangle with weights `1,2,9`. Edge `9` is uniquely heaviest in the 3-edge cycle, so no MST contains it.

### Theorem 2B — Tied for Heaviest: There Exists an MST Without That Edge

If `e` is **one of the heaviest edges** on the cycle (ties allowed), then:

\[
\boxed{\text{There exists at least one MST not containing }e.}
\]

This is a **weaker** statement: we cannot conclude `e` is excluded from **every** MST.

Example triangle with weights `5,5,5`:

- Any two edges form an MST of weight `10`.
- For each specific edge `e`, there is an MST **not using** `e`.
- At the same time, `e` belongs to **some other MSTs**.

**Saying "every heaviest edge on a cycle cannot be in an MST" is false under tied weights.** You must say "a heaviest edge can be excluded while still leaving at least one MST," or add the condition "unique heaviest" to say "belongs to no MST."

## 5. Proving the Cycle Property by Edge Exchange

The following proof is the core of this topic. It also explains precisely why deleting heavy edges does not worsen the optimal result.

Suppose `T` is an MST and `e=\{u,v\}` lies on a cycle `C` of the original graph.

### Step 1: If `e\notin T`, Nothing Needs to Be Done

`T` itself is already an MST not containing `e`. So we only need to examine the case `e\in T`.

### Step 2: Delete `e` from Tree `T`

Since `T` is a tree, deleting one edge splits it into exactly two components, call them `A` and `B`. The endpoints `u,v` of `e` lie on opposite sides.

No path remains between `A` and `B` in `T-e`.

### Step 3: Find an Edge `f` Different from `e` on Cycle `C` Connecting the Two Sides

Cycle `C` contains `e` and also has a path from `u` to `v` using edges **other than `e`**. This path starts in `A` and ends in `B`, so there must be at least one edge `f` crossing from `A` to `B`.

Because `T-e` has no edges crossing between the two components, `f` **cannot belong to `T-e`**.

### Step 4: Exchange `e` for `f`

Set:

\[
T'=(T-\{e\})\cup\{f\}.
\]

Set `T'` has exactly `n-1` edges and reconnects components `A,B`, so it is a spanning tree.

Because `e` is a heaviest edge of `C`:

\[
w(f)\le w(e).
\]

Hence:

\[
W(T')=W(T)-w(e)+w(f)\le W(T).
\]

Yet `T` is already optimal, so no spanning tree can be lighter than `T`. Therefore we must have:

\[
W(T')=W(T).
\]

Thus `T'` is an MST not containing `e`. This proves **Theorem 2B**, even when weights tie.

### Unique Heaviest Case

If `w(e)>w(f)` for every edge `f\ne e` on `C`, we get:

\[
W(T')<W(T),
\]

contradicting the optimality of `T`. Thus the assumption `e\in T` is impossible: **no MST contains `e`**. This is **Theorem 2A**.

### Invariant to Remember

An edge exchange is **not just swapping a number**. We must show the new edge set:

1. Still includes all vertices.
2. Remains connected.
3. Creates no cycles.
4. Has total weight **no greater than** the old tree.

Omitting the reconnection of the two components leaves `T'` unproven as a valid spanning tree.

## 6. Three Completely Different Questions About "Can Edge `e` Be Removed?"

Assume `G` is connected and `e` is an edge of `G`.

| Question | Necessary and sufficient condition | Meaning |
|---|---|---|
| **A.** Remove `e` and graph stays connected? | `e` lies on a cycle of `G`, i.e., is not a bridge | Ignores total weight |
| **B.** Remove `e` and an MST with the **same optimal weight** still exists? | At least one MST of `G` does not contain `e` | Another optimal solution can be chosen |
| **C.** `e` cannot appear in **any** MST? | For a non-loop edge, there is a path between `e`'s endpoints using edges **strictly lighter than `e`**; equivalently `e` is the unique heaviest edge on some cycle | Stronger than Question B |

Condition C also holds for a self-loop if the loop itself is treated as a length-1 cycle; in actual code, loops can be handled directly without referring to a path between endpoints.

### 6.1. Checking B via MST Weight After Edge Deletion

Let:

\[
M(G)=\text{weight of an MST of }G.
\]

If `G-e` is disconnected, treat `M(G-e)` as "does not exist." When `G` is connected:

\[
\boxed{
e\text{ can be removed while keeping optimality}
\iff M(G-e)=M(G).
}
\]

Explanation:

- If an MST `T` does not contain `e`, then `T` remains a spanning tree in `G-e`; the optimal weight there cannot exceed `M(G)` and cannot be less because `G-e` has fewer choices. Thus they are equal.
- Conversely, if `G-e` has an MST of weight `M(G)`, that MST itself is an optimal spanning tree of `G` not using `e`.

An edge that **cannot be removed while preserving optimality** is called a **critical edge** for the MST: deleting it either disconnects the graph or increases the MST weight.

This differs from a **bridge**:

- Every bridge is critical in **every** spanning tree, hence also critical for the MST.
- However, a non-bridge edge **can still be critical** if every alternative path is more expensive.

### 6.2. Example of a Non-Bridge Critical Edge

Triangle with edges:

```text
e0: 0--1, weight 1
e1: 1--2, weight 2
e2: 0--2, weight 9
```

None of the three edges is a bridge, because removing any one leaves the triangle connected.

However:

- The original MST uses `e0,e1`, weight `3`.
- Deleting `e0` forces the spanning tree to use `e1,e2`, weight `11>3`: **`e0` is critical**, despite not being a bridge.
- Deleting `e1` gives spanning tree weight `1+9=10>3`: **`e1` is critical**.
- Deleting `e2` keeps MST weight `3`: **`e2` is removable without changing optimality**.

That is why you cannot simply run a bridge-finding algorithm and conclude every non-bridge edge can be deleted while preserving the MST.

### 6.3. Checking B/C via Weight-Threshold Replacement Paths

For a non-loop edge `e=\{u,v\}`, consider **edges other than `e`** whose weight does not exceed a threshold.

- `e` **lies in no MST** if and only if there exists a path from `u` to `v` consisting solely of edges with weight **strictly less than `w(e)`**.
- `e` **can be removed while preserving an optimal MST** if and only if there exists a path from `u` to `v` consisting solely of edges with weight **less than or equal to `w(e)`**.

**Why is "`\le`" sufficient?** The replacement path plus `e` forms a cycle where `e` is a heaviest edge, so Theorem 2B guarantees an MST without `e`.

**Why is it also necessary?** Suppose an MST `T` does not contain `e`. In `T` there is a unique path from `u` to `v`. If that path had an edge `f` heavier than `e`, replacing `f` with `e` would yield a lighter spanning tree than `T`, contradicting optimality. Thus every edge on this path has weight `\le w(e)`.

**Why does "`<`" correspond to appearing in no MST?** If there is a path of strictly lighter edges, `e` is uniquely heaviest on the cycle, so it is excluded from every MST. Conversely, if no such path exists, the connected components of `u` and `v` in the subgraph of strictly lighter edges are distinct. When edges of weight `w(e)` are added, there is a Kruskal execution that picks `e` to connect those two components, so at least one MST contains `e`.

These two criteria are very useful for **classifying critical/optional/never-used edges**, without necessarily building a full MST and deleting edges one by one.

### 6.4. Optional Edges vs. Edges Appearing in No MST

If `e` can be deleted with the optimal weight unchanged, there are **two possibilities**:

- `e` belongs to **some MSTs but not all**: commonly called **optional / pseudo-critical**.
- `e` **belongs to no MST**: an edge completely unnecessary for optimal solutions.

A test that merely "deletes the edge and compares MST weight" **cannot distinguish** these two cases. To tell whether an edge lies in **at least one MST**, use the **strictly lighter** replacement-path criterion or **force-include `e`** and optimize the rest.

Do not confuse:
- "Delete `e` and the graph stays connected";
- "There is an MST not containing `e`";
- "No MST contains `e`."

The three statements have different logical strengths.

## 7. Equal Weights, Negative Weights, Parallel Edges, and Self-Loops

### 7.1. Equal-Weight Triangle

```text
e0: 0--1 (5)
e1: 1--2 (5)
e2: 0--2 (5)
```

There are three MSTs, dropping one of the three edges each time; all sum to `10`. Each edge **can be excluded** while still leaving an optimal MST, yet **no edge is guaranteed absent from all MSTs**.

If **reverse-delete** processes `e2` first, it may drop `e2` and keep `e0,e1`. Changing tie-breaking can pick a different MST. **Same optimal weight** does not require the same ID set.

### 7.2. Negative Weights Do Not Break the Cycle Property

```text
e0: 0--1 (-5)
e1: 1--2 ( 2)
e2: 0--2 ( 4)
```

Edge `e2` of weight `4` is uniquely heaviest so it appears in no MST. The MST uses `e0,e1` with sum:

\[
-5+2=-3.
\]

There is no requirement that an MST have a positive sum. Nor should you exclude an edge merely for being negative or positive; compare **against alternative edges on cycles or cuts**.

### 7.3. Parallel Edges

Suppose there are two physical edges:

```text
e0: 0--1 (3)
e1: 0--1 (8)
```

The two edges form a cycle of length two in the **multigraph**. `e1` is uniquely heaviest, so it belongs to no MST; `e0` is the edge kept to connect the two vertices.

Using a `HashSet` of vertex pairs `(0,1)` and storing only one edge can accidentally discard the cheaper edge or misinterpret the cycle. Every edge must have its own ID.

### 7.4. Very Negative Self-Loop

```text
e0: 0--0 (-100)
e1: 0--1 (3)
```

Self-loop `e0` does not connect distinct vertices and so **cannot lie in a spanning tree**, even though `-100` is tiny. The MST of the two vertices must use `e1`, total `3`.

This shows why you cannot blindly take "the `n-1` lightest edges by weight." You must check whether an edge creates a cycle in the chosen set; a self-loop creates a cycle by itself.

### 7.5. An MST Need Not Be Unique Even If Critical Edges Exist

A graph can have both **mandatory edges** and **tied regions**. For example, connecting two vertex clusters by a cheap bridge while placing equal-weight triangles inside each cluster: the bridge belongs to **every MST**, yet inside each triangle there are multiple ways to choose two edges.

The number of MSTs can be large; the usual goal only asks for **one MST** or the **minimum weight**, not listing all of them. Do not assert that an edge skipped by **a single Kruskal run** cannot belong to any MST.

## 8. Connection to the Cut Property

A **cut** partitions the vertex set into two non-empty parts `A` and `B=V\setminus A`. An **edge crossing the cut** has one endpoint in `A` and one in `B`.

**Cut property:**

> If `e` is **a lightest edge** crossing a cut, then there exists **at least one MST** containing `e`.

If `e` is the **unique lightest** edge crossing a cut, then `e` lies in **every MST**.

### Exchange Proof for the Cut Property

Suppose `T` is an MST not containing `e`. Adding `e` to `T` creates a cycle, because `T` is a tree. That cycle must contain an edge `f` different from `e` that also crosses the cut: any cycle going from `A` to `B` must return to `A`.

Deleting `f` yields another spanning tree:

\[
T'=(T+\{e\})-\{f\}.
\]

Since `e` is lightest across the cut, `w(e)\le w(f)`, so `W(T')\le W(T)`. As `T` is optimal, they are equal, so an MST containing `e` exists.

If `e` is **uniquely** lightest, `w(e)<w(f)`; assuming `T` lacks `e` produces a tree lighter than `T`, a contradiction. Thus every MST must contain `e`.

### Two Complementary Properties

- **Cycle:** the **heaviest** edge is a candidate for **removal**; if uniquely heaviest, excluded from **every MST**.
- **Cut:** the **lightest** edge is a candidate for **retention**; if uniquely lightest, included in **every MST**.

They reflect the exact same **exchange** principle. Never swap "heaviest" with "lightest" on a cycle or vice versa on a cut.

### What If All Weights Are Distinct?

If all edges have **distinct weights**, the MST is **unique**. This can be proved by assuming two distinct MSTs, taking the lightest edge belonging to one but not the other, and using the cut/exchange property to derive a contradiction.

**The converse is false:** the MST can still be unique even with equal-weight edges in positions that produce no optimal alternative.

## 9. Kruskal Viewed Through the Cycle Property

**Kruskal** processes edges in **non-decreasing order of weight** and keeps only edges joining **two different components** of the already-chosen edge set.

Pseudocode:

```text
sort edges by increasing weight
DSU = each vertex in its own component
chosen = empty

for each edge e=(u,v,w):
    if DSU.find(u) != DSU.find(v):
        chosen.add(e)
        DSU.union(u,v)
    else:
        skip e because adding e creates a cycle

if chosen.size == n-1:
    chosen is an MST of the connected graph
else:
    graph has no global spanning tree
```

### Why Is Skipping Cycle-Forming Edges Safe?

When Kruskal examines an edge `e` whose endpoints already lie in the **same DSU component**, the chosen edges contain a path connecting `e`'s endpoints.

All edges on that path were examined and chosen **before `e`** in **non-decreasing** weight order, so:

\[
w(f)\le w(e)
\]

for every edge `f` on that path.

Adding `e` would form a cycle where `e` is **a heaviest edge**. By the cycle property, there exists an MST that does not need `e`. Thus skipping `e` preserves **the ability to achieve the optimal weight**.

When weights tie, `e` might belong to another MST; Kruskal simply selects **one** MST consistent with its tie-breaking rule.

### Role of DSU

**Disjoint Set Union (Union–Find)** maintains the connected components of the chosen edge set. Two operations:

- `find(x)`: finds the representative of the component containing `x`.
- `union(u,v)`: merges the two components; returns false if they are already in the same component.

With **path compression** and **union by size**, the amortized cost per operation is nearly constant, tighter bound `O(\alpha(n))`, where `\alpha` is the extremely slowly growing inverse Ackermann function.

Kruskal sorts edges in `O(m\log m)` and performs roughly `m` DSU operations, typically written:

\[
\boxed{O(m\log m+m\alpha(n))}
\]

with `m=|E|` and `n=|V|`.

### Why Doesn't Kruskal Drop the "Lightest Edge on the Cycle"?

Suppose we currently have `0--1` of weight `1` and `1--2` of weight `2`. Edge `0--2` of weight `9` arrives later. Keeping `9` and dropping `1` merely because the result stays acyclic produces a heavier tree. Kruskal selects small edges first; when a cycle appears, the **later edge** (a heaviest edge on the current cycle) is what gets discarded.

## 10. Reverse-Delete: Deleting from Heaviest to Lightest

The **reverse-delete** algorithm is a direct embodiment of the cycle property.

Idea:

1. Start by keeping **all edges** of the connected graph.
2. Sort edges in **descending order of weight**.
3. Inspect each edge `e` in that order.
4. **If deleting `e` leaves the graph of currently kept edges connected**, delete `e`.
5. If deleting `e` disconnects it, keep `e`.
6. Once all edges are processed, the remaining edges form an MST.

Pseudocode:

```text
keep[e] = true for all edges
sort edges by weight descending

for e in sorted edges:
    keep[e] = false
    if graph of kept edges is disconnected:
        keep[e] = true

return all edges with keep[e] == true
```

**Note:** connectivity is checked on **the current graph after prior deletions**, not always on the original graph. If you merely check "does the edge lie on a cycle in the original graph" and delete in bulk, you can delete **too many** edges and disconnect the graph.

### 10.1. Why Is a Deletable Edge Heaviest in a Remaining Cycle?

Suppose `e` is being inspected and deleting it does not break connectivity. Thus `e` lies on a cycle in the current graph.

Every edge **heavier than `e`** was inspected earlier:

- If a heavier edge was deleted, it is no longer in the current cycle.
- If a heavier edge was kept, at the time it was inspected it was a **bridge in the kept graph**. Deleting further edges later can never create a new alternative path, so that edge remains a bridge at every future step. A bridge **cannot** lie on any current cycle.

Therefore every other edge on the cycle under consideration has weight **at most `w(e)`**. Edge `e` is a heaviest edge on the cycle; by the cycle property, we can drop `e` while still retaining at least one optimal MST.

### 10.2. Invariant: An Optimal MST Still Remains Within the Kept Edges

Initially the original graph contains at least one MST. Whenever reverse-delete deletes an edge `e`:

- `e` lies on a cycle of the currently kept graph.
- In that cycle, `e` is a heaviest edge.
- The cycle property guarantees there exists **an MST** of the current graph not needing `e`, with the same optimal weight.

Thus after deletion, at least one MST with the original optimal weight still remains. If not deleted, the kept set is unchanged and the invariant still holds.

### 10.3. Why Are No Cycles Left at the End?

Suppose a cycle `C` still remained at the end. Consider the edge `e` of `C` processed **earliest** in reverse-delete order. When `e` was inspected, all edges of `C` were still present (since all survived to the end). Hence deleting `e` would not have disconnected the graph, and the algorithm should have deleted it — a contradiction.

Thus the final graph is **acyclic**. Because reverse-delete always preserves connectivity, the result is a spanning tree. By the invariant, that tree has the exact optimal MST weight.

### 10.4. Ties and Loops

Reverse-delete may choose a different MST from Kruskal when edges tie in weight. **Do not treat two different edge-ID sets as a bug** if both are spanning trees with the same minimum sum.

For reproducible output, ties can be broken by ID: when two edges share the same weight, reverse-delete inspects **larger IDs first**. With this rule, the result often matches Kruskal inspecting **smaller IDs first**, though correctness **does not** depend on the two methods choosing identical edges.

## 11. Complete Java 17+: Kruskal, Reverse-Delete, Edge-Removal Checks

The program uses:

- `Edge(u,v,weight)`: undirected edge; the edge ID is its **index in `List<Edge>`**.
- `Tree(total,edgeIds)`: total weight and list of IDs in the spanning tree. `total` is **`BigInteger`** to prevent overflow when summing many `long` weights.
- `kruskal`: builds an MST with DSU, returning `null` if the graph is disconnected.
- `reverseDelete`: inspects edges descending, deleting only while connectivity holds.
- `removableForConnectivity`: checks whether an edge can be deleted while keeping the graph connected.
- `removableWithoutCostIncrease`: checks whether after deleting an edge an MST with the **same optimal sum** still exists.
- `bruteForce`: oracle only for small graphs; tests every edge subset of size `n-1`, checks tree validity, and takes the minimum sum.
- `main`: prints examples with distinct weights, parallel edges/loops, disconnected graphs, and runs seeded randomized tests.

**Input contract:** `n\ge1`; `edges` non-null and free of null elements; all endpoints in `[0,n-1]`; negative weights, equal weights, self-loops, and parallel edges are allowed. For `n=1`, the empty spanning tree has sum `0`. Both MST-building APIs return `null` when the graph is disconnected, instead of silently returning a spanning forest and mislabeling it an MST.

**Filename:** `MstCyclePropertyDemo.java`.

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public final class MstCyclePropertyDemo {
    private MstCyclePropertyDemo() {
    }

    public record Edge(int u, int v, long weight) {
    }

    public record Tree(
            BigInteger total, List<Integer> edgeIds) {
        public Tree {
            Objects.requireNonNull(total, "total");
            edgeIds = List.copyOf(edgeIds);
        }
    }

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
            int ra = find(a);
            int rb = find(b);
            if (ra == rb) {
                return false;
            }
            if (size[ra] < size[rb]) {
                int temp = ra;
                ra = rb;
                rb = temp;
            }
            parent[rb] = ra;
            size[ra] += size[rb];
            components--;
            return true;
        }
    }

    private static void check(
            int n, List<Edge> edges) {
        Objects.requireNonNull(edges, "edges");
        if (n < 1) {
            throw new IllegalArgumentException(
                "this demo requires n >= 1"
            );
        }
        for (Edge e : edges) {
            Objects.requireNonNull(e, "edge");
            if (e.u() < 0 || e.u() >= n
                    || e.v() < 0 || e.v() >= n) {
                throw new IllegalArgumentException(
                    "edge endpoint out of range"
                );
            }
        }
    }

    private static void checkEdgeId(
            List<Edge> edges, int edgeId) {
        if (edgeId < 0 || edgeId >= edges.size()) {
            throw new IllegalArgumentException(
                "invalid edge ID"
            );
        }
    }

    // Kruskal, skipping one ID if forbiddenId >= 0.
    // null means no spanning tree exists for all n vertices.
    private static Tree kruskalSkipping(
            int n, List<Edge> edges, int forbiddenId) {
        List<Integer> order = new ArrayList<>();
        for (int id = 0; id < edges.size(); id++) {
            if (id != forbiddenId) {
                order.add(id);
            }
        }

        order.sort((a, b) -> {
            int cmp = Long.compare(
                edges.get(a).weight(),
                edges.get(b).weight()
            );
            return cmp != 0 ? cmp : Integer.compare(a, b);
        });

        DSU dsu = new DSU(n);
        List<Integer> selected = new ArrayList<>();
        BigInteger total = BigInteger.ZERO;

        for (int id : order) {
            Edge e = edges.get(id);
            if (dsu.union(e.u(), e.v())) {
                selected.add(id);
                total = total.add(
                    BigInteger.valueOf(e.weight())
                );
                if (selected.size() == n - 1) {
                    break;
                }
            }
        }
        if (selected.size() != n - 1) {
            return null;
        }

        Collections.sort(selected);
        return new Tree(total, selected);
    }

    public static Tree kruskal(
            int n, List<Edge> edges) {
        check(n, edges);
        return kruskalSkipping(n, edges, -1);
    }

    // Connectivity using only kept IDs, excluding bannedId.
    private static boolean connectedKeeping(
            int n, List<Edge> edges,
            boolean[] keep, int bannedId) {
        DSU dsu = new DSU(n);
        for (int id = 0; id < edges.size(); id++) {
            if (keep[id] && id != bannedId) {
                Edge e = edges.get(id);
                dsu.union(e.u(), e.v());
            }
        }
        return dsu.components == 1;
    }

    public static Tree reverseDelete(
            int n, List<Edge> edges) {
        check(n, edges);
        if (kruskalSkipping(n, edges, -1) == null) {
            return null; // Disconnected graph.
        }

        int m = edges.size();
        boolean[] keep = new boolean[m];
        Arrays.fill(keep, true);

        List<Integer> order = new ArrayList<>();
        for (int id = 0; id < m; id++) {
            order.add(id);
        }

        // Descending weight; on tie, larger ID processed first.
        order.sort((a, b) -> {
            int cmp = Long.compare(
                edges.get(b).weight(),
                edges.get(a).weight()
            );
            return cmp != 0 ? cmp : Integer.compare(b, a);
        });

        for (int id : order) {
            if (connectedKeeping(n, edges, keep, id)) {
                keep[id] = false;
            }
        }

        List<Integer> selected = new ArrayList<>();
        BigInteger total = BigInteger.ZERO;

        for (int id = 0; id < m; id++) {
            if (keep[id]) {
                selected.add(id);
                total = total.add(
                    BigInteger.valueOf(edges.get(id).weight())
                );
            }
        }
        if (selected.size() != n - 1) {
            throw new IllegalStateException(
                "reverse-delete did not produce a tree"
            );
        }
        return new Tree(total, selected);
    }

    // Question A: delete an edge and graph stays connected?
    public static boolean removableForConnectivity(
            int n, List<Edge> edges, int edgeId) {
        check(n, edges);
        checkEdgeId(edges, edgeId);
        if (kruskalSkipping(n, edges, -1) == null) {
            throw new IllegalArgumentException(
                "the graph must be connected"
            );
        }

        boolean[] keep = new boolean[edges.size()];
        Arrays.fill(keep, true);
        return connectedKeeping(n, edges, keep, edgeId);
    }

    // Question B: still an MST with the exact optimal weight?
    public static boolean removableWithoutCostIncrease(
            int n, List<Edge> edges, int edgeId) {
        check(n, edges);
        checkEdgeId(edges, edgeId);
        Tree best = kruskalSkipping(n, edges, -1);
        if (best == null) {
            throw new IllegalArgumentException(
                "the graph must be connected"
            );
        }
        Tree without = kruskalSkipping(n, edges, edgeId);
        return without != null
            && without.total().equals(best.total());
    }

    // Oracle only: iterate every subset of n-1 IDs.
    // Never use to solve large inputs.
    public static Tree bruteForce(
            int n, List<Edge> edges, int forbiddenId) {
        check(n, edges);
        if (edges.size() > 16) {
            throw new IllegalArgumentException(
                "bruteForce supports at most 16 edges"
            );
        }

        Tree best = null;
        int m = edges.size();
        long limit = 1L << m;

        for (long mask = 0L; mask < limit; mask++) {
            if (Long.bitCount(mask) != n - 1) {
                continue;
            }
            if (forbiddenId >= 0
                    && (mask & (1L << forbiddenId)) != 0L) {
                continue;
            }

            DSU dsu = new DSU(n);
            List<Integer> selected = new ArrayList<>();
            BigInteger total = BigInteger.ZERO;
            boolean acyclic = true;

            for (int id = 0; id < m; id++) {
                if ((mask & (1L << id)) == 0L) {
                    continue;
                }

                Edge e = edges.get(id);
                if (!dsu.union(e.u(), e.v())) {
                    acyclic = false;
                    break;
                }
                selected.add(id);
                total = total.add(
                    BigInteger.valueOf(e.weight())
                );
            }

            if (acyclic && dsu.components == 1
                    && (best == null
                    || total.compareTo(best.total()) < 0)) {
                best = new Tree(total, selected);
            }
        }
        return best;
    }

    private static boolean sameWeight(Tree a, Tree b) {
        if (a == null || b == null) {
            return a == null && b == null;
        }
        return a.total().equals(b.total());
    }

    // Verify witness is a real tree and total weight is accurate.
    private static boolean validTree(
            int n, List<Edge> edges, Tree tree) {
        if (tree == null) {
            return false;
        }
        if (tree.edgeIds().size() != n - 1) {
            return false;
        }

        boolean[] seen = new boolean[edges.size()];
        DSU dsu = new DSU(n);
        BigInteger total = BigInteger.ZERO;

        for (int id : tree.edgeIds()) {
            if (id < 0 || id >= edges.size() || seen[id]) {
                return false;
            }
            seen[id] = true;
            Edge e = edges.get(id);
            if (!dsu.union(e.u(), e.v())) {
                return false;
            }
            total = total.add(
                BigInteger.valueOf(e.weight())
            );
        }
        return dsu.components == 1
            && total.equals(tree.total());
    }

    private static void show(String label, Tree tree) {
        if (tree == null) {
            System.out.println(label + ": NO MST");
        } else {
            System.out.println(
                label + ": weight=" + tree.total()
                + " ids=" + tree.edgeIds()
            );
        }
    }

    public static void main(String[] args) {
        List<Edge> triangle = List.of(
            new Edge(0, 1, 1),
            new Edge(1, 2, 2),
            new Edge(0, 2, 9)
        );
        show("Triangle Kruskal",
            kruskal(3, triangle));
        show("Triangle reverse-delete",
            reverseDelete(3, triangle));
        System.out.println(
            "Edge 0 removable for connectivity: "
            + removableForConnectivity(3, triangle, 0)
        );
        System.out.println(
            "Edge 0 preserves MST weight: "
            + removableWithoutCostIncrease(3, triangle, 0)
        );
        System.out.println(
            "Edge 2 preserves MST weight: "
            + removableWithoutCostIncrease(3, triangle, 2)
        );

        List<Edge> tied = List.of(
            new Edge(0, 1, 5),
            new Edge(1, 2, 5),
            new Edge(0, 2, 5)
        );
        show("Tie triangle MST", kruskal(3, tied));
        System.out.println(
            "Tie edge 0 avoidable in an MST: "
            + removableWithoutCostIncrease(3, tied, 0)
        );

        List<Edge> negative = List.of(
            new Edge(0, 1, -5),
            new Edge(1, 2, 2),
            new Edge(0, 2, 4)
        );
        show("Negative triangle MST",
            reverseDelete(3, negative));

        List<Edge> selfLoop = List.of(
            new Edge(0, 0, -100),
            new Edge(0, 1, 3)
        );
        show("Self-loop MST", kruskal(2, selfLoop));

        List<Edge> huge = List.of(
            new Edge(0, 1, Long.MAX_VALUE),
            new Edge(1, 2, Long.MAX_VALUE)
        );
        show("Large exact sum", kruskal(3, huge));

        List<Edge> disconnected = List.of(
            new Edge(0, 1, 1),
            new Edge(2, 3, 1)
        );
        System.out.println(
            "Disconnected MST exists: "
            + (kruskal(4, disconnected) != null)
        );
        show("One vertex empty MST",
            kruskal(1, List.of()));

        Random random = new Random(303L);
        int checked = 0;
        for (int trial = 0; trial < 300; trial++) {
            int n = 1 + random.nextInt(6);
            int m = random.nextInt(10);
            List<Edge> edges = new ArrayList<>();

            for (int id = 0; id < m; id++) {
                int u = random.nextInt(n);
                int v = random.nextInt(n);
                long w = random.nextInt(21) - 10L;
                edges.add(new Edge(u, v, w));
            }

            Tree oracle = bruteForce(n, edges, -1);
            Tree fast = kruskal(n, edges);
            Tree reverse = reverseDelete(n, edges);

            if (!sameWeight(oracle, fast)
                    || !sameWeight(oracle, reverse)) {
                throw new AssertionError(
                    "MST mismatch in trial " + trial
                );
            }
            if (fast != null
                    && (!validTree(n, edges, fast)
                    || !validTree(n, edges, reverse))) {
                throw new AssertionError(
                    "invalid MST witness"
                );
            }

            // Separately test Question B for each edge ID.
            for (int id = 0; id < m; id++) {
                Tree without =
                    bruteForce(n, edges, id);
                Tree predicted =
                    kruskalSkipping(n, edges, id);
                if (!sameWeight(without, predicted)) {
                    throw new AssertionError(
                        "delete-edge mismatch"
                    );
                }
                if (fast != null) {
                    boolean expected =
                        without != null
                        && without.total().equals(fast.total());
                    boolean actual =
                        removableWithoutCostIncrease(
                            n, edges, id
                        );
                    if (actual != expected) {
                        throw new AssertionError(
                            "avoidability mismatch"
                        );
                    }
                }
            }
            checked++;
        }
        System.out.println(
            "Random brute-force checks: " + checked
        );

        boolean rejected = false;
        try {
            kruskal(2, List.of(new Edge(0, 2, 5)));
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println(
            "Invalid endpoint rejected: " + rejected
        );
    }
}
```

Compile and run with **JDK 17 or higher**:

```bash
javac -encoding UTF-8 MstCyclePropertyDemo.java
java MstCyclePropertyDemo
```

**Exact output:**

```text
Triangle Kruskal: weight=3 ids=[0, 1]
Triangle reverse-delete: weight=3 ids=[0, 1]
Edge 0 removable for connectivity: true
Edge 0 preserves MST weight: false
Edge 2 preserves MST weight: true
Tie triangle MST: weight=10 ids=[0, 1]
Tie edge 0 avoidable in an MST: true
Negative triangle MST: weight=-3 ids=[0, 1]
Self-loop MST: weight=3 ids=[1]
Large exact sum: weight=18446744073709551614 ids=[0, 1]
Disconnected MST exists: false
One vertex empty MST: weight=0 ids=[]
Random brute-force checks: 300
Invalid endpoint rejected: true
```

### Explaining Program Output

- **Triangle Kruskal / reverse-delete:** both algorithms find the same MST in a triangle with distinct weights.
- **Edge 0 removable for connectivity: true:** `e0` lies on a cycle, so deleting it leaves a path from `0` to `1` via `2`.
- **Edge 0 preserves MST weight: false:** deleting `e0` raises the lightest remaining MST from `3` to `11`.
- **Edge 2 preserves MST weight: true:** `e2` is uniquely heaviest, unneeded by any MST.
- **Tie triangle:** weights are equal, so `e0` can be replaced by another edge of equal weight. Kruskal's result represents just **one** MST.
- **Negative triangle:** negative weights are completely valid; the MST sums to `-3`.
- **Self-loop:** the very negative self-loop is not selected, as it connects no two components.
- **Large exact sum:** two edges of weight `Long.MAX_VALUE` produce **`18446744073709551614`**, exceeding signed `long`; `BigInteger` preserves exactness.
- **Disconnected:** no graph-wide spanning tree exists; the function returns `null` rather than calling a spanning forest an MST.
- **One vertex:** the empty spanning tree has sum `0`.
- **Random brute-force checks:** cross-checks **300 small graphs**, including disconnected graphs, self-loops, parallel edges, ties, and negative weights.

### Why Does the Code Avoid Subtracting Two Weights to Sort?

If you write:

```java
// Avoid: can overflow directly inside the comparator.
return (int) (a.weight() - b.weight());
```

two large `long` numbers can overflow or be truncated to `int`, corrupting sort order. The code uses **`Long.compare`**, handling both `Long.MIN_VALUE` and `Long.MAX_VALUE` accurately.

### Why Use `BigInteger` for the MST Total?

Each individual weight can fit in `long`, yet the sum of `n-1` edges can exceed the `long` range. `BigInteger` preserves exact sums even with many large negative edges.

If a problem guarantees the sum fits in `long`, `long` can be used for performance; otherwise, use either a wider type or `Math.addExact` to catch overflow instead of accepting silent wrong totals.

### Why Not Deduplicate by Endpoint Pair Instead of ID?

A multigraph may contain two `Edge(0,1,5)` records with **identical content** that are still **two distinct physical edges**. Looping over `id=0..m-1` preserves each edge accurately. `DSU` only tests whether adding an edge creates a cycle in the chosen set, rather than stripping copies from the original data.

## 12. Correctness Proofs for Both Algorithms in Code

### 12.1. Kruskal: Maintaining Part of an MST at Every Step

Kruskal sorts edges ascending. Key invariant: after processing some edges, the chosen edge set is a **forest** extensible to **at least one MST**.

Suppose edge `e` connects two different components of the forest. Since `e` is the cheapest available edge joining two components in scan order, the cut/exchange property guarantees an MST exists containing the current forest together with `e`. Choosing `e` never locks out all optimal solutions.

If `e` connects two vertices already in the same component, adding it creates a cycle in the forest plus `e`. All edges along the forest path have weight at most `w(e)`, so the cycle theorem ensures `e` can be skipped while leaving an optimal MST.

Upon termination, if there are `n-1` edges, the forest is connected and is an MST. If fewer, the graph is disconnected, so no graph-wide MST exists.

### 12.2. Reverse-Delete: Delete Heavy First While Preserving Optimality

Reverse-delete begins from the full connected graph. If an edge cannot be deleted without losing connectivity, it is kept; it is a bridge of the currently kept graph. Deleting other edges in the future **cannot create an alternative path** for that bridge, so it remains necessary for connectivity later.

If `e` can be deleted, it lies on a current cycle. Edges heavier than `e` were inspected earlier and, if still kept, are bridges, lying on no cycles. Hence `e` is a heaviest edge (possibly tied) on this cycle, and the exchange argument ensures optimal MST weight does not increase.

After scanning all edges, if any cycle remained, the earliest-processed edge on that cycle would have been deleted. Contradiction. Thus the result is connected and acyclic — a spanning tree; the optimality invariant shows it is an MST.

### 12.3. Edge-Removal Question and Post-Deletion MST Check

In `removableWithoutCostIncrease`, the program computes an MST of `G` and an MST of `G-e` using the same proven Kruskal algorithm. If both exist and their sums are equal, there is an optimal MST without `e`. If `G-e` becomes disconnected or its MST weight increases, `e` belongs to every MST of `G`.

Notice that the check **only asks whether an MST without `e` exists**, not whether `e` appears in **other MSTs**. Equal-weight cases must be distinguished accurately.

## 13. Complexity: Kruskal vs. Naive Reverse-Delete

Let `n` be the vertex count and `m` be the physical edge count.

| Algorithm / Operation | Typical Time | Auxiliary Space |
|---|---|---|
| Kruskal + DSU | `O(m\log m+m\alpha(n))` | `O(n+m)` including sorted ID list |
| Checking if one edge is removable for connectivity via DSU scan of remaining edges | `O(m\alpha(n)+n)` | `O(n)` |
| Direct reverse-delete scanning `m` edges, checking connectivity with DSU each time | `O(m\log m+m(m\alpha(n)+n))` | `O(n+m)` |
| Checking if an edge is removable while keeping MST weight via 2 Kruskal runs | `O(m\log m+m\alpha(n))` | `O(n+m)` |
| Brute-forcing all edge subsets as an oracle | Up to `O(2^m\cdot m\alpha(n))` | `O(n+m)` beyond input |

This analysis assumes fixed-size weights and arithmetic operations; with `BigInteger`, addition/comparison cost also depends on bit length of the sum.

**Kruskal** is usually preferable when an efficient MST is needed. **Reverse-delete** is great for visualizing the cycle property, yet an implementation that rechecks connectivity from scratch after each candidate deletion can be slow for large `m`.

To find **bridges** of an undirected graph, DFS with `tin/low` runs in `O(n+m)`, but as edges are repeatedly deleted the graph structure changes; you cannot compute bridges **once on the original graph** and reuse them throughout reverse-delete.

To **classify MST edges by weight**, advanced algorithms process edges in **equal-weight groups**, combining DSU with bridge detection on contracted component graphs. They avoid re-running Kruskal per edge when `m` is large. However, **tied-weight groups must be processed simultaneously**, without arbitrarily committing one equal-weight edge ahead of all others.

## 14. Brute-Force Testing: Checking Both Weight and Tree Structure

An independent oracle for very small graphs can enumerate all subsets `S\subseteq E`:

1. Keep only subsets `S` with exactly `n-1` edge IDs.
2. Use DSU to verify `S` has no cycles.
3. Verify that after adding all IDs in `S`, all vertices belong to one component.
4. Compute exact `W(S)`.
5. Take the minimum sum over valid subsets `S`. If none exist, no MST exists.

The oracle **does not use heaviest-edge-on-cycle rules to decide**, so it catches implementation bugs in Kruskal/reverse-delete.

### 14.1. Invariants to Verify

If the algorithm reports an MST exists:

- **Exactly `n-1` edges** with **distinct IDs**.
- **Connected** across all `n` vertices.
- **Acyclic**, including no self-loops or parallel 2-cycles.
- **Actual weight sum of the edge IDs** matches the reported total.
- Total weight matches the brute-force oracle.
- Under ties, **ID sets need not match the oracle**; multiple MSTs may differ.

If the algorithm reports no MST exists, the oracle must find no spanning tree either.

### 14.2. Per-Edge Verification

For each ID `e`:

- Remove `e` from input (or forbid selecting this ID).
- Brute-force the MST of the remaining graph.
- Compare against Kruskal forbidding ID `e`.
- If equal to the original MST weight, `e` is removable while keeping optimality.
- If larger or no spanning tree remains, `e` is **critical**.

This cross-checks directly against the definition "can remove the edge while keeping an optimal MST," rather than testing a derived condition built on the same code.

### 14.3. Bug-Exposing Cases

```text
One vertex, no edges: empty MST, sum 0.
One vertex, multiple negative loops: MST still empty, sum 0.
Two vertices, one edge: edge is a bridge and critical.
Two vertices, two equal parallel edges: each edge optional.
Triangle weights [1,2,9]: edge 9 belongs to no MST.
Triangle weights [5,5,5]: multiple MSTs, no critical edges.
Triangle with one negative edge: exchange still valid.
Two disjoint components: no graph-wide MST.
Multiple equal-weight edges, permuted input order.
Weights Long.MIN_VALUE / Long.MAX_VALUE.
Two spanning trees with different IDs yet identical optimal sum.
```

**Testing does not replace proof.** A few hundred passing cases do not prove an algorithm works on all inputs. The cycle/cut theorems and Kruskal/reverse-delete invariants provide the guarantee. Yet brute-force tests are invaluable for catching code bugs like reversed sorting, dropped parallel edges, or integer overflow.

## 15. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Deleting any edge on a cycle arbitrarily when seeking an MST | Preserves connectivity but may raise optimal sum | Prefer deleting a **heaviest** edge per the cycle property |
| Saying "any heaviest edge on a cycle belongs to no MST" under ties | Wrongly excludes an edge present in another MST | Only conclude **belongs to no MST** when **uniquely heaviest** |
| Using "not a bridge" to conclude "not critical" | A cheap edge on a cycle can still be critical | Compare MST after forbidding edge or use weight threshold |
| Deleting a tree edge without adding a replacement edge | Disconnects the tree | Use an edge exchange across a cut |
| Mixing up the cut and cycle properties | Keeps heavy edges, drops light ones | On a **cycle**, pick heaviest to drop; on a **cut**, pick lightest to keep |
| Dropping multiple edges simultaneously based on original-graph cycles | Cumulative deletions can disconnect the graph | Check the **currently kept graph** at each step |
| Using Kruskal descending to find MST | May produce a maximum spanning tree | MST Kruskal must inspect **ascending** |
| Not distinguishing parallel edges by ID | Loses edges, corrupts cycles and degrees | Assign separate IDs to each physical edge |
| Picking negative self-loops because they are "very cheap" | A loop is a cycle and connects no vertices | DSU rejects `union(u,u)` |
| Using `a.weight-b.weight` in a comparator | Can overflow `long` | Use `Long.compare` |
| Summing with `long` without overflow check | Wrong MST total on large weights | Use `BigInteger` or `Math.addExact` within bounds |
| Treating two MSTs with different edge IDs as a bug | Fails when weights tie | Compare **optimal value and tree structure**, not just IDs |
| Treating a spanning forest as an MST when disconnected | Violates the definition | Use MSF or report no graph-wide MST |
| Applying undirected MST algorithms to directed graphs | Does not solve arborescence properly | Clarify graph type |
| Assuming every edge `> 0` is removable | False; it could be a bridge | Check connectivity/cuts, not just weight sign |
| Assuming every negative edge must belong to the MST | False for loops and negative-edge cycles | Justify via cycles/cuts |
| Concluding every edge rejected by Kruskal belongs to no MST | False under tied weights | Kruskal returns **one** MST; rejected edges may lie in others |
| Not validating input `n`, IDs, endpoints | Array errors or bad statistics | Validate before running the algorithm |
| Omitting optimality proof, checking only connected and `n-1` edges | Tree can be valid yet suboptimal | Rely on cycle/cut properties and oracle tests |

## 16. Self-Study Exercises and Solutions

**Exercise 1 — Distinguishing connectivity and optimality.** A triangle has weights `1,2,9`. Does removing the weight-`1` edge disconnect the graph? Does it preserve the optimal MST?

*Answer:* It stays connected, yet the new MST weighs `2+9=11`, exceeding the original optimum `1+2=3`, so optimality is not preserved.

**Exercise 2 — Unique heaviest.** In a cycle with edges `[3,5,7,11]`, can edge `11` appear in an MST of the whole graph?

*Answer:* No, if this is genuinely a cycle in the same graph. `11` is uniquely heaviest; the exchange proof shows no MST contains it.

**Exercise 3 — Tied weights.** A triangle has three edges all of weight `4`. How many MSTs exist? Must a specific edge be excluded from every MST?

*Answer:* There are `3` MSTs, each picking two of the three edges, total `8`. No edge is forbidden from all MSTs; for each edge, there is an MST containing it and an MST excluding it.

**Exercise 4 — Bridge and critical.** Must a bridge belong to every MST of a connected graph?

*Answer:* Yes. Every spanning tree must join both sides of the bridge using that exact edge; deleting it disconnects the graph.

**Exercise 5 — Not a bridge yet critical.** Why is the weight-`1` edge in the `1,2,9` triangle critical?

*Answer:* Deleting edge `1` keeps the graph connected, yet forces using `2+9=11` instead of `1+2=3`. Every MST must contain edge `1`.

**Exercise 6 — Parallel edges.** Two edges connecting `0` and `1` have weights `3` and `8`. Which edge is excluded from every MST?

*Answer:* The weight-`8` edge, as it is uniquely heaviest in the 2-edge parallel cycle.

**Exercise 7 — Negative self-loop.** Can a self-loop `0--0` of weight `-1000` enter an MST to reduce the sum?

*Answer:* No. A loop connects no new vertex and forms a cycle by itself; spanning trees contain no loops.

**Exercise 8 — Edge exchange.** If `e` belongs to an MST and lies on a cycle of the original graph, why can we find another edge `f` on the cycle connecting the two components after deleting `e`?

*Answer:* The remainder of the cycle connects the two endpoints of `e` in different components; along that path there must be an edge crossing the cut between the two components.

**Exercise 9 — Threshold condition.** Given edge `e` of weight `8`. After deleting `e`, its endpoints have a path using edges of weights `[2,7,8]`. Can `e` be removed while preserving an optimal MST? Is it guaranteed that no MST contains `e`?

*Answer:* It can be removed because all edges on the replacement path are `\le8`. However, we cannot conclude `e` lies in no MST, because a tied weight-`8` alternative exists; some MST may choose `e`.

**Exercise 10 — Stronger classification.** If after removing `e` there is a path between its endpoints using only weights **strictly less than `w(e)`**, what can we conclude?

*Answer:* `e` is uniquely heaviest in the cycle formed by `e` and the replacement path, so `e` belongs to no MST.

**Exercise 11 — Reverse-delete.** Why must reverse-delete attempt deletions **in descending weight order**, rather than deleting arbitrary non-bridge edges?

*Answer:* Descending order guarantees a deletable edge is a heaviest edge in a remaining cycle. Arbitrary deletion can retain overly expensive edges and produce a suboptimal tree.

**Exercise 12 — Summing.** With three vertices and triangle weights `-5,2,4`, what is the MST sum?

*Answer:* `-3`, picking the two edges `-5` and `2`.

**Exercise 13 — Two different MSTs.** If Kruskal returns IDs `[0,2,4]` and reverse-delete returns IDs `[1,2,4]` on a graph with ties, is that enough to flag one algorithm as wrong?

*Answer:* Not yet. You must verify each ID set is a spanning tree and both achieve the **optimal weight**, e.g., via an oracle or correctness proof.

**Exercise 14 — Complexity justification.** When reverse-delete rechecks connectivity with a fresh DSU per edge, why does it not match Kruskal's runtime?

*Answer:* Up to `m` deletion attempts occur; each scans up to `m` edges to check connectivity, giving roughly quadratic cost in `m`, instead of a single DSU pass after sorting as in Kruskal.

**Exercise 15 — Self-testing.** Generate small undirected multigraphs allowing loops, parallel edges, negative weights, and ties. Cross-check MST weights from Kruskal, reverse-delete, and brute force; for each edge, test forbidding it and cross-check again.

*Expected outcome:* all three agree on **existence** and **optimal weight**. If two algorithms pick different IDs that are still optimal spanning trees, both are valid.

## 17. Checklist Before Excluding an Edge

To avoid mistakenly cutting an edge in MST problems, ask yourself:

1. **Is the graph undirected, weighted, and connected?** If disconnected, MSF may be needed instead of MST.
2. **Are we asked to preserve connectivity or preserve optimal MST weight?** The two goals are not equivalent.
3. **Is the edge a bridge or on a cycle?** If a bridge, every spanning tree needs it.
4. **If deleting while keeping MST weight**, is there a cycle where that edge is **a heaviest edge**, or is there an optimal MST not using it?
5. **Are there tied weights?** Only uniquely heaviest guarantees exclusion from **every** MST.
6. **Can an exchange be made after deletion?** Identify the two components of `T-e` and the replacement edge crossing the cut.
7. **Are there parallel edges / self-loops?** Use physical edge IDs; do not collapse by endpoint pair.
8. **Are negative weights and overflow handled?** Never use `long` subtraction in comparators.
9. **If using Kruskal:** does it sort ascending and only union distinct components?
10. **If using reverse-delete:** does it sort descending and check connectivity on the **current** graph after each deletion?
11. **If ID sets differ:** have both been verified as trees with optimal sum?
12. **Do you have a small independent oracle and fixed counterexamples for testing?**

## Key Takeaways

In a connected undirected graph:

\[
\boxed{
e\text{ lies on a cycle}
\iff
G-e\text{ remains connected}.
}
\]

That criterion is **for connectivity only**.

For **MST weight**:

- If `e` is **a heaviest edge** on a cycle, there exists **at least one MST not using `e`**.
- If `e` is the **unique heaviest edge** on a cycle, `e` **belongs to no MST**.
- To check whether `e` can be deleted while preserving optimal weight, test `M(G-e)=M(G)` or look for a replacement path between `e`'s endpoints using only edges of weight `\le w(e)`.
- A **bridge** is mandatory in every spanning tree; a **non-bridge** can still be mandatory in **every MST** when all alternatives are costlier.

Kruskal **adds light edges first and rejects cycle-forming edges**. Reverse-delete **deletes heavy edges first while connectivity holds**. Both can be proved via the cycle property and edge exchange.

**The key is not to delete blindly whenever a cycle appears. You must know whether you are preserving connectivity or preserving optimality, and handle the difference between unique heaviest and tied weights correctly.**
