# Vertex covers, matchings, and min-max duality

In the **Paths and Networks** chapter, this lesson studies two ways of choosing graph elements: selecting edges with no shared endpoints for matching and selecting vertices to cover all edges. The matching problem seeks the largest set of non-overlapping edges; the vertex cover problem seeks the smallest set of vertices such that every edge has at least one endpoint selected. The two problems satisfy a lower-bound relationship in all graphs and a special equality relationship in bipartite graphs by König's theorem.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it develops the ability to reason about correctness, analyze algorithmic growth, and model problems using mathematical notation and structures. Matchings and vertex covers are fundamental models for task assignment, pairing people with tasks, resource allocation, and identifying sets of components to monitor in order to cover all links.

After this lesson, learners can:

- Define matchings, maximum matchings, maximal matchings, and perfect matchings.
- Define vertex covers and the minimum vertex cover number.
- Prove that matching size never exceeds vertex cover size.
- State Hall's theorem for matchings saturating one side of a bipartite graph.
- State and explain König's theorem: maximum matching and minimum vertex cover have the same size in bipartite graphs.
- Use augmenting paths to improve a matching.
- Find a minimum vertex cover from a maximum matching in a bipartite graph.
- Distinguish min–max relationships in bipartite graphs versus general graphs.
- Relate matchings, vertex covers, and edge covers to assignment problems in computer science.

## 1. Bipartite graphs and the matching problem

A simple undirected graph `G=(V,E)` is a **bipartite graph** if its vertex set can be partitioned into two disjoint sets `L` and `R` such that every edge connects a vertex in `L` with a vertex in `R`:

\[
V=L\cup R,\qquad L\cap R=\varnothing,
\]

\[
E\subseteq\{\{u,v\}:u\in L,\ v\in R\}.
\]

For example, in an assignment problem, `L` can be the set of employees and `R` the set of tasks; edge `uv` indicates employee `u` can take task `v`.

A **matching** is an edge set `M⊆E` such that no two edges in `M` share an endpoint. In other words, each vertex appears in at most one selected edge.

For a matching `M`, vertices lying on an edge in `M` are called **matched** vertices; remaining vertices are **unmatched**.

## 2. Types of matchings

### Maximum matching

A matching has **maximum size** (*maximum matching*) if no other matching in the graph contains more edges. The size of a maximum matching is denoted:

\[
\nu(G)=\max\{|M|:M\text{ is a matching of }G\}.
\]

### Maximal matching

A matching is **maximal** (*maximal matching*) if no edge can be added to it while preserving the matching property.

The two concepts are not identical:

- **Maximum in size:** no larger matching exists.
- **Maximal under inclusion:** no new edge can be added to the current matching.

Every maximum matching is maximal, yet a maximal matching may not be maximum.

### Perfect matchings and one-sided saturating matchings

- A **perfect matching** matches every vertex of the graph. Because each edge matches exactly two vertices, the graph must have an even number of vertices.
- A matching **saturates set `L`** (*matching saturating `L`*) if every vertex of `L` is matched; vertices of `R` may remain left over.
- If a matching saturates both `L` and `R`, it is a perfect matching.

In a bipartite graph, if `|L|=|R|`, a matching saturating `L` is also a perfect matching because then every vertex in `R` must also be matched.

In an assignment problem, a matching saturating the employee set means every employee is assigned exactly one task, though some tasks may remain unassigned if there are more tasks.

## 3. Example distinguishing maximal and maximum

Consider a path graph with four vertices:

```mermaid
graph LR
    A((a)) --- B((b))
    B --- C((c))
    C --- D((d))
```

The edge set `M₁={bc}` is a maximal matching: both edges `ab` and `cd` touch `b` or `c`, so no edge can be added to `M₁`.

However, `M₁` is not maximum in size because:

\[
M_2=\{ab,cd\}
\]

is a matching with two edges. Thus:

\[
|M_1|=1<2=|M_2|=\nu(P_4).
\]

This example shows that being unable to add an edge to a current matching does not prove it has the largest size.

## 4. Vertex covers

A vertex set `C⊆V` is called a **vertex cover** if every edge of the graph has at least one endpoint in `C`:

\[
\forall\{u,v\}\in E,\quad u\in C\text{ or }v\in C.
\]

In other words, after selecting vertices in `C`, no edge remains with both endpoints outside `C`.

