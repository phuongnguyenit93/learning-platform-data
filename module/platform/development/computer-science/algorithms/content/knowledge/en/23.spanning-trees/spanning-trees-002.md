# Cut Property and Safe Edges

## Learning Objectives

The **cut property** is the foundation for proving the correctness of many algorithms that find a **minimum spanning tree (MST)**. It answers a crucial question:

> When some edges have already been chosen and we still want to complete a spanning tree with minimum total weight, **which edge can be added without losing the ability to reach an optimal solution**?

The answer is not simply "always take the lightest unchosen edge." We must identify **a cut that does not slice through already-chosen edges**, and then pick **a lightest edge crossing that cut**. When the theorem's hypotheses are met, the chosen edge is a **safe edge**: there exists at least one MST containing both the already-chosen edge set and the new edge.

In this lesson, you will:

1. Master weighted undirected graphs, spanning trees, MSTs, and **minimum spanning forests** when a graph is disconnected.
2. Define precisely a **cut `(S,V\setminus S)`**, an edge **crossing the cut**, a **light edge**, and **a cut respecting set `A`**.
3. Distinguish **"an edge safe for `A`"** from "an edge in every MST" and "the lightest edge in the entire graph."
4. Prove the cut theorem using the **add edge — create cycle — remove edge** (**exchange argument**) technique.
5. Trace **Kruskal** step by step with DSU/Union–Find and **Prim** with a priority queue.
6. Understand why the algorithms remain valid with **equal weights, zero weights, and negative weights**, but do not apply directly to directed graphs.
7. Recognize when an edge is **not safe**, even if it connects two different components or is a light edge of a cut that **does not respect `A`**.
8. Contrast the cut property with the **cycle property**, and deduce uniqueness under ties and bridges.
9. Run a standalone **Java 17+** program implementing Kruskal, Prim, connectivity checks, and exact output.
10. Analyze complexity, prove correctness, and self-test with edge-case graphs.

---

## 1. From Spanning Trees to Total Weight Optimization

Consider an undirected graph:

\[
G=(V,E,w)
\]

where `V` is the vertex set, `E` is the edge set, and `w(e)` is the weight of edge `e`. Weights can represent **cable connection cost**, road length, construction fee, material amount, or any additive criterion.

### 1.1. What Is a Tree?

An undirected graph is a **tree** when it is:

- **Connected**: there is a path between any two vertices.
- **Acyclic** (contains no cycles).

With `n` vertices (`n≥1`), a tree has exactly `n-1` edges. Equivalently, in a tree there is a **unique simple path** between every pair of vertices.

### 1.2. What Is a Spanning Tree?

A **spanning tree** of a connected undirected graph `G` is an edge set `T⊆E` such that:

1. `T` connects **all vertices** of `G`.
2. `T` forms no cycles.
3. Therefore `|T|=|V|-1`.

A graph can have very many different spanning trees. The goal of an MST is to find a spanning tree with the **minimum total weight**:

\[
\operatorname{MST}(G)
=\arg\min_{T\text{ is a spanning tree}}\sum_{e\in T}w(e).
\]

The notation above refers to an optimal **edge set**; when multiple MSTs share the same minimum total weight, returning one tree suffices unless the problem asks for all of them.

### 1.3. Spanning Tree vs. Shortest Paths

These are two different problems:

- **MST:** select `n−1` edges connecting all vertices such that the **total weight of selected edges** is minimized.
- **Shortest-path tree from `s`:** for every vertex `v`, the path from `s` to `v` on the tree must be a shortest path in the original graph.

An MST **does not guarantee** that paths from a source to all vertices are shortest. Nor does a shortest-path tree **necessarily** have the minimum total edge weight.

Triangle example:

```text
A --1-- B
 \      /
  2    1
   \  /
     C
```

If the source is `A`, the direct path `A→C` costs 2, equal to `A→B→C` of cost 2; however, in another graph with different weights, the shortest path might not lie on the MST. Do not use Prim/Kruskal results to answer path-distance queries if the problem asks for Dijkstra.

### 1.4. Disconnected Graphs

If a graph is disconnected, **no single spanning tree connects all of `V`**. Instead, we can find a **minimum spanning forest (MSF)**: each connected component receives its own MST.

Example:

```text
A --(-2)-- B     C --5-- D     E (isolated)
```

The forest has three trees/components: `{A,B}`, `{C,D}`, and `{E}`; the total edge weight is `-2+5=3`. You must not call this entire forest "an MST of the five-vertex graph" because the graph is disconnected.

---

## 2. What Is a Cut?

Choose a vertex subset `S` that is a **non-empty proper subset** of `V`:

\[
\varnothing\ne S\subsetneq V.
\]

The cut `(S,V\setminus S)` partitions the vertices into **two sides**:

- Side 1: `S`.
- Side 2: the remaining vertices `V\setminus S`.

An undirected edge `e=\{u,v\}` **crosses the cut** if one endpoint is in `S` and the other is outside `S`:

\[
u\in S,\quad v\notin S
\quad\text{or vice versa}.
\]

The set of edges crossing the cut is commonly denoted `\delta(S)`:

\[
\delta(S)
=\{\{u,v\}\in E:\;u\in S,\ v\notin S\}.
\]

### 2.1. Simple Example

Graph:

```text
A --4-- B
|       |
3       2
|       |
C --4-- D
```

Choose `S=\{A,C\}`. Edge `AB` has one endpoint `A` in `S` and `B` outside → crosses the cut. Edge `CD` also crosses. Edge `AC` lies wholly inside `S`, while edge `BD` lies wholly outside `S`; those two edges **do not cross**.

**A cut is a partition of vertices, not a way of "splitting the graph into pre-existing components."** Many different sets `S` can be chosen; edges crossing `S` still connect the two sides in the original graph.

### 2.2. Light Edge of a Cut

An edge `e` is a **light edge** crossing cut `S` if:

\[
e\in\delta(S),\qquad
w(e)=\min_{f\in\delta(S)}w(f).
\]

In other words: **`e` has the smallest weight among all edges crossing that cut**.

Multiple edges may tie for this minimum value. In that case, **each tied edge is a light edge**; an algorithm needs a tie-breaking rule for deterministic output, yet the theorem remains true.

For example, edges crossing `S` have weights `3, 3, 8`. There are **two** light edges of weight 3. The edge of weight 8 is not a light edge even though it is a valid edge connecting the two sides.

### 2.3. There Must Be a Crossing Edge

On a connected graph, every valid cut has at least one crossing edge; otherwise, the two sides cannot be connected.

On a disconnected graph, one could choose `S` to be one or more complete connected components, in which case `\delta(S)=\varnothing`. **You cannot take a minimum over an empty set** or speak of "the lightest edge of the cut" when no edges cross it.

In an MSF, the argument is applied **per connected component**, where enough edges exist to build a tree inside that component.

---

## 3. Edge Set `A` and the "Cut Respects `A`" Condition

While building an MST, let **A** be the set of edges already chosen. The algorithm wants to maintain the invariant:

\[
\boxed{\text{There exists at least one MST containing all edges of }A.}
\]

`A` does **not necessarily** connect all vertices yet. Typically `A` is a **forest** — acyclic — since it is a subset of a tree.

A cut `(S,V\setminus S)` is said to **respect `A`** if **no edge in `A` crosses the cut**:

\[
A\cap\delta(S)=\varnothing.
\]

### 3.1. Intuition: "Do Not Split an Already-Built Tree"

If `A` already contains edge `B–C`, a cut placing `B` and `C` on **opposite sides** crosses an edge belonging to `A`. That cut **does not respect `A`**.

