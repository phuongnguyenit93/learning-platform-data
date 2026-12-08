# Depth, Height, Node Degree, and Height Conventions

## 1. Why Do These Three Quantities Matter?

In a directory tree, how many levels deep does a file sit from the root directory? In an expression tree, how many call layers at most are needed to evaluate the result? In a search tree, how many child branches does a node have, and how many edges might a key search traverse?

Those are three different questions:

- **Depth** measures distance **from the root down to a node**.
- **Height** measures the longest path **from a node down to a leaf**.
- **Node degree** (*degree* in a rooted tree) is the node's **number of direct children**.

In the **Basic Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, distinguishing these quantities forms the foundation for learning binary search trees, heaps, DFS/BFS traversals, and hierarchical structures. Just as when choosing arrays, linked lists, stacks, queues, hash tables, or graph representations, we need to understand **invariants, operations, and time/space complexity** rather than reasoning solely from drawings.

In particular, textbooks and libraries may use **two height conventions**: counting **edges** or counting **nodes** along the longest path. Without stating the convention, two answers differing by one unit can both be right in their respective contexts.

**After this lesson, you will be able to:**

1. Identify the root, parents, children, leaves, paths, and levels of a rooted tree.
2. Accurately compute `depth(v)`, `height(v)`, and `degree(v)` on a concrete example.
3. Convert between edge-counting and node-counting conventions, including empty trees.
4. Explain relationships among height, maximum depth, branching factor, and traversal/search costs.
5. Implement BFS and bottom-up child-to-parent processing to compute these quantities along with tree validation.

## 2. Specifying a Rooted Tree Before Computing

A finite **rooted tree** consists of nodes and parent–child links satisfying:

1. Exactly one **root** node if the tree is non-empty.
2. Every non-root node has **exactly one parent**; the root has no parent.
3. From the root to each node there is **exactly one path** along parent–child links.
4. No cycles and no nodes outside the root's component.

In a children-list representation, each node `u` has a list `children(u)`. Children may be stored in left-to-right order for algorithmic purposes, yet **depth, height, and degree** do not depend on how siblings are ordered.

**Basic terminology:**

| Term | Meaning |
| --- | --- |
| Root | Node with no parent |
| Parent | Node immediately preceding on the path from the root |
| Child | Node immediately following a link from a parent |
| Siblings | Nodes sharing the same parent |
| Ancestor | Node lying on the path from the root to the given node |
| Descendant | Node lying in the subtree below the given node |
| Leaf | Node **with no children** |
| Internal node | Node **with at least one child** |
| Subtree rooted at `v` | Node `v` together with all of its descendants |
| Path | Sequence of nodes connected successively through edges |

An **empty tree** has `0` nodes and no root. This is a useful case when defining recursive functions, though per-node metrics are meaningless when no node exists.

### 2.1. Edges vs. Nodes on a Path

Example path:

```text
A ──► B ──► F ──► H
```

This path has **4 nodes** yet **3 edges**. Every simple path containing `q≥1` nodes has exactly `q-1` edges. That exact relation creates the two height conventions differing by **1** for non-empty trees.

## 3. A Running Example Tree Used Throughout the Lesson

Consider the tree rooted at `A`:

```text
                 A
               / | \
              B  C  D
             / \     \
            E   F     G
                 \
                  H
```

Child relationships:

```text
A: [B, C, D]
B: [E, F]
C: []
D: [G]
E: []
F: [H]
G: []
H: []
```

There are **8 nodes** and **7 edges**. `A` is the root; `E`, `C`, `G`, and `H` are leaves. For instance, `F` is the parent of `H`; `B` is an ancestor of `H` yet **not** the direct parent of `H`.

The longest path starting from the root is `A → B → F → H`, consisting of **3 edges** and **4 nodes**.

We will use the following default convention unless stated otherwise:

> **Root depth is 0; height is measured in edges; a leaf has height 0; an empty tree has height -1.**

This is **this lesson's convention**, not a mandatory rule across all references or APIs.

## 4. Node Depth: Distance from the Root

### 4.1. Edge-Count Definition

For root `r`:

\[
\operatorname{depth}(r)=0.
\]

For every non-root node `v` with parent `p`:

\[
\operatorname{depth}(v)=\operatorname{depth}(p)+1.
\]

Equivalently, `depth(v)` is the **number of edges** on the unique path from the root to `v`.

Applied to the example tree:

| Node | Path from root | Depth in edges |
| --- | --- | ---: |
| `A` | `A` | 0 |
| `B` | `A → B` | 1 |
| `C` | `A → C` | 1 |
| `D` | `A → D` | 1 |
| `E` | `A → B → E` | 2 |
| `F` | `A → B → F` | 2 |
| `G` | `A → D → G` | 2 |
| `H` | `A → B → F → H` | 3 |

