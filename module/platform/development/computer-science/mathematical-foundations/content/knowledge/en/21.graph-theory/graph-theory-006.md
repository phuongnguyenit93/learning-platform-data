# Graph isomorphism and preserved invariants

In the **Computer Science Mathematical Foundations** module, graphs are used to model computer networks, dependency relationships, paths, connectivity, and many discrete structures. Two graphs may be drawn in very different shapes or labeled differently while still describing the same structure. The concept of **graph isomorphism** makes it possible to recognize when two representations differ only in vertex names or arrangement. From there, we understand which properties are always preserved and why having a few matching characteristics is still not enough to conclude two graphs are isomorphic.

## 1. Graphs and representations

In this lesson, we first consider simple undirected graphs:

```text
G = (V(G), E(G))
```

where `V(G)` is the set of vertices and `E(G)` is the set of edges; each edge is a set consisting of two distinct vertices. A simple graph has no self-loops and no parallel edges.

For example, the graph with:

```text
V(G) = {a, b, c, d}
E(G) = {{a,b}, {b,c}, {c,d}, {d,a}}
```

is a four-vertex cycle `C₄`. We can draw it as a square, a rhombus, or any distorted shape as long as the adjacency relationships do not change.

Vertices `u` and `v` are **adjacent** if `{u,v}∈E(G)`. The degree `deg(u)` is the number of edges incident to `u`. A graph description only cares about adjacency relationships, independent of the geometric positions of the vertices on the page.

## 2. Definition of graph isomorphism

Two simple undirected graphs `G` and `H` are **isomorphic** if there exists a bijection:

```text
φ: V(G) → V(H)
```

such that for all `u,v∈V(G)`:

```text
{u,v} ∈ E(G)  ⇔  {φ(u),φ(v)} ∈ E(H)
```

This condition states that `φ` preserves and reflects adjacency: two vertices are adjacent in `G` if and only if their images are adjacent in `H`.

We write `G ≅ H` when two graphs are isomorphic.

Three points to remember:

- `φ` must be a bijection, so the two graphs have the same number of vertices.
- Every pair of vertices must preserve its adjacent or non-adjacent status.
- Vertex names, position, rotation orientation, or drawing shape are not part of the graph structure.

Isomorphism is a consistent renaming of vertices. If only some vertices are renamed without updating the corresponding edges, adjacency relationships can change and the transformation is no longer an isomorphism.

## 3. Example of two isomorphic graphs

Consider graph `G` with:

```text
V(G) = {a,b,c,d}
E(G) = {{a,b}, {b,c}, {c,d}, {d,a}}
```

and graph `H` with:

```text
V(H) = {1,2,3,4}
E(H) = {{1,3}, {3,2}, {2,4}, {4,1}}
```

Consider the mapping:

```text
φ(a)=1
φ(b)=3
φ(c)=2
φ(d)=4
```

This mapping is a bijection. The edges of `G` are mapped to:

```text
{a,b} ↦ {1,3}
{b,c} ↦ {3,2}
{c,d} ↦ {2,4}
{d,a} ↦ {4,1}
```

That is precisely the edge set of `H`, so `G ≅ H`.

Two drawings may look different, yet each vertex and each adjacency relationship of the first graph has a corresponding object in the second graph.

## 4. Isomorphism is an equivalence relation

The isomorphism relation has three properties:

1. **Reflexive:** every graph `G` is isomorphic to itself via the identity map `φ(v)=v`.
2. **Symmetric:** if `φ:V(G)→V(H)` is an isomorphism, then the inverse map `φ⁻¹:V(H)→V(G)` is also an isomorphism.
3. **Transitive:** if `φ:G→H` and `ψ:H→K` are isomorphisms, then the composition `ψ∘φ:G→K` is also an isomorphism.

Therefore, graphs can be partitioned into equivalence classes: all graphs in the same class differ only in vertex naming or representation.

In graph classification, we usually care about isomorphism classes rather than individual labeled graphs. This avoids treating multiple copies that only rename vertices as different structures.

## 5. Preserved properties

If `G ≅ H`, the structural characteristics below must be the same. They are called **isomorphism invariants**.

### 5.1. Number of vertices and number of edges

Because there is a bijection between the two vertex sets:

```text
|V(G)| = |V(H)|
```

The isomorphism map also creates a bijection between the two edge sets, because each edge `{u,v}` corresponds uniquely to `{φ(u),φ(v)}`. Therefore:

```text
|E(G)| = |E(H)|
```

If the number of vertices or the number of edges differs, the two graphs are definitely not isomorphic.

### 5.2. Vertex degrees and degree sequence

For each vertex `v`, an isomorphism preserves the vertices adjacent to it. Therefore:

