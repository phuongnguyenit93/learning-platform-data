# Rooted trees, ancestor relations, and descendant relations

In **Computer Science Mathematical Foundations**, a tree is a data structure and mathematical model used to represent hierarchical relationships. Directory systems, program syntax trees, organizational charts, and classification structures can all be described using rooted trees. Once a vertex is chosen as the root, we can determine the parent, children, ancestors, descendants, depth, and subtree of each vertex.

Ancestor and descendant relations indicate the relative position of two nodes in the structure. They form the basis for tree traversal, finding paths in a hierarchy, checking whether a node lies in the subtree of another node, and analyzing algorithms on trees.

This lesson builds the definition of a rooted tree from path uniqueness, explains parent–child and ancestor–descendant relations, distinguishes depth from height, and then presents how to test the ancestor relation using DFS and entry/exit time intervals.

## 1. From trees to rooted trees

A **tree** is a connected undirected graph with no cycles. Between any two vertices of a tree there is a unique simple path.

A **rooted tree** is a tree with one vertex chosen as the **root**, usually denoted \(r\). Choosing the root orients how we interpret hierarchical relations:

- The root has no parent.
- Every non-root vertex has a unique parent.
- Vertices directly connected below a vertex are its children.
- The unique path from the root to a vertex determines that vertex's chain of ancestors.

For example, consider the tree:

```mermaid
flowchart TD
    A["A: gốc"] --> B["B"]
    A --> C["C"]
    B --> D["D"]
    B --> E["E"]
    E --> G["G"]
    C --> F["F"]
```

In this tree, A is the root; B and C are children of A; D and E are children of B; G is a child of E; F is a child of C.

An unrooted tree can be rooted in multiple ways. When changing the root, the graph structure does not change, but parent, child, ancestor, and descendant relations may change.

## 2. Parents, children, and siblings

For a vertex \(v\ne r\), the **parent** of \(v\), denoted \(parent(v)\), is the vertex immediately preceding \(v\) on the unique path from the root to \(v\).

If \(u=parent(v)\), we say:

- \(u\) is the parent of \(v\).
- \(v\) is a child of \(u\).

Two vertices with the same parent are called **siblings**. In the example above, B and C are siblings; D and E are also siblings.

A vertex can have many children, one child, or no children. A vertex with no children is called a **leaf**. A vertex with at least one child is called an **internal node**.

In the example tree:

- A, B, and E are internal nodes.
- C is also an internal node because it has child F.
- D, F, and G are leaves.

The root can be a leaf if the tree consists of only one vertex.

## 3. Path from the root and ancestor chain

For each vertex \(v\), there is a unique simple path from the root \(r\) to \(v\). Write that path as:

\[
r=v_0,v_1,\ldots,v_k=v.
\]

The vertices \(v_0,v_1,\ldots,v_{k-1}\) are the **proper ancestors** of \(v\). Vertex \(v_k=v\) is \(v\) itself, not a proper ancestor of itself.

In the example:

- The path from A to G is A–B–E–G.
- The proper ancestors of G are A, B, and E.
- The ancestors-or-self of G are A, B, E, and G.

One must state the convention clearly when using the word "ancestor". In this lesson:

- **Proper ancestor** excludes the vertex itself.
- **Non-strict ancestor** (ancestor-or-self) includes the vertex itself.

Similarly, a proper descendant excludes the node itself; a non-strict descendant may include the node itself.

## 4. Ancestor and descendant relations

A vertex \(u\) is an ancestor of \(v\) if \(u\) lies on the path from the root to \(v\). We denote the non-strict ancestor relation by:

\[
u\preceq v.
\]

Under this convention, \(u\preceq v\) when \(u=v\) or \(u\) is a proper ancestor of \(v\).

The **descendant** relation is the inverse relation:

\[
v\text{ is a descendant of }u
\quad\Longleftrightarrow\quad
u\preceq v.
\]

For example, in the given tree:

| Vertex \(u\) | Proper descendants of \(u\) |
|---|---|
| A | B, C, D, E, F, G |
| B | D, E, G |
| C | F |
| E | G |
| D | None |
| F | None |
| G | None |

Every vertex is a non-strict descendant of itself under the \(\preceq\) relation convention.

## 5. The ancestor relation is a partial order

The relation \(\preceq\) on the vertices of a rooted tree is a **partial order**, because it satisfies three properties:

### Reflexivity

For every vertex \(u\):

\[
u\preceq u.
\]

Every vertex is a non-strict ancestor of itself.

### Antisymmetry

If:

\[
u\preceq v
\quad\text{and}\quad
v\preceq u,
\]

then \(u=v\). One vertex cannot simultaneously lie above and below another vertex in a rooted tree.

### Transitivity

If:

\[
u\preceq v
\quad\text{and}\quad
v\preceq w,
\]

then:

\[
u\preceq w.
\]

If A is an ancestor of B and B is an ancestor of G, then A is also an ancestor of G.

This is a partial order because not every pair of vertices is comparable. For instance, B and C are siblings, so B is not an ancestor of C, and C is not an ancestor of B.

If we only consider the **proper ancestor** relation, that relation is transitive and irreflexive, not reflexive. It is a strict partial order.

## 6. Depth of a vertex

The **depth** of a vertex \(v\), denoted \(depth(v)\), is the number of edges on the path from the root to \(v\):

\[
depth(v)=dist(r,v).
\]

By definition:

\[
depth(r)=0.
\]

For every non-root vertex:

\[
depth(v)=depth(parent(v))+1.
\]

In the example tree:

| Vertex | Depth |
|---|---:|
| A | 0 |
| B, C | 1 |
| D, E, F | 2 |
| G | 3 |

Depth tells how many edge levels away from the root a vertex lies. Two vertices with the same depth do not necessarily share the same parent or have an ancestor relation with each other.

## 7. Height of a vertex and height of a tree

The **height** of a vertex \(v\) is the maximum number of edges on a path from \(v\) down to a leaf in the subtree of \(v\):

\[
height(v)=
\begin{cases}
0,&v\text{ is a leaf},\\
1+\max\limits_{c\in children(v)}height(c),&\text{if }v\text{ has children}.
\end{cases}
\]

The height of a rooted tree is the height of the root:

\[
height(T)=height(r).
\]

In the example:

- \(height(D)=height(F)=height(G)=0\).
- \(height(E)=1\).
- \(height(B)=2\), because the longest path from B down to a leaf is B–E–G.
- \(height(C)=1\).
- \(height(A)=3\), because the longest path is A–B–E–G.

Depth measures downward from the root to a vertex; height measures from a vertex downward to the farthest leaf. The two concepts measure in opposite directions and should not be used interchangeably.

## 8. Subtree rooted at a vertex

For a vertex \(v\), the **subtree rooted at \(v\)** consists of:

- Vertex \(v\).
- All descendants of \(v\).
- The edges connecting these vertices according to the original tree structure.

The vertex set of the subtree is denoted by:

\[
T_v=\{u\in V\mid v\preceq u\}.
\]

In the example, the subtree rooted at B contains vertices B, D, E, and G. The subtree rooted at E contains E and G.

A useful property: if \(u\) is an ancestor of \(v\), then the entire subtree rooted at \(v\) lies inside the subtree rooted at \(u\).

Two subtrees rooted at two vertices that have no ancestor relation with each other are disjoint in their vertex sets. For example, the subtree rooted at B and the subtree rooted at C are disjoint.

## 9. Ordered trees and unordered trees

In an **ordered rooted tree**, the order of the children of each vertex is part of the structure. For example, a tree with left child B and right child C differs from a tree with left child C and right child B.

In an **unordered rooted tree**, only the set of children matters; swapping the positions of child branches does not create a new structure.

This distinction is important in:

- Syntax trees, where operand order can change the expression.
- Binary search trees, where left and right have meaning.
- Organizational hierarchies, where direct reports may not need an ordering.
- Classification trees, where the display order of branches may be merely a presentation choice.

Ancestor and descendant relations do not depend on the left/right order of children; they depend on the path from the root.

## 10. Representing rooted trees in programs

There are multiple ways to store a rooted tree. The appropriate choice depends on the program's main operations.

### Child lists

Each vertex stores a list of its direct children. This is a convenient representation when frequently traversing from parent to children.

```python
children = {
    "A": ["B", "C"],
    "B": ["D", "E"],
    "C": ["F"],
    "D": [],
    "E": ["G"],
    "F": [],
    "G": [],
}
```

### Parent array

Each non-root vertex stores its parent vertex. The root has a special value, such as None.

```python
parent = {
    "A": None,
    "B": "A",
    "C": "A",
    "D": "B",
    "E": "B",
    "F": "C",
    "G": "E",
}
```

A parent array is convenient when walking back up from a vertex to the root. To list all children of a vertex, an additional index structure or a scan of parent values is needed.

### Undirected adjacency list with root

A tree can be stored as an undirected graph and the root recorded separately. During traversal, skip the parent vertex so as not to go back to the vertex just traversed.

