# Subgraphs, induced subgraphs, and complement graphs

When analyzing a large network, we are often only interested in a group of vertices or a group of edges. For instance, in a social network, we may examine only accounts belonging to one community; in a computer network, we may keep certain servers and the connections between them; in a scheduling problem, we may examine a set of tasks together with their conflict relationships. A **subgraph** describes taking a part of the original graph. An **induced subgraph** retains all existing edges between the chosen vertices. A **complement graph** describes the pairs of vertices not yet connected by an edge in the original graph.

These three concepts help break down structure, compare connection relationships, and convert between problems about existing edges and problems about non-existing edges. They commonly appear in graph search, cluster analysis, the clique problem, independent sets, and network modeling.

## 1. Graphs and notation

In this lesson, unless stated otherwise, we consider **undirected simple graphs**:

\[
G=(V,E),
\]

where:

- \(V\) is the vertex set.
- \(E\) is the edge set; each edge is an unordered pair of two distinct vertices.
- There are no self-loops (edges connecting a vertex to itself) and no multiple parallel edges between the same pair of vertices.

We write the edge connecting \(u\) and \(v\) as \(uv\) or \(\{u,v\}\). Because the graph is undirected, \(uv=vu\).

Example:

\[
V=\{a,b,c,d\},\qquad
E=\{\{a,b\},\{a,c\},\{b,c\},\{c,d\}\}.
\]

This graph has four vertices and four edges. Vertices \(a,b,c\) form a triangle; vertex \(d\) is only connected to \(c\).

Notation:

- \(V(G)\): the vertex set of \(G\).
- \(E(G)\): the edge set of \(G\).
- \(|V(G)|=n\): number of vertices.
- \(|E(G)|=m\): number of edges.
- \(\deg_G(v)\): degree of vertex \(v\), i.e., the number of edges incident to \(v\).

## 2. Subgraphs

Given a graph \(G=(V,E)\). A graph \(H=(V_H,E_H)\) is called a **subgraph** of \(G\), denoted:

\[
H\subseteq G,
\]

if:

\[
V_H\subseteq V
\]

and:

\[
E_H\subseteq E,
\]

while every edge in \(E_H\) has both endpoints in \(V_H\).

In other words, we choose some vertices of \(G\), then choose some edges of \(G\) whose both endpoints lie in the chosen vertex set.

### 2.1. Example

For the graph:

\[
V=\{a,b,c,d\},\quad
E=\{ab,ac,bc,cd\},
\]

choose:

\[
V_H=\{a,b,c\},\qquad E_H=\{ab,ac\}.
\]

Then:

\[
H=(\{a,b,c\},\{ab,ac\})
\]

is a subgraph of \(G\). The edge \(bc\) exists in \(G\) but was not chosen for \(H\), which is completely valid for an ordinary subgraph.

We can also choose:

\[
V_K=\{a,d\},\qquad E_K=\varnothing.
\]

Graph \(K\) consists of two isolated vertices and is still a subgraph of \(G\).

### 2.2. Spanning subgraphs

If a subgraph keeps the entire vertex set:

\[
V_H=V(G),
\]

then \(H\) is called a **spanning subgraph** of \(G\). In that case, one can only remove edges:

\[
E_H\subseteq E(G).
\]

For example, removing edge \(ac\) from graph \(G\) while keeping all four vertices produces a spanning subgraph.

Spanning subgraphs are commonly used when finding spanning trees, minimum spanning trees, or a connection network sufficient to maintain connectivity.

## 3. Vertex-induced subgraphs

Let \(S\subseteq V(G)\). The **subgraph induced by \(S\)**, denoted \(G[S]\), is the graph with:

\[
V(G[S])=S
\]

and edge set:

\[
\boxed{
E(G[S])=\{uv\in E(G)\mid u\in S,\ v\in S\}.
}
\]

That means after choosing the vertex set \(S\), we keep **all** edges of \(G\) that have both endpoints in \(S\).

This is the key difference from an ordinary subgraph: for the same vertex set \(S\), the induced subgraph is uniquely determined; one cannot arbitrarily omit an existing edge between two vertices in \(S\).

### 3.1. Example

Reconsider:

\[
V=\{a,b,c,d\},\quad E=\{ab,ac,bc,cd\}.
\]

Choose:

\[
S=\{a,b,c\}.
\]

The edges with both endpoints in \(S\) are \(ab,ac,bc\), so:

\[
G[S]=(\{a,b,c\},\{ab,ac,bc\}).
\]

