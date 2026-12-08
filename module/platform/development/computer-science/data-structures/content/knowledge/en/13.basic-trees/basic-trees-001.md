# Trees as Hierarchies and Trees as Connected Acyclic Graphs

An organization chart, a directory tree, or a parse tree is often drawn with **one node on top and child nodes below**. That is the view of **a tree as a rooted hierarchy** (*rooted tree*). In graph theory, however, a tree is defined very concisely: **an undirected, connected, acyclic graph**. These two perspectives do not contradict each other: from an undirected tree, we can **pick any vertex as the root** to establish parent–child relationships; from a valid hierarchy, we can **drop the direction of parent–child links** to obtain an undirected tree.

This lesson belongs to the **Basic Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on **invariants, operations, and time/space complexity**. Therefore, the lesson does not just introduce terminology, but also clarifies **the conditions for a structure to actually be a tree**, the properties that follow from them, how to represent trees, and how to validate correctness when programming.

## 1. Two Perspectives on the Same Structure

### 1.1. The Hierarchy Perspective: Who Is the Parent, Who Is the Child?

A rooted tree organizes nodes according to **parent–child** relationships:

```text
                 A (root)
                / \
               B   C
              / \   \
             D   E   F
                /
               G
```

We read the diagram from root `A`:

- `A` is the **root**, having no parent.
- `B` and `C` are **children** of `A`.
- `B` is the **parent** of `D` and `E`.
- `G` is a **child** of `E`.
- Every node other than `A` has **exactly one parent**.
- Every node is reached from the root by **a unique chain of parent–child relationships**.

This perspective is useful for directories, the DOM, expression trees, work breakdown structures, or an organization with a single direct manager per member. **Left-to-right ordering among children** is not automatically part of the tree concept: only when a problem specifies an **ordered tree** does the list of children carry a meaningful order.

### 1.2. The Graph Perspective: Connected and Acyclic

Instead of saying "parent" and "child", we treat each node as a **vertex** and each link as an **undirected edge**:

```text
    Vertices: V = {A, B, C, D, E, F, G}
    Edges:    E = {AB, AC, BD, BE, CF, EG}
```

This graph is:

1. **Connected**: between any two vertices, there is always a path connecting them.
2. **Acyclic**: there is no simple undirected cycle—that is, you cannot traverse distinct edges around a loop back to the starting vertex without simply retracing the edge you just crossed.

This is the definition of an **undirected tree** on a finite, non-empty simple graph:

\[
T=(V,E)\text{ is a tree}\iff T\text{ is connected and acyclic}.
\]

There is no need to designate a root to determine whether this structure is a tree graph-theoretically. **A root is an additional choice made to interpret the tree as a hierarchy.**

### 1.3. Scope of Assumptions

In this lesson, when referring to an **undirected tree**, we consider a **finite simple graph**: no self-loops `(v,v)`, no parallel multiple edges connecting the same pair of vertices, and at least one vertex. Some textbooks allow an "empty tree" as a programming convention; in such cases, it must be stated separately because the `|E|=|V|-1` theorems here apply directly to **`|V| >= 1`**.

When referring to a **rooted tree**, we orient each edge **from parent to child**. With this orientation, the root reaches every node; every node other than the root has exactly one incoming edge from its parent. An arbitrary directed graph does **not** become a tree merely by having a vertex called "root".

## 2. Terminology: Root, Parent, Child, Siblings, and Leaf

Returning to the `A, B, C, D, E, F, G` diagram.

| Term | Definition in a rooted tree | Example |
| --- | --- | --- |
| Root | Node with no parent | `A` |
| Parent | Node immediately preceding on the path from the root to the given node | Parent of `G` is `E` |
| Child | Node whose parent is the node under consideration | `D`, `E` are children of `B` |
| Siblings | Nodes sharing the same parent | `D` and `E` |
| Ancestor | Node lying on the path from the root to the given node | `A`, `B`, `E` are ancestors of `G` |
| Descendant | Node lying below a node along parent–child relationships | `G` is a descendant of `B` |
| Leaf | Node with no children | `D`, `F`, `G` |
| Internal node | Node with at least one child | `A`, `B`, `C`, `E` |
| Subtree | A node together with all of its descendants | Subtree at `B`: `B,D,E,G` |

**Note on convention:** sometimes "ancestor" includes the node itself, and sometimes it does not; the term **strict ancestor** always excludes the node itself. In this lesson, when listing ancestors of `G`, we do **not** count `G` as an ancestor of itself.

### 2.1. Two Easily Confused Types of "Degree"

In an **undirected graph**, the degree `degree(v)` is the **number of edges incident** to vertex `v`. In a **rooted tree**, "node degree" is also used to mean the **number of children**.

With the parent–child orientation:

\[
\deg_{\text{undirected}}(v)=
\begin{cases}
\#\text{children}(v), & v=\text{root},\\
\#\text{children}(v)+1, & v\ne\text{root}.
\end{cases}
\]

For example, `B` has two children `D`, `E`, so its **child count is 2**, whereas in the undirected graph `B` has three neighbors `A,D,E`, so its **undirected degree is 3**. A **leaf of a rooted tree** is a node with **0 children**, which usually has undirected degree 1 if it is not the root.

For a tree with **only one vertex**, however, the root is both a leaf (no children) and has undirected degree **0**. Therefore, one should not define every leaf as a "vertex of undirected degree 1" without specifying the `n=1` case and how the root is chosen.

## 3. Depth, Level, Height, and Paths

To measure "how far from the root", this lesson uses **edge count**, not vertex count:

- **Depth** of node `v`: number of edges from the root to `v`.
- **Level**: this lesson chooses `level(v) = depth(v)`, so the root is at level 0. Some references number levels starting at 1; always check the convention.
- **Height** of node `v`: number of edges on the longest path from `v` down to a leaf in its subtree.
- **Height of the tree**: `height(root)`, equal to the maximum depth among all nodes.

For the example tree:

```text
                 A           depth=0
                / \
               B   C         depth=1
              / \   \
             D   E   F       depth=2
                /
               G             depth=3
```

| Node | Depth | Height | Reason |
| --- | ---: | ---: | --- |
| `A` | 0 | 3 | Longest path down to `G` has 3 edges |
| `B` | 1 | 2 | `B → E → G` is 2 edges long |
| `C` | 1 | 1 | `C → F` is 1 edge long |
| `D` | 2 | 0 | Leaf |
| `E` | 2 | 1 | `E → G` |
| `F` | 2 | 0 | Leaf |
| `G` | 3 | 0 | Leaf |

For a leaf node, the height is **0** in edge units. If another source counts the number of **nodes** on the path, the height value will be larger by 1. Do not mix the two conventions in the same algorithm or comparison table.

### 3.1. Height Recurrence Formula

\[
height(v)=
\begin{cases}
0, & v\text{ has no children},\\
1+\max_{c\text{ is a child of }v} height(c), & \text{otherwise}.
\end{cases}
\]

In a tree with `n` nodes, the height in edges lies between **0** and **`n-1`**. A **binary tree** does not automatically guarantee `O(log n)` height: if every node has only one child, the height can be `n-1`. Balancing or shape constraints are needed to achieve logarithmic height.

### 3.2. Path Between Two Nodes

In an undirected tree, between `u` and `v` there is **exactly one simple path**. For example, between `D` and `F` it is:

```text
D → B → A → C → F
```

This path is **4 edges** long. In a rooted tree, it can be described using the **Lowest Common Ancestor (LCA)**: go up from `u` to `LCA(u,v)`, then down to `v`.

If `w=LCA(u,v)`, the number of edges on the path is:

\[
dist(u,v)=depth(u)+depth(v)-2\,depth(w).
\]

For example, `LCA(D,F)=A`, so `dist(D,F)=2+2-2(0)=4`.

## 4. Turning an Undirected Tree into a Hierarchy by Choosing a Root

Consider the undirected graph with edges `AB, AC, BD, BE, CF, EG`. **No edge inherently carries a "parent" or "child" label**. We choose the root ourselves.

### 4.1. Choosing `A` as the Root

```text
A
├── B
│   ├── D
│   └── E
│       └── G
└── C
    └── F
```

The links are interpreted in the direction **away from root `A`**. The path from `A` to `G` is `A→B→E→G`, so the parent of `G` is `E`.

### 4.2. Choosing `B` as the Root

```text
B
├── A
│   └── C
│       └── F
├── D
└── E
    └── G
```

Now `A` is a **child** of `B`; `C` is a **grandchild** of `B`; `D` is a **leaf**. Although parent–child relationships, depths, and heights change, **the vertex set and undirected edge set remain unchanged**.

**Conclusion:** an undirected tree can be "rooted" in multiple ways. Choosing a root does not add or remove edges, but rather establishes a **direction of interpretation** and root-dependent attributes.

### 4.3. Why Does Every Node Have a Unique Parent After Choosing a Root?

For a node `v ≠ root`, connectivity guarantees **at least one path** from the root to `v`. Acyclicity guarantees there is only **one simple path**. The node immediately preceding `v` on that path is therefore uniquely determined: that is `parent(v)`. If `v` had two distinct parents, there would be two different simple paths from the root to `v`, contradicting the tree property.

Orienting edges away from the root creates an **out-arborescence**. This is a special case of a directed acyclic graph (*DAG*) with the extra constraint that **every non-root node has only one parent and every node is reachable from the root**.

## 5. Characterization Theorem of Undirected Trees

For a finite simple undirected graph with **`n≥1` vertices** and **`m` edges**, the following statements are equivalent:

1. The graph is **connected and acyclic**.
2. Between **every pair of distinct vertices** there is **exactly one simple path**.
3. The graph is **connected** and **`m=n-1`**.
4. The graph is **acyclic** and **`m=n-1`**.
5. The graph is connected and if **any single edge is removed**, it becomes **disconnected** (*minimal connected*).
6. The graph is acyclic and if **a new edge is added connecting two non-adjacent vertices**, it creates **a cycle** (*maximal acyclic*, for a fixed vertex set). For `n=1` or a two-vertex tree, the "non-existent edge" condition may have no test case, but the main characterizations still hold.

Key takeaway:

\[
\boxed{\text{A tree with }n\ge1\text{ vertices has exactly }n-1\text{ edges.}}
\]

However, **merely seeing `m=n-1` is not enough to conclude it is a tree**. You still need to verify **connectivity** or **acyclicity**.

### 5.1. Proof Sketch: Connected + Acyclic ⇒ Unique Path

Connectivity guarantees at least one path from `u` to `v`. If there were **two distinct simple paths**, they would have to diverge at some vertex and meet again at a later vertex; combining the two distinct segments creates **a cycle**. This contradicts the acyclic assumption. Thus the path is unique.

### 5.2. Proof Sketch: A Tree Has `n-1` Edges

A finite tree with at least two vertices always has **at least two leaf vertices in the undirected graph sense** (degree 1). Take a longest simple path; its two endpoints cannot have any additional neighbors outside the path, otherwise either the path would not be longest or a cycle would be formed. Thus both endpoints have degree 1.

Removing a leaf and its single incident edge neither disconnects the remaining vertices nor creates a cycle. Repeating until one vertex remains:

```text
n vertices → n-1 vertices → ... → 2 vertices → 1 vertex
  remove 1 edge per step, total n-1 edges
```