A vertex cover has **minimum size** (*minimum vertex cover*) if no vertex cover contains fewer vertices. The minimum vertex cover size is denoted:

\[
\tau(G)=\min\{|C|:C\text{ is a vertex cover of }G\}.
\]

For example, in graph `P₄` from the previous section, the set `{b,c}` is a vertex cover because all three edges `ab,bc,cd` touch at least one of the two vertices `b,c`. The set `{a,c}` is also a vertex cover. Three edges cannot be covered by one vertex, so `τ(P₄)=2`.

## 5. Fundamental bound: matching is no larger than vertex cover

For every finite graph `G`, we always have:

\[
\boxed{\nu(G)\le\tau(G).}
\]

### Proof

Take any matching `M` and any vertex cover `C`.

The edges in `M` share no endpoints pairwise. Because `C` must touch every edge, each edge of `M` requires at least one endpoint selected in `C`. Since the edges of `M` share no vertices, one vertex in `C` cannot simultaneously touch two different edges of `M`.

Therefore:

\[
|C|\ge|M|.
\]

This holds for every matching and every vertex cover. Taking a maximum matching and a minimum vertex cover, we obtain:

\[
\nu(G)\le\tau(G).
\]

This bound holds for both bipartite graphs and general graphs. König's theorem will tell when equality can be achieved.

## 6. Augmenting paths

An **alternating path** with respect to a matching `M` is a path whose edges alternate between not in `M`, in `M`, not in `M`, in `M`, ... or starting in the reverse order.

An **augmenting path** is an alternating path whose two endpoints are both unmatched. When flipping the membership of edges along the path—bringing edges not in `M` in and removing edges currently in `M`—we obtain a new matching with one more edge.

For example, on the path:

\[
u_1-v_1-u_2-v_2,
\]

suppose edge `v₁u₂` is in `M`, while `u₁v₁` and `u₂v₂` are not in `M`. Both endpoints `u₁` and `v₂` are unmatched. After flipping edge states along the path, we add two edges and remove one edge, so the matching size increases by 1.

```mermaid
flowchart LR
    A[u₁ chưa ghép] -->|không thuộc M| B[v₁]
    B -->|thuộc M| C[u₂]
    C -->|không thuộc M| D[v₂ chưa ghép]
```

### Berge's lemma

A matching `M` is a maximum matching if and only if there is no augmenting path with respect to `M`.

- If an augmenting path exists, flipping edge states along the path increases the matching size, so `M` is not maximum.
- Conversely, if a matching larger than `M` exists, consider the symmetric difference of the two edge sets. The components of the subgraph formed by the symmetric difference are alternating paths or cycles. Because the new matching has more edges, there must be at least one component that is an alternating path with more new edges than old edges; the two endpoints of that component are unmatched in `M`. That is an augmenting path.

Berge's lemma provides the basis for maximum matching algorithms: repeatedly find an augmenting path and flip states until no path remains.

## 7. Hall's theorem: when can an entire side be matched?

Given a bipartite graph `G=(L∪R,E)`. For a subset `S⊆L`, denote `N(S)` as the set of vertices in `R` adjacent to at least one vertex in `S`:

\[
N(S)=\{v\in R:\exists u\in S,\ \{u,v\}\in E\}.
\]

**Hall's theorem** states that there exists a matching saturating all of `L` if and only if:

\[
\boxed{|N(S)|\ge|S|\quad
\text{for all }S\subseteq L.}
\]

This condition says any group `S` of vertices on the left must have at least that many options on the right. If a group of 4 employees can only do 3 different tasks, each person cannot be assigned a distinct task.

### Why is the condition necessary?

Suppose there is a matching saturating `L`. Each vertex in `S` is matched with a distinct vertex in `N(S)`, because matching edges share no endpoints. Therefore:

\[
|N(S)|\ge|S|.
\]

This holds for all `S⊆L`.

### Example failing Hall's condition

Given `L={a,b,c}` and `R={1,2}` with edges:

\[
E=\{a1,b1,c1,c2\}.
\]

With `S={a,b}` we have:

\[
N(S)=\{1\},\qquad |N(S)|=1<2=|S|.
\]

Therefore no matching can saturate all of `L`. Both vertices `a,b` have only one option `1`, so at least one vertex must remain unmatched.

### Why is Hall's condition also sufficient?