The **deepest node** here is `H` with depth `3`. Depth does not measure "how many layers remain in the subtree below"; it only measures position **relative to the root**.

### 4.2. Levels Are Not Always Numbered the Same Way

Two conventions are common:

- **0-based levels:** `level(v)=depth(v)`. The root is on level `0`.
- **1-based levels:** `level(v)=depth(v)+1`. The root is on level `1`.

For example, `F` has depth `2`, belonging to level `2` if counting from `0` and level `3` if counting from `1`.

| Position | Depth (root 0) | 0-based level | 1-based level |
| --- | ---: | ---: | ---: |
| Root `A` | 0 | 0 | 1 |
| `B`, `C`, `D` | 1 | 1 | 2 |
| `E`, `F`, `G` | 2 | 2 | 3 |
| `H` | 3 | 3 | 4 |

If a problem asks for "the number of levels in the tree", clarify whether it means **level count** or **maximum level index**. The tree above has **4 levels** by count, yet the deepest level has index **3** when 0-based.

### 4.3. Depth When Changing the Root

Depth depends on which node is chosen as root. Keeping the same edges while picking another root and re-orienting parent–child relationships can change node depths.

For example, path `A–B–F–H`: with root `A`, `depth(H)=3`; if `H` is chosen as root, `depth(A)=3` and the other branches must also be re-oriented.

Never compute depth from an unspecified "default root" when the data is merely an undirected graph.

## 5. Node Height: Path Down to the Farthest Leaf

### 5.1. Edge-Counting Convention

The edge-based height of node `v` is the **maximum number of edges on a path from `v` down to any leaf in the subtree rooted at `v`**:

\[
h_e(v)=
\begin{cases}
0, & \text{if }v\text{ is a leaf},\\
1+\max\limits_{c\in children(v)}h_e(c), & \text{if }v\text{ has children}.
\end{cases}
\]

The subscript `e` stands for *edges*. In a valid rooted tree, every node lies on at least one path to a leaf, so the formula determines a height for every existing node.

Examples:

- `H` is a leaf ⇒ `h_e(H)=0`.
- `F` has child `H` ⇒ `h_e(F)=1+0=1`.
- `B` has `E` of height `0` and `F` of height `1` ⇒ `h_e(B)=1+max(0,1)=2`.
- `D` has `G` of height `0` ⇒ `h_e(D)=1`.
- `A` has `B` of height `2`, `C` of height `0`, and `D` of height `1` ⇒ `h_e(A)=1+max(2,0,1)=3`.

Height measures from **a node downward**, whereas depth measures **from the root down to a node**.

### 5.2. Height of the Tree

In a non-empty tree with root `r`:

\[
H_e(T)=h_e(r).
\]

Because a longest path from the root ends at a leaf, we have:

\[
\boxed{H_e(T)=\max_{v\in T}\operatorname{depth}(v)}.
\]

For the example tree: `H_e(T)=3` and the maximum depth is also `3`.

**Every node's height does NOT equal the tree's maximum depth minus that node's depth.** For instance, `C` has `depth(C)=1` and `height(C)=0`, whereas `H_e(T)-depth(C)=3-1=2`. The discrepancy occurs because the branch under `C` is not as long as the branch through `B`.

### 5.3. Complete Table of Height and Depth

| Node | Depth (edges) | Height (edges) | Notes |
| --- | ---: | ---: | --- |
| `A` | 0 | 3 | Root, deepest path down to `H` |
| `B` | 1 | 2 | Branch `B → F → H` |
| `C` | 1 | 0 | Leaf node |
| `D` | 1 | 1 | Branch `D → G` |
| `E` | 2 | 0 | Leaf node |
| `F` | 2 | 1 | Branch `F → H` |
| `G` | 2 | 0 | Leaf node |
| `H` | 3 | 0 | Deepest leaf node |

Notice that `B`, `C`, and `D` **all have depth 1** yet have heights **2, 0, 1** respectively. Conversely, `E`, `C`, `G`, `H` all have height `0` despite differing depths.

## 6. Two Height Conventions: Counting Edges vs. Counting Nodes

This is the point to settle immediately when reading a problem or designing an API.

### 6.1. Convention A — Height by Edge Count

The convention used in the earlier sections:

- **Leaf node:** height `0`.
- **Single-node tree:** height `0`.
- **Non-empty tree:** height is the maximum number of edges from root to leaf.
- **Empty tree:** typically defined as height `-1` to preserve the recursive formula.

Example with root `A` and deepest path `A → B → F → H`:

```text
4 nodes and 3 edges:
A ─── B ─── F ─── H

height_edges(A) = 3
height_edges(H) = 0
height_edges(empty_tree) = -1    (under the chosen convention)
```

### 6.2. Convention B — Height by Node Count

Other references define height as the **maximum number of nodes** on a path from the node under consideration to a leaf:

- **Leaf node:** height `1`.
- **Single-node tree:** height `1`.
- **Empty tree:** typically defined as height `0`.

For a non-empty node:

\[
h_n(v)=
\begin{cases}
1, & \text{if }v\text{ is a leaf},\\
1+\max\limits_{c\in children(v)}h_n(c), & \text{if }v\text{ has children}.
\end{cases}
\]

For an actually existing node:

\[
\boxed{h_n(v)=h_e(v)+1}.
\]

For example, `h_n(A)=4` and `h_n(H)=1`.

### 6.3. Empty-Tree Convention Must Be Stated Separately

Let `T=∅` have no root:

| Case | Edge-counting convention | Node-counting convention |
| --- | ---: | ---: |
| Empty tree | Usually `-1` | Usually `0` |
| Tree with exactly one node | `0` | `1` |
| Tree with deepest path of 3 edges | `3` | `4` |
| Existing leaf node | `0` | `1` |

Some references choose **empty-tree height equal to `0` even when using edge count for non-empty trees**. This is a valid API convention if explicitly stated, though the recursive formula must handle empty trees separately. Some sources use "height of a null/empty node" equal to `-1` as a **base value**; a `null` node is not an actual data node.

You cannot blindly return `0` for both an **empty tree** and a **single-node tree** and then deduce every calculation with the same formula without checking boundary cases.

### 6.4. How to Avoid Off-by-One Errors When Reading Problems

When encountering a height problem, verify in order:

1. Does the problem refer to **edges**, **nodes**, or **levels**?
2. Is the root defined with depth `0` or level `1`?
3. Is a **leaf's** height `0` or `1`?
4. Is an **empty tree's** height `-1`, `0`, or undefined?
5. Is the desired result the height **of the tree**, **of a specific node**, or the maximum depth across the tree?

Checking just **an empty tree**, **a single-node tree**, and **one edge joining two nodes** suffices to detect almost any convention mismatch.

## 7. Node Degree: Direct Child Count

### 7.1. Definition in a Rooted Tree

For node `v`:

\[
\boxed{\operatorname{degree}(v)=|children(v)|}.
\]

In the example tree:

| Node | Direct children | Degree |
| --- | --- | ---: |
| `A` | `B, C, D` | 3 |
| `B` | `E, F` | 2 |
| `C` | None | 0 |
| `D` | `G` | 1 |
| `E` | None | 0 |
| `F` | `H` | 1 |
| `G` | None | 0 |
| `H` | None | 0 |

**Leaves have degree 0**. A node with just **one child** is an internal node of degree `1`, not a leaf. Root `A` has degree `3` yet depth `0`; these are two independent concepts.

### 7.2. What Is the Degree of a Tree?

A common convention defines the **degree of a rooted tree** as the **maximum degree among its nodes**:

\[
\operatorname{degree}(T)=\max_{v\in T}\operatorname{degree}(v).
\]

In the example, `degree(T)=3` because root `A` has three children. For an empty tree, `max` has no node set to inspect; a library may return `0` by convention or consider it undefined.

**Do not confuse:** "a tree of maximum degree 3" only states that each node has **no more than 3 children**, not that every node has exactly 3 children.

### 7.3. Binary Trees and `b`-ary Trees

A **binary tree** has at most **two child positions** per node: left child and right child. A node may have:

- No children (degree 0).
- Only one child (degree 1).
- Both children (degree 2).

"Binary tree" is **not synonymous** with "every internal node has two children". A **full/strict binary tree** requires each node to have `0` or `2` children; a **perfect** tree further requires all leaves to lie at the same depth.

In a binary tree, **left and right children serve distinct roles** when implementing BSTs, heaps, or mathematical expressions. When computing **degree**, count only children that actually exist—do not count `null` child slots as data nodes.

### 7.4. Distinguishing Rooted-Tree Degree from Undirected Graph Degree

In graph theory, a **vertex's degree** in an **undirected** graph is the number of edges incident to it. When converting a rooted tree to an undirected graph:

- **Root:** graph degree equals child count.
- **Non-root node:** graph degree equals child count **plus 1 edge connecting to its parent**.

For instance, `F` has **one child** `H`, so its degree in the rooted tree is `1`; yet viewed as a vertex in an undirected graph, `F` is adjacent to both `B` and `H`, giving graph degree `2`.

If represented with directed **parent → child** edges:

- Root has `in-degree = 0`.
- Every non-root node has `in-degree = 1`.
- `out-degree(v) = childCount(v)`.

Never mistake **graph degree** for a rooted tree's branching factor.

## 8. Key Relationships Between Depth, Height, and Degree

### 8.1. Edge Count Equals Total Child Count

For a non-empty tree with `n` nodes:

\[
|E|=n-1.
\]