Hence the tree has `n-1` edges. The `n=1` case has `0` edges, which also matches the formula.

### 5.3. Why Does Connected + `n-1` Edges ⇒ Acyclic?

A connected graph always contains a **spanning tree** consisting of all `n` vertices and exactly `n-1` edges, which can be constructed via BFS or DFS. If the original graph already has exactly `n-1` edges, then **all of its edges** must be edges of that spanning tree. Hence the original graph is the spanning tree itself and has no cycles.

Conversely, an **acyclic** graph with `n-1` edges must also be connected: if it has `c` connected components, it is a **forest** with:

\[
m=n-c.
\]

From `m=n-1` it follows that `c=1`, i.e., connected.

### 5.4. Every Edge of a Tree Is a Bridge

In a tree, deleting an edge `(u,v)` splits the tree into **two connected components**. If a path from `u` to `v` still remained after deletion, adding the removed edge back would create a cycle in the original tree, which is impossible.

In graph terminology, every edge of a tree is a **bridge**. This explains why the path between every pair of vertices is unique and why changing parent–child relationships can disconnect a hierarchy.

### 5.5. Adding a New Edge Creates a Unique Cycle

Suppose two vertices `u` and `v` in a tree **do not yet have a direct edge**. They already have a unique simple path `P(u,v)`. When edge `(u,v)` is added, path `P(u,v)` and the new edge combine to form a cycle. Since the tree was previously acyclic and only one edge was added, this is the **unique new cycle**.

For example, adding `D—F` to the tree in Section 1 creates the cycle:

```text
D — B — A — C — F — D
```

This is the basis of many graph algorithms, including spanning tree construction and cycle detection when adding edges.

## 6. Counting Edges, Total Children, and Total Degree

For a tree with `n` vertices and `n-1` undirected edges, the handshaking lemma in graph theory gives:

\[
\sum_{v\in V} \deg(v)=2|E|=2(n-1).
\]

In a rooted tree, each edge connects **one parent to one child**; every node except the root has exactly one parent. Therefore:

\[
\sum_{v\in V} \#children(v)=n-1.
\]

For example, the tree `A,B,C,D,E,F,G` has 7 nodes and 6 edges. The child counts are:

```text
A:2, B:2, C:1, D:0, E:1, F:0, G:0
Total children = 2+2+1+0+1+0+0 = 6 = n-1
```

The undirected degrees of the vertices are:

```text
deg(A)=2, deg(B)=3, deg(C)=2,
deg(D)=1, deg(E)=2, deg(F)=1, deg(G)=1
Total degree = 12 = 2*6
```

**These two checks are useful for catching invalid data**, but a correct edge total alone still does not prove that the structure is connected. You must also check connectivity or acyclicity.

### 6.1. Forests and Component Counts

A **forest** is an acyclic undirected graph, which may consist of multiple disjoint trees. If there are `c` connected components and `n` total vertices:

\[
|E|=n-c.
\]

For a forest of three components having `4, 2, 1` vertices respectively, total `n=7`, the edge count is `(4-1)+(2-1)+(1-1)=4=7-3`.

A collection of multiple independent rooted trees, such as a list of top-level directories, is often called a **rooted forest**. A **virtual root** connected to all existing roots can be added if a problem wants to represent it as a single tree, though doing so **changes the vertex set and edge set** and must be stated explicitly.

## 7. Structures That Look Like Trees but Are Not Trees

Not every hierarchical diagram drawn with boxes and arrows satisfies the definition of a tree.

### 7.1. Contains a Cycle

```text
A ── B
 \  /
  C
```

The three edges `AB, BC, CA` form a triangle. You can walk `A→B→C→A` and return to the starting point, so it is **not a tree**.

### 7.2. Disconnected

```text
A ── B      C ── D
```

There are two connected components, each of which is a tree; the whole structure is a **forest**, not a single tree.

### 7.3. Has Exactly `n-1` Edges but Is Still Not a Tree

```text
A ── B        D (isolated)
 \  /
  C
```

There are `n=4` vertices and `m=3=n-1` edges, but the triangle `A,B,C` has a cycle and `D` is disconnected from them. **Counting edges is not enough**: you must verify connectivity or acyclicity.

### 7.4. A Node Has Two Parents: A DAG, Not an Ordinary Hierarchical Tree

```text
        A
       / \
      B   C
       \ /
        D
```

If arrows point downward, `D` has **two parents**, `B` and `C`. This directed graph may have **no directed cycles**—making it a **DAG**—but it is **not a rooted tree** under the rule that every non-root node has only one parent. Dropping edge directions yields the undirected cycle `A—B—D—C—A`.

This arises in tasks with **multiple managers**, courses with **multiple prerequisites**, software package dependency systems, and taxonomies allowing **multiple parent categories**. In those cases, use a **DAG or graph**, rather than forcing the data into a tree if doing so loses information.

### 7.5. "One Parent per Node" Alone Is Still Not Enough

Consider 4 nodes with `parent(A)=null`, `parent(B)=C`, `parent(C)=B`, `parent(D)=A`. Every node other than `A` has exactly one parent, yet `B` and `C` form a **parent cycle** and cannot reach `A`. This is **not** a valid rooted tree.

To validate a hierarchy properly, ensure there is **a single root**, **every node is reachable from the root**, and there are **no cycles** (or an equivalent set of conditions).

## 8. Representing Trees in Memory

A tree can be represented in several ways. Each representation makes certain operations more convenient.

### 8.1. Node with a Children List

```python
class Node:
    def __init__(self, value):
        self.value = value
        self.children = []


a = Node("A")
b = Node("B")
c = Node("C")
a.children = [b, c]
```