```text
deg_G(v) = deg_H(φ(v))
```

Consequently, the multiset of vertex degrees of the two graphs must be the same. When sorting degrees in non-increasing order, we obtain the **degree sequence**; two isomorphic graphs must have the same degree sequence.

For example, the degree sequence `(3,2,2,1)` differs from `(2,2,2,2)`, so the corresponding two graphs cannot be isomorphic.

### 5.3. Connectivity and number of connected components

A path from `u` to `v` in `G` is mapped to a path from `φ(u)` to `φ(v)` in `H`. The converse is also true because adjacency is preserved in both directions.

Therefore:

- `G` is connected if and only if `H` is connected.
- The number of connected components of the two graphs is equal.
- The sizes of the corresponding connected components are preserved.

### 5.4. Cycles and cycle lengths

An isomorphism maps a cycle to a cycle of the same length. Therefore, the number of cycles of length `k` and the existence of a cycle of length `k` are preserved.

Properties such as having a triangle (`C₃`), having a Hamiltonian cycle, or having an Eulerian cycle are also preserved. For a Hamiltonian cycle, the image of a cycle visiting each vertex once still has that property in the other graph.

### 5.5. Bipartiteness and chromatic number

A bipartite graph can have its vertex set partitioned into two parts such that every edge connects two different parts. An isomorphism map transforms these two parts into a corresponding partition, so bipartiteness is preserved.

Similarly, a valid coloring of `G` transforms into a valid coloring of `H` by assigning `φ(v)` the color of `v`. Since the inverse map also exists, the **chromatic number** `χ(G)` equals `χ(H)`.

### 5.6. Bridges, cut vertices, and trees

An edge is a **bridge** if deleting that edge increases the number of connected components. A vertex is a **cut vertex** (articulation point) if deleting the vertex together with its incident edges increases the number of connected components. These definitions depend only on the adjacency structure, so isomorphism preserves bridges and cut vertices.

A graph is a tree if and only if it is connected and acyclic. Since both properties are preserved, the tree property is also preserved.

### 5.7. Distances and shortest paths

For two vertices `u,v` belonging to the same connected component, the distance `d_G(u,v)` is the length of a shortest path between them. An isomorphism preserves the length of every path and has an inverse map, so:

```text
d_G(u,v) = d_H(φ(u),φ(v))
```

Therefore, the diameter and radius of a connected graph, or of each connected component, are preserved.

### 5.8. Planarity

A graph is planar if it can be drawn in the plane such that edges only meet at shared endpoints. Isomorphism only renames vertices without changing the structure, so planarity is preserved.

The fact that a specific drawing has crossing edges does not prove the graph is non-planar; another drawing without crossings may exist. Planarity is a property of the graph, not of an arbitrary drawing.

## 6. Invariants are necessary but usually not sufficient

If two graphs are isomorphic, then all isomorphism invariants must be the same. However, the converse is generally not true: two graphs can have the same number of vertices, number of edges, and degree sequence yet still not be isomorphic.

Consider two graphs on six vertices:

- `G = C₆`, a cycle of six vertices.
- `H = C₃ ⊔ C₃`, the disjoint union of two triangles.

Both have:

```text
|V| = 6
|E| = 6
degree sequence = (2,2,2,2,2,2)
```

Yet `G` is connected, while `H` has two connected components. Because connectivity is preserved, `G` and `H` are not isomorphic.

This example shows that the degree sequence is a useful test for elimination, but not a sufficient criterion to conclude isomorphism.

## 7. Summary table of invariants

| Invariant | What is kept unchanged under isomorphism |
|---|---|
| Number of vertices | `|V|` |
| Number of edges | `|E|` |
| Degree sequence | Multiset of vertex degrees |
| Connectivity | Connectivity and number of components |
| Cycles | Existence and counts of cycles by length |
| Bipartiteness | Presence or absence of a bipartite partition |
| Chromatic number | `χ(G)` |
| Bridges and cut vertices | Corresponding bridge edges and cut vertices |
| Tree | Being connected and acyclic |
| Distances | Lengths of corresponding shortest paths |
| Planarity | Presence or absence of a planar drawing |

Multiple invariants can be used simultaneously. Each invariant adds another way to detect differences, yet an arbitrarily chosen finite set of invariants may still fail to distinguish all isomorphism classes.

## 8. Adjacency matrix and permutation

For a simple graph with vertex ordering `v₁,...,vₙ`, the **adjacency matrix** `A_G` is the `n×n` matrix defined by:

```text
(A_G)ᵢⱼ = 1 nếu {vᵢ,vⱼ} ∈ E(G)
(A_G)ᵢⱼ = 0 nếu không có cạnh
```