Since every node except the root has exactly **one incoming edge from its parent**, every edge is counted once in the sum of parent–child degrees:

\[
\boxed{\sum_{v\in T}\operatorname{degree}(v)=n-1}.
\]

Checking the example tree:

\[
3+2+0+1+0+1+0+0=7=8-1.
\]

This is a very useful invariant check when implementing trees yourself. However, **merely having the sum of degrees equal `n-1` does not prove the structure is a tree**: a graph with a cycle in one part and another part disconnected from the root can still happen to match the edge count. You must also check **acyclicity** and **reachability of all nodes from the root**.

### 8.2. Leaf Count and Internal Node Count

For a non-empty tree:

\[
n=n_{\text{leaf}}+n_{\text{internal}}.
\]

In the example, leaves are `C, E, G, H` so `n_leaf=4`; internal nodes are `A, B, D, F` so `n_internal=4`.

**Beware the single-node tree:** the root is simultaneously a **leaf** because it has no children. Being a root does not force a node to be an internal node.

### 8.3. Depth and Height Relationship on a Node

Under the convention where both are measured in **edges**:

\[
\operatorname{depth}(v)+h_e(v)\le H_e(T).
\]

**Why does this hold?** Concatenating the path from the root to `v` (`depth(v)` edges) with the longest path from `v` to a leaf in `v`'s subtree (`h_e(v)` edges) produces a root-to-leaf path. It cannot be longer than the deepest path in the whole tree.

For `F`: `depth(F)=2`, `h_e(F)=1`, summing to `3=H_e(T)`. For `C`: `depth(C)=1`, `h_e(C)=0`, summing to only `1<3`.

Equality holds when `v`'s subtree contains **one of the deepest leaves of the whole tree**.

### 8.4. Height and Diameter Are Different

**Rooted tree height** is the maximum length from **root to leaf**. The **diameter** of the corresponding undirected tree is the number of edges on the **longest shortest path between any two nodes**.

If `H=H_e(T)`:

\[
H\le\operatorname{diameter}(T)\le 2H
\]

for a non-empty tree with height in edges. The longest path between two nodes may travel **from a leaf in a left branch through a common ancestor to a leaf in a right branch**, rather than having to start at the root.

In the example tree, path `H → F → B → A → D → G` has **5 edges**. Thus the diameter is **5**, whereas the height from root `A` is only **3**. Never substitute one quantity for the other.

## 9. How Do Maximum Degree and Height Bound Node Count?

Suppose **each node has at most `b` children** and the root has depth `0`. The maximum number of nodes at depth `i` is `b^i`; the maximum total nodes of a tree of height `h` edges is:

\[
n\le\sum_{i=0}^{h}b^i.
\]

If `b\ge2`:

\[
\boxed{n\le\frac{b^{h+1}-1}{b-1}}.
\]

If `b=1`, the structure is merely a chain and `n\le h+1`. For a tree that actually has height `h`, the deepest path already contains `h+1` nodes, so `n\ge h+1`.

### 9.1. Binary Trees

For `b=2`:

\[
n\le2^{h+1}-1.
\]

A **perfect** binary tree of height `h` edges achieves equality because every position at every level is occupied:

| Height in edges `h` | Maximum node count `2^(h+1)-1` |
| ---: | ---: |
| 0 | 1 |
| 1 | 3 |
| 2 | 7 |
| 3 | 15 |
| 4 | 31 |

Hence for `n` nodes in any binary tree, height `h` must satisfy:

\[
h\ge\left\lceil\log_2(n+1)\right\rceil-1.
\]

**This is a lower bound, not an upper bound.** Knowing only "each node has at most two children" is **not enough** to conclude `h=O(\log n)`.

### 9.2. Chain Trees vs. Balanced Trees

Both trees have 7 nodes:

```text
Degenerate chain tree:          Perfect binary tree:

A                                      A
 \                                   /   \
  B                                 B     C
   \                               / \   / \
    C                             D   E F   G
     \
      D
       \
        E
         \
          F
           \
            G

height_edges = 6                  height_edges = 2
max_degree = 1                    max_degree = 2
```

With `n` nodes in a chain tree, `h=n-1`. For tree families kept sufficiently balanced, `h` can be on the order of `O(\log n)`. Tree shape and **balancing invariants** create height guarantees—not the maximum degree number alone.

### 9.3. Trade-off When Degree Is Large

A root with many children can make **height small** while making **level width large**. For a star tree with 1 root and `n-1` leaves:

- `height_edges(root)=1` when `n>1`.
- `degree(root)=n-1`.
- BFS may have to hold `n-1` nodes in the queue.

Therefore, low height **does not guarantee** that every algorithm uses little memory: DFS depends on the depth of the active path, while BFS typically depends on pending nodes across wide levels.

## 10. Computing Depth via BFS and Height via Bottom-Up Traversal