Pros: directly represents the hierarchy; traversing from parent down to children is straightforward. Cons: finding a node's **parent** requires adding a `parent` pointer or searching from the root. If an **unordered** tree is desired, the element order inside `children` is merely a storage detail, not necessarily semantic.

### 8.2. Parent Array

Number vertices from `0` to `n-1` and maintain `parent[v]`:

```text
Vertex:  0    1    2    3    4    5    6
Name:    A    B    C    D    E    F    G
Parent: None  0    0    1    1    2    4
```

**Pros:** **`O(1)`** parent lookup, convenient for walking up to the root and expressing that each node has exactly one parent. **Cons:** with only a parent array, listing all children of a node may require scanning all `n` entries, i.e., **`O(n)`**. A **children list** can be built alongside it to list direct children faster.

A parent array **does not guarantee validity on its own**: it may contain out-of-range indices, multiple roots, parent cycles, or components unreachable from the root.

### 8.3. Adjacency List of an Undirected Graph

```python
adjacency = [
    [1, 2],       # A = 0, adjacent to B and C
    [0, 3, 4],    # B = 1, adjacent to A, D, E
    [0, 5],       # C = 2, adjacent to A, F
    [1],          # D = 3
    [1, 6],       # E = 4, adjacent to B, G
    [2],          # F = 5
    [4],          # G = 6
]
```

Each undirected edge `u—v` appears **twice** in the adjacency list: `v` in `adjacency[u]` and `u` in `adjacency[v]`. Because a tree has `n-1` edges, the total number of entries across all adjacency lists is **`2(n-1)`**.

**Pros:** root-neutral representation, easy BFS/DFS traversal, changing the root only requires re-running a traversal. **Cons:** without `parent` metadata, you do not yet know which edges are parent–child.

### 8.4. Comparison of Representations

| Representation | Find parent | List children | Re-root | Basic memory |
| --- | --- | --- | --- | --- |
| Node + `children` | Not direct without `parent` | Direct, by child count | Must rebuild link directions | `O(n)` references/nodes |
| `parent` array | `O(1)` | `O(n)` without child index | Must recompute `parent` | `O(n)` |
| `parent` array + children list | `O(1)` | `O(k)` for `k` children | Must update both structures | `O(n)` |
| Undirected adjacency list | Requires choosing root/traversing | Requires orienting from root | Easy to pick root and re-traverse | `O(n+m)=O(n)` for trees |
| `n×n` adjacency matrix | Not direct | Scan one row `O(n)` | Matrix unchanged, must re-orient | `O(n^2)` |

For sparse trees (`m=n-1`), **an adjacency list is usually more space-efficient than an adjacency matrix**. However, an adjacency matrix remains useful when a problem needs **`O(1)`** edge checks at cell `[u][v]` and `n` is small.

## 9. From Adjacency List to Rooted Tree via BFS

From an undirected tree, choose root `r`, then use **BFS** (*Breadth-First Search*) to compute parents and depths:

```text
root_tree(G, r):
    parent[r] = None
    depth[r] = 0
    queue = [r]
    mark r as visited

    while queue is not empty:
        u = pop front of queue
        for v adjacent to u:
            if v is not visited:
                mark v as visited
                parent[v] = u
                depth[v] = depth[u] + 1
                append v to back of queue
```

Because a tree is acyclic, every non-root node is discovered through **the unique edge on the path from the root**. Thus `parent[v]` is the true parent. BFS traverses by distance from the root, so `depth[v]` is also accurate in edge count.

In an **arbitrary undirected graph** with cycles, BFS can still produce a **BFS tree** consisting of the discovery edges, but **not every edge of the original graph belongs to the BFS tree**. This distinction is critical: **producing a traversal tree from a graph does not prove the original graph is a tree**.

### 9.1. DFS Can Also Assign Parents, but Assumptions Must Be Checked

**DFS** (*Depth-First Search*) can also build parents and depths. On a **true tree**, the path from the root to each vertex is unique, so BFS and DFS determine **the same parent–child relationships** (ignoring sibling visit order). On graphs with multiple paths, BFS and DFS traversal trees may **differ**, and depth in a DFS tree does not necessarily equal the shortest-path distance in the original graph.

With adjacency lists, both BFS and DFS visit all vertices and edges in **`O(n+m)`**, which is **`O(n)`** when the input is confirmed to be a tree. BFS requires a queue; DFS can use a stack or recursion. Recursion on a very deep chain-like tree can **exceed the call stack limit**; using an explicit stack or queue gives better resource control.

## 10. Python Implementation: Verifying a Graph Is a Tree and Building the Hierarchy

The code below takes a **simple undirected graph** represented as an adjacency list with vertices `0..n-1`. It checks:

1. Non-empty graph, valid root.
2. Neighbor indices are valid; no **self-loops** and no duplicate edges.
3. **Symmetric** adjacency list: if `v` is adjacent to `u`, then `u` must be adjacent to `v`.
4. Edge count equals **`n-1`**.
5. All vertices are **reachable from the root**.

By the theorem in Section 5, **connected + `n-1` edges** suffices to prove acyclicity. After verification, the code constructs `parent`, `depth`, `children`, and `height`.