The induced subgraph is a triangle. The subgraph \(H\) in the previous section only had edges \(ab,ac\), so \(H\) is a subgraph of \(G\) but not the subgraph induced by \(\{a,b,c\}\).

### 3.2. Example choosing another vertex set

If:

\[
T=\{a,c,d\},
\]

then the edges with both endpoints in \(T\) are \(ac\) and \(cd\). Therefore:

\[
G[T]=(\{a,c,d\},\{ac,cd\}),
\]

which is a path of three vertices in the order \(a-c-d\).

## 4. Edge-induced subgraphs

Besides choosing vertices, we can start from an edge set \(F\subseteq E(G)\). The edge-induced subgraph by \(F\) is usually defined as:

\[
G[F]=(V_F,F),
\]

where \(V_F\) is the set of all endpoints of edges in \(F\).

For example, if:

\[
F=\{ab,cd\},
\]

then the edge-induced subgraph consists of two disjoint edges \(ab\) and \(cd\), with vertex set:

\[
V_F=\{a,b,c,d\}.
\]

Some sources allow adding isolated vertices to an edge-induced subgraph; because conventions can differ, the definition should be stated clearly when used. In this lesson, \(V_F\) only consists of the endpoints of the edges in \(F\).

## 5. Comparing subgraphs and induced subgraphs

| Feature | Ordinary subgraph | Vertex-induced subgraph |
|---|---|---|
| Vertex set | Choose a subset of \(V(G)\) | Choose a subset \(S\) of \(V(G)\) |
| Edge set | Arbitrarily choose available edges among the chosen vertices | Keep all edges having both endpoints in \(S\) |
| Can an edge between two chosen vertices be omitted? | Yes | No |
| Uniquely determined from the vertex set? | No | Yes |
| Common notation | \(H\subseteq G\) | \(G[S]\) |

Every vertex-induced subgraph is an ordinary subgraph. The converse is not true.

For example, with \(S=\{a,b,c\}\), the graph with edges \(ab,ac\) is an ordinary subgraph of \(G\), but not \(G[S]\) because the existing edge \(bc\) was omitted.

## 6. Complement graphs

Given an undirected simple graph \(G=(V,E)\). The **complement** (or complement graph) of \(G\), denoted \(\overline G\) or \(G^c\), is the graph with the same vertex set:

\[
V(\overline G)=V(G)=V,
\]

and two distinct vertices are connected by an edge in \(\overline G\) if and only if they are not connected by an edge in \(G\).

The edge set of the complement graph is:

\[
\boxed{
E(\overline G)=
\{\{u,v\}\mid u,v\in V,\ u\ne v,\ \{u,v\}\notin E(G)\}.
}
\]

If \(\binom V2\) denotes the set of all unordered pairs of distinct vertices, we have:

\[
\boxed{E(\overline G)=\binom V2\setminus E(G)}.
\]

The complement graph keeps the vertices unchanged and flips the present/absent state of every possible edge.

### 6.1. Example

With:

\[
V=\{a,b,c,d\},
\]

the set of all possible edges is:

\[
\binom V2=\{ab,ac,ad,bc,bd,cd\}.
\]

The original graph has:

\[
E(G)=\{ab,ac,bc,cd\}.
\]

Therefore:

\[
E(\overline G)=\{ad,bd\}.
\]

The complement graph has the same four vertices, consisting only of two edges \(ad\) and \(bd\). Vertex \(c\) becomes an isolated vertex in the complement graph.

### 6.2. Empty graphs and complete graphs

- The empty (edgeless) graph \(N_n\) has \(n\) vertices and no edges.
- The complete graph \(K_n\) has an edge between every pair of distinct vertices.

These two types of graphs are complements of each other:

\[
\overline{N_n}=K_n,\qquad
\overline{K_n}=N_n.
\]

The complete graph has:

\[
|E(K_n)|=\binom n2=\frac{n(n-1)}2.
\]

## 7. Properties of complement graphs

### 7.1. Taking the complement twice returns the original graph

Because the complement graph flips the state of each vertex pair, taking the complement a second time restores the exact original edge set:

\[
\boxed{\overline{\overline G}=G}.
\]

The vertex set does not change either time.

### 7.2. Edge count formula

For an undirected simple graph with \(n\) vertices, there are \(\binom n2\) pairs of distinct vertices in total. Each pair belongs to exactly one of the two edge sets \(E(G)\) or \(E(\overline G)\). Therefore:

\[
|E(G)|+|E(\overline G)|=\binom n2.
\]

Hence:

\[
\boxed{
|E(\overline G)|=\frac{n(n-1)}2-|E(G)|.
}
\]

### 7.3. Relationship between vertex degree and complement graph

For each vertex \(v\), among the \(n-1\) remaining vertices, each vertex other than \(v\) is either adjacent to \(v\) in \(G\) or adjacent to \(v\) in \(\overline G\), but cannot be in both. Therefore:

\[
\boxed{\deg_G(v)+\deg_{\overline G}(v)=n-1}.
\]

Or:

\[
\deg_{\overline G}(v)=n-1-\deg_G(v).
\]

For example, if \(G\) has 6 vertices and \(\deg_G(v)=4\), then \(\deg_{\overline G}(v)=1\).

### 7.4. Connection with induced subgraphs

For \(S\subseteq V(G)\), the complement of the subgraph induced on \(S\) equals the subgraph induced on \(S\) of the complement graph:

\[
\boxed{\overline{G[S]}=\overline G[S]}.
\]

Both sides have vertex set \(S\). A pair of vertices in \(S\) is an edge on one side if and only if it is not an edge of \(G\), so it is also an edge on the other side.

## 8. Induced subgraphs and complement graphs through a shared example

With the graph:

\[
G=(\{a,b,c,d\},\{ab,ac,bc,cd\}),
\]

we have:

- The induced subgraph on \(\{a,b,c\}\) is the triangle \(K_3\).
- The induced subgraph on \(\{a,c,d\}\) is the path \(a-c-d\).
- The complement graph has edges \(ad,bd\).
- The induced subgraph of the complement graph on \(\{a,b,d\}\) has edges \(ad,bd\), which is also the path \(a-d-b\).

This example illustrates two different operations:

1. Selecting vertices to restrict the region under consideration, then keeping all available edges among them.
2. Keeping all vertices unchanged and replacing the edge set with the pairs that previously had no edge.

## 9. Cliques and independent sets

A **clique** is a set of vertices in which every pair of distinct vertices is adjacent. An **independent set** is a set of vertices in which no two vertices in the set are connected by an edge.

The complement graph transforms these two concepts into each other:

\[
\boxed{
S\text{ is a clique in }G
\iff
S\text{ is an independent set in }\overline G.
}
\]

Similarly:

\[
S\text{ is an independent set in }G
\iff
S\text{ is a clique in }\overline G.
\]

The reason is that every pair of vertices with an edge in \(G\) is precisely a pair without an edge in \(\overline G\).

This is a useful transformation in algorithms: an algorithm for finding a clique can be applied to find an independent set on the complement graph, or vice versa.

## 10. Applications in computer science

### 10.1. Analyzing a group of vertices

In a social network, selecting a group of accounts \(S\) and examining the induced subgraph \(G[S]\) lets us know the complete internal connection relationships of the group. Edges connecting outside the group are excluded because one endpoint does not belong to \(S\).

This is useful when measuring connection density, finding communities, or checking whether a group forms a clique.

### 10.2. Analyzing non-existent relationships

The complement graph describes pairs of vertices that do not yet have a connection in the original network. For example:

- In a compatibility network, edges of the original graph represent two compatible components; edges of the complement graph represent incompatible pairs.
- In a conflict problem, edges of the original graph represent two tasks that cannot be executed simultaneously; the complement graph represents pairs with no direct conflict.
- In clique/independent set problems, the complement graph helps convert one constraint form into the other.

When interpreting a complement graph, the meaning of edges in the model must be clearly stated. "No edge" only indicates the absence of the modeled relationship, and does not automatically mean the opposite relationship has been confirmed in the real world.

### 10.3. Graph data preprocessing

If multiple vertex groups need to be examined, corresponding induced subgraphs can be constructed instead of processing the entire graph. With an adjacency matrix representation, the induced subgraph on \(S\) is obtained by keeping the rows and columns corresponding to vertices in \(S\).

For the complement graph, if an adjacency matrix of an undirected simple graph is used, off-diagonal entries are flipped from 0 to 1 and 1 to 0; the diagonal remains 0 because there are no self-loops.

### 10.4. Representation complexity

With \(n\) vertices, the complement graph can have up to \(\Theta(n^2)\) edges, even when the original graph is sparse. Therefore, creating an explicit adjacency list for the complement graph can consume large amounts of memory. In some algorithms, we can operate on non-adjacent vertex sets or use suitable data structures without needing to store all complement edges.