To compute **depth**, start from the root and propagate downward along parent–child links. A **BFS queue** is very direct: once `u`'s depth is known, set `depth(child)=depth(u)+1`.

To compute **height**, children's heights must be known **before** computing the parent's height. You can use **postorder DFS** or take the BFS order and process it **in reverse**; in a tree, children are always recorded after their parent by BFS, so scanning in reverse ensures children are processed first.

### 10.1. Pseudocode

```text
ANALYZE_TREE(children, root):
    requires: data describes a valid, finite rooted tree

    depth[root] = 0
    queue = [root]
    order = []

    while queue is non-empty:
        u = pop from front of queue
        append u to back of order
        for each v in children[u]:
            depth[v] = depth[u] + 1
            append v to back of queue

    for u in reverse order:
        degree[u] = number of children of u
        if degree[u] == 0:
            height[u] = 0
        else:
            height[u] = 1 + max(height[v] for v in children[u])

    return depth, degree, height
```

**BFS invariant:** before processing a node `u`, `u`'s depth from the root has already been determined accurately. **Reverse-scan invariant:** when computing `height[u]`, all `height[v]` values for children `v` are already available.

## 11. Python Implementation with Tree Validation

This example uses a `node → children list` map. Every node must appear as a **key** of the map, including leaves with empty children lists. Node labels must be hashable; strings are used here.

```python
from collections import deque


def analyze_rooted_tree(children, root):
    """
    Compute depth, height (in edges), and degree (child count).
    Every node must have a key in children.
    Accepts only a single rooted tree with no cycles and
    no node shared between two parents.
    """
    if root not in children:
        raise ValueError("Root node not found")

    depth = {root: 0}
    parent = {root: None}
    order = []
    queue = deque([root])

    # Traverse top-down while validating parent-child links.
    while queue:
        u = queue.popleft()
        order.append(u)

        for v in children[u]:
            if v not in children:
                raise ValueError(f"Child node {v!r} is not declared")
            if v in parent:
                raise ValueError(
                    f"Node {v!r} is repeated, has multiple parents, or forms a cycle"
                )
            parent[v] = u
            depth[v] = depth[u] + 1
            queue.append(v)

    if len(parent) != len(children):
        raise ValueError("Some nodes are unreachable from the root")

    degree = {u: len(children[u]) for u in order}
    height = {}

    # Children always appear after their parent in BFS order.
    for u in reversed(order):
        if degree[u] == 0:
            height[u] = 0
        else:
            height[u] = 1 + max(height[v] for v in children[u])

    return {
        "parent": parent,
        "order_bfs": order,
        "depth": depth,
        "height_edges": height,
        "degree": degree,
        "tree_height_edges": height[root],
        "tree_height_nodes": height[root] + 1,
        "max_degree": max(degree.values()),
        "leaves": [u for u in order if degree[u] == 0],
    }


children = {
    "A": ["B", "C", "D"],
    "B": ["E", "F"],
    "C": [],
    "D": ["G"],
    "E": [],
    "F": ["H"],
    "G": [],
    "H": [],
}

info = analyze_rooted_tree(children, "A")
print(info["order_bfs"])
# ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']

for u in info["order_bfs"]:
    print(
        u,
        "depth =", info["depth"][u],
        "height =", info["height_edges"][u],
        "degree =", info["degree"][u],
    )

print(info["tree_height_edges"])  # 3
print(info["tree_height_nodes"])  # 4
print(info["max_degree"])         # 3
print(info["leaves"])             # ['C', 'E', 'G', 'H']
```

### 11.1. Program Output

| Node | Depth | Height in edges | Degree |
| --- | ---: | ---: | ---: |
| `A` | 0 | 3 | 3 |
| `B` | 1 | 2 | 2 |
| `C` | 1 | 0 | 0 |
| `D` | 1 | 1 | 1 |
| `E` | 2 | 0 | 0 |
| `F` | 2 | 1 | 1 |
| `G` | 2 | 0 | 0 |
| `H` | 3 | 0 | 0 |

**Why validate the data?** An arbitrary map holding parent–child links could describe a **cyclic graph**, a **node with multiple parents**, or **disconnected components**, rather than a tree. The height algorithm assumes every downward path terminates at a leaf; if cycles exist, tree height as defined above no longer applies.

The demo function rejects:

```python
# Node A points back to itself: cycle.
try:
    analyze_rooted_tree({"A": ["A"]}, "A")
except ValueError as error:
    print("Invalid data:", error)

# Both nodes B and C have child D: D has two parents.
try:
    analyze_rooted_tree(
        {"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []},
        "A",
    )
except ValueError as error:
    print("Invalid data:", error)
```

This is **structural validation of input data**, not complexity testing or business-type validation of labels.

### 11.2. Time and Space Analysis