```python
from collections import deque


def describe_tree(adjacency: list[list[int]], root: int = 0) -> dict:
    n = len(adjacency)
    if n == 0:
        raise ValueError("This example requires a tree with at least one vertex")
    if type(root) is not int or not (0 <= root < n):
        raise ValueError("Invalid root")

    # 1. Build neighbor sets; check for self-loops and duplicate edges.
    neighbor_sets = []
    for u, neighbors in enumerate(adjacency):
        seen = set()
        for v in neighbors:
            if type(v) is not int or not (0 <= v < n):
                raise ValueError("Adjacent vertex out of 0..n-1 range")
            if u == v:
                raise ValueError("Self-loops are not allowed")
            if v in seen:
                raise ValueError("Duplicate edge in adjacency list")
            seen.add(v)
        neighbor_sets.append(seen)

    # 2. Every undirected edge must appear on both sides.
    for u, neighbors in enumerate(neighbor_sets):
        for v in neighbors:
            if u not in neighbor_sets[v]:
                raise ValueError("Adjacency list is not symmetric")

    twice_edges = sum(len(neighbors) for neighbors in neighbor_sets)
    if twice_edges != 2 * (n - 1):
        raise ValueError("Edge count does not equal n-1")

    # 3. BFS to verify connectivity and build parent/depth.
    parent = [None] * n
    depth = [-1] * n
    depth[root] = 0
    order = []
    queue = deque([root])

    while queue:
        u = queue.popleft()
        order.append(u)
        for v in adjacency[u]:
            if depth[v] != -1:
                continue
            depth[v] = depth[u] + 1
            parent[v] = u
            queue.append(v)

    if len(order) != n:
        raise ValueError("Graph is not connected")

    # 4. Represent the rooted tree with children lists.
    children = [[] for _ in range(n)]
    for v in range(n):
        if v != root:
            children[parent[v]].append(v)

    # 5. Iterate in reverse BFS order: children are always computed before parents.
    height = [0] * n
    for u in reversed(order):
        if children[u]:
            height[u] = 1 + max(height[c] for c in children[u])

    return {
        "root": root,
        "parent": parent,
        "depth": depth,
        "children": children,
        "height": height,
        "tree_height": height[root],
        "edges": n - 1,
    }
```

### 10.1. Successful Example

```python
adj = [
    [1, 2],
    [0, 3, 4],
    [0, 5],
    [1],
    [1, 6],
    [2],
    [4],
]

t = describe_tree(adj, root=0)

assert t["edges"] == 6
assert t["parent"] == [None, 0, 0, 1, 1, 2, 4]
assert t["depth"] == [0, 1, 1, 2, 2, 2, 3]
assert t["height"] == [3, 2, 1, 0, 1, 0, 0]
assert t["tree_height"] == 3
assert t["children"][1] == [3, 4]
```

### 10.2. Counterexample: `n-1` Edges Present but Disconnected

```python
bad = [
    [1, 2],  # 0 connects to 1 and 2
    [0, 2],  # triangle 0-1-2
    [0, 1],
    [],      # vertex 3 is isolated
]

try:
    describe_tree(bad)
except ValueError as error:
    print(error)  # "Graph is not connected"
```

Graph `bad` has `n=4` and exactly `3=n-1` edges, yet it is not a tree. The BFS check is the decisive step to catch this error.

### 10.3. Single-Node Case

```python
single = describe_tree([[]], root=0)
assert single["edges"] == 0
assert single["parent"] == [None]
assert single["depth"] == [0]
assert single["height"] == [0]
assert single["children"] == [[]]
```

This is a valid tree with one vertex, zero edges, and one root that is simultaneously a leaf.

### 10.4. Complexity of the Example Code

Let `n` be the number of vertices and `m` the number of edges:

- Building neighbor sets and checking symmetry: **`O(n+m)` expected** using hash set lookups for integers.
- Counting edges, BFS, building children lists, and computing heights: **`O(n+m)`**.
- Total time: **`O(n+m)` expected**; specifically when the input is a tree, `m=n-1`, so **`O(n)`**.
- Auxiliary space for `neighbor_sets`, `parent`, `depth`, `queue`, `order`, `children`, `height`: **`O(n+m)`**, which equals **`O(n)`** for a tree.

`height` is computed using **reverse BFS order**: every parent always appears before its children when BFS starts from the root, so in the reversed list, the heights of all children are already computed before evaluating the parent. This is an example of a **dependency-driven processing order** that computes a hierarchical property without recursion.

**Note:** the code is for educational purposes with sequential input data and no concurrent edge modifications. It is not executed as a live script test within this document.

## 11. Validating a Tree with Only a Parent Array

Many systems store a hierarchy using `parent[v]` without an undirected edge list. For example:

```text
parent = [None, 0, 0, 1, 1, 2, 4]
root = 0
```

To validate a rooted tree:

1. Exactly **one** node has `parent=None` (the root); all other nodes have exactly one valid parent.
2. No non-root node has `parent[v]=v`.
3. Following parent links from **every** node eventually reaches the **same root**, without falling into a loop.
4. If the representation also stores children lists, parent–child links on both sides must be **consistent**.

One validation approach is to build `children` lists from `parent`, then run BFS/DFS from the root. If **all `n` vertices are reachable**, and every non-root node has exactly one parent, the structure has exactly `n-1` directed parent–child edges; it is a valid rooted tree.

**Common mistake:** checking only that "every non-root node has a parent" while ignoring reachability from the root. A separate cycle `B↔C` can still pass that check.

### 11.1. A Rooted Tree Need Not Be a Binary Tree

In the example, `A` has two children; however, a general tree may allow **0, 1, 2, or more children**. A **binary tree** restricts each node to at most two child slots, usually distinguished as **left/right**. A **binary search tree (BST)** further adds a **key-ordering** invariant; a **heap** adds a parent–child priority invariant along with a shape constraint.

Therefore, simply hearing the word "tree" is not enough to infer:

- Each node has at most two children.
- Keys are sorted.
- Height is `O(log n)`.
- The minimum or maximum element sits at the root.

Any additional property must come from the **specific tree variant and its invariants**.

## 12. Tree Traversal: From Hierarchy to Algorithms