The sufficiency direction can be proved by induction on the number of vertices in `L`. Suppose Hall's condition holds for all subsets of `L`.

- If there exists a non-empty proper subset `S` of `L` such that `|N(S)|=|S|`, first apply the induction hypothesis to the subgraph on `S∪N(S)` to get a matching saturating `S`. Then consider the remaining graph on `L\S` and `R\N(S)`. For every `T⊆L\S`, Hall's condition for `S∪T` gives:

  \[
  |N(T)\setminus N(S)|
  =|N(S\cup T)|-|N(S)|
  \ge |S|+|T|-|S|=|T|.
  \]

  Thus the remaining graph still satisfies Hall's condition; induction matches and saturates `L\S`. Combining the two parts yields a matching saturating all of `L`.
- If no non-empty proper subset `S⊂L` achieves equality, then every non-empty proper subset `S⊂L` has `|N(S)|≥|S|+1`. Choose a vertex `u∈L` and a neighbor `v∈R` (a neighbor exists by Hall's condition). Match `u` with `v`, then delete these two vertices. Deleting `v` removes at most one neighbor from each set `T⊆L\{u}`; since previously `|N(T)|≥|T|+1`, the remaining graph still satisfies Hall's condition. By induction, the remainder has a matching saturating `L\{u}`; adding edge `uv` gives a matching saturating `L`.

The base cases with `|L|=0` or `|L|=1` are checked directly. Thus Hall's condition is sufficient.

### Meaning in assignment

If `L` is employees, `R` is tasks, and edges represent capability to perform them, Hall's theorem gives the exact condition for every employee to receive a separate task. It is not enough to check only that each employee has at least one suitable task; every subset of employees must be checked.

## 8. König's theorem: min–max duality

**König's theorem** states:

> In every finite bipartite graph, the size of a maximum matching equals the size of a minimum vertex cover.

Written symbolically:

\[
\boxed{\nu(G)=\tau(G)\quad
\text{if }G\text{ is a bipartite graph}.}
\]

We already know `ν(G)≤τ(G)` for all graphs. König's theorem asserts that in a bipartite graph, there always exists a vertex cover having exactly `ν(G)` vertices. Thus two seemingly different optimization problems have the same optimal value.

This is a **min–max** relationship: the maximum value of a matching equals the minimum value of a vertex cover.

## 9. Proof of König's theorem via alternating paths

Given a bipartite graph `G=(L∪R,E)` and a maximum matching `M`. We will construct a vertex cover of size exactly `|M|`.

### Step 1: Find vertices reachable via alternating paths

Start from all unmatched vertices on side `L`. Follow:

- Edges **not in `M`** when going from `L` to `R`.
- Edges **in `M`** when going from `R` to `L`.

Let `Z_L` and `Z_R` be the vertices on sides `L` and `R` respectively reachable in this way.

Because `M` is maximum, there cannot be an augmenting path ending at an unmatched vertex in `R`. Therefore every vertex in `Z_R` is matched.

### Step 2: Construct the vertex cover

Set:

\[
\boxed{C=(L\setminus Z_L)\cup Z_R.}
\]

We select:

- Unreachable vertices on the left (`L\Z_L`).
- Reachable vertices on the right (`Z_R`).

### Step 3: Prove `C` covers every edge

Consider any edge `uv` with `u∈L`, `v∈R`.

- If `u∉Z_L`, then `u∈C`, so the edge is already covered.
- If `u∈Z_L` and edge `uv` is not in `M`, the alternating-walk rule allows going from `u` to `v`; hence `v∈Z_R⊆C`.
- If `u∈Z_L` and edge `uv` is in `M`, then `u` cannot be an unmatched starting vertex. It was reached precisely via the matched edge from its partner in `R`, so `v∈Z_R⊆C`.

In every case, at least one endpoint of the edge belongs to `C`. Thus `C` is a vertex cover.

### Step 4: Prove the cover size equals the matching size

All unmatched vertices in `L` are starting points, so they belong to `Z_L`. Therefore all vertices in `L\Z_L` are matched.

Each vertex in `Z_R` is also matched; its partner on side `L` lies in `Z_L`. Conversely, each matched vertex in `Z_L` has its corresponding partner in `Z_R`. Because edges of `M` share no endpoints, we have a one-to-one correspondence:

- Matching edges with left endpoint outside `Z_L` correspond to vertices in `L\Z_L`.
- Matching edges with right endpoint inside `Z_R` correspond to vertices in `Z_R`.

Therefore:

\[
|M|=|L\setminus Z_L|+|Z_R|=|C|.
\]

On the other hand, for every matching and vertex cover we already have `ν(G)≤τ(G)`. We just constructed a vertex cover `C` with `|C|=|M|=ν(G)`, so:

\[
\nu(G)\le\tau(G)\le|C|=\nu(G).
\]

It follows that:

\[
\boxed{\nu(G)=\tau(G).}
\]

König's theorem is proved.

## 10. Example applying König's theorem

Consider the bipartite graph:

\[
L=\{a,b,c\},\qquad R=\{1,2\},
\]

with edges:

\[
E=\{a1,b1,b2,c2\}.
\]

```mermaid
graph LR
    subgraph L[Phía L]
      A((a))
      B((b))
      C((c))
    end
    subgraph R[Phía R]
      X((1))
      Y((2))
    end
    A --- X
    B --- X
    B --- Y
    C --- Y
```

A matching of size 2 is:

\[
M=\{a1,c2\}.
\]

There cannot be a larger matching because side `R` has only 2 vertices. Therefore:

\[
\nu(G)=2.
\]

The vertex set `C={1,2}` is a vertex cover: every edge has an endpoint in `C`. Since `ν(G)≤τ(G)` and this cover has 2 vertices, we have:

\[
2=\nu(G)\le\tau(G)\le2.
\]

Thus:

\[
\boxed{\tau(G)=\nu(G)=2.}
\]

This example shows a maximum matching solution simultaneously provides a lower bound for vertex covers, while a vertex cover of the same size certifies optimality of both.

## 11. Finding a minimum vertex cover from a maximum matching

König's proof also gives a method to construct a minimum vertex cover in a bipartite graph:

1. Find a maximum matching `M`.
2. Mark all unmatched vertices on side `L` as starting points.
3. Find all vertices reachable via alternating paths: unmatched edges from `L` to `R`, matched edges from `R` to `L`.
4. Obtain `Z_L` and `Z_R`.
5. Return:

\[
C=(L\setminus Z_L)\cup Z_R.
\]

Set `C` is a minimum vertex cover and has size equal to the maximum matching.

If the matching already saturates all of `L`, there are no unmatched starting vertices in `L`; then `Z_L=Z_R=∅` and the formula returns `C=L`, which is a vertex cover. In this case `|L|=|M|`, so by König's theorem this cover is also minimum.

## 12. Algorithms for finding maximum matchings

### Finding augmenting paths

For a bipartite graph, one can start from an empty matching and repeatedly search for an augmenting path. Each time a path is found, flip edge states on the path to increase matching size by 1. When no augmenting path remains, Berge's lemma guarantees the current matching is maximum in size.

A basic implementation uses DFS to try finding an augmenting path from each vertex on the left. With an adjacency list representation, this implementation typically has a time bound of `O(|V||E|)` in the general case of simple DFS matching.

### Hopcroft–Karp

The **Hopcroft–Karp** algorithm finds multiple shortest augmenting paths in the same phase, thereby improving performance on bipartite graphs:

\[
O(|E|\sqrt{|V|})
\]

for running time. This is the standard algorithm for maximum matching in large bipartite graphs.

After obtaining a maximum matching, we can use the alternating traversal from the previous section to extract a minimum vertex cover. Thus in bipartite graphs, solving the matching problem once also provides a solution for the vertex cover problem.

## 13. Independent sets and the relation `α(G)+τ(G)=|V|`

A vertex set `I⊆V` is an **independent set** if no edge connects two vertices in `I`.

Set `C` is a vertex cover if and only if its complement `V\C` is an independent set:

\[
C\text{ is a vertex cover}
\quad\Longleftrightarrow\quad
V\setminus C\text{ is an independent set}.
\]

Let `α(G)` be the size of a maximum independent set. Because taking the complement turns a vertex cover into an independent set and vice versa, we have:

\[
\boxed{\alpha(G)+\tau(G)=|V|.}
\]

This identity holds for every finite graph, not just bipartite graphs.

In bipartite graphs, combining with König's theorem gives:

\[
\boxed{\alpha(G)+\nu(G)=|V|.}
\]

Therefore, once the maximum matching size is known, we also deduce the maximum independent set size of the bipartite graph.

## 14. Edge covers and relation to matchings

An **edge cover** is an edge set `F⊆E` such that every vertex is an endpoint of at least one edge in `F`. Unlike vertex cover, edge cover selects edges to cover all vertices.

The minimum number of edges in an edge cover is denoted `ρ(G)`. If a graph has an isolated vertex, no edge cover exists, because no edge can cover that isolated vertex.

For a finite graph without isolated vertices, there is the relation:

\[
\boxed{\rho(G)=|V|-\nu(G).}
\]

### Explaining the formula

Take a maximum matching `M` with `ν(G)` edges. It covers `2ν(G)` vertices. Each unmatched vertex has at least one incident edge because the graph has no isolated vertices. Pick one incident edge for each unmatched vertex. There cannot be an edge connecting two unmatched vertices, because then that edge could be added to `M` to increase the matching size. Hence the added edges are distinct and together with `M` form an edge cover with:

\[
\nu(G)+(|V|-2\nu(G))=|V|-\nu(G)
\]

edges.

Conversely, consider a minimum edge cover. In the subgraph formed by the edges of the cover, there cannot be a cycle or a path of three or more edges, because a middle edge could be removed while every vertex remains covered. Hence every component of a minimum edge cover is a star (including a single edge). Picking one edge from each component forms a matching. If the cover has `k` edges on `n` vertices, the number of components is `n−k`; therefore `ν(G)≥n−k`, implying `k≥n−ν(G)`. Combining both directions yields the formula.

## 15. Why is König's equality special to bipartite graphs?

In every graph:

\[
\nu(G)\le\tau(G).
\]

Yet equality does not hold for all general graphs.

### Example: triangle `K₃`

In a triangle, a matching can contain only one edge because any two edges share a vertex. Thus:

\[
\nu(K_3)=1.
\]

To cover all three edges, at least two vertices must be chosen. Therefore:

\[
\tau(K_3)=2.
\]

It follows that:

\[
\nu(K_3)<\tau(K_3).
\]

The triangle is not a bipartite graph, so this does not contradict König's theorem.

### Distinguishing applicability conditions

- Theorem `ν(G)≤τ(G)` applies to every finite graph.
- König's theorem `ν(G)=τ(G)` applies to bipartite graphs.
- Do not use König's theorem for general graphs without verifying the graph is bipartite.

## 16. Hall's theorem and König's theorem answer two different questions

The two theorems are often used together yet answer two distinct questions:

| Theorem | Question | Conclusion |
|---|---|---|
| Hall | Can all vertices on side `L` be matched? | A matching saturating `L` exists iff `|N(S)|≥|S|` for all `S⊆L` |
| König | How does maximum matching size relate to minimum vertex cover size? | `ν(G)=τ(G)` in bipartite graphs |

Hall's is an existence condition for a matching saturating one side. König's is a min–max relationship between two optimization problems. A graph may have no matching saturating `L` yet still satisfy König's theorem like every bipartite graph.

For example, the graph with `L={a,b,c}`, `R={1,2}` in the Hall section cannot saturate `L`, yet its maximum matching has size 2 and its minimum vertex cover also has size 2.

## 17. Applications in assignment problems

Suppose there is an employee set `L` and a task set `R`. An edge connects an employee to a task if the employee has the skills to perform that task.

- A matching is an assignment set where each employee and each task appears at most once.
- Maximum matching finds the largest number of assignment pairs.
- A matching saturating `L` finds a way to assign a distinct task to every employee.
- Minimum vertex cover finds the smallest number of employees and tasks such that every feasible pair (every edge) has at least one endpoint in the selected set.

If the maximum matching has size `k`, König's theorem guarantees we can choose exactly `k` vertices to cover all edges in the bipartite graph. This cover set may consist of employees, tasks, or a combination of both.

In operations, a minimum vertex cover can be interpreted as the smallest set of focal points to monitor so that every feasible relation touches at least one selected focal point. The exact business meaning depends on what vertices and edges model.

## 18. Vertex cover and optimization problems

Minimum vertex cover can be formulated as a binary integer program. For each vertex `v`, introduce variable:

\[
x_v=\begin{cases}
1,&v\text{ is selected in the cover},\\
0,&v\text{ is not selected}.
\end{cases}
\]

We need to minimize:

\[
\min\sum_{v\in V}x_v
\]

subject to constraints for each edge `{u,v}`:

\[
x_u+x_v\ge1,\qquad x_w\in\{0,1\}\text{ for all }w\in V.
\]

Each constraint ensures the corresponding edge is covered. For bipartite graphs, König's theorem guarantees the optimal value of vertex cover equals the maximum matching size. In linear optimization, this relates to the integrality of matching and vertex cover problems on bipartite graphs.

For general graphs, minimum vertex cover is computationally harder; the decision problem of whether a vertex cover of size at most `k` exists is NP-complete. Thus bipartite structure has major practical value: it allows exact efficient solutions via matching algorithms.

## 19. Common mistakes

| Mistake | Why wrong or insufficient? | How to fix |
|---|---|---|
| Confusing maximal matching with maximum matching | Not being able to add an edge does not guarantee largest size | Search for augmenting paths or compare with an upper bound |
| Allowing two matching edges to share a vertex | Violates matching definition | Verify each vertex appears at most once |
| Confusing vertex cover with edge cover | Vertex cover selects vertices; edge cover selects edges | Clearly identify the selected objects and objects to be covered |
| Thinking `ν(G)=τ(G)` holds for all graphs | A triangle has `ν=1`, `τ=2` | Only use König's theorem when the graph is bipartite |
| Checking only that each left vertex has a neighbor | Hall's condition must hold for every subset `S` | Check subgroups and sizes of `N(S)` |
| Using Hall to conclude about minimum vertex cover | Hall examines one-sided saturating matchings | Use König for maximum matching / minimum vertex cover duality |
| Building cover from wrong-direction alternating paths | May miss uncovered edges | Go from `L` to `R` via unmatched edges and from `R` to `L` via matched edges |
| Applying edge cover formula when isolated vertices exist | No edge cover exists to cover isolated vertices | Check that the graph has no isolated vertices first |

## 20. Procedure for solving matching and cover problems

When encountering an assignment or covering problem on graphs, proceed as follows:

1. **Identify the graph:** identify vertex sets, edge set, and the meaning of each side.
2. **Check bipartiteness:** confirm every edge connects `L` to `R` if wanting to use Hall or König.
3. **Determine matching objective:** maximum pairs, matching all vertices on one side, or perfect matching?
4. **Find a matching:** use augmenting paths; for large bipartite graphs Hopcroft–Karp can be used.
5. **Check maximality:** confirm no augmenting path remains.
6. **Find a vertex cover:** use König's theorem and the vertex sets reachable via alternating paths.
7. **Check bounds:** verify the vertex cover touches every edge and has size equal to the maximum matching.
8. **Check related identities:** use Hall if checking one-sided saturating matchings; use `α(G)+τ(G)=|V|` if independent sets are needed; use `ρ(G)=|V|−ν(G)` if edge covers are needed and the graph has no isolated vertices.
9. **Interpret:** translate mathematical results into required numbers of assignments, focal points, or resources.

Before concluding, ask yourself:

- Is the graph genuinely bipartite?
- Is the current matching merely maximal or actually maximum in size?
- Does any augmenting path exist?
- Does the chosen vertex set touch every edge?
- Is Hall's condition checked across all subsets of the side to be saturated?
- Does the min–max relation being used satisfy its hypotheses?

## 21. Key takeaways

- A matching is a set of edges pairwise sharing no endpoints; `ν(G)` is the maximum matching size.
- A maximal matching cannot have edges added; a maximum matching has the largest size.
- A vertex cover is a set of vertices touching every edge; `τ(G)` is the minimum vertex cover size.
- For every graph, `ν(G)≤τ(G)` because each edge of a matching needs its own covering vertex.
- An augmenting path increases matching size; a matching is maximum if and only if no augmenting path exists.
- Hall's theorem: a matching saturating `L` exists if and only if `|N(S)|≥|S|` for all `S⊆L`.
- König's theorem: in bipartite graphs, `ν(G)=τ(G)`.
- From a maximum matching, a minimum vertex cover can be constructed via `C=(L\Z_L)∪Z_R`.
- For every graph, `α(G)+τ(G)=|V|`; for bipartite graphs, combining with König gives `α(G)+ν(G)=|V|`.
- If there are no isolated vertices, the minimum edge cover number satisfies `ρ(G)=|V|−ν(G)`.
- Do not apply König's equality to general graphs; for example `K₃` has `ν=1` and `τ=2`.