Let `n` be the number of nodes and `e` the number of declared parent–child links:

- BFS visits each node and each link once: `O(n+e)`.
- Reverse scan to compute heights also inspects each node and its children: `O(n+e)`.
- For a **valid tree**, `e=n-1`, so **total time is `O(n)`**.
- Maps `depth`, `parent`, `height`, `degree`, and list `order` use `O(n)` auxiliary space; the queue can hold up to `O(n)` nodes in the worst case.

Computing just **tree height** can be done via DFS using stack space proportional to height `h`, yet this example computes **metrics for all nodes**, so it still needs `O(n)` space to store the results. Do not confuse BFS queue space with the memory of the input tree itself.

## 12. Alternative: Computing Height with Postorder Recursion

If the input is already proven to be a tree and only **one node's height** is needed, a very short recursive function can be written:

```python
def height_edges(node, children):
    # Precondition: finite, acyclic tree,
    # all children present in children.
    if not children[node]:
        return 0

    return 1 + max(
        height_edges(child, children)
        for child in children[node]
    )


print(height_edges("A", children))  # 3
print(height_edges("B", children))  # 2
print(height_edges("H", children))  # 0
```

**Why is this called postorder processing?** To compute a parent's height, **its children must be processed first**, before adding one edge. The algorithm follows:

\[
h_e(v)=1+\max_{c\in children(v)}h_e(c)
\]

for nodes with children. In a valid tree model, traversing an entire `s`-node subtree takes `O(s)` time, with recursive call stack depth at most `O(h+1)` frames under the edge-height convention.

**Python note:** very deep trees can exceed the runtime recursion limit. For degenerate trees of thousands of nodes or untrusted data, consider iterative DFS/BFS with an **explicit stack/queue** and check for cycles before computing.

### 12.1. Non-Recursive Bottom-Up Version

When you need to track progress across children or control recursion depth, you can use a **frame stack** storing `(node, next_child_index)`:

```text
Push frame (root, 0)

While stack is non-empty:
    peek top frame u
    if u still has unvisited children:
        increment u's next child index
        push frame for that child
    else:
        compute height[u] from existing height[child] values
        pop frame u
```