Knowing a tree is rooted helps organize traversals around parent–child semantics.

### 12.1. Preorder DFS

Process the node **before** its subtrees. With the diagram's child order (`B` before `C`, `D` before `E`), the output is:

```text
A, B, D, E, G, C, F
```

Suitable when you want to **create parents before children**, print an indented hierarchy, or construct a copy representation.

### 12.2. Postorder DFS

Process the subtrees **first**, then process the parent:

```text
D, G, E, B, F, C, A
```

Suitable for computing **height**, subtree sizes, or freeing/deleting an entire subtree when ownership permits.

### 12.3. Level-Order Traversal (BFS)

Process the root, then nodes at depth 1, 2, 3, ...:

```text
A, B, C, D, E, F, G
```

Suitable for computing depth or finding the node closest to the root satisfying a condition. Output within the **same level** may depend on child order in the representation. If the tree is unordered, do not treat sibling order as an invariant.

### 12.4. Cost Table

| Operation | Typical cost | Notes |
| --- | --- | --- |
| Traverse entire `n`-node tree | `O(n)` | Each node/edge inspected a constant number of times |
| Compute depth of all nodes | `O(n)` | BFS/DFS from root |
| Compute height of all nodes | `O(n)` | Traverse from children toward parent |
| Walk from a node up to root | `O(depth)` | If parent pointers exist |
| List `k` direct children | `O(k)` | If children list exists |
| Traverse a subtree of `s` nodes | `O(s)` | If representation allows descending |
| Check for an arbitrary key/value | Potentially `O(n)` | A general tree is not automatically a BST/hash map |

**Traversal memory:** BFS may have to hold a **very wide level** in the queue; recursive DFS uses call stack proportional to **height `h`**. With iterative DFS using an explicit stack, the number of pending items also depends on how children are pushed and can reach `O(n)` in a very wide-branching tree. Hence, one should not automatically assume every DFS implementation uses only `O(h)` memory.

## 13. Structural Operations: Adding a Child, Cutting a Subtree, and Reparenting

On a rooted tree, operations must preserve **acyclicity**, **paths from the root to all nodes**, and **a single parent per non-root node**.

### 13.1. Adding a New Node as a Child

If `x` is a **new node not yet in the tree** and `p` is an existing node, we can add edge `p→x`:

```text
Before:  p             After:  p
                              /
                             x
```

This increases vertex count `n` by 1 and edge count `m` by 1, preserving `m=n-1`. The new node connects to the tree via a single edge and cannot create a cycle because it was not previously in the tree. If `x` is already in the tree, adding an edge can create a **cycle**, and must be handled as **moving a subtree** rather than adding a new node.

### 13.2. Cutting a Parent–Child Edge

If edge `p→x` is cut, the entire subtree at `x` splits off into a separate component. The result is a **two-tree forest**:

```text
Remaining root tree    Detached subtree
        ...                   x
        p                    / \
                             ... ...
```

A single connected tree cannot be maintained if an edge is simply deleted without deleting the entire subtree or reattaching it elsewhere. "Deleting a node" must therefore be clearly specified: **delete the entire subtree**, **delete only the node and reconnect its children**, or **detach the subtree from the system**; each choice has different semantics.

### 13.3. Moving a Subtree to a New Parent

To move the subtree at `x` under node `q`:

1. `x` must not be the root if the old root is to be kept.
2. `q` must be a node currently in the tree.
3. **`q` must not lie inside the subtree at `x`**, including `q=x`.
4. Detach the edge from `x`'s old parent, then attach `q→x`; update metadata, depth/height, and any related secondary indices.

If `q` is a descendant of `x`, attaching `q→x` creates a parent–child cycle. This is a dangerous bug in file managers, category tree UIs, or task systems. Always **check reachability/subtree membership** before reparenting, and if data can be modified concurrently, the check-and-move operation must be synchronized.

## 14. Applications: When Is a Tree Model Right?

### 14.1. Directory Trees

Each folder or item can have one **direct containing folder** in a simple hierarchy model. Walking from the root directory to an item forms a unique path, so `parent`, `children`, depth, and subtree are all meaningful.

**Limitation:** real file systems may support **hard links, symbolic links, mount points**, or other reference mechanisms. If these reference links are counted as structural edges, the overall link network is **no longer necessarily a tree**. When building a directory tree, clarify whether you are modeling **primary containment** or all link types.

### 14.2. Organization Charts

An organization where **each person has one direct manager**, all reporting up to a single top executive, can be modeled as a rooted tree. If a member has two managers in a **matrix organization**, reporting relationships may form a **DAG** and no longer fit a single-parent tree.

### 14.3. Syntax Trees and the DOM

An expression parse tree describes operators and operands under parent–child relationships. For example:

```text
      (+)
     /   \
    (*)   5
   /   \
  2     3
```

Here each operand holds a position in the expression structure; **left/right child order matters** for many operations (especially `-` or `/`). A document's DOM is likewise organized as a parent–child node tree in its structural model, even though reference links, events, and non-DOM relationships may not be edges of that tree itself.

### 14.4. Spanning Trees in Graphs

A road network with cycles is not a tree, but we can select **a subset of edges that connects all vertices without creating a cycle**. That edge set is a **spanning tree** if the graph is connected.

```text
Original graph with multiple alternate routes
      ↓ select n-1 edges ensuring connectivity
Spanning tree: the path between any two vertices is unique
```

**BFS** builds a spanning tree in level order from the root; on an unweighted undirected graph, the path from the root to each vertex in the BFS tree is a **shortest path by edge count in the original graph**. **DFS** also produces a spanning tree, though paths in a DFS tree are not guaranteed to be shortest. If the graph is weighted and minimal total weight is needed, the problem is a **minimum spanning tree (MST)** using an appropriate algorithm.