This approach is useful when general graph algorithms are needed, though parent information or visited state must be maintained.

## 11. Finding ancestors by following parents

With a parent array, the simplest way to check whether \(u\) is an ancestor of \(v\) is to walk back up from \(v\) toward the root:

```python
def is_ancestor_by_parent(u, v, parent):
    current = v

    while current is not None:
        if current == u:
            return True
        current = parent[current]

    return False
```

If \(u=v\), the function returns True because the non-strict ancestor convention is used. To check for a proper ancestor, one can add the condition \(u\ne v\) or start walking from the parent of \(v\).

The time for one query is \(O(h)\), where \(h\) is the tree height, because in the worst case we walk from a node to the root.

This approach is simple and requires no preprocessing. If there are very many queries on the same tree, we can use DFS to preprocess entry/exit intervals.

## 12. Checking ancestors using DFS entry and exit times

In DFS, we record two timestamps for each vertex:

- \(tin[v]\): the time when DFS enters vertex \(v\).
- \(tout[v]\): the time when DFS finishes traversing the entire subtree of \(v\) and leaves \(v\).

When DFS enters a vertex, it traverses that vertex's entire subtree before returning to its parent. Therefore, a vertex's time interval completely encloses the time intervals of all its descendants.

We have the condition:

\[
\boxed{
u\preceq v
\iff
tin[u]\leq tin[v]
\ \land\
tout[v]\leq tout[u]
}.
\]

This is a non-strict ancestor check. If a proper ancestor check is desired, add \(u\ne v\).

### Example

In the example tree, DFS may assign time intervals as follows (exact values depend on the order children are visited):

| Vertex | \(tin\) | \(tout\) |
|---|---:|---:|
| A | 0 | 13 |
| B | 1 | 8 |
| D | 2 | 3 |
| E | 4 | 7 |
| G | 5 | 6 |
| C | 9 | 12 |
| F | 10 | 11 |

G's interval lies completely inside the intervals of E, B, and A, so all three are ancestors of G. C's interval does not lie inside B's interval, so B is not an ancestor of C.

### Python implementation

```python
def build_dfs_intervals(root, children):
    tin = {}
    tout = {}
    timer = 0

    def dfs(node):
        nonlocal timer

        tin[node] = timer
        timer += 1

        for child in children.get(node, []):
            dfs(child)

        tout[node] = timer
        timer += 1

    dfs(root)
    return tin, tout


def is_ancestor(u, v, tin, tout):
    return tin[u] <= tin[v] and tout[v] <= tout[u]


tin, tout = build_dfs_intervals("A", children)

print(is_ancestor("B", "G", tin, tout))  # True
print(is_ancestor("C", "G", tin, tout))  # False
print(is_ancestor("G", "G", tin, tout))  # True: ancestor-or-self
```

After preprocessing, each ancestor query needs only two comparisons, so it takes \(O(1)\) time if looking up the timestamp table takes \(O(1)\) average time. DFS processes each vertex and each edge a constant number of times, so preprocessing time is \(O(|V|)\) for a tree stored using child lists.

For very deep trees, recursive DFS may exceed the stack limit of the language or runtime environment. In that case, iterative DFS with an explicit stack can be used to avoid recursion limits.

## 13. Depth-first and breadth-first tree traversal

Two common traversals visit vertices in a rooted tree:

### DFS — depth-first traversal

DFS goes deep into a branch before backtracking. It is usually implemented with recursion or a stack. DFS is suitable for:

- Computing depth and height.
- Generating entry/exit timestamps.
- Traversing an entire subtree.
- Computing properties that need aggregation from children up to parents.

### BFS — breadth-first traversal

BFS visits vertices level by level, starting from the root. It usually uses a queue. BFS is convenient for:

- Listing vertices in increasing order of depth.
- Computing distances from the root in a tree.
- Processing a tree level by level.

```mermaid
flowchart TD
    A["A: tầng 0"] --> B["B: tầng 1"]
    A --> C["C: tầng 1"]
    B --> D["D: tầng 2"]
    B --> E["E: tầng 2"]
    C --> F["F: tầng 2"]
    E --> G["G: tầng 3"]
```

For the tree above, the BFS order from the given child lists is A, B, C, D, E, F, G. A preorder DFS order could be A, B, D, E, G, C, F.

The traversal order depends on the order in which children are stored. Even though the order may change, the sets of ancestors and descendants do not change if the tree structure and root stay the same.

## 14. Lowest common ancestor