This is iterative postorder, useful when you want to store a single deepest processing path in `O(h)` frames (if each frame stores that node's own progress). On an arbitrary graph, visited state and cycle detection must be added; you cannot apply a tree algorithm unchanged as if every node had only one parent.

## 13. Connections to Other Data Structures

### 13.1. Binary Search Trees (BST)

In an unbalanced BST, searching for a key follows a path from the root downward; the number of comparisons is typically `O(h+1)`, where `h` is height **in edges**.

- Degenerate chain-shaped BST with `n` nodes: `h=n-1`, so search can be `O(n)`.
- Properly balanced BST: `h=O(\log n)`, so search can be `O(\log n)`.

**A tree being "binary" does not automatically mean "balanced"**. What determines cost here is height.

### 13.2. Binary Heaps

Binary heaps are commonly represented with an **array** because the tree shape is a **complete binary tree**: all levels before the last are full, and the last level is filled from left to right.

With `n` elements, the edge height of this shape is `⌊log₂ n⌋` when `n≥1`, i.e. `O(log n)`. By storing in level order in a 0-indexed array:

```text
left_child(i)  = 2*i + 1
right_child(i) = 2*i + 2
parent(i)      = floor((i - 1)/2), when i > 0
```

A node's child count can be `0`, `1`, or `2` depending on position and actual element count; do not count out-of-bounds array slots as nodes.

### 13.3. DFS and BFS Traversals

- **DFS** prioritizes going deep down one branch; when implemented recursively, call depth directly relates to the **height of the branch being traversed**. An explicit stack can avoid call-stack limits.
- **BFS** visits level by level, making it very convenient for computing **depth** and node counts per depth; uses a queue to hold pending nodes.
- Algorithms computing **height** typically process in postorder (children before parent), rather than relying solely on top-down level-by-level visitation.

### 13.4. Directory Trees, Parse Trees, and Tries

In a directory tree rooted at the home/main folder, depth measures edges from the root directory to the current item; a folder's degree is its direct item count; height measures the maximum depth of any descendant item.

In a parse tree, height relates to the number of nested structural layers to process. In a trie, degree describes the number of next-character branches, while a node's height represents the length of the deepest branch from that prefix to a leaf in the stored structure.

**Real-world exceptions exist:** folders with symbolic links, multi-parent hierarchies, or DAG structures are no longer pure trees. To apply tree formulas, clearly identify which links form the **rooted tree** and whether cycles are disallowed.

## 14. Common Mistakes

### Mistake 1 — Using Height in Place of Depth

`depth(v)` measures the path from **root to v**, while `height(v)` measures the longest path from **v to a leaf**. `C` and `B` both have depth 1 yet heights 0 and 2 respectively.

### Mistake 2 — Confusing Edge Count with Node Count

Path `A → B → F → H` has 3 edges and 4 nodes. Specify `height_edges(A)=3` or `height_nodes(A)=4`, never leave the convention unstated.

### Mistake 3 — Giving Leaves Height 1 While the Algorithm Uses Edge Convention

Under the **edge-counting** convention, leaves must have height 0. Setting leaves to height 1 while comparing against edge-based references shifts every non-empty tree result by +1.

### Mistake 4 — Handling Empty Trees and Single-Node Trees Indistinguishably

Under this lesson's edge-counting convention, `height(empty)=-1` and `height(singleton)=0`. If an API chooses 0 for an empty tree's height, document it as an **exception**, and do not deduce leaf height 0 from the empty case.

### Mistake 5 — Confusing Node Degree with Total Descendant Count

`degree(B)=2` because only `E` and `F` are **direct** children, even though `B` also has descendant `H`. Degree does not count grandchildren or further descendants.

### Mistake 6 — Confusing Rooted-Tree Degree with Undirected Vertex Degree

A non-root node has an extra **edge to its parent** in its undirected graph degree. Without specifying scope, `degree(F)=1` or `2` may refer to two different concepts.

### Mistake 7 — Assuming a Tree with at Most Two Children Is Balanced

A chain tree of `n` nodes is still a binary tree in the max-degree-2 sense, yet has height `n-1`. To conclude path operations are `O(log n)`, a sufficiently strong **balancing/shape invariant** is required.

### Mistake 8 — Computing Parent Height Before Child Heights

The formula `height(parent)=1+max(height(child))` depends on child data. You must use postorder, a reverse scan of an order where parents precede children, or another bottom-up evaluation mechanism.

### Mistake 9 — Failing to Detect Cycles or Multi-Parent Nodes

A `children` map can accidentally describe a cyclic graph or a DAG. Then leaf-based tree height computation may fail to terminate or double-count. Validate the structure first.

### Mistake 10 — Measuring Tree Height with the Wrong Root

Changing the root can change the depth and height of a rooted tree. If a problem gives an **undirected** tree graph without specifying a root, explicitly state the vertex chosen to orient it.

### Mistake 11 — Assuming Small Height Means BFS Uses Little RAM

In a star tree, height is only 1 yet the BFS queue can hold nearly all the leaves at once. BFS memory depends on **level widths**, not just height.

## 15. Verifying Correctness with Small Invariants

After computing the metrics, you can verify:

1. For a non-empty tree, `depth(root)=0`.
2. For every edge parent `u` → child `v`, `depth(v)=depth(u)+1`.
3. Leaf nodes have `degree(v)=0` and `height_edges(v)=0`.
4. Internal nodes have `height_edges(v)=1+max(height_edges(child))`.
5. `height_edges(root)=max(depth(v))`.
6. Total degree across the tree equals `n-1`.
7. `0≤degree(v)≤max_degree` for all nodes.
8. `depth(v)+height_edges(v)≤height_edges(root)`.
9. For a non-empty tree, `height_nodes(v)=height_edges(v)+1`.
10. If each node has at most `b≥2` children, node count does not exceed `(b^(h+1)-1)/(b-1)`.

### Verification in Python

The code below assumes `children` and `info` from the earlier implementation:

```python
def check_tree_metrics(children, root, info):
    depth = info["depth"]
    height = info["height_edges"]
    degree = info["degree"]
    n = len(children)

    assert n >= 1
    assert depth[root] == 0
    assert sum(degree.values()) == n - 1
    assert height[root] == max(depth.values())
    assert info["max_degree"] == max(degree.values())

    for u, child_list in children.items():
        assert degree[u] == len(child_list)
        assert depth[u] + height[u] <= height[root]

        if not child_list:
            assert height[u] == 0
        else:
            assert height[u] == 1 + max(height[v] for v in child_list)

        for v in child_list:
            assert depth[v] == depth[u] + 1


check_tree_metrics(children, "A", info)
```

**Note:** `assert` statements verify **results** within an established model, yet do not replace full input validation. Nor should you scan every node after every tree update in a high-performance execution path, since a full check costs `O(n)`.

### 15.1. Edge-Case Suite to Test

| Structure | Root depth | Root height (edges) | Root height (nodes) | Max degree |
| --- | ---: | ---: | ---: | ---: |
| Empty tree | Undefined | By convention: `-1` | By convention: `0` | Undefined or per API convention |
| Single node `A` | 0 | 0 | 1 | 0 |
| Two nodes `A → B` | 0 | 1 | 2 | 1 |
| Chain of `n` nodes | 0 | `n-1` | `n` | 1 if `n>1` |
| Root with `k` leaf children, `k≥1` | 0 | 1 | 2 | `k` |

In the "empty tree" row, there is no **root depth** because no root exists. That is not a computation bug; it is a condition the API must specify.

## 16. Self-Check Exercises

**Exercise 1 — Computing on a Diagram.** For the tree in Section 3, write `depth`, `height_edges`, and `degree` for `A, B, C, D, E, F, G, H`. Which nodes are leaves?

**Exercise 2 — Converting Conventions.** A problem states a tree's deepest path has 6 nodes. What is the height in edges? What is the height in nodes? What level is the root if 0-based vs. 1-based?

**Exercise 3 — Empty Trees.** If an algorithm uses `height(null)=-1` and `height(node)=1+max(height(left),height(right))`, what are the heights of a leaf and a single-node tree? How do results change if `height(null)=0` is used instead?

**Exercise 4 — Degree vs. Descendants.** Node `B` has two children `E`, `F`; `F` also has child `H`. What is `B`'s degree? How many descendants **excluding `B` itself** does `B` have? Must the two numbers be equal?

**Exercise 5 — Checking Total Degree.** A tree has 12 nodes. What is the sum of direct children across all nodes? If your data yields 13 parent–child edges, what errors should you suspect?

**Exercise 6 — Distinguishing Depth and Height.** Must two distinct nodes at the same depth have the same height? Find a counterexample in the tree from Section 3. Must two nodes with the same height have the same depth?

**Exercise 7 — Height and Balance.** Compare a 15-node chain tree with a 15-node perfect binary tree. What are their heights in edges? Do both satisfy "each node has at most two children"?

**Exercise 8 — Bounding Node Count.** A tree has at most 3 children per node and height 2 in edges. What is the maximum number of nodes? What is the minimum number of nodes for the height to be **exactly 2**?

**Exercise 9 — Programming.** Write `tree_height_edges(children, root)` and `tree_height_nodes(children, root)`, reusing `analyze_rooted_tree`. Explain why both need a separate convention for empty trees.

**Exercise 10 — Testing Invalid Data.** Why is `{"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []}` not a tree rooted at `A`, even though it has no cycles? Analyze the error that occurs when computing `D`'s depth.

**Exercise 11 — Binary Tree in an Array.** In a heap holding `n=10` elements at indices `0..9`, what are the child indices for the node at `i=4`? How many **actual** children does it have? What is the tree height in edges?

**Exercise 12 — BFS/DFS Applications.** A star tree has a root and 1,000 leaves. What is its height in edges and maximum degree? Explain why BFS can use significant queue memory despite the very small height.

### Selected Answer Hints

- **Exercise 1:** `A=(0,3,3)`, `B=(1,2,2)`, `C=(1,0,0)`, `D=(1,1,1)`, `E=(2,0,0)`, `F=(2,1,1)`, `G=(2,0,0)`, `H=(3,0,0)`; each tuple in `(depth,height_edges,degree)` order. Leaves: `C, E, G, H`.
- **Exercise 2:** height in edges `5`, in nodes `6`; root level `0` or `1`.
- **Exercise 3:** if `height(null)=-1`, a leaf has height `0`; if `height(null)=0` with the same binary formula, a leaf has height `1`.
- **Exercise 4:** degree `B=2`, descendant count of `B` is `3` (E, F, H); they do not have to be equal.
- **Exercise 5:** total children `=11`; 13 edges could indicate duplicate links, a node with multiple parents, cycles, or data not describing a valid rooted tree.
- **Exercise 7:** chain tree height `14` edges; 15-node perfect tree height `3` edges. Both have maximum degree at most 2.
- **Exercise 8:** maximum `1+3+9=13` nodes; minimum `3` nodes along a root–child–grandchild path.
- **Exercise 10:** `D` has two direct parents `B` and `C`; the path from root to `D` is no longer unique, violating the tree structure.
- **Exercise 11:** candidate child indices `9` and `10`, but `10≥n` so there is only one actual child at slot `9`; heap height is `⌊log₂10⌋=3` edges.
- **Exercise 12:** height `1`, max degree `1,000`; the BFS queue can hold nearly 1,000 leaves after expanding the root.

## 17. Key Takeaways

In a rooted tree, **depth** `depth(v)` is the number of edges from the **root to `v`**; **height** `height(v)` is the length of the longest path from **`v` to a leaf**; **degree** `degree(v)` is the number of **direct children**. Under the **edge-counting** convention, the root has depth `0`, leaves have height `0`, and empty trees typically have height `-1`; under the **node-counting** convention, leaves have height `1` and empty trees typically have height `0`. For non-empty trees, node-based height equals edge-based height plus `1`, and edge-based tree height equals the **maximum depth**. The difference between **maximum degree** and a **balancing invariant** determines whether height can be linear or logarithmically bounded; therefore, always state conventions explicitly before computing or analyzing complexity.