**Do not confuse a spanning tree with the original graph:** unselected edges still exist in the original graph; the spanning tree is just a **substructure**.

## 15. The Unique-Path Property and the Lowest Common Ancestor Problem

A special advantage of trees is that the path between any two nodes is unique, requiring no choice among multiple routes.

Assuming `parent` and `depth` are already available, to find `LCA(u,v)`:

1. If `u` is deeper than `v`, walk up from `u` to its parent until both nodes are at the same depth; do the same for `v` if needed.
2. Once at the same depth, move **both up one step at a time** until they meet.
3. The first node where they meet is the LCA.

```python
def lca_with_parents(u, v, parent, depth):
    while depth[u] > depth[v]:
        u = parent[u]
    while depth[v] > depth[u]:
        v = parent[v]
    while u != v:
        u = parent[u]
        v = parent[v]
    return u


parents = [None, 0, 0, 1, 1, 2, 4]
depths = [0, 1, 1, 2, 2, 2, 3]

assert lca_with_parents(3, 5, parents, depths) == 0  # D, F
assert lca_with_parents(3, 6, parents, depths) == 1  # D, G
```

The algorithm takes **`O(h)` time** in a tree of height `h` and **`O(1)` auxiliary space** once parent/depth arrays exist. For many LCA queries, **binary lifting** can preprocess in `O(n log n)` time/space and answer in roughly **`O(log n)`** per query. These techniques rely on the **unique parent and unique path** invariant; they do not apply directly in the same way to a graph with multiple paths.

## 16. Testing Tree Invariants

A good test suite must distinguish a **valid tree** from structures violating a condition, even when edge counts happen to match.

| Case | Connected? | Has cycle? | Is a tree? |
| --- | --- | --- | --- |
| Single vertex, no edges | Yes (standard convention for 1 vertex) | No | **Yes** |
| Two vertices joined by one edge | Yes | No | **Yes** |
| A straight line `A—B—C—D` | Yes | No | **Yes** |
| A star, one center joined to all leaves | Yes | No | **Yes** |
| Triangle `A—B—C—A` | Yes | **Yes** | No |
| Two components `A—B`, `C—D` | **No** | No | No (forest) |
| Triangle plus an isolated vertex | **No** | **Yes** | No, despite `m=n-1` |
| Two nodes with two parallel edges | Invalid under simple model | Not considered | Outside simple-tree scope |
| One node with edge `A—A` | Invalid under simple model | Self-loop | No |

### 16.1. Edge Cases to Test in Code

```python
# Single vertex
assert describe_tree([[]])["tree_height"] == 0

# 4-vertex chain: height 3 if root is an endpoint
path = [[1], [0, 2], [1, 3], [2]]
assert describe_tree(path, root=0)["tree_height"] == 3

# Star: height 1 if root is the center
star = [[1, 2, 3], [0], [0], [0]]
assert describe_tree(star, root=0)["tree_height"] == 1

# Choosing a leaf as root changes the height
assert describe_tree(star, root=1)["tree_height"] == 2

# Triangle: n=3, m=3, not a tree
triangle = [[1, 2], [0, 2], [0, 1]]
try:
    describe_tree(triangle)
    assert False, "Must reject triangle"
except ValueError:
    pass

# Asymmetric adjacency list: reject malformed input
try:
    describe_tree([[1], []])
    assert False, "Must reject one-way edge"
except ValueError:
    pass
```

Beyond fixed examples, you can randomly generate trees by **adding a new vertex with one edge connecting to an existing vertex**, then verifying `n-1` edges, connectivity, and parent–child relationships after rooting. To test counterexamples, try adding an edge **between two existing vertices** to create a cycle or deleting an edge to disconnect the graph.

**Testing does not replace proof**: why `n-1` edges suffices alongside connectivity must rest on the theorem; running many cases only helps catch implementation bugs.

## 17. Common Misconceptions

1. **"A tree must have a root."** An undirected tree is defined without needing a root; a root is only needed for a hierarchical interpretation.
2. **"A tree is a graph with `n-1` edges."** Counting edges alone is not enough; a triangle plus an isolated vertex is a counterexample.
3. **"A connected graph is a tree."** A triangle is connected but contains a cycle.
4. **"An acyclic graph is a tree."** A multi-component forest is acyclic but is not a single tree.
5. **"Every non-root node having one parent is enough."** A parent cycle outside the root's component still violates the tree definition.
6. **"A vertex of undirected degree 1 is always a leaf of a rooted tree."** A root with one child has degree 1, yet is not a leaf in the no-children sense.
7. **"Depth and height are the same quantity."** Depth measures from the root down to a node; height measures from a node down to its farthest leaf.
8. **"Every tree has height `O(log n)`."** A chain tree has height `n-1`; even a binary tree can be skewed.
9. **"A general tree is a binary tree."** A general tree does not limit each node to two children.
10. **"Every DAG is a tree."** A DAG can give a node multiple parents; its underlying undirected graph can have cycles.
11. **"Finding a BFS tree means the original graph is acyclic."** BFS/DFS produces a traversal tree even on graphs with cycles.
12. **"An edge appearing twice in an adjacency list is two different edges."** For undirected graphs, two symmetric entries normally represent **one** edge.
13. **"Re-rooting changes the undirected graph."** Re-rooting changes parent/depth/height without altering the undirected edge set.
14. **"Cutting one edge does not affect other nodes."** In a tree, every edge is a bridge; cutting one splits it into two components.
15. **"You can attach a subtree under any of its descendants."** Doing so creates a parent–child cycle.
16. **"Going from a value to a node in a tree is always `O(log n)`."** A general tree does not maintain search order; finding a value can require `O(n)` traversal.
17. **"Recursive DFS carries no risk."** A tall tree can exceed the call stack limit.
18. **"Child order always matters."** Only ordered trees or specific problems require it.