For a simple undirected graph, the adjacency matrix is symmetric and its main diagonal is `0`.

Two simple graphs with the same number of vertices are isomorphic if and only if there exists a permutation matrix `P` such that:

```text
A_H = Pᵀ A_G P
```

The permutation matrix simply reorders the rows and columns according to the same vertex permutation. Using the same permutation for both rows and columns preserves the adjacency relationship between each pair of vertices.

Since `P` is an orthogonal matrix (`PᵀP=I`), the two adjacency matrices are related by a similarity transformation. Therefore they have the same multiset of eigenvalues, or the same **graph spectrum**.

Graph spectrum is a stronger invariant than some basic features, yet having the same spectrum still does not guarantee two graphs are isomorphic: non-isomorphic cospectral graphs exist.

## 9. Adjacency matrix example of a cycle

For the cycle `C₄` with vertex ordering `(1,2,3,4)` and edges `{1,2}`, `{2,3}`, `{3,4}`, `{4,1}`, the adjacency matrix is:

```text
A = 0 1 0 1
    1 0 1 0
    0 1 0 1
    1 0 1 0
```

If we change the vertex ordering to `(1,3,2,4)`, the matrix will have its rows and columns reordered in the same order. The `0`s and `1`s may appear in different positions, yet the graph being represented is still the exact same structure.

One should not compare two adjacency matrices entry by entry before allowing vertex permutation. Two different matrices can represent two isomorphic graphs.

## 10. Automorphisms and graph symmetry

An **automorphism** is an isomorphism from a graph `G` to itself:

```text
φ: V(G) → V(G)
```

such that adjacency is preserved. An automorphism represents a structural symmetry of the graph, even when the drawing does not show obvious geometric symmetry.

For example, the cycle `C₄` has vertex rotations and reflections that preserve the edges. A graph in which every vertex plays the same structural role can have many automorphisms.

The set of all automorphisms of `G` forms a group under composition, called the automorphism group `Aut(G)`. The number of elements in this group measures the number of structure-preserving vertex permutations.

## 11. How to check whether two graphs can be isomorphic

To check `G ≅ H`, one can use a process of elimination followed by finding a mapping:

1. Compare the number of vertices and the number of edges. If they differ, conclude not isomorphic.
2. Compare degree sequences. If they differ, conclude not isomorphic.
3. Compare the number of connected components and the size of each component.
4. Compare additional invariants such as the number of triangles, number of short cycles, bipartiteness, chromatic number, or number of cut vertices.
5. If not yet eliminated, try constructing a bijection `φ` between the vertices.
6. For each pair of vertices, check that adjacency is preserved in both directions.
7. If a mapping satisfying the definition is found, conclude the two graphs are isomorphic; if all possibilities are ruled out, conclude they are not isomorphic.

The initial steps are usually very cheap and eliminate many pairs of graphs. However, if all basic invariants match, a search algorithm or structural proof may still be needed.

### 11.1. Basic mapping search algorithm

For small graphs, one can try matching vertices of the same degree:

- Choose a vertex `v` of `G` and a candidate `w` of `H` with the same degree.
- Tentatively assign `φ(v)=w`.
- Check whether adjacency between `v` and already-matched vertices matches the adjacency of `w`.
- Continue extending; if a contradiction is found, backtrack and try another candidate.

This is the idea of backtracking search. In practical algorithms, candidates can be refined using vertex colors, neighborhood structures, and local invariants to reduce the number of cases to try.

One should not merely pair two vertices of the same degree and conclude. Degree is a necessary condition, yet relationships among neighbors must also be preserved.

## 12. Isomorphism in directed and weighted graphs

The definition needs to be adapted according to the graph type:

**Directed graphs:** the mapping must preserve ordered arcs. If `(u,v)` is an arc in `G`, then `(φ(u),φ(v))` must be an arc in `H`, and the converse must also hold. In-degrees and out-degrees of corresponding vertices are preserved.

**Weighted graphs:** if edge `{u,v}` has weight `w_G(u,v)`, then the corresponding edge must have the same weight in `H`:

```text
w_G(u,v) = w_H(φ(u),φ(v))
```

**Labeled graphs:** if vertices or edges carry meaningful labels, the mapping must preserve those labels that are considered part of the structure.

Therefore, before checking isomorphism, one must clearly state the graph type and which information is considered meaningful. Omitting weights or labels when the problem requires preserving them can lead to a wrong conclusion.

## 13. Distinguishing isomorphism from closely related concepts