If `A` contains small trees, a cut respecting `A` must place **each component of forest `A` wholly on one side**; it must not split a component already connected by `A`.

### 3.2. Why Does This Condition Matter?

In the exchange-argument proof, we will find an edge `f` belonging to an original MST to **remove** after adding edge `e`. If the cut respects `A`, every edge crossing the cut is **not in `A`**. Therefore the removed edge `f` is guaranteed **not** to be an edge already committed in `A`; we preserve all previous choices.

If the cut **does not respect `A`**, that guarantee disappears. An edge `e` may be a light edge of a cut yet **not be safe for `A`** because adding it to `A` creates a cycle or forces removing an edge already committed.

### 3.3. "A Is a Forest" Is Not Enough

If `A` is merely an arbitrary forest that does not lie inside **any MST**, no additions of edges can turn it into an MST; the safety theorem cannot rescue a bad earlier choice.

The theorem's hypothesis is stronger:

\[
\exists T\text{ that is an MST such that }A\subseteq T.
\]

Being an acyclic forest is **necessary**, but not **sufficient**, for `A` to still be completable into an MST.

---

## 4. What Is a Safe Edge?

Let `A` be the current chosen edge set. An edge `e` is called **safe for `A`** if:

\[
\boxed{
\exists T'\text{ that is an MST of }G:
A\cup\{e\}\subseteq T'.
}
\]

Interpretation:

- Adding `e` still **preserves the possibility of completing an MST**.
- Edge `e` need not belong to **every** MST.
- Set `A\cup\{e\}` might not yet be a complete MST; it is just a **partial selection** extensible to an MST.
- "Safe" is a property **relative to `A`**, not a permanent label on an edge at all times.

### 4.1. Comparing Concepts

| Concept | Meaning |
| --- | --- |
| Light edge across `S` | Smallest weight in `\delta(S)` |
| Cut respects `A` | No edge of `A` crosses `S` |
| Safe edge for `A` | At least one MST contains `A\cup\{e\}` |
| Edge in an MST | At least one MST contains that edge |
| Edge in every MST | Every MST contains that edge |
| Edge joining two components of `A` | Endpoints lie in two different trees of forest `A`; adding it creates no cycle in `A` |

**Joining two components of `A`** does not imply the edge is **safe**: one could still pick an overly heavy wrong edge.

### 4.2. Cut Theorem — Exact Statement

Suppose:

1. `G` is a **connected, weighted undirected graph**.
2. `A` is a subset of **some MST**.
3. Cut `(S,V\setminus S)` **respects `A`**.
4. `e` is a **light edge** crossing this cut.

Then:

\[
\boxed{e\text{ is a safe edge for }A.}
\]

That is:

\[
\exists T'\text{ that is an MST}:A\cup\{e\}\subseteq T'.
\]

**Key point:** the theorem does not require weights to be **positive**, **distinct**, or the graph to be simple. It remains true for **negative or zero** edge weights and when multiple edges tie for lightest, as long as we are solving **undirected** MST.

---

## 5. Proof of the Theorem by Exchange Argument

This is the central proof of the lesson.

### 5.1. Pick an MST `T` Containing `A`

Since by assumption at least one MST contains `A`, pick one such MST and call it `T`:

\[
A\subseteq T.
\]

If `e` is already in `T`, we are done immediately: `T` contains `A\cup\{e\}`. The case to analyze is **when `e` is not yet in `T`**.

### 5.2. Adding `e` to `T` Creates Exactly One Cycle

Because `T` is a tree, the two endpoints of `e` already have **a unique path in `T`**. Adding `e` creates **a unique cycle** `C`.

Since `e` crosses cut `S`, the path in `T` connecting the endpoints of `e` must also **cross from side `S` to the other side at least once**. Thus on that path there exists an edge **`f` that also crosses cut `S`**.

At the same time:

- `e` is a light edge ⇒ `w(e)\le w(f)`.
- The cut respects `A` ⇒ no edge of `A` crosses ⇒ **`f\notin A`**.

### 5.3. Removing `f` Leaves a Spanning Tree

Let:

\[
T'=T\cup\{e\}\setminus\{f\}.
\]

`T'` still connects all vertices and has no cycles:

- Adding `e` creates exactly one cycle.
- Removing `f` from that cycle breaks the cycle without disconnecting the tree.

Because `f` is **not in `A`**, we do not delete any edge of `A`. Therefore:

\[
A\cup\{e\}\subseteq T'.
\]

### 5.4. Total Weight Does Not Increase

Compute the sum:

\[
w(T')=w(T)+w(e)-w(f)\le w(T).
\]

However, `T` is already a **minimum spanning tree**, so no spanning tree can weigh **less** than `T`. It follows that in fact:

\[
w(T')=w(T),
\]

and `T'` is also an **MST**.

We have constructed an MST `T'` containing `A\cup\{e\}`; hence **`e` is safe for `A`**. Q.E.D.

### 5.5. What Happens When Two Edges Have Equal Weight?

If `w(e)=w(f)`, the exchange does not change the total weight. `T'` is a different MST (or same edge structure depending on the case). The theorem remains true.

**Do not infer** that "a light edge is always in every MST." When multiple edges tie across a cut, we are only guaranteed that picking **one** specific light edge can lead to **at least one** MST compatible with `A`.

### 5.6. What If `e` Is the Unique Light Edge of a Cut?

If `e` is **strictly lighter than all other edges crossing the same cut**, `e` lies in **every MST**. If an MST `T` omitted `e`, we apply the exchange above and pick `f` crossing the cut along `T`'s path. Since `w(e)<w(f)`, `T'` has smaller total weight than `T`, a contradiction.

This is a **stronger** conclusion and requires the **unique / strictly lighter** condition on that cut.

---

## 6. Six-Vertex Graph Example: Choosing Safe Edges Step by Step

Consider the undirected graph with vertices `A,B,C,D,E,F`:

| Edge | Weight |
| --- | ---: |
| A–B | 4 |
| A–C | 3 |
| B–C | 1 |
| B–D | 2 |
| C–D | 4 |
| C–E | 5 |
| D–E | 2 |
| D–F | 6 |
| E–F | 3 |
| B–E | 4 |
| A–F | 9 |

The graph is connected with 6 vertices. Any spanning tree has exactly `6-1=5` edges.

### 6.1. A Sequence of Cuts Respecting `A`

Start with `A_{\mathrm{selected}}=\varnothing`. Let `S` denote the connected vertex set on the chosen side, not confusing **vertex `A`** with the **selected edge set**.

**Step 1 — `S={A}`:**

Edges crossing `S` are `A–C(3)`, `A–B(4)`, `A–F(9)`. The light edge is **`A–C(3)`**. The cut respects the empty chosen set, so `A–C` is safe.

Chosen edges: `\{A-C\}`; connected vertex set `S={A,C}`.

**Step 2 — `S={A,C}`:**

Crossing edges include `B–C(1)`, `A–B(4)`, `C–D(4)`, `C–E(5)`, `A–F(9)`. Lightest is **`B–C(1)`**.

The chosen edge `A–C` lies **wholly inside `S`**, so the cut **respects** `A_selected`. Adding `B–C` is safe.

**Step 3 — `S={A,B,C}`:**

Crossing edges include `B–D(2)`, `B–E(4)`, `C–D(4)`, `C–E(5)`, `A–F(9)`. Lightest is **`B–D(2)`** → safe.

**Step 4 — `S={A,B,C,D}`:**

Crossing edges include `D–E(2)`, `B–E(4)`, `C–E(5)`, `D–F(6)`, `A–F(9)`. Lightest is **`D–E(2)`** → safe.

**Step 5 — `S={A,B,C,D,E}`:**

Crossing edges include `E–F(3)`, `D–F(6)`, `A–F(9)`. Lightest is **`E–F(3)`** → safe.

Result:

```text
A-C (3)
B-C (1)
B-D (2)
D-E (2)
E-F (3)
```

Total:

\[
3+1+2+2+3=\boxed{11}.
\]

There are exactly 5 edges, connecting all 6 vertices, with no cycles; every step picked via the cut theorem ⇒ this is an **MST**.

### 6.2. A Notable Detail

The sequence of chosen edge weights above is:

```text
3, 1, 2, 2, 3
```

It is **not monotonically increasing**. This does not contradict correctness: at step 1, `B–C(1)` **did not cross the cut `S={A}`**, so it was not a candidate in that step.

This also highlights how **Prim** differs in edge selection from **Kruskal**: Prim picks a lightest edge **crossing the cut of the current tree**, rather than the lightest unused edge in the whole graph.

### 6.3. Total Weight Alone Does Not Validate a Result

An edge list summing to 11 is not necessarily an MST: it might fail to connect all vertices or contain a cycle. To verify an output, you must simultaneously check:

1. All edges actually exist in the graph.
2. Exactly `V-1` edges are chosen when the graph is connected.
3. The chosen edges form no cycles.
4. The chosen edges connect all vertices.
5. There is a proof or oracle showing the total weight is minimum.

Edge count and total weight **do not replace** structural validity checks.

---

## 7. Kruskal: Taking Light Edges in Global Order

**Kruskal** starts with `V` isolated vertices and an empty `A_selected`. It:

1. Sorts **all edges** in non-decreasing order of weight.
2. Examines each edge in that order.
3. If the two endpoints belong to **two different components** of forest `A_selected`, **accept the edge**.
4. If both endpoints are already in the same component, discard the edge because adding it creates a cycle.
5. When the graph is connected and `V−1` edges are chosen, stop; if edges run out earlier, the result is an **MSF**.

### 7.1. DSU / Union–Find Manages Components

To know whether two vertices are already connected by chosen edges, use **Disjoint Set Union (DSU)**:

- `find(v)` returns the representative of the component containing `v`.
- `union(u,v)` merges the two components if distinct, returning whether a merge occurred.
- Uses **path compression** and **union by size/rank** for nearly constant amortized time per operation, specifically `O(\alpha(V))`.

If `find(u)==find(v)`, adding edge `u–v` creates a cycle in the chosen forest → skip.

### 7.2. Why Is an Edge Chosen by Kruskal Safe?

Suppose Kruskal is about to accept edge `e=(u,v)`, with `u` and `v` in **two different DSU components**.

Take `S` to be **all vertices in the DSU component of `u`**. Every already-chosen edge in `A_selected` lies **wholly within one DSU component**, so **no edge of `A_selected` crosses `S`**. The cut respects `A_selected`.

Because Kruskal inspects edges in non-decreasing weight order, `e` is a **light edge** crossing this cut. If any strictly lighter edge crossing `S` had been inspected earlier, it could not have been skipped due to forming a cycle back then: two vertices connected earlier remain connected later, contradicting that they are currently in two different components.

Thus `e` is a light edge of a cut respecting `A_selected` ⇒ **`e` is safe**.

This argument still holds when weights tie: whichever light edge is selected first under tie-breaking remains safe.

### 7.3. Kruskal on the Six-Vertex Graph

Sort by weight (and on ties, by endpoint names for deterministic output):

```text
B-C 1
B-D 2
D-E 2
A-C 3
E-F 3
A-B 4
B-E 4
C-D 4
C-E 5
D-F 6
A-F 9
```

The first five accepted edges:

```text
B-C (1)
B-D (2)
D-E (2)
A-C (3)
E-F (3)
```

After accepting the fifth edge, all 6 vertices are connected with no cycles, so stop. Total `1+2+2+3+3=11`.

Difference from Prim: Kruskal picks `B–C(1)` **before** `A–C(3)` because it follows global order rather than growing from a specific root.

---

## 8. Prim: Choosing a Light Edge Crossing the Growing Tree

**Prim** starts at an arbitrary vertex `s`. It maintains:

- Set `S` of vertices already inside the growing tree.
- Edge set `A_selected` connecting vertices in `S` into a tree.
- Edges crossing the cut `(S,V\setminus S)`.

Each step, Prim picks **an edge of minimum weight with one endpoint in `S` and the other outside `S`**, adds the edge, and expands `S`.

### 8.1. Prim's Natural Cut

Because all chosen edges lie wholly inside `S`, the cut `(S,V\setminus S)` **automatically respects `A_selected`**.

The chosen edge is a **light edge of the cut**, hence safe by the theorem proved above.

Repeating until `S=V` (if the graph is connected), Prim obtains an MST.

### 8.2. Prim Using a Min-Heap

A priority queue can store edges connecting the visited set `S` to unvisited vertices. Each step:

1. Poll the smallest edge.
2. If the destination vertex is already visited, discard the stale entry.
3. If the destination vertex is unvisited, accept the edge, mark the destination visited, and push the destination's new edges into the heap.

Never mark a vertex **immediately when an edge to it is pushed**: a cheaper edge may be discovered before that vertex is selected. Mark visited only when the edge is **polled and accepted**.

### 8.3. Prim on the Six-Vertex Graph, Starting at `A`

```text
Pick A-C (3)
Pick C-B (1)
Pick B-D (2)
Pick D-E (2)
Pick E-F (3)
```

The total is also `11`. The two algorithms may differ in **order** and even in **edge set** when multiple MSTs tie, yet both must reach the minimum total.

### 8.4. Disconnected Graphs

If the heap becomes empty while unvisited vertices remain, that indicates the growing tree cannot reach the remaining vertices. To find a **minimum spanning forest**, start a new Prim tree at an unvisited vertex and repeat.

Each new root increments the **component count** of the forest; never artificially connect two components with a nonexistent edge.

---

## 9. Tied Weights, Uniqueness, and "Edges in Every MST"

### 9.1. Multiple Light Edges: Can Any One Be Chosen?

The theorem allows picking **any light edge** across a cut **respecting `A`**, provided `A` lies in at least one MST.

Triangle example:

```text
A--1--B
 \    /
  1  1
   \/
    C
```

Every tree of two of the three edges sums to 2, so there are **three distinct MSTs**. Edge `A–B` is a light edge of cut `\{A\}` and safe for empty `A_selected`, yet **does not belong to every MST** (tree `A–C`, `B–C` also sums to 2).

**Safe** means there exists **at least one** MST containing the edge, not that all MSTs must contain it.

### 9.2. When Must an Edge Appear in Every MST?

If an edge `e` is the **unique lightest edge** crossing **some cut**, then `e` belongs to **every MST** of the connected graph.

Exchange proof: if an MST omits `e`, adding `e` creates a cycle, and removing an edge `f` also crossing the cut leaves a tree. Since `e` is **strictly** lighter than `f`, the new tree is cheaper, contradicting optimality.

### 9.3. Distinct Weights and Uniqueness

If **all edges in the entire graph have distinct weights**, the MST is **unique**. This can be proved by comparing two distinct MSTs, taking the lightest edge in their symmetric difference, and applying the cut/exchange property.

The converse, however, is **false**: a graph with **some equal-weight edges** can still have a unique MST if those equal weights create no alternative choice preserving the sum.

Never conclude "two edges have the same weight ⇒ multiple MSTs exist."

### 9.4. Bridges

In a connected undirected graph, a **bridge** is an edge whose removal disconnects the graph. Every spanning tree must contain it, so every MST contains it too, **regardless of the edge's weight**.

This is a structural conclusion, not requiring the bridge to have a globally small weight. Consider the cut formed by the two components when the bridge is removed: the bridge is the **sole crossing edge**.

### 9.5. Tied Edges Can Yield Different Trees

A program breaking ties by vertex ID gives one deterministic MST. Another program preserving input order may give a different MST. In testing, when a graph has multiple MSTs, check:

- `V−1` edges, acyclic, connected.
- Optimal total weight.

Do not force a program to return the exact same order or edge set as a reference unless the specification mandates it.

---

## 10. Counterexample: A Light Edge Whose Cut Does Not Respect `A`

This point is essential to avoid over-applying the theorem.

Use the triangle with three weight-1 edges:

```text
A--1--B
 \    /
  1  1
   \/
    C
```

Suppose the already-chosen edge set is:

\[
A_{\mathrm{selected}}=\{A-B,A-C\}.
\]

This set is **already an MST**. Choose the cut `S=\{A,B\}`, with the other side `\{C\}`. Edges crossing the cut:

- `A–C(1)`, **already in `A_selected`**.
- `B–C(1)`, **not yet in `A_selected`**.

Both are light edges. If one mistakenly believes "a light edge of any cut is safe" and adds `B–C`, the new set:

```text
A-B, A-C, B-C
```

forms a **triangle cycle**. It cannot be a subset of any 3-vertex spanning tree because a tree has only two edges.

**The issue:** cut `S` **does not respect `A_selected`**, because the already-chosen edge `A–C` crosses `S`. The cut theorem **cannot be applied** to choose `B–C` in this situation.

### 10.1. Similarly: Connecting Two Components Is Not Necessarily Safe

Consider the triangle:

```text
A-B : 1
A-C : 2
B-C : 3
```

`A_selected` is empty, so the three vertices are in three separate components. Edge `B–C` of weight 3 **connects two different components**, creating no cycle if added right now.

Yet the unique MST is `\{A-B,A-C\}` with sum 3; any tree containing `B–C` is heavier. Therefore `B–C` is **not safe** for empty `A_selected`.

Take cut `S=\{C\}`: crossing edges are `A–C(2)` and `B–C(3)`. The light edge is **`A–C(2)`**, not `B–C(3)`.

**Conclusion:** "creating no cycle" is necessary for building a tree, but **not sufficient to guarantee optimality**. Kruskal pairs this condition with **sorting edges ascending**; Prim pairs it with **lightest edge across the current tree's cut**.

---

## 11. Cycle Property and Relationship to Cuts

The cut theorem helps **select** safe edges. A dual theorem helps **discard** edges that are definitely unnecessary.

### 11.1. Key Statement

If an edge `e` has weight **strictly greater than every other edge** on **some cycle** of an undirected graph, then:

\[
\boxed{e\text{ belongs to no MST}.}
\]

Edge `e` is the **unique heaviest edge** on that cycle.

### 11.2. Proof by Reverse Exchange

Suppose an MST `T` contains `e`. Removing `e` from `T` creates two components `S` and `V\setminus S`.

The cycle containing `e` still provides a path between the endpoints of `e` **not using `e`**. On this path there is at least one edge `f` crossing the cut between the two components. Since `e` is **strictly** the heaviest edge on the cycle:

\[
w(f)<w(e).
\]

Adding `f` to `T\setminus\{e\}` creates a new spanning tree cheaper than `T`. Contradiction. Hence no MST contains `e`.

### 11.3. What If the Heaviest Edge Is Tied?

An edge tied for heaviest on a cycle **can still belong to an MST**. For example, a triangle with all edges weight 1: each edge has maximum (and minimum) weight on the cycle, yet each edge belongs to two of the three MSTs.

Do not use "`≥` all other edges" to discard **all tied heaviest edges** independently.

### 11.4. Which Property Applies When?

| Situation | Tool | Conclusion |
| --- | --- | --- |
| Cut respecting `A`, a lightest crossing edge | **Cut property** | That edge is safe for `A` |
| Cut with a unique light edge | **Strong cut property** | That edge belongs to every MST |
| Cycle with a unique heaviest edge | **Cycle property** | That edge belongs to no MST |
| Edge creates no cycle with `A` | Structural forest check only | Not sufficient to prove safety |
| Light edge across a cut that does **not** respect `A` | Insufficient hypotheses | Cannot infer safety for `A` |

---

## 12. Negative Weights and Difference from Dijkstra

Some learners mistakenly transfer Dijkstra's "non-negative weights" rule to **Prim/Kruskal**.

**MST does not require non-negative weights.** The cut property only compares relative weights among edges crossing a cut, rather than relying on an added segment increasing total path cost.

Example:

```text
A --(-2)-- B     C --5-- D     E isolated
```

Kruskal picks `A–B(-2)` and `C–D(5)`, giving an MSF of total 3. Prim running per component picks the exact same two edges.

### 12.1. Why Do Negative Edges Not Cause Path-Style Issues?

An MST selects only an **acyclic edge set** connecting all vertices. There is no notion of "looping around a negative cycle infinitely," because a tree has no cycles and each edge is either chosen once or not chosen.

For **shortest paths** on graphs with negative weights, adding a segment can lower total path cost, breaking Dijkstra's greedy vertex-finalization choice. The two theorems rely on **different invariants**:

- **Dijkstra:** optimizes path length from a source; `w\ge0` ensures finalized labels cannot decrease.
- **Prim/Kruskal:** optimizes total tree edge weight; the exchange argument for the **cut property** holds even with negative weights.

### 12.2. What About Directed Graphs?

The minimum spanning tree defined here is for **undirected graphs**. If a problem asks for an **arborescence** rooted at `r` on a directed graph, that is a different problem (directed MST / minimum arborescence), typically solved with Chu–Liu/Edmonds.

Never drop edge directions, run Kruskal/Prim, and call the result an optimal arborescence; root reachability and in-degree constraints are not preserved by doing so.

---

## 13. Java 17+: Kruskal and Prim for MST / MSF

The program below implements both **Kruskal** and **Prim** for undirected graphs.

Features:

- Edges are represented by `Edge(u,v,weight)`; each undirected edge needs to be listed **once** in the input list.
- Kruskal uses **DSU with path compression + union by size**.
- Prim builds a bidirectional adjacency list and uses a `PriorityQueue` of `(from,to,weight)` candidates.
- When the graph is disconnected, both return the **minimum spanning forest** and **component count**.
- Weights are `long`, and sums use `Math.addExact` to **throw on overflow** instead of producing wrong totals.
- Comparators use `comparingLong`, avoiding subtraction of two weights that might overflow.
- Equal-weight edges break ties by vertex ID for deterministic demonstration output.
- Self-loops are allowed in the input but excluded from the tree; parallel edges are handled properly.
- Input data is never mutated.

Save as **`MstCutPropertyDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public class MstCutPropertyDemo {

    public record Edge(int u, int v, long weight) {
    }

    private record Neighbor(int to, long weight) {
    }

    private record Candidate(int from, int to, long weight) {
    }

    public record ForestResult(
            long totalWeight,
            List<Edge> edges,
            int components) {
    }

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

        int find(int x) {
            int root = x;
            while (parent[root] != root) {
                root = parent[root];
            }

            // Path compression without recursive calls.
            while (x != root) {
                int next = parent[x];
                parent[x] = root;
                x = next;
            }
            return root;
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

    private static void validate(int n, List<Edge> edges) {
        if (n < 0) {
            throw new IllegalArgumentException("negative vertex count");
        }
        Objects.requireNonNull(edges, "edges");

        for (Edge e : edges) {
            if (e == null || e.u() < 0 || e.u() >= n
                    || e.v() < 0 || e.v() >= n) {
                throw new IllegalArgumentException(
                        "invalid edge or vertex");
            }
        }
    }

    // Kruskal: global increasing edge order + DSU.
    public static ForestResult kruskal(
            int n, List<Edge> edges) {
        validate(n, edges);

        List<Edge> sorted = new ArrayList<>(edges);
        sorted.sort(
                Comparator.comparingLong(Edge::weight)
                        .thenComparingInt(Edge::u)
                        .thenComparingInt(Edge::v));

        DSU dsu = new DSU(n);
        List<Edge> chosen = new ArrayList<>();
        long total = 0;

        for (Edge e : sorted) {
            if (dsu.union(e.u(), e.v())) {
                chosen.add(e);
                total = Math.addExact(total, e.weight());

                if (chosen.size() == n - 1) {
                    break; // One spanning tree, if connected.
                }
            }
        }

        return new ForestResult(
                total, List.copyOf(chosen), dsu.components);
    }

    private static void offerOutgoing(
            int from,
            List<List<Neighbor>> adj,
            boolean[] visited,
            PriorityQueue<Candidate> pq) {

        for (Neighbor x : adj.get(from)) {
            if (!visited[x.to()]) {
                pq.offer(
                        new Candidate(from, x.to(), x.weight()));
            }
        }
    }

    // Prim over every connected component: minimum forest.
    public static ForestResult primForest(
            int n, List<Edge> edges) {
        validate(n, edges);

        List<List<Neighbor>> adj = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            adj.add(new ArrayList<>());
        }

        for (Edge e : edges) {
            if (e.u() == e.v()) {
                continue; // Self-loop cannot be a tree edge.
            }
            adj.get(e.u()).add(
                    new Neighbor(e.v(), e.weight()));
            adj.get(e.v()).add(
                    new Neighbor(e.u(), e.weight()));
        }

        PriorityQueue<Candidate> pq =
                new PriorityQueue<>(
                        Comparator.comparingLong(Candidate::weight)
                                .thenComparingInt(Candidate::from)
                                .thenComparingInt(Candidate::to));

        boolean[] visited = new boolean[n];
        List<Edge> chosen = new ArrayList<>();
        int components = 0;
        long total = 0;

        for (int root = 0; root < n; root++) {
            if (visited[root]) {
                continue;
            }

            components++;
            visited[root] = true;
            offerOutgoing(root, adj, visited, pq);

            while (!pq.isEmpty()) {
                Candidate e = pq.poll();

                if (visited[e.to()]) {
                    continue; // Old edge into the grown tree.
                }

                visited[e.to()] = true;
                chosen.add(
                        new Edge(e.from(), e.to(), e.weight()));
                total = Math.addExact(total, e.weight());

                offerOutgoing(e.to(), adj, visited, pq);
            }
        }

        return new ForestResult(
                total, List.copyOf(chosen), components);
    }

    private static String letter(int vertex) {
        return String.valueOf((char) ('A' + vertex));
    }

    private static String showEdges(List<Edge> edges) {
        List<String> names = new ArrayList<>();
        for (Edge e : edges) {
            names.add(
                    letter(e.u()) + "-" + letter(e.v())
                            + "(" + e.weight() + ")");
        }
        return names.toString();
    }

    public static void main(String[] args) {
        // A=0, B=1, C=2, D=3, E=4, F=5.
        List<Edge> graph = List.of(
                new Edge(0, 1, 4),
                new Edge(0, 2, 3),
                new Edge(1, 2, 1),
                new Edge(1, 3, 2),
                new Edge(2, 3, 4),
                new Edge(2, 4, 5),
                new Edge(3, 4, 2),
                new Edge(3, 5, 6),
                new Edge(4, 5, 3),
                new Edge(1, 4, 4),
                new Edge(0, 5, 9));

        ForestResult k = kruskal(6, graph);
        ForestResult p = primForest(6, graph);

        System.out.println(
                "Kruskal edges: " + showEdges(k.edges()));
        System.out.println(
                "Kruskal total: " + k.totalWeight()
                        + ", components: " + k.components());

        System.out.println(
                "Prim edges: " + showEdges(p.edges()));
        System.out.println(
                "Prim total: " + p.totalWeight()
                        + ", components: " + p.components());
        System.out.println(
                "Equal total: "
                        + (k.totalWeight() == p.totalWeight()));

        // Three equal edges -> more than one valid MST.
        List<Edge> triangle = List.of(
                new Edge(0, 1, 1),
                new Edge(0, 2, 1),
                new Edge(1, 2, 1));
        ForestResult t = kruskal(3, triangle);

        System.out.println(
                "Tie triangle total: " + t.totalWeight()
                        + ", edges: " + showEdges(t.edges()));

        // Two small components plus isolated vertex E.
        List<Edge> disconnected = List.of(
                new Edge(0, 1, -2),
                new Edge(2, 3, 5));
        ForestResult f = kruskal(5, disconnected);
        ForestResult fp = primForest(5, disconnected);

        System.out.println(
                "Disconnected forest total: " + f.totalWeight()
                        + ", components: " + f.components());
        System.out.println(
                "Disconnected forest edges: "
                        + showEdges(f.edges()));
        System.out.println(
                "Prim forest agrees: "
                        + (fp.totalWeight() == f.totalWeight()
                                && fp.components() == f.components()));

        System.out.println(
                "Empty graph components: "
                        + kruskal(0, List.of()).components());
    }
}
```

Compile and run with **JDK 17 or higher**:

```bash
javac MstCutPropertyDemo.java
java MstCutPropertyDemo
```

**Exact standard output:**

```text
Kruskal edges: [B-C(1), B-D(2), D-E(2), A-C(3), E-F(3)]
Kruskal total: 11, components: 1
Prim edges: [A-C(3), C-B(1), B-D(2), D-E(2), E-F(3)]
Prim total: 11, components: 1
Equal total: true
Tie triangle total: 2, edges: [A-B(1), A-C(1)]
Disconnected forest total: 3, components: 3
Disconnected forest edges: [A-B(-2), C-D(5)]
Prim forest agrees: true
Empty graph components: 0
```

### 13.1. Explaining the Output

- **Kruskal** inspects edges in ascending order, accepting `B–C(1)`, `B–D(2)`, `D–E(2)`, `A–C(3)`, `E–F(3)`.
- **Prim** starts at vertex `A` (id 0) and grows the tree through `A–C(3)`, `C–B(1)`, `B–D(2)`, `D–E(2)`, `E–F(3)`.
- Both trees have 5 edges and total **11**.
- The triangle with three weight-1 edges has three MSTs; Kruskal breaks ties by ID, picking `A–B` and `A–C`, total 2.
- The disconnected five-vertex graph has components `{A,B}`, `{C,D}`, `{E}`, giving `components=3` and forest sum `-2+5=3`.
- The empty graph (`V=0`) is represented by an empty forest with **0** components. This does not imply a spanning tree can have a root/vertex in an empty graph.

### 13.2. Why Use Java 17 Records?

`Edge`, `Candidate`, `Neighbor`, and `ForestResult` use Java 17's `record` syntax, providing accessors such as `weight()`, `u()`, and `edges()`.

`ForestResult` returns:

- `totalWeight`: total weight of selected edges.
- `edges`: list of selected edges, copied via `List.copyOf`.
- `components`: number of resulting forest components.

If `components==1` (with `n≥1`), the result is an **MST**. If `components>1`, it is an **MSF**, not a single MST of the whole graph.

### 13.3. Why Does Kruskal Use DSU?

`DSU.union(u,v)` returns `true` when the two endpoints belong to different components. Adding the edge to the forest creates no cycle, and the component count decreases by one.

If `union` returns false, the two endpoints are already connected by a path in the forest; adding the edge would form a cycle, so it is discarded.

**Path compression** shortens DSU parent chains on each `find`. **Union by size** always attaches the smaller DSU tree to the larger one, yielding amortized `O(\alpha(V))` cost per operation.

### 13.4. Why Does Prim Not Mark Settled on Push?

In Prim, the same vertex `v` can receive multiple candidate edges from visited vertices. If `v` were marked **when the first candidate is pushed**, the algorithm could be forced to accept a heavy edge before a lighter one enters the heap.

In the code:

```java
Candidate e = pq.poll();
if (visited[e.to()]) {
    continue;
}
visited[e.to()] = true;
```

A vertex is marked **only when the lightest still-valid edge is polled and accepted**. This is a lazy-heap approach for handling stale candidates.

### 13.5. Negative Weights and Overflow Control

There is no `weight>=0` check in `validate` because MST **allows negative weights**.

The sum uses:

```java
total = Math.addExact(total, e.weight());
```

If the sum overflows `long`, Java throws `ArithmeticException` instead of silently wrapping to a wrong number. In systems that must support weights or totals exceeding 64 bits, `BigInteger` can be used.

The comparator:

```java
Comparator.comparingLong(Edge::weight)
```

avoids subtracting two weights and casting to `int`, preventing ordering bugs caused by overflow.

### 13.6. Undirected Edge Representation and Self-Loops

The input lists each undirected edge **once** as `Edge(u,v,w)`. Kruskal uses that list directly; Prim inserts **both adjacency directions**.

A self-loop `u==v` cannot connect two distinct components and cannot be a tree edge: Kruskal rejects it via DSU, and Prim skips it when building adjacency lists. Multi-edges are accepted; selecting the lighter edge among those connecting the same pair works normally.

---

## 14. Time and Space Complexity

Let `V=|V|`, `E=|E|`.

### 14.1. Kruskal

- Sorting `E` edges: `O(E\log(E+1))`.
- Up to `E` `find/union` operations, amortized `O(\alpha(V))` each with path compression and union by size.
- Iterating edges and recording the forest: `O(E+V)`.

Hence:

\[
T_{\mathrm{Kruskal}}
=O(V+E\log(E+1)+E\alpha(V)).
\]

This is often written concisely as `O(E\log E)` when `E` is large enough. On connected simple graphs, `E\le O(V^2)` so it can be expressed equivalently near `O(E\log V)`, whereas in multigraphs with many parallel edges, `\log E` reflects the sorting cost more accurately.

Auxiliary space:

- DSU: `O(V)`.
- Copy of edge list for sorting: `O(E)`.
- Output of at most `V−1` edges when connected, or `V-c` edges with `c` components: `O(V)`.

Total auxiliary space is `O(V+E)` in the demo implementation.

### 14.2. Prim with an Edge-Candidate Heap

- Building bidirectional adjacency lists: `O(V+E)` time, `O(V+E)` space.
- Each undirected edge can generate a candidate when one endpoint first enters the tree; total offers are `O(E)`.
- The heap can hold `O(E)` candidates, each push/pop `O(\log(E+1))`.

An upper bound:

\[
T_{\mathrm{Prim,edge\ heap}}
=O(V+E+E\log(E+1)).
\]

Auxiliary space is `O(V+E)` for `visited`, adjacency lists, heap, and output.

A variant of **Prim with a per-vertex best-key heap** and decrease-key can keep the heap at `O(V)` and achieve `O((V+E)\log V)` with an appropriate binary heap.

### 14.3. Prim Using an Adjacency Matrix

For dense graphs, selecting the out-of-tree vertex with the **cheapest connecting key** by scanning an array in `O(V)` per step takes `O(V^2)` overall. This is a different trade-off and does not carry the `O(E\log E)` complexity of the heap code above.

### 14.4. Summary and Differences Due to Data Structures

The same cut principle yields different runtimes depending on:

- Number of vertices and edges.
- Whether the graph is sparse or dense.
- Using DSU, min-heap, indexed heap, or array scan.
- How undirected edges are represented (one entry or two per edge).
- Handling of multi-edges, self-loops, and input validation.
- Numeric types `int/long/BigInteger`.

Do not conclude "MST is always `O(V+E)`" merely because the output has `V−1` edges. Finding the **valid light edges** dominates most of the cost.

---

## 15. Proving Kruskal and Prim via the Safe-Edge Invariant

### 15.1. Common Invariant

Let `A_k` be the edge set accepted after `k` steps. Invariant:

\[
\exists T_k\text{ that is an MST}:A_k\subseteq T_k.
\]

**Base case:** `A_0=\varnothing`, which is a subset of any MST.

**Inductive step:** assume `A_k` lies inside some MST. The algorithm picks a light edge `e` crossing **a cut respecting `A_k`**. By the cut theorem, `e` is **safe**; thus `A_{k+1}=A_k∪{e}` still lies inside an MST.

When `A` has `V-1` edges, connects all vertices, and has no cycles, it is already a spanning tree. Since `A` is a subset of an MST that also has `V−1` edges, the two edge sets must be equal. Therefore `A` is an **MST**.

### 15.2. Applying to Kruskal

When inspecting edges in increasing weight order, if the two endpoints belong to different components of the chosen forest, the cut between one of those components and the rest:

- Respects `A` because all edges of `A` lie inside the components.
- Has the accepted edge as a light edge across the cut due to sorted order.

Hence every edge Kruskal accepts is safe. Edges rejected due to being in the same component form cycles and are unneeded for further merging.

### 15.3. Applying to Prim

At each step, Prim's tree covers vertex set `S`:

- Chosen edges `A` lie wholly inside `S`.
- Cut `(S,V\setminus S)` respects `A`.
- The min-heap picks a light edge leaving `S`.
- That edge is safe; it adds a new vertex without creating a cycle.

If the graph is connected, the process expands to all of `V`. Ending with `V−1` edges produces an MST.

### 15.4. Proving MSF for Disconnected Graphs

Each connected component can be viewed as its own connected subgraph. No edges exist between components, so any spanning forest must have one tree per component. Minimum total weight is achieved when **each component's tree** is an MST of that component.

The Kruskal and Prim forest implementations in the code only add edges **within real components** and maintain optimality per component, thus returning an **MSF**.

---

## 16. How to Check Whether an Edge Is Safe

Many theory problems do not ask to run full Prim/Kruskal, but simply ask "is edge `e` safe?"

### 16.1. Checklist for the Cut Theorem

1. Is the graph **undirected**, and are we considering a valid connected component?
2. Is the already-chosen set `A` **a subset of at least one MST**?
3. Has a specific cut `(S,V\setminus S)` been chosen?
4. Does the cut **respect `A`** — no edge of `A` crosses it?
5. Does edge `e` **cross** that cut?
6. Is `e` a **lightest edge** among all edges crossing the cut?
7. If yes, conclude `e` is **safe for `A`**.

If you cannot verify 2, 4, or 6, **you cannot use this theorem as proof**. That does not automatically mean `e` is unsafe; it only means the proof via the chosen cut is **insufficient**.

### 16.2. An Edge Can Be Safe Even If Not Light Across the Cut Being Viewed

"There exists a cut respecting `A` for which `e` is a light edge" is a **sufficient condition** for safety. If `e` is not light across **one** particular cut you try, that **does not prove `e` is unsafe**; there may be another cut or another argument.

Do not confuse a **sufficient proof criterion** with a complete negative test.

### 16.3. A Strong Condition to Exclude an Edge

If you find a cycle where `e` is the **unique heaviest edge**, you prove by the cycle property that `e` **belongs to no MST**. That is an exclusion proof, unlike merely observing "`e` is not light across the cut I just picked."

---

## 17. Testing Kruskal/Prim and Brute-Force Oracle

### 17.1. Recommended Test Cases

| Graph | Expected |
| --- | --- |
| 6 vertices from Section 6 | MST of total **11**, 5 edges |
| Triangle with three weight-1 edges | Total **2**, multiple MSTs |
| Path `A-B(2),B-C(4),C-D(6)` | All three edges are bridges, total 12 |
| One vertex, no edges | One 0-edge tree, total 0, `components=1` |
| Empty graph `n=0` | Empty forest, `components=0` |
| Two components and one isolated vertex | MSF, no cross-component edges |
| Negative edge `A-B(-2)` | MST/MSF is allowed to pick negative edges |
| Zero-weight edge | Must not be skipped for having weight 0 |
| Parallel edges `A-B(2),A-B(5)` | Picks weight-2 edge if connecting `A` and `B` |
| Self-loop `A-A(-100)` | Never picks self-loop despite very negative weight |
| Vertex outside `[0,n)` | Reports invalid input |
| Very large weights | `Math.addExact` throws if total overflows |

### 17.2. Result Properties for Connected Graphs

1. Exactly `n-1` edges for `n≥1`.
2. All edges are **real input edges**.
3. No cycles are created.
4. All `n` vertices lie in one component when considering only the chosen edges.
5. The sum of chosen edge weights equals `totalWeight`.
6. `components=1`.
7. Minimum sum among all spanning trees (proved by theorem or oracle).

If the graph has `c` connected components, the MSF has:

\[
|A|=n-c.
\]

On program output, check:

```text
chosenEdges.size() == n - result.components()
```

and every input component is fully spanned in the forest.

### 17.3. Brute Force for Small Graphs

For `n≤7` and small `m`, generate all edge subsets of size `n−1`:

```text
BRUTE_MST(n, edges):
    best = +INF

    for each subset T of edges with |T| = n-1:
        if T is acyclic
           and T connects all vertices:
            best = min(best, sum(weight(e) for e in T))

    return best if found
    return "no MST" if graph is disconnected
```

Then compare `best` with Kruskal and Prim results. If the graph is disconnected, run the oracle **on each connected component** and sum the values to check the MSF.

On small inputs, an independent oracle is great for catching bugs missed by sample tests, especially **tied weights, negative weights, self-loops, and multi-edges**.

### 17.4. Testing via the Cut Invariant

After each edge `e` is chosen in Kruskal/Prim on a small graph, you can:

1. Save `A` before adding `e`.
2. Identify the cut used to justify safety.
3. Verify no edge of `A` crosses the cut.
4. List all edges crossing the cut and find the minimum weight.
5. Confirm `e`'s weight equals that minimum.
6. Add `e` to `A` and confirm no cycle is formed.

This check does not replace a general proof, yet quickly catches bugs in **cut selection, comparators, or visited/DSU management**.

### 17.5. Two Algorithms Need Not Return the Same Edges

If the input has multiple MSTs, Kruskal and Prim may return different edge sets with the same total. Proper testing checks **validity + optimality**, rather than expecting equal `List<Edge>` unless detailed tie-breaking is specified.

---

## 18. Common Mistakes

1. **Confusing MST with shortest paths**, using Prim/Kruskal trees to return distances from a source.
2. **Applying the cut property to directed graphs** without the corresponding theorem for arborescences.
3. **Forgetting the condition that `A` lies in an MST**, and trying to use the cut property to repair a poorly chosen forest.
4. **Choosing a cut that does not respect `A`**, yet claiming a new light edge is safe.
5. **Checking only that an edge creates no cycle** and concluding it is safe; acyclicity alone does not ensure minimum total weight.
6. **Picking the globally lightest edge in the graph** at every Prim step, even if it does not cross the current tree's cut.
7. **Using the lightest edge out of a single vertex** instead of a light edge across the entire set `S` in Prim.
8. **Failing to examine all edges crossing the cut**, missing a lighter edge.
9. **Assuming every light edge must belong to every MST**, which fails under ties.
10. **Assuming equal-weight edges guarantee the MST is non-unique**, when a graph can still have a unique MST.
11. **Eliminating all tied heaviest edges on a cycle** using a non-strict condition, potentially eliminating valid MSTs.
12. **Accepting cycle-forming edges** in Kruskal due to missing DSU checks.
13. **Broken union** or missing path compression in DSU, skewing component checks.
14. **Marking Prim `visited` upon push** instead of upon acceptance, risking keeping a heavier edge.
15. **Not skipping Prim candidates whose destination is already visited**, leading to redundant/cycle edges.
16. **Forgetting to add both adjacency directions** when implementing Prim on undirected graphs.
17. **Putting both directions in the input AND doubling them again during adjacency construction**, complicating edge-count checks even if total weight stays unchanged.
18. **Assuming a disconnected graph still has a graph-wide MST**, inventing virtual connecting edges.
19. **Filtering out negative-weight edges** by confusing Dijkstra's assumption with MST.
20. **Subtracting weights in a comparator** for large `long` values, risking overflow.
21. **Summing weights in `int`** when totals can exceed 32-bit range.
22. **Failing to validate `n`, vertex IDs, or null edges**, causing hard-to-trace runtime errors.
23. **Inferring optimality solely from `n−1` edges and acyclicity**, which are only structural conditions.
24. **Forcing Kruskal and Prim to match in edge order/set** when a graph has multiple equal-weight MSTs.
25. **Stating `O(V+E)` as Kruskal's overall complexity** while ignoring edge sorting.
26. **Assuming any chosen cut always has crossing edges** on disconnected graphs; a cut separating components can be empty.
27. **Mishandling very negative self-loops**, thinking light edges are automatically valid in a tree; a self-loop cannot cross a two-sided cut.
28. **Not testing small graphs with multiple optimal solutions**, allowing equality-handling bugs to go unnoticed.

---

## 19. Self-Check Exercises

### Exercise 1 — Cut Definition

Let `V=\{A,B,C,D\}` and `S={A,C}`. Given edges `A–B`, `B–D`, `C–D`, `A–C`: which edges cross the cut `(S,V\setminus S)`?

### Exercise 2 — Light Edge

A cut has four crossing edges with weights `[3,7,3,9]`. How many light edges exist? If `A_selected` is empty and the graph is connected, can we safely choose a weight-3 edge?

### Exercise 3 — Cut Respecting `A`

Suppose `A_selected=\{A-B,C-D\}`. Does cut `S={A,B}` respect `A`? What about cut `S={A,C}`? Explain.

### Exercise 4 — Stating the Theorem

Write out all four hypotheses needed to conclude from the cut theorem that an edge `e` is "safe for `A`."

### Exercise 5 — Exchange Proof

In an MST `T` containing `A`, add a light edge `e` crossing a cut respecting `A` where `e` is not in `T`. Why can we find another edge `f` on the resulting cycle such that `f` crosses the cut and `f` is not in `A`?

### Exercise 6 — Total Weight After Exchange

If `w(e)=5`, `w(f)=7`, and `T` is already an MST, what contradiction arises? Why can this not actually happen when `e` is light across a cut respecting `A` and `T` is an MST containing `A`?

### Exercise 7 — Prim on the Six-Vertex Graph

Starting from `A`, repeatedly pick a light edge across the current tree's cut on the graph from Section 6. Record the edge order, `S` after each step, and the final total.

### Exercise 8 — Kruskal on the Six-Vertex Graph

Sort edges in ascending weight order and record the first five accepted edges. Does the sum match Prim?

### Exercise 9 — Light Edge Yet Unsafe

On a triangle with three weight-1 edges, `A_selected={A–B,A–C}`. Take cut `S={A,B}`. Why is `B–C`, despite being a light edge, not safe for `A_selected`?

### Exercise 10 — Joining Two Components Is Not Enough

On triangle `A–B(1)`, `A–C(2)`, `B–C(3)`, does edge `B–C` join two components of the empty chosen set? Is it safe? Prove your answer.

### Exercise 11 — Tied Weights

In a triangle with three weight-1 edges, how many MSTs exist? Does edge `A–B` belong to every MST?

### Exercise 12 — Unique Light Edge

If an edge `e` has weight **strictly less** than all other edges crossing a cut, does `e` appear in every MST? Explain via exchange.

### Exercise 13 — Cycle Property

On a cycle with edge weights `[1,2,5,3]`, can the weight-5 edge belong to an MST of a graph containing that cycle, given that it is the unique heaviest edge of the cycle?

### Exercise 14 — Negative Weights

Do Kruskal/Prim work with negative-weight edges? Contrast with Dijkstra.

### Exercise 15 — Spanning Forest

A graph with 7 vertices splits into three connected components. How many edges does an MSF have? Is there an MST connecting all 7 vertices?

### Exercise 16 — Bridge

A bridge has weight 100, while many other edges have weight 1. Must the bridge belong to the MST? Why?

### Exercise 17 — DSU

In Kruskal, if `find(u)==find(v)`, why must edge `u–v` be discarded even if its weight is 0 or negative?

### Exercise 18 — Prim and `visited`

Why must `v` not be marked `visited` as soon as a candidate edge to `v` is pushed into the min-heap? When is marking valid?

### Exercise 19 — Complexity Analysis

What is the complexity of Kruskal with sorting + DSU? What is Prim with an edge min-heap? When is an `O(V²)` array scan reasonable?

### Exercise 20 — Oracle

Describe how to brute-force edge subsets of size `n−1` on small graphs to find an MST and cross-check Kruskal/Prim. If the graph is disconnected, how should the oracle be adjusted?

### Exercise 21 — False Statement

"If an edge `e` is not a light edge of the cut `S` being inspected, then `e` definitely belongs to no MST." Is this true? If false, identify the flaw in reasoning.

### Exercise 22 — Uniqueness

"A graph has two equal-weight edges, so it definitely has at least two MSTs." Is this true? Identify what actually determines whether equal-weight exchanges exist.

### Suggested Answers

1. `A–B` and `C–D` cross the cut. `B–D` lies wholly on side `\{B,D\}`; `A–C` lies wholly in `S`.
2. There are two light edges of weight 3; with `A` empty, picking either weight-3 crossing edge is safe by the theorem.
3. `S={A,B}` does not cut `A–B`, and since `C,D` are both outside `S`, it does not cut `C–D` either. Therefore cut `S={A,B}` **respects** `A`. Cut `S={A,C}` cuts both `A–B` and `C–D`, so it **does not respect** `A`.
4. `G` undirected and connected; `A` lies in at least one MST; the cut respects `A`; `e` is a light edge across the cut. Then there exists an MST containing `A\cup\{e\}`.
5. The unique path in `T` between the endpoints of `e` must cross the cut at least once, so some `f` on that path crosses the cut. Because the cut respects `A`, `f` is not in `A`.
6. Exchanging gives a tree `T'` with smaller weight than `T`, `w(T')=w(T)+5-7`, contradicting that `T` is an MST. Hence under valid theorem hypotheses, there cannot simultaneously be a crossing edge `f` heavier than `e` in `T` while `T` remains optimal; in fact when `T` is an MST, the exchange must preserve weight.
7. Order: `A–C(3)`, `C–B(1)`, `B–D(2)`, `D–E(2)`, `E–F(3)`; `S` expands through `\{A,C\}`, `\{A,B,C\}`, `\{A,B,C,D\}`, `\{A,B,C,D,E\}`, `V`. Total 11.
8. Kruskal: `B–C(1)`, `B–D(2)`, `D–E(2)`, `A–C(3)`, `E–F(3)`. Total 11, matching Prim.
9. Cut `S={A,B}` cuts edge `A–C`, which is in `A_selected`, so it **does not respect `A`**. Adding `B–C` would form a triangle cycle, which cannot be a subset of an MST.
10. `B–C` connects two vertices in different components when `A` is empty, yet it is unsafe: the unique MST is `A–B(1), A–C(2)` of total 3; any tree using `B–C(3)` must have a larger sum.
11. There are three MSTs, each picking two of the three edges. `A–B` does not belong to every MST.
12. Yes. If an MST omitted `e`, exchanging another edge crossing the cut for `e` would make the tree cheaper, a contradiction.
13. No. It is the **unique** heaviest edge on the cycle; the cycle property excludes it from every MST.
14. Yes, MST relies on cut/exchange and does not require `w≥0`. Dijkstra finds shortest paths using a greedy label-finalizing rule that requires non-negative weights.
15. The MSF has `7-3=4` edges; no single MST connects the entire graph because it is disconnected.
16. Yes. Removing a bridge disconnects the graph, so every spanning tree must contain it, regardless of weight.
17. Both endpoints already have a path through `A_selected`; adding the edge creates a cycle, regardless of weight.
18. Because the first candidate edge to `v` is not necessarily the cheapest; mark visited only when the minimum valid edge is popped and chosen to expand the tree.
19. Kruskal `O(V+E\log(E+1)+E\alpha(V))`; edge-heap Prim `O(V+E+E\log(E+1))`. For small `V` or dense graphs, `O(V²)` array-scan Prim can be advantageous in practice.
20. Brute-force subsets of `n−1` edges, keep only connected acyclic subsets, and take the minimum sum. For disconnected graphs, solve per component and sum.
21. False. Not being light across one cut only shows **that cut does not prove** `e` is safe; `e` may still belong to an MST via another cut or reason.
22. False. Having two equal weights is insufficient to create a cost-preserving exchange. One must examine cycle/cut structure and whether an equal-sum alternative MST exists.

---

## Key Takeaways

**Cut property:** if `A` lies in at least one MST and cut `(S,V\setminus S)` **respects `A`**, then **every lightest edge crossing the cut is a safe edge for `A`**. Proved by taking an MST containing `A`, adding `e` to form a cycle, removing another crossing edge `f` (so `f` is not in `A`), and comparing `w(e)\le w(f)`. The resulting tree is still an MST and contains `A` together with `e`.

**Kruskal** applies this by choosing edges in ascending order that connect **two distinct DSU components**. **Prim** applies it by choosing a lightest edge going **from the growing tree to the outside**. Both produce an MST when the undirected graph is connected, or an MSF when disconnected; both remain correct when **weights are tied, zero, or negative**. Being a "light edge" does not mean "in every MST," and "creating no cycle" is not enough to prove optimality without the safe-edge condition.