## 18. Practice Exercises and Hints

**Exercise 1.** An undirected graph has `n=9` vertices and is claimed to be a tree. How many edges must it have? If the edge count is 9, what can you conclude?

*Hint:* A tree must have `8` edges. With 9 edges, the graph **cannot be a tree** under the simple-graph model; if connected, it contains at least one cycle.

**Exercise 2.** A graph has `n=5` vertices and `m=4` edges. Is it guaranteed to be a tree? Construct a counterexample.

*Hint:* No. A triangle (`3` edges) plus a segment joining the remaining two vertices (`1` edge) forms `2` components, totaling `5` vertices and `4` edges.

**Exercise 3.** Using the tree `A,B,C,D,E,F,G` from the start of the lesson, when `A` is chosen as root, write the parent, depth, and height of `E` and `G`. Then choose `B` as root and compare the depths of `A` and `F`.

*Hint:* With root `A`, `parent(E)=B`, `depth(E)=2`, `height(E)=1`; `parent(G)=E`, `depth(G)=3`, `height(G)=0`. With root `B`, `depth(A)=1`, `depth(F)=3`.

**Exercise 4.** Why is there a unique simple path between any two vertices in an undirected tree? What happens when a new edge is added joining two previously non-adjacent vertices?

*Hint:* Two distinct paths would form a cycle. The new edge combines with the unique existing path to create exactly one cycle.

**Exercise 5.** The parent array `[None, 2, 1, 0]` has a single root `0`, and all three non-root nodes have a parent. Does it represent a valid tree?

*Hint:* No. Nodes `1` and `2` form a loop `1↔2` and cannot reach root `0`; the "one parent" property alone is not enough.

**Exercise 6.** A forest has `n=12` vertices and `c=3` connected components. How many edges does the forest have? If you want to connect it into a single tree by adding edges between components, what is the minimum number of edges needed?

*Hint:* `m=n-c=9`; `c-1=2` edges must be added, each connecting two previously distinct components.

**Exercise 7.** A tree has `n=6` vertices. What is the sum of undirected degrees? What is the total number of children across all nodes after choosing a root?

*Hint:* Total degree is `2(n-1)=10`; total child count equals `n-1=5`.

**Exercise 8.** Given adjacency list `[[1,2],[0,3],[0],[1]]`, choose root `0`. Compute `parent`, `depth`, and `height`.

*Hint:* `parent=[None,0,0,1]`, `depth=[0,1,1,2]`, `height=[2,1,0,0]`.

**Exercise 9.** A directory tree allows creating a **symlink** to an ancestor directory. If symlinks are included as structural parent–child edges, is the tree still guaranteed to be acyclic?

*Hint:* No. You must separate **direct containment** relationships from **reference** relationships, or handle them with a graph model.

**Exercise 10.** In a category management application, you want to move the subtree at `x` to a new parent `q`. What minimum checks must be performed to avoid creating a cycle or splitting the system?

*Hint:* `x` and `q` must be valid nodes; `q` must not lie inside `x`'s subtree; the detach-and-attach operation must be consistent and synchronized if concurrent edits exist.

**Exercise 11.** Given the tree rooted at `A` at the start of the lesson, find `LCA(D,G)`, `LCA(E,F)`, and compute the distance between `D` and `G` in edges.

*Hint:* `LCA(D,G)=B`, `LCA(E,F)=A`; `dist(D,G)=depth(D)+depth(G)-2depth(B)=2+3-2=3`.

**Exercise 12.** Explain why a **BFS tree** of a cyclic graph is still a tree, even though the original graph is not a tree.

*Hint:* BFS selects **one discovery edge** for each non-root vertex, so there are `n-1` edges if the graph is connected and no loops are formed within the traversal tree. The unselected edges still belong to the original graph and can form cycles.

## 19. Key Takeaways

- An **undirected tree** is a finite simple graph that is **connected and acyclic**; no root needs to be defined upfront.
- **Choosing a root** turns an undirected tree into a **hierarchical tree**: every non-root node has a **unique parent**, every node is reachable from the root, and parent–child directions contain no cycles.
- For `n≥1` vertices, a tree has **`n-1` edges**, total undirected degree **`2(n-1)`**, and total child count after rooting **`n-1`**.
- Between **any two vertices there is a unique simple path**. Deleting any edge disconnects the tree; adding a new edge between two non-adjacent vertices creates a cycle.
- **`n-1` edges alone are not enough** to prove a graph is a tree: you must also verify connectivity or acyclicity.
- **Depth** measures from the root down to a node; **height** measures from a node down to its farthest leaf; both depend on how the root is chosen, whereas the undirected edge set stays fixed.
- **Parent array, children list, and adjacency list** are three different representations; choose based on the operations needed. BFS/DFS from the root computes parent–child relationships in **`O(n)`** on a tree.
- A **forest** is a collection of disjoint trees; a **DAG** can have multiple parents; **BSTs, heaps, and binary trees** add their own invariants rather than characterizing all trees.
- When **adding, deleting, or moving subtrees**, preserve reachability from the root, unique parents, and acyclicity; if multiple index structures describe the tree together, they must be updated consistently.

The key insight is that the two views complement each other: **"hierarchy"** explains the meaning of root, parent, child, and subtree; **"connected acyclic graph"** explains why paths are unique, why there are exactly `n-1` edges, and what happens when an edge is added or cut. Mastering both lets you choose and implement trees accurately, rather than recognizing them merely by org-chart-like drawings.