## 11. How to check if a graph is an induced subgraph

Given \(G=(V,E)\) and a graph \(H=(S,F)\) with \(S\subseteq V\). To check whether \(H=G[S]\):

1. Confirm the vertex set of \(H\) is exactly \(S\).
2. Find all edges of \(G\) that have both endpoints in \(S\).
3. Compare the found edge set with \(F\).
4. If any edge is missing or any edge does not exist in \(G\), \(H\) is not the induced subgraph on \(S\).

For example, if \(S=\{a,b,c\}\) and \(G\) has \(ab,ac,bc\), the graph \(H\) with only \(ab,ac\) is not \(G[S]\), because edge \(bc\) is missing.

## 12. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Thinking every subgraph on \(S\) is an induced subgraph | An ordinary subgraph can omit edges between chosen vertices | Check whether all internal edges were kept |
| Omitting an edge with both endpoints in \(S\) when forming \(G[S]\) | Violates the definition of an induced subgraph | Keep every original edge whose both endpoints belong to \(S\) |
| Thinking the complement graph has a different vertex set from the original graph | The complement graph only flips the edge set | Keep the vertex set unchanged |
| Adding self-loops to the complement graph | Considering simple graphs, only distinct vertex pairs are considered | Keep the adjacency matrix diagonal at 0 |
| Computing complement edge count as \(n^2-m\) | Counts ordered pairs and self-loops | Use \(\binom n2-m\) |
| Forgetting the vertex degree relationship | May miss some complement edges | Use \(\deg_{\overline G}(v)=n-1-\deg_G(v)\) |
| Treating vertex blocks or sets as ordered | Vertex sets are unordered | Use sets and unordered pairs |
| Generating the entire complement graph even when unnecessary | The complement graph can be dense and take \(O(n^2)\) memory | Consider implicit representation or operations |
| Applying the simple-graph complement definition to directed graphs without stating conventions | The pair universe can be ordered pairs and self-loop handling differs | Specify the universe of possible arcs before taking the complement |

## 13. Self-check exercises

**Question 1.** Define a subgraph \(H\) of \(G\). What condition must hold for the endpoints of edges in \(H\)?

**Question 2.** Given \(G\) with \(V=\{a,b,c,d\}\), \(E=\{ab,ac,bc,cd\}\). Find \(G[\{a,b,c\}]\).

**Question 3.** With the same graph from question 2, state whether the graph with vertex set \(\{a,b,c\}\) and edge set \(\{ab,ac\}\) is the induced subgraph on that vertex set.

**Question 4.** Find the edge set of the complement graph of \(G\) in question 2.

**Question 5.** An undirected simple graph has 7 vertices and 9 edges. How many edges does its complement graph have?

**Question 6.** If a vertex has degree 5 in a simple graph with 8 vertices, what is its degree in the complement graph?

**Question 7.** Prove that a vertex set is a clique in \(G\) if and only if it is an independent set in \(\overline G\).

**Question 8.** State the difference between a spanning subgraph and a vertex-induced subgraph.

### Suggested answers

1. \(V(H)\subseteq V(G)\), \(E(H)\subseteq E(G)\), and every edge of \(H\) must have both endpoints in \(V(H)\).
2. \(G[\{a,b,c\}]\) has three edges \(ab,ac,bc\), which is a triangle.
3. No. Edge \(bc\) is missing even though it exists in \(G\) and both endpoints belong to the chosen vertex set.
4. The possible edges are \(ab,ac,ad,bc,bd,cd\); removing \(ab,ac,bc,cd\) leaves \(ad,bd\).
5. \(\binom72-9=21-9=12\) edges.
6. \(8-1-5=2\).
7. Every pair of vertices in the set has an edge in \(G\) if and only if no pair among them has an edge in \(\overline G\); that is precisely the condition for an independent set in the complement graph.
8. A spanning subgraph keeps all vertices and selects a subset of edges; a vertex-induced subgraph selects a subset of vertices and must keep every original edge lying completely within that set.

## Conclusion

A subgraph is formed by choosing a subset of vertices and a valid subset of edges of the original graph. A vertex-induced subgraph \(G[S]\) keeps all edges having both endpoints in \(S\), so it is uniquely determined by \(S\). The complement graph \(\overline G\) keeps the vertex set unchanged and connects precisely those pairs of vertices that had no edge in \(G\). Formulas for edge count and vertex degree, together with the relationship between cliques and independent sets, help transform and analyze many graph problems in computer science.