For two vertices \(u,v\), a **common ancestor** is a vertex that is an ancestor of both \(u\) and \(v\). The common ancestors form the segment from the root to the deepest shared node on the two paths.

The **lowest common ancestor** (LCA) is the common ancestor with the greatest depth.

Example:

- Non-strict ancestors of D are A, B, and D.
- Non-strict ancestors of G are A, B, E, and G.
- Common ancestors of D and G are A and B.
- The lowest common ancestor of D and G is B.

LCA is useful in directory trees, hierarchical trees, and syntax structures. It helps find the nearest hierarchical node containing both objects.

A simple way to find the LCA is to store the set of ancestors of one vertex and then walk up the parents of the other vertex. This can take \(O(h)\) time and memory. For many queries, preprocessing techniques such as binary lifting or Euler tour combined with range query structures can be used.

## 15. Applications in computer science

### File systems

Directories are internal nodes, and files are usually leaves. The path from the root directory to a file is the file's ancestor chain. A directory is an ancestor of all subdirectories and files beneath it.

### Abstract syntax trees

In an AST (Abstract Syntax Tree), nodes represent operators, statements, or expressions; child nodes represent constituent components. Ancestors of an expression node indicate the syntactic context containing that expression.

### DOM trees

In an HTML document, elements are nested according to parent–child relations. Ancestor queries can find an element containing another element, such as determining which form or content region a node lies inside.

### Permission and organizational hierarchies

A node can represent a department, role, or permission scope. Ancestor relations can be used to determine inheritance scope or groups containing a unit.

In every application, one must clearly identify the root and the meaning of the parent–child relation. An ancestor relation in a data model is only valid when the hierarchy is actually a tree or has been converted into an appropriate tree.

## 16. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Thinking a rooted tree has multiple roots | A rooted tree has only one vertex chosen as the root. |
| Forgetting the root has no parent | Every non-root vertex has a unique parent. |
| Confusing parent with ancestor | A parent is an immediate ancestor; an ancestor can be multiple edges away. |
| Confusing child with descendant | A child is an immediate descendant; a descendant can be many levels below. |
| Not specifying whether an ancestor includes itself | Choose the strict or non-strict convention and use it consistently. |
| Confusing depth with height | Depth is measured from the root to a node; height is measured from a node down to the farthest leaf. |
| Thinking siblings have an ancestor relation | Nodes with the same parent are normally not ancestors of each other. |
| Treating every pair of nodes as comparable | The ancestor relation is a partial order; different branches can be incomparable. |
| Thinking changing the root does not affect parent–child relations | Choosing a different root can change the direction of the hierarchy. |
| Checking ancestors with DFS intervals in the wrong direction | The ancestor's interval must enclose the descendant's interval. |
| Using recursive DFS on very deep trees without considering the stack | Use iterative DFS when depth may exceed recursion limits. |

## 17. Self-check

**Question 1.** In a rooted tree, what is the parent of a vertex \(v\ne r\)?

**Hint:** It is the vertex immediately preceding \(v\) on the unique path from the root to \(v\).

**Question 2.** If the path from root A to G is A–B–E–G, what are the proper ancestors of G?

**Hint:** A, B, and E.

**Question 3.** What three properties of a partial order does the non-strict ancestor relation have?

**Hint:** Reflexivity, antisymmetry, and transitivity.

**Question 4.** What is the depth of the root?

**Hint:** Equal to 0 because the path from the root to itself has 0 edges.

**Question 5.** What is the height of a leaf under the edge-count definition?

**Hint:** Equal to 0 because there are no edges going down from a leaf to a descendant.

**Question 6.** If \(tin[u]\leq tin[v]\) and \(tout[v]\leq tout[u]\), what can we conclude?

**Hint:** \(u\) is a non-strict ancestor of \(v\) in the DFS-preprocessed tree.

**Question 7.** In the example tree, which vertex is the lowest common ancestor of D and G?

**Hint:** B.

**Question 8.** When should BFS be used instead of DFS to traverse a tree?

**Hint:** When processing level by level or in increasing order of depth is needed.

## 18. Connections to subsequent topics

A rooted tree creates a hierarchical structure with clear parent–child relations. From the unique path between the root and each node, we determine ancestors, descendants, depth, height, and subtrees. The non-strict ancestor relation is a partial order, helping precisely describe containment structure among nodes.

In computer science, these concepts are foundational for tree traversal, parsing, directory management, DOM processing, and LCA queries. When implementing, standardize the convention on whether ancestors include the node itself, choose a suitable representation, and check the DFS timestamp order before using it to answer many queries.