- **Equality by representation:** two graphs may use the same vertex names and the same edge list. This is representational identity, stronger than the isomorphism requirement.
- **Isomorphism:** allows renaming vertices via an adjacency-preserving bijection.
- **Geometric similarity:** requires drawings to preserve geometric characteristics such as angles or distances; graph isomorphism does not require that.
- **Subgraph:** a graph can be formed by taking part of the vertices/edges of another graph; this relation does not require the two graphs to have the same number of vertices.
- **Graph homeomorphism:** a concept related to subdividing edges into paths with other conditions; not synonymous with isomorphism.

Isomorphism cares only about the combinatorial structure specified in the definition. It does not preserve coordinate positions, edge lengths in a drawing, or visual layout.

## 14. Applications in computer science

**Network and topology matching.** Two networks may use different device identifiers while having the same connection structure. Isomorphism helps determine whether they have the same connection pattern.

**Detecting repeated structures.** In program analysis, dependency graphs or state graphs may contain structurally equivalent regions despite different node names. Invariants help identify candidates for comparison.

**Data canonicalization.** When storing graphs, vertex names are often arbitrary details. Classifying by isomorphism class avoids storing multiple copies that only differ in labeling.

**Model verification.** Two finite-state models can be compared structurally by a transition-preserving mapping, similar to the idea of graph isomorphism.

**Algorithm optimization.** Invariants such as degree sequence, connected components, or triangle count allow quickly ruling out many graph pairs before running a full isomorphism check.

## 15. Common mistakes

1. **Comparing vertex names:** vertex names do not matter if they can be renamed via a bijection.
2. **Comparing only vertex count and edge count:** having both quantities equal is not enough to conclude isomorphism.
3. **Treating degree sequence as a sufficient criterion:** two non-isomorphic graphs can have the same degree sequence.
4. **Preserving only edges while forgetting non-adjacent pairs:** the definition requires a two-way equivalence `⇔`.
5. **Using a non-bijective map:** two vertices cannot map to the same image and every target vertex must be used.
6. **Confusing a drawing with the graph:** crossing edges in a drawing do not necessarily make a graph non-planar.
7. **Comparing adjacency matrices in fixed row/column order:** simultaneous vertex permutations on rows and columns must be considered.
8. **Assuming the same spectrum means isomorphic:** the same spectrum can still belong to two non-isomorphic graphs.
9. **Ignoring weights or directions:** for directed/weighted graphs, these attributes must be preserved if they belong to the model.
10. **Concluding from a few invariants:** differing invariants prove non-isomorphism; matching invariants only leave isomorphism possible.

## 16. Procedure for writing an isomorphism proof

When needing to prove two graphs `G` and `H` are isomorphic:

1. Write down the vertex set and edge set of each graph clearly.
2. Propose a bijection `φ:V(G)→V(H)`.
3. Verify each vertex appears once in the image.
4. List or argue that every edge of `G` maps to an edge of `H`.
5. Check the converse: every edge of `H` corresponds to an edge of `G`.
6. Conclude adjacency is preserved and therefore `G≅H`.

When needing to prove non-isomorphism:

1. Find an isomorphism invariant.
2. Compute that invariant for both graphs.
3. Show the values are different.
4. Conclude no adjacency-preserving bijection exists.

Choose an invariant as simple as possible. If basic invariants are all the same, deeper structural characteristics must be sought or a direct proof constructed.

## 17. Self-check

1. What properties does a graph isomorphism mapping require? Answer: a bijection that preserves adjacency in both directions.
2. Do two isomorphic graphs have the same number of edges? Yes, the vertex mapping creates a bijection between the edge sets.
3. Is the degree sequence an isomorphism invariant? Yes, because the degree of each vertex is preserved under the mapping.
4. Must two graphs with the same degree sequence be isomorphic? No; `C₆` and `C₃⊔C₃` have the same degree sequence yet differ in the number of connected components.
5. Is connectivity preserved? Yes, because paths are mapped to paths and vice versa.
6. Does isomorphism preserve bipartiteness? Yes, the bipartite partition is carried over by the bijection.
7. How are the adjacency matrices of two isomorphic graphs related? There is a permutation matrix `P` such that `A_H=PᵀA_GP`.
8. Is the graph spectrum an invariant? Yes; however, having the same spectrum is not enough to conclude isomorphism.
9. What is an automorphism? An isomorphism from a graph to itself, representing a structural symmetry.
10. If an invariant of two graphs differs, what do we conclude? The two graphs are not isomorphic.

Graph isomorphism precisely expresses the idea that two graphs differ only in vertex naming or ordering. Invariants such as vertex count, edge count, degree sequence, connectivity, cycles, and chromatic number help compare structures, yet are usually only necessary conditions. To conclude two graphs are isomorphic, one must exhibit an adjacency-preserving bijection; to refute it, finding a single invariant with differing values suffices.
