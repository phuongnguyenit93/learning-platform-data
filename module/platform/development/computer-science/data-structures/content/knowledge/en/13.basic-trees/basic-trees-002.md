# Root, Parent, Child, Siblings, Leaf, and Internal Node

## 1. Why Is Understanding Exact Tree Node Relationships Important?

A directory management system displays a root folder, subfolders, and the files inside each folder. An enterprise management application represents departments, teams, and employees hierarchically. In a parser, a large expression can contain many subexpressions. These structures share a common idea: **an upper-level object links to lower-level objects**, and we often want to process an entire branch starting from a single object.

A **tree** is the data structure suited for modeling such hierarchical relationships. However, to write correct algorithms, we must first distinguish the roles of **root**, **parent**, **child**, **siblings**, **leaf**, and **internal node**.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, while learning invariants, operations, and time/space complexity to choose the right structure for a problem. This lesson in the **Basic Trees** chapter serves as the foundation for understanding binary trees, search trees, heaps, syntax trees, and tree traversal algorithms.

After this lesson, you will be able to:

1. Correctly identify **root, parent, child, sibling, leaf, and internal node** on a tree diagram.
2. State the **invariants** of a rooted tree: the root has no parent, every non-root node has exactly one parent, and there are no cycles.
3. Distinguish **siblings** from **ancestors/descendants**, **leaves** from **internal nodes**, and **trees** from **cyclic graphs**.
4. Explain **node degree, depth, height, and level**, along with edge-counting vs. node-counting conventions.
5. Build a simple tree in Python, query relationships, and traverse with DFS/BFS.
6. Analyze time and space complexity of operations in terms of **n**, **h**, and **w**.
7. Choose a tree representation suited to parent lookup, child listing, or full-tree traversal requirements.

## 2. A Running Tree Diagram Used Throughout the Lesson

Consider a tree with eight nodes, labeled A through H:

~~~text
                       A
                    /  |  \
                   B   C   D
                  / \      |
                 E   F     G
                     |
                     H
~~~

In this diagram, the connecting lines represent **edges** between a node and its child nodes. We choose A as the root and interpret the hierarchy **from top to bottom**.

| Node | Direct Parent | Direct Children | Role |
| --- | --- | --- | --- |
| A | None | B, C, D | Root, internal node |
| B | A | E, F | Internal node |
| C | A | None | Leaf |
| D | A | G | Internal node |
| E | B | None | Leaf |
| F | B | H | Internal node |
| G | D | None | Leaf |
| H | F | None | Leaf |

True statements:

- A is the **root**.
- A is the **parent** of B, C, D; B, C, D are the **children** of A.
- B, C, D are **siblings** of one another because they share parent A.
- E and F are **siblings** because they share parent B.
- C, E, G, H are **leaves** because they have no children.
- A, B, D, F are **internal nodes** because each has at least one child.
- F is the parent of H; B is the hierarchical **grandparent** of H, not its direct parent.
- G has only parent D and no other siblings; **having no siblings** does not mean being a leaf, even though G happens to be a leaf in this example.

**Convention:** The terms parent/child in this lesson refer only to **direct relationships across a single edge**. When referring to relationships across multiple edges, we use **ancestor** and **descendant**.

## 3. Rooted Trees: Definition and Invariants

In graph theory, an **undirected tree** is a **connected, acyclic** graph. By picking any node as the root, we orient parent–child relationships along **paths from the root**. In the **rooted tree** data structure, it is this orientation that lets us tell which node is the parent and which is the child.

For a tree with n nodes and n greater than 0:

1. There is **exactly one root**.
2. The root **has no parent**.
3. Every **non-root node has exactly one parent**.
4. There are no cycles when following valid parent–child links.
5. Every node is reachable from the root by descending through children.
6. Every node has **exactly one simple path** from the root to it.
7. The tree has **exactly n − 1 edges**.

A tree may be allowed to have **no nodes at all**, called an *empty tree*, depending on the definition and API. Under that convention, an empty tree has no root, leaves, or internal nodes. You should not claim "every tree has exactly one root" without accounting for the empty tree case if the API accepts it.

### 3.1. Why Does a Non-Root Node Have Only One Parent?

If a node X had two distinct parents P and Q in the same rooted tree, there would ordinarily be two paths from the root to X: one through P, and one through Q. That breaks the tree's **unique path** property.

~~~text
Not a valid rooted tree:

        A
       / \
      B   C
       \ /
        X

X has two parents, B and C.
~~~

This figure can be a **directed acyclic graph (DAG)** if the edges are directed downward. DAGs are very useful for dependency relationships, but this is **not a rooted tree** under the invariant that every non-root node has exactly one parent.

### 3.2. Why Are Cycles Forbidden?

~~~text
Invalid:
A -> B -> C
     ^    |
     |____|

B -> C -> B forms a cycle.
~~~

If a recursive traversal keeps descending into children, the algorithm can loop over B, C, and back to B forever. In a valid tree, **descending through children always progresses along a finite branch** and terminates at leaf nodes. If data can contain arbitrary links or comes from an untrusted source, validate the structure and consider using a visited set to detect revisiting a node.

### 3.3. Edges, Nodes, and Total Child Count

With n nodes in a non-empty tree, there are exactly n − 1 non-root nodes. Each non-root node has **exactly one edge connecting from its parent**, so:

\[
|E|=n-1.
\]

On the other hand, each edge is counted **once** in the children list of exactly one parent:

\[
\sum_{v\in V} \operatorname{childCount}(v)=n-1.
\]

For tree A–H, the child counts of each node are:

~~~text
A:3, B:2, C:0, D:1, E:0, F:1, G:0, H:0
Total = 3+2+0+1+0+1+0+0 = 7 = 8-1.
~~~

This is a **useful invariant check** once the data has been constructed. However, simply counting n − 1 edges is **not enough** to confirm the structure is a tree: you must still verify connectivity and acyclicity.

## 4. Root: The Unique Starting Point

The **root** is the node chosen as the starting point of the hierarchy. It:

- **Has no parent**.
- May have **0, 1, or more children** depending on tree type and node count.
- Has **depth 0** under the standard convention.
- Can be a **leaf** if the tree has only one node.

In diagram A–H, **A is the root**. If you change the root selection on the same undirected tree graph, parent/child relationships can change, even though the vertex and edge sets do not.

### 4.1. Single-Node Tree

~~~text
    R
~~~

Node R is simultaneously the **root** and a **leaf**:

- R has no parent.
- R has no children.
- R has child-count degree 0.
- R has depth 0, and height 0 when counting edges.

R is **not an internal node** under the definition that an internal node has at least one child.

### 4.2. Empty Tree

~~~text
(no nodes)
root = None
~~~

For an empty tree, inspecting the root or getting the first node must return an empty state, a sentinel value, or an error according to the API. Do not confuse an empty tree with a one-node tree whose value is None: **node value** and **node existence** are two different concepts.

## 5. Parent and Child Nodes

If a hierarchical edge connects P and X, and P is one level closer to the root than X, then **P is the direct parent of X**, and **X is a direct child of P**.

For the sample tree:

~~~text
parent(B) = A
parent(C) = A
parent(D) = A
parent(E) = B
parent(F) = B
parent(G) = D
parent(H) = F
parent(A) = None
~~~

Common points of confusion:

- B is the parent of E and F, **not the direct parent of H**.
- A is an ancestor of H, but **not the direct parent of H**.
- C has no children, yet **still has a parent**, A.
- D has exactly one child, G: D is still an **internal node**, even though its child count is only 1.

### 5.1. A Node Can Be Both a Child and a Parent

B is a **child of A** and simultaneously the **parent of E and F**. The two roles do not conflict: parent/child describes a relationship **relative to another node**, not a mutually exclusive fixed label.

### 5.2. Child Count and Node Degree

In a rooted tree, **node degree** (*degree of a node*) is commonly used to mean **the number of direct children**. Under this convention:

\[
\operatorname{degree}(v)=|\operatorname{children}(v)|.
\]

In the sample tree:

- degree(A) = 3.
- degree(B) = 2.
- degree(D) = degree(F) = 1.
- degree(C) = degree(E) = degree(G) = degree(H) = 0.

**Terminology note:** In an **undirected** graph, a vertex's degree is the number of incident edges, including the edge to its parent. Thus node B of a rooted tree can have **2 children**, while its **undirected graph degree is 3** (edges to A, E, and F). When reading a problem, determine whether it uses **child count** or **incident edge count**.

## 6. Siblings: Nodes Sharing the Same Parent

Two distinct nodes X and Y are **siblings** if:

\[
X\ne Y,\qquad parent(X)=parent(Y)\ne None.
\]

In the sample tree:

~~~text
Siblings of B: {C, D}
Siblings of C: {B, D}
Siblings of D: {B, C}
Siblings of E: {F}
Siblings of F: {E}
Siblings of G: {}
Siblings of H: {}
Siblings of A: {}
~~~

The condition **X ≠ Y** is necessary: a node is not called a **sibling of itself** just because it shares the same parent with itself.

### 6.1. Sharing a Grandparent Is Not Enough to Be Siblings

E is a child of B; C is a child of A. E and C do not share a parent, so they are **not siblings**. E and G are also not siblings, even though B and D are siblings and both branches belong to root A.

### 6.2. Does the Root Have Siblings?

In a proper rooted tree, there is only **one root**. The root has no parent, so it has no siblings under the definition of **sharing a parent within that tree**. If a diagram has multiple roots at the top level, we are looking at a **forest** or a hypothetical structure with a virtual root, not a single-rooted tree.

### 6.3. Number of Siblings of a Node

For a non-root node v:

\[
\operatorname{siblingCount}(v)
=\operatorname{childCount}(parent(v))-1.
\]

If a parent has 4 children, each child has **3 other siblings**. If a parent has only one child, that node has **0 siblings**. A leaf may have many siblings or none; the two concepts are independent.

## 7. Leaf and Internal Node

Under the standard definition for rooted trees:

- **Leaf (terminal node):** a node with **no children**.
- **Internal (non-leaf) node:** a node with **at least one child**.

In tree A–H:

~~~text
Leaves:         C, E, G, H
Internal nodes: A, B, D, F
~~~

These two groups are **disjoint** and together partition the entire node set:

\[
V=L\cup I,\quad L\cap I=\varnothing,
\quad |L|+|I|=n.
\]

In the sample tree, there are 4 leaves and 4 internal nodes, totaling 8 nodes.

### 7.1. Common Misconceptions

**Misconception 1 — Only nodes on the bottom row are leaves.** False: C is at depth 1 yet is a leaf, whereas H is at depth 3. A leaf is defined by **having no children**, not by being at the maximum depth of the entire tree.

**Misconception 2 — A root is never a leaf.** False: in a one-node tree, the root is also a leaf.

**Misconception 3 — A node with one child is a leaf because it only has one branch.** False: D and F are both internal nodes even though each has only one child.

**Misconception 4 — A node with no siblings is a leaf.** False: a node can be an only child of its parent and still have many children of its own.

### 7.2. Relationship Between Leaf Count and Internal Node Count

For an arbitrary tree, there is no formula **leaf count = internal node count**. For example, a chain tree A→B→C→D has **1 leaf** and **3 internal nodes**. A star tree with root A and 10 children that are all leaves has **10 leaves** and **1 internal node**.

However, the general edge-sum formula still holds:

\[
\sum_{v\in I}\operatorname{childCount}(v)=n-1,
\]

because leaves contribute 0 children.

## 8. Ancestors, Descendants, and Subtrees

Parent/child relationships are **direct relationships**. Moving across multiple edges, we have:

- **Ancestors** of node X: nodes on the path from the root up to **before X**.
- **Descendants** of node X: nodes below X, reachable by a downward path from X.
- **Subtree rooted at X:** X itself **and all descendants** of X.

~~~text
                       A
                    /  |  \
                   B   C   D
                  / \      |
                 E   F     G
                     |
                     H

Subtree rooted at B:
                   B
                  / \
                 E   F
                     |
                     H
~~~

For H:

- **Direct parent:** F.
- **Ancestors from nearest to farthest:** F, B, A.
- **Siblings:** none, because F has only one child H.
- **Descendants:** none, so H is a leaf.

For B:

- **Parent:** A.
- **Descendants:** E, F, H.
- **Subtree rooted at B:** B, E, F, H.

### 8.1. Strict Ancestors vs. Ancestor-or-Self

Some sources define "ancestor" to **exclude the node itself**, while some contexts use "ancestor-or-self" to include it. This lesson adopts the convention that **strict ancestors/descendants exclude the node itself**; when we want to include the node, we say **ancestor-or-self** and **descendant-or-self**.

That rule lets us state:

\[
\operatorname{subtree}(X)=\{X\}\cup\operatorname{descendants}(X).
\]

### 8.2. A Node Is the Root of Its Own Subtree

B is not the root of the **whole tree A–H**, but it is the **root of subtree B**. The role of "root" must therefore always be tied to the **tree under consideration**.

When detaching a subtree to process independently, the subtree root's parent link might still point into the original tree or be cleared depending on the API. If upward links remain intact, you must distinguish the **boundary of the subtree being traversed** so you do not accidentally walk outside it.

## 9. Depth, Level, and Height: Do Not Confuse Definitions

These three terms describe node position or tree shape, yet they are **not synonymous**.

### 9.1. Depth

The **depth of a node X** is the number of **edges** from the whole tree's root to X:

\[
\operatorname{depth}(root)=0,
\]

\[
\operatorname{depth}(child)
=\operatorname{depth}(parent)+1.
\]

For the sample tree:

| Depth | Nodes at that depth |
| ---: | --- |
| 0 | A |
| 1 | B, C, D |
| 2 | E, F, G |
| 3 | H |

The path from A to H is A–B–F–H, which has **3 edges**, so depth(H) = 3.

### 9.2. Level

There are **two common conventions**:

1. 0-based level numbering: level(X) = depth(X).
2. 1-based level numbering: level(X) = depth(X) + 1.

When reading a problem or interface, identify the convention. A problem placing the root at **level 1** puts H at level 4, whereas placing the root at **level 0** puts H at level 3. **The actual edge count does not change.**

### 9.3. Height

Under the **edge-counting** convention in this lesson:

- A leaf has **height 0**.
- The height of node X is the number of edges on the **longest downward path from X to a leaf**.
- The height of the whole tree is the height of the root.

Written recursively:

\[
height(X)=
\begin{cases}
0 & \text{if X is a leaf},\\
1+\max_{Y\in children(X)}height(Y)&\text{if X has children}.
\end{cases}
\]

In the sample tree:

| Node | Height in edges |
| --- | ---: |
| C, E, G, H | 0 |
| D, F | 1 |
| B | 2 |
| A | 3 |

Thus **depth(H) = 3 while height(H) = 0**. Depth asks "how far down from the root is this node?", whereas height asks "how far down from this node is its deepest leaf?".

### 9.4. Height Measured in Nodes

Another convention counts the **number of nodes on the longest path**: leaves have height 1, and tree A–H has height 4. If a problem counts edges while the code counts nodes, results will typically differ by **1**.

For an **empty tree**, height can be defined by convention as −1 when counting edges, or 0 when counting nodes. This lesson uses **−1 for an empty tree** in practical functions so the formula stays consistent with leaves of height 0. This is an **implementation convention**, not the sole definition across all textbooks.

### 9.5. Depth, Height, and Algorithm Cost

Let **h** denote the tree height in edges. A recursive DFS call from root to leaf passes through at most **h+1 existing nodes**. Thus with O(1) extra state per frame, call stack space is **O(h+1)**, often written O(h) for non-tiny trees.

A **chain-like skewed tree** has h = n−1; a balanced tree with a constant bound on children per node can have height around log n, if the structure is sufficiently balanced. However, **an arbitrary tree is not automatically balanced**; simply having many nodes does not imply h = O(log n).

## 10. General Trees, Binary Trees, and Ordered Trees

### 10.1. General Rooted Tree

In a **general tree**, each node can have **0, 1, 2, or more children**. The sample tree A–H is a general tree because A has **3 children**.

### 10.2. Binary Tree

In a **binary tree**, a node has at most **two distinctly labeled child slots**: **left** and **right**. It is not merely "at most 2 children"—those two positions carry separate meaning.

~~~text
           R
          / \
         L   T
              \
               Z
~~~

For R, L is the **left child** and T is the **right child**; for T, the **left child is empty** and Z is the **right child**. Swapping left and right is normally treated as **two different binary trees** under the ordered definition.

A binary tree also has a root, parents, children, siblings, leaves, and internal nodes just like a general tree. However, the child-count degree of each node cannot exceed 2.

### 10.3. Ordered vs. Unordered Trees

In an **ordered tree**, the order of children under the same parent is meaningful data. For instance, A has children in order **B, C, D**. Swapping C and D changes the ordered representation.

In an **unordered tree**, the child set **{B, C, D}** is treated as having no intrinsic order. Traversing in a concrete implementation may still yield an order due to storage layout, yet that order is **not a semantic invariant** if the specification states the tree is unordered.

Examples:

- Syntax trees usually must distinguish **left/right operands**.
- A directory listing might not enforce child order, or might sort by name at the display layer.
- A menu structure may care about the exact order of submenu items.

### 10.4. A Special Property of Full Binary Trees

If a **non-empty** binary tree has the property that **every internal node has exactly two children** (*full/proper binary tree*), let I be the number of internal nodes and L be the number of leaves. Counting edges in two ways:

\[
|E|=2I
\]

because each internal node has 2 edges to children; on the other hand:

\[
|E|=I+L-1.
\]

Therefore:

\[
\boxed{L=I+1.}
\]

**Do not apply** this formula to an arbitrary binary tree that may contain internal nodes with only one child. Also do not confuse *full* (every internal node has 2 children) with *complete* (filled level by level from left to right) or *perfect* (all leaves at the same depth and all internal nodes have 2 children).

## 11. Three Ways to Represent Parent–Child Relationships

For a program to manipulate a tree, we must choose how to store links. This choice directly affects the cost of finding parents, listing children, and adding/removing subtrees.

### 11.1. Each Node Stores a List of Children

~~~text
Node:
    value
    children = [child1, child2, ...]
~~~

Pros:

- Descending through children is natural.
- Easy to implement recursive DFS.
- Each parent→child edge is stored in the list of exactly one parent node.

Cons: without storing **parent**, finding a node's parent from the root may require **an O(n) full-tree traversal**. If "walking up" is needed frequently, store a parent link as well.

### 11.2. Each Node Stores Both Parent and Children

~~~text
Node:
    value
    parent
    children = [child1, child2, ...]
~~~

Pros:

- Moving from a node to its parent in O(1) once you have the node.
- Finding siblings by inspecting the parent's children list.
- Easy to retrieve the path from a node back to the root.

Cons: **bidirectional links must be kept in sync**. Adding a child to the list while forgetting to set parent, or setting a new parent without removing the child from the old parent, breaks tree invariants.

### 11.3. Parent Array

When each node has consecutive integer IDs from 0 to n−1, you can store an array:

\[
parent[i]=\text{index of parent of node }i
\]

and use **−1** for the root as an illustrative convention.

Mapping tree A–H as A=0, B=1, ..., H=7:

~~~text
ID:       0  1  2  3  4  5  6  7
Name:     A  B  C  D  E  F  G  H
parent:  -1  0  0  0  1  1  3  5
~~~

Characteristics of a parent array:

- Look up parent of ID i in **O(1)**.
- Walk from a node to the root in O(depth(i)).
- Finding **all children of i** by scanning the parent array alone takes O(n).
- Building children lists for all nodes takes O(n) time and O(n) auxiliary space.
- Must validate a single root, valid parent IDs, no cycles, and reachability of all nodes from the root.

A parent array is very useful when the structure mainly needs **ancestor path** queries and node names/IDs are already normalized.

### 11.4. First-Child / Next-Sibling Representation

Another representation of general trees stores **first_child** and **next_sibling** at each node. For example, with A having three children B, C, D:

~~~text
A.first_child -> B
B.next_sibling -> C
C.next_sibling -> D
D.next_sibling -> None
~~~

This is the **first-child/next-sibling** technique, keeping a fixed number of link fields per node while still representing an arbitrary number of children. However, accessing the k-th child may require following k sibling links. It often appears when simulating a general tree with binary-tree-like links.

**Important:** next_sibling describes two nodes with the **same parent** in the general tree; do not automatically interpret it as a binary tree's right-child relationship with the same semantics unless a transformation is specified.

## 12. Python: Representing Nodes with Parent and Children List

To implement the sample tree, use a Node object holding **label**, **parent**, and a **children** list. When attaching a child, verify that the child node does not already belong to another parent and does not create a cycle.

~~~python
from dataclasses import dataclass, field


@dataclass(eq=False)
class TreeNode:
    label: str
    children: list["TreeNode"] = field(default_factory=list)
    parent: "TreeNode | None" = field(default=None, repr=False)

    def add_child(self, child: "TreeNode") -> None:
        if not isinstance(child, TreeNode):
            raise TypeError("child must be a TreeNode")
        if child.parent is not None:
            raise ValueError("node already has a parent")

        # Cannot attach an ancestor as a child of its own descendant.
        cursor = self
        while cursor is not None:
            if cursor is child:
                raise ValueError("operation would create a cycle")
            cursor = cursor.parent

        self.children.append(child)
        child.parent = self


# Build tree A-H as in the diagram in Section 2.
nodes = {label: TreeNode(label) for label in "ABCDEFGH"}
A, B, C, D, E, F, G, H = (
    nodes[label] for label in "ABCDEFGH"
)

A.add_child(B)
A.add_child(C)
A.add_child(D)
B.add_child(E)
B.add_child(F)
D.add_child(G)
F.add_child(H)

root = A
assert root.parent is None
assert [child.label for child in A.children] == ["B", "C", "D"]
assert E.parent is B
assert H.parent is F
assert C.children == []
~~~

### 12.1. Why Use eq=False?

In this example, two TreeNode objects with the same **label** can still be **two different nodes**. We want **object identity** when checking whether a node lies on an ancestor path or recording visited nodes. The dataclass option **eq=False** leaves equality as identity rather than generating recursive field comparisons.

This has benefits:

- Two nodes with the same label are not automatically treated as one node.
- No deep traversal of children lists is needed to compare two objects.
- Nodes can be used as identity-based set elements in invariant checks.

**Labels are display data**, not necessarily unique identifiers. If a problem requires lookup by ID, maintain a stable ID and an ID → node map; in that case, define key rules and hash consistency clearly as covered in the hash table section of the module.

### 12.2. Invariants Protected by add_child

Before the operation, the child node must **have no parent**. The method walks from self up to the root; if it encounters child itself, then child is currently an ancestor of self or is self. Attaching child under self then would create a **cycle**.

For example:

~~~python
try:
    H.add_child(A)      # A is an ancestor of H.
except ValueError:
    pass
else:
    raise AssertionError("must not create a cycle")

try:
    D.add_child(E)      # E already has parent B.
except ValueError:
    pass
else:
    raise AssertionError("must not assign two parents")
~~~

If child is the **root of an independent tree**, with no parent, it can be attached to self as **an entire subtree** as long as no cycle is formed. Production applications also need to handle ownership, multithreading, exceptions, and subtree moves.

### 12.3. Limitations of the Demo Implementation

**children and parent are externally mutable attributes.** A programmer can still write **node.children.append(x)** directly while forgetting to assign **x.parent**, breaking invariants. The class above is suited for **learning the mechanism**, not as a container encapsulated safely against arbitrary mutations.

A real-world library typically:

1. Hides direct mutation of links.
2. Exposes only validated **add, detach, move, remove_subtree** APIs.
3. Defines node ownership and post-detachment state.
4. Protects multi-link updates against concurrency or partial failures.

## 13. Implementing Queries for Root, Parent, Child, Siblings, and Leaf

Given a node reference, simple functions can be defined:

~~~python
def is_root(node: TreeNode) -> bool:
    return node.parent is None


def is_leaf(node: TreeNode) -> bool:
    return len(node.children) == 0


def is_internal(node: TreeNode) -> bool:
    return len(node.children) > 0


def child_count(node: TreeNode) -> int:
    return len(node.children)


def siblings(node: TreeNode) -> list[TreeNode]:
    if node.parent is None:
        return []
    return [
        candidate for candidate in node.parent.children
        if candidate is not node
    ]


assert is_root(A)
assert not is_root(B)
assert is_leaf(C) and is_leaf(E) and is_leaf(G) and is_leaf(H)
assert is_internal(A) and is_internal(B)
assert is_internal(D) and is_internal(F)
assert child_count(A) == 3
assert [x.label for x in siblings(B)] == ["C", "D"]
assert [x.label for x in siblings(E)] == ["F"]
assert siblings(G) == []
assert siblings(A) == []
~~~

### 13.1. Time Complexity of Local Queries

If each node stores parent and children as a list with O(1) length lookup:

- **is_root:** O(1), checking only parent.
- **is_leaf/is_internal:** O(1), since child count is available from the list.
- **child_count:** O(1).
- **Get parent:** O(1).
- **Get all children:** takes O(d) to emit all d children, even though accessing the list reference is O(1).
- **List siblings:** O(d) where d is the parent's child count, because all d items must be scanned to exclude the queried node itself.

Do not say "find all siblings in O(1)" simply because parent exists. **Locating the list** is different from **outputting every element in the list**.

### 13.2. Cost with Only a Parent Array

With parent[i] and no stored children list, getting parent is still O(1), yet finding siblings of i may require **scanning n elements** to pick every j with parent[j] = parent[i]. That is why representation affects query complexity even though the mathematical tree is the same.

## 14. Ancestors, Depth, and Height in Python

### 14.1. Walking Up from a Node to the Root

~~~python
def ancestor_chain(node: TreeNode) -> list[TreeNode]:
    """Ancestors from nearest to farthest, excluding node."""
    chain = []
    current = node.parent
    while current is not None:
        chain.append(current)
        current = current.parent
    return chain


def depth(node: TreeNode) -> int:
    return len(ancestor_chain(node))


def is_strict_ancestor(candidate: TreeNode,
                       node: TreeNode) -> bool:
    current = node.parent
    while current is not None:
        if current is candidate:
            return True
        current = current.parent
    return False


assert [x.label for x in ancestor_chain(H)] == ["F", "B", "A"]
assert depth(A) == 0
assert depth(H) == 3
assert is_strict_ancestor(B, H)
assert is_strict_ancestor(A, G)
assert not is_strict_ancestor(H, H)
assert not is_strict_ancestor(C, H)
~~~

If the node's depth is d, traversing d parent links costs **O(d)**. On a chain-like tree, d can reach n−1.

**Caution:** These functions assume the structure has no parent cycles. If data is corrupted and a parent loop appears, the loop may never terminate. The tree structure must preserve invariants or be validated before querying untrusted data.

### 14.2. Computing Height Bottom-Up

~~~python
def height(node: "TreeNode | None") -> int:
    """Height in edges; empty tree has height -1."""
    if node is None:
        return -1
    if not node.children:
        return 0
    return 1 + max(height(child) for child in node.children)


assert height(H) == 0
assert height(F) == 1
assert height(B) == 2
assert height(A) == 3
assert height(None) == -1
~~~

To compute the entire tree's height **from scratch**, the function must inspect every node below the root, taking **O(n) time**. With O(1) state per frame beyond the child iterator, the call stack is as deep as the longest path, sizing **O(h+1)**.

**Distinction:** If a **cached_height** field is properly maintained after each update, reading height can be O(1), but inserting/deleting subtrees may require **updating the cache along the ancestor path**. Never count the fast read benefit while ignoring invariant maintenance cost.

### 14.3. Number of Nodes in a Subtree

~~~python
def subtree_size(node: "TreeNode | None") -> int:
    if node is None:
        return 0
    return 1 + sum(subtree_size(child) for child in node.children)


assert subtree_size(A) == 8
assert subtree_size(B) == 4   # B, E, F, H.
assert subtree_size(D) == 2   # D, G.
assert subtree_size(H) == 1
~~~

The number of nodes in subtree B is 4, because the subtree **includes B itself**. This computation visits every node in the subtree, taking **O(k) time** for a k-node subtree; for the full tree it is O(n).

## 15. Validating Invariants After Building a Tree

A validation function can traverse from root, ensuring:

1. Root has no parent.
2. Every parent→child edge has child.parent pointing back to the right parent.
3. No node is visited twice along children paths.
4. Total edges to children equals reachable node count minus 1.

~~~python
def validate_rooted_tree(root: "TreeNode | None") -> int:
    """Return reachable node count; raise if internal links are invalid."""
    if root is None:
        return 0
    if root.parent is not None:
        raise ValueError("root has a parent")

    seen = set()             # Nodes use identity equality/hash.
    pending = [root]
    edge_count = 0

    while pending:
        node = pending.pop()
        if node in seen:
            raise ValueError("cycle or reused node")
        seen.add(node)

        for child in node.children:
            if not isinstance(child, TreeNode):
                raise ValueError("child is not a TreeNode")
            if child.parent is not node:
                raise ValueError("parent/children link mismatch")
            edge_count += 1
            pending.append(child)

    if edge_count != len(seen) - 1:
        raise ValueError("inconsistent edge count")
    return len(seen)


assert validate_rooted_tree(root) == 8
assert validate_rooted_tree(None) == 0
~~~

**Validation limitation:** The function only sees nodes **reachable from root**. If a program stores a 10-node directory where 2 nodes are **disconnected from root**, the function returns 8 without knowing 2 extra nodes exist outside. To guarantee a given ID set forms a single tree, compare the reachable count against the **expected node set** and validate the full input list.

For n valid nodes, validation inspects each node/edge a constant number of times, taking **O(n) time** and **O(n) auxiliary space** for seen and the stack in the worst case. Some applications rely on design invariants to skip full validation on every operation, running this check only in tests or during data ingestion.

## 16. Traversing Trees: Different Orders, Unchanged Relationships

Once root/parent/children are understood, we can list tree nodes in various orders.

- **DFS (Depth-First Search):** dives deep down one branch before backtracking to another.
- **BFS (Breadth-First Search):** moves level by level, from closest to farthest from the root.
- **Preorder:** processes the current node **before** its subtrees.
- **Postorder:** processes the current node **after** its subtrees.

These methods do not alter roots, parents, children, siblings, or leaves; they only dictate the **visitation order**. For **ordered** trees, child list order affects traversal output.

### 16.1. Recursive Preorder DFS

~~~python
def preorder(node: "TreeNode | None") -> list[str]:
    if node is None:
        return []

    result = [node.label]
    for child in node.children:
        result.extend(preorder(child))
    return result


assert preorder(A) == ["A", "B", "E", "F", "H", "C", "D", "G"]
~~~

**Explanation:** Starts at A, enters subtree B, visits E, F, and H, then returns to process C, and finally D and G. For an ordered tree, children are visited in exact order **B, C, D** and **E, F**.

**Complexity note on the list-returning version:** It calls **result.extend** repeatedly; merging lists can copy previously built labels, and actual cost may exceed O(n) if intermediate lists are continually created. For clear O(n) complexity, process each node directly or append into **a single shared output list**.

### 16.2. Preorder DFS with a Shared Output List

~~~python
def preorder_linear(root: "TreeNode | None") -> list[str]:
    order = []

    def visit(node):
        if node is None:
            return
        order.append(node.label)
        for child in node.children:
            visit(child)

    visit(root)
    return order


assert preorder_linear(A) == ["A", "B", "E", "F", "H", "C", "D", "G"]
~~~

Assuming O(1) per-node processing, the function visits exactly n nodes and n−1 edges in **O(n) time**. Auxiliary space is **O(h+1) call stack**, plus **O(n)** for the output list of n labels. Printing or processing in place avoids holding the full output, though printing carries its own I/O cost.

### 16.3. Postorder DFS: Children First, Parent Last

~~~python
def postorder_linear(root: "TreeNode | None") -> list[str]:
    order = []

    def visit(node):
        if node is None:
            return
        for child in node.children:
            visit(child)
        order.append(node.label)

    visit(root)
    return order


assert postorder_linear(A) == ["E", "H", "F", "B", "C", "G", "D", "A"]
~~~

**Postorder** is especially useful when a parent needs processed results from all its children, such as:

- Computing subtree size or height.
- Deleting a directory after processing all its files and subdirectories.
- Evaluating an expression from child operands.

### 16.4. Level-Order BFS with a Queue

~~~python
from collections import deque


def level_order(root: "TreeNode | None") -> list[str]:
    if root is None:
        return []

    order = []
    pending = deque([root])

    while pending:
        current = pending.popleft()
        order.append(current.label)
        pending.extend(current.children)

    return order


assert level_order(A) == ["A", "B", "C", "D", "E", "F", "G", "H"]
~~~

BFS uses a **FIFO queue**, unlike recursive DFS using the **call stack** or iterative DFS using a **LIFO stack**. Node H is visited after E, F, G because H is at depth 3 while those three are at depth 2.

If w is the **maximum number of nodes at any level**, BFS queue space is O(w) in a finite tree model: at any point the queue mainly holds the remainder of the current level and the start of the next level. Keeping the full output list still requires O(n).

### 16.5. Non-Recursive DFS

If a tree is very deep, a recursive version may hit the call stack limit. We can use an **explicit stack**:

~~~python
def preorder_iterative(root: "TreeNode | None") -> list[str]:
    if root is None:
        return []

    stack = [root]
    order = []
    while stack:
        node = stack.pop()
        order.append(node.label)
        # Push in reverse order so the first child is popped first.
        stack.extend(reversed(node.children))
    return order


assert preorder_iterative(A) == preorder_linear(A)
~~~

**Subtlety:** This explicit-stack version can store **many unprocessed children simultaneously**. On a star tree with a root and n−1 children, the stack after expanding the root can hold O(n) nodes; you cannot blindly claim its space is always O(h). If you want to faithfully mirror DFS frames holding only a node and **its next child position**, use a stack of **(node, iterator)** pairs for O(h+1) frame space with constant cost per iterator.

### 16.6. Tree Traversal Complexity

With n nodes, height h, and maximum width w:

| Algorithm | Time | Auxiliary space excluding output | Order on tree A–H |
| --- | --- | --- | --- |
| Recursive preorder DFS, single output list | O(n) | O(h+1) frames | A B E F H C D G |
| Recursive postorder DFS, single output list | O(n) | O(h+1) frames | E H F B C G D A |
| BFS with deque | O(n) | O(w) queue | A B C D E F G H |
| Stack preorder DFS, pushing all children | O(n) | O(n) worst case | A B E F H C D G |

**Assumption:** Each node appears exactly once in the tree, and inspecting a child link takes O(1). If the data is a **cyclic graph or shares nodes**, a visited mechanism is needed and you cannot reuse the "every node has a single path from the root" argument directly.

## 17. Quantitative Questions on Nodes and Relationships

### 17.1. Counting Leaves and Internal Nodes

~~~python
def count_node_roles(root: "TreeNode | None"):
    if root is None:
        return {"nodes": 0, "leaves": 0, "internal": 0}

    total = 0
    leaves = 0
    internal = 0
    pending = [root]

    while pending:
        node = pending.pop()
        total += 1
        if not node.children:
            leaves += 1
        else:
            internal += 1
        pending.extend(node.children)

    return {"nodes": total, "leaves": leaves,
            "internal": internal}


assert count_node_roles(A) == {
    "nodes": 8, "leaves": 4, "internal": 4
}
~~~

For a valid tree, **nodes = leaves + internal** by definition of the two sets. Every non-empty tree has at least **one leaf**: pick a deepest node; it cannot have children, otherwise that child would be deeper, contradicting the choice.

### 17.2. Counting Edges

For a non-empty tree:

\[
E=n-1.
\]

For example, if a tree has 101 nodes, it must have 100 edges. If input data has 101 nodes but only 98 edges, it cannot be **a single connected tree**, though it could be a **forest** of multiple trees.

### 17.3. Chain Trees vs. Star Trees

**Chain tree**

~~~text
R
|
A
|
B
|
C
~~~

It has n = 4, h = 3, **1 leaf C**, and **3 internal nodes R, A, B**. Walking up from C to the root takes 3 steps.

**Star tree**

~~~text
    R
  / | \
 A  B  C
~~~

It has n = 4, h = 1, **3 leaves**, and **1 internal node R**. BFS may hold 3 children simultaneously; recursive DFS has at most two active node frames.

Two trees can have the **same n** yet vastly different h, leaf counts, internal node counts, and algorithm memory demands.

## 18. Attaching, Detaching, and Moving Subtrees

When building a hierarchical tree, we often need to **add a team to a department**, **move a folder elsewhere**, or **detach a branch for separate processing**. These operations must preserve:

1. Every non-root node has exactly one parent.
2. Parent/children links match bidirectionally.
3. No cycles are created.
4. No node appears twice in the tree.
5. Child order is preserved if the structure is an ordered tree.

### 18.1. Attaching a Node or Subtree

The **add_child** method in Section 12 handled attaching a **parentless** node under an existing node. If that node is the root of an independent subtree, all of its descendants come along.

~~~python
X = TreeNode("X")
Y = TreeNode("Y")
X.add_child(Y)

# Attach the entire X -> Y tree under node C.
C.add_child(X)
assert X.parent is C
assert Y.parent is X
assert subtree_size(C) == 3
~~~

**Notable point:** C used to be a **leaf**, yet after attaching X, C becomes an **internal node**. X used to be the root of an independent tree, yet after attaching to C, X is a **child of C** in the larger tree.

### 18.2. Detaching a Subtree

With parent and a children list, node X can be detached from its old parent. Afterward, X becomes the **root of an independent tree** (with X's children intact):

~~~python
def detach_subtree(node: TreeNode) -> TreeNode:
    old_parent = node.parent
    if old_parent is None:
        raise ValueError("node is already a root, no parent to detach from")

    old_parent.children.remove(node)
    node.parent = None
    return node


detached = detach_subtree(X)
assert detached is X
assert X.parent is None
assert Y.parent is X
assert is_leaf(C)
assert subtree_size(A) == 8  # Back to sample tree A-H.
~~~

**Not synonymous with destroying data:** In Python, detaching a node only edits links. If variable **X** still references the subtree, objects X and Y remain alive. "Removing from the tree" and "freeing all objects" are not operations with the same meaning across all languages or environments.

### 18.3. Computing Actual Cost

With **children as a Python list**, calling **old_parent.children.remove(node)** must search for the element in the children list, taking O(d) worst-case if the parent has d children. **add_child** checks for cycles by walking up the parent chain, taking O(depth(parent)+1) before appending.

Hence, you cannot claim "all subtree move operations in the demo class are always O(1)" just because only a few links are ultimately swapped. Using a **doubly linked list** for children with a direct handle to the link node allows local O(1) detach/attach, yet you must still account for the cost of **verifying acyclicity** or maintaining metadata to check it.

### 18.4. Moving a Branch Without Creating a Cycle

Suppose you want to move the subtree rooted at B under D. You must verify that D is not inside subtree B. Attempting to move B under H (a descendant of B) would create the loop B→F→H→B.

~~~text
Valid:
A
├─ C
└─ D
   ├─ G
   └─ B
      ├─ E
      └─ F
         └─ H

Invalid:
Moving B under H while H is still a descendant of B.
~~~

A conceptually safe procedure:

1. **Pre-check**: the new parent is neither the moved node itself nor inside its subtree.
2. Check ownership, permission contracts, or other data conditions.
3. Detach from the old parent.
4. Attach to the new parent, updating both parent and children.
5. Update auxiliary fields such as size, depth, cached_height, or paths if the application stores them.

In real systems, steps 3–5 may require an **atomic transaction** or rollback mechanism to avoid leaving the structure corrupted if an error occurs mid-way.

## 19. Query Costs by Representation

Notation:

- n: number of nodes in the tree under consideration.
- h: height of the whole tree in edges.
- d: number of children of a specific parent.
- k: number of nodes in the subtree being traversed.
- w: maximum number of nodes at the same level.

In the **Node storing parent and list children** model, reading references, list lengths, and comparing identity take O(1):

| Operation | Time | Notes |
| --- | --- | --- |
| Get root when root is stored | O(1) | No need to walk up from an arbitrary node |
| Check whether a node has a parent | O(1) | Read parent |
| Get parent of a known node | O(1) | Direct access |
| Check whether a node is a leaf | O(1) | Based on len(children) |
| Count direct children | O(1) | If container stores length |
| List all d children | O(d) to iterate/emit | Output cost cannot be ignored |
| List siblings | O(d) for parent's d children | Filter out the queried node itself |
| Find all ancestors | O(depth(v)) | Walk along parent |
| Check if u is an ancestor of v? | O(depth(v)) | Without secondary indices |
| Compute height of k-node subtree | O(k) | Must inspect branches to find longest path |
| Count leaves or internal nodes in whole tree | O(n) | Visit each node |
| Find node by label without index | O(n) worst case | Labels may duplicate |
| Full-tree DFS/BFS traversal | O(n) | Each edge visited O(1) times |
| Add child with ancestor check in example | O(depth(parent)+1) | Excluding object allocation cost |
| Detach node via list.remove | O(d) | Uses list to store children |

### 19.1. Already Holding a Reference vs. Searching First

These two requests differ:

1. "Check whether **node H, to which the program already holds a reference**, is a leaf?" — O(1).
2. "In an n-node tree, find **the node named H** and check whether it is a leaf?" — may take O(n) to find, then O(1) to check.

Just like linked lists, **already holding a reference to the target position** often determines an operation's cost. If ID queries occur frequently, you can pair the tree with an **ID → Node hash map**, at the cost of updating the index on inserts, deletes, or ID changes.

### 19.2. Auxiliary Structures That Change Costs

Some systems maintain:

- **subtree_size** to retrieve subtree node count in O(1) once properly updated.
- **cached_height** for fast height reads, though updates can propagate back up through ancestors.
- **Euler tour + entry/exit timestamps** to check ancestry efficiently on a preprocessed static tree.
- **Binary lifting** to find k-th ancestors and lowest common ancestors at specialized costs after preprocessing.
- **Hash map** for fast node lookup by ID.

These techniques require extra memory, preprocessing time, and update rules whenever the tree mutates. In this lesson, the goal is to **understand root–parent–child–sibling–leaf–internal node relationships thoroughly** before moving into advanced query optimizations.

## 20. Applications: Choosing the Right Hierarchy Semantics

### 20.1. File Systems

A **folder** can hold files and subfolders; an empty folder can be a **leaf** in the folder tree. The current folder is the **parent** of items directly inside it; two files in the same folder are **siblings** in that hierarchy model.

**Model limitation:** Symbolic links, hard links, mount points, and aliases can make real relationships more complex than a single tree. A file browser may present a tree view to the user, yet the full storage model may violate "every object has exactly one parent" if link mechanisms are included.

### 20.2. Organization Charts

The CEO can be the root of an organization chart; department heads are children; employees on the same team are siblings in the **direct reporting** tree. A team lead is both a child of upper management and a parent of direct reports.

If an employee reports to **two direct managers** and both relationships must be represented symmetrically, the structure may be a **directed graph**, not an ordinary tree. To force it into a tree, you must pick one primary parent relationship or duplicate display nodes with explicit identity handling.

### 20.3. Expression Syntax Trees

The expression \(2+(3\times4)\) can be represented as:

~~~text
             +
            / \
           2   *
              / \
             3   4
~~~

- **+** is the root and an internal node.
- **2**, **3**, **4** are leaves.
- **\*** is the right child of + and an internal node.
- **3** and **4** are siblings.
- The subtree rooted at **\*** represents the multiplication that must be evaluated before the + node combines results.

In expression trees, child order **is meaningful**, especially for non-commutative subtraction or division. Left and right cannot be swapped arbitrarily as in an unordered tree.

### 20.4. HTML/DOM Trees and Menus

A UI element can be the parent of child elements; text nodes and childless components act as leaves in the corresponding representation. Preorder traversal fits building structures top-down from parent to children; postorder fits work requiring children to finish before processing the parent.

In menu applications, **child order** usually dictates display order, making an **ordered** tree an important choice.

### 20.5. Trees in Games or AI

A state node has child nodes representing states reached after an action. Leaves can be **terminal states** or **depth-limited search cutoffs**. However, if states can be reached via multiple paths, a search tree may **repeat the same logical state** across multiple nodes; when states are merged by identity, the structure becomes a **state graph**.

That illustrates the difference between a "search tree node" and a "domain state". Two distinct tree nodes do not necessarily represent two different states.

## 21. Mini Project: Managing a Department Chart

**Context:** A company has one root department and many sub-departments. Each department has a unique **department_id**, a display name, and **one direct parent department**, except the root department. The system must display hierarchical relationships, find peer units, and support moving a branch under another managing unit.

### 21.1. Data Model

~~~text
DepartmentNode:
    department_id: immutable ID
    display_name: mutable display name
    parent: DepartmentNode | None
    children: list of DepartmentNode

OrganizationTree:
    root: DepartmentNode
    by_id: HashMap[department_id, DepartmentNode]
~~~

Here **department_id** is an identifier independent of the name. Two departments may share a name, yet must not share an ID within the same chart. A node can still be the **parent** of sub-departments and simultaneously a **child** of an upper unit.

### 21.2. Required Features

1. **add_department(parent_id, id, name):** look up parent by ID, create a new node, append to the parent's children list.
2. **get_parent(id):** return the parent's ID or indicate no parent if it is the root.
3. **list_children(id):** list direct children in display order.
4. **list_siblings(id):** list departments with the same parent, excluding itself.
5. **is_leaf(id):** does the department currently have no sub-departments?
6. **list_ancestors(id):** return the path from direct parent to root.
7. **move_department(id, new_parent_id):** move the entire subtree to a new parent, rejecting cycles.
8. **list_leaves():** list departments managing no sub-units.
9. **validate():** verify parent/children match, single root, no cycles, reachable node count equals key count of by_id.

### 21.3. Mandatory Invariants

- Exactly **one** root department when the tree is non-empty.
- Only the root has no parent; every other department has exactly **one parent**.
- Adding a new department never duplicates a **department_id**.
- Every entry in parent.children has **child.parent** equal to parent.
- Moving a department creates no cycles and loses no nodes.
- **by_id** maps all and only the nodes belonging to the tree.
- With n departments, the total number of parent→child links equals **n−1**.

### 21.4. Testing a Branch Move

Suppose the initial tree is:

~~~text
Company
├── Engineering
│   ├── Platform
│   └── Mobile
└── Operations
    └── Support
~~~

Request to move **Mobile** from Engineering to Operations:

~~~text
Company
├── Engineering
│   └── Platform
└── Operations
    ├── Support
    └── Mobile
~~~

After the operation:

- Mobile has a new parent, Operations.
- Platform no longer has Mobile as a sibling.
- Support and Mobile become siblings.
- Engineering remains an internal node because it still has Platform.
- Total nodes/edges remain unchanged.

Attempting to move **Engineering** under **Platform** must be **rejected** because Platform is a descendant of Engineering, and linking backward creates a cycle.

### 21.5. Expected Complexity Analysis

With an ID → Node hash map having O(1) expected lookup, finding an ID can be faster than a full-tree traversal. However, moving a branch still requires:

- Checking whether the new parent lies inside the subtree being moved.
- Detaching the node from the old parent's children.
- Attaching the node to the new parent.
- Updating related metadata if the app stores depth, paths, or subtree node counts.

Therefore, you must not claim the entire move operation is always O(1) simply because hash lookup is O(1) expected. With the example's **list children**, finding the removal index in the list can take O(d); checking ancestors via parent takes O(h).

### 21.6. Completion Criteria

A solution meets requirements when:

- Queries for root/parent/children/siblings/leaf/internal work properly on empty, single-node, and multi-branch trees.
- Valid branch moves preserve the whole tree and update bidirectional links.
- Cycle-inducing moves or duplicate IDs are rejected before mutating state.
- Invariant checks and a test matrix are run after each operation.
- Analysis separates **ID lookup cost**, **link update cost**, and **auxiliary metadata update cost**.

## 22. Practice Exercises and Hints

### Exercise 1 — Identifying Six Basic Relationships

On tree A–H in Section 2, identify the root, parent of H, children of A, siblings of C, all leaves, and all internal nodes.

**Hint:** Root A; parent of H is F; children of A are B,C,D; siblings of C are B,D; leaves C,E,G,H; internal nodes A,B,D,F.

### Exercise 2 — Two Roles at Once

Is B both a child node and a parent node? Is it the root? If considering only the subtree rooted at B, how does the answer about the root change?

**Hint:** B is a child of A and parent of E,F. B is not the root of the whole tree, yet it is the root of subtree B.

### Exercise 3 — Leaf at a Shallow Level

Someone says "C is not a leaf because H is at a deeper level." Explain the mistake.

**Hint:** A leaf is a node **with no children**; it is not required to lie at the maximum depth. C is a leaf even though depth(C)=1.

### Exercise 4 — Siblings and Ancestors

Are E and H siblings? Is B the direct parent of H? Is A an ancestor of H?

**Hint:** E and H do not share a parent; B is the hierarchical grandparent of H, while F is H's parent; A is an ancestor of H.

### Exercise 5 — Edge and Child Counts

A tree has 45 nodes, all reachable from one root and acyclic. How many edges does it have? What is the sum of direct children across all nodes?

**Hint:** 44 edges, total children equals 44, since every non-root node is counted once under its parent.

### Exercise 6 — Counting Leaves and Internal Nodes in Two Shapes

The first tree is a 5-node chain. The second tree has one root and 4 children that are all leaves. State the leaf count, internal node count, and height in edges.

**Hint:** 5-node chain: 1 leaf, 4 internal nodes, height 4. Star: 4 leaves, 1 internal node, height 1.

### Exercise 7 — A Root Can Also Be a Leaf

For a single-node tree R, state its root, leaf, internal, parent, siblings roles, depth, and height.

**Hint:** R is both root and leaf, not an internal node, has no parent or siblings; depth=0, height=0 in edges.

### Exercise 8 — Depth and Height

For tree A–H, compute depth(E), depth(H), height(B), height(D), and height(A) in edges.

**Hint:** depth(E)=2, depth(H)=3, height(B)=2, height(D)=1, height(A)=3.

### Exercise 9 — 1-Based Levels

A problem defines the root to be at level 1. What level is H at? What is the relationship between H's level and depth(H)?

**Hint:** H is at level 4, depth(H)=3; level=depth+1 under the problem's convention.

### Exercise 10 — Tree or DAG?

Node X has two parents B and C; all edges point downward and there are no cycles. Is the structure a rooted tree?

**Hint:** No, because every non-root node must have exactly one parent. The structure can be a DAG.

### Exercise 11 — Parent Array Representation

Given **parent = [-1, 0, 0, 1, 1, 4]** for six nodes with IDs 0..5. Find the root, children of 1, siblings of 3, ancestors of 5, and leaves.

**Hint:** Root 0; children of 1 are 3,4; sibling of 3 is 4; ancestors of 5 from nearest to farthest are 4,1,0; leaves 2,3,5.

### Exercise 12 — Traversal Paths

Write the **preorder**, **postorder**, and **level-order** sequences of tree A–H, assuming children are visited left to right.

**Hint:** Preorder A B E F H C D G; postorder E H F B C G D A; level-order A B C D E F G H.

### Exercise 13 — Choosing a Query-Friendly Structure

An application frequently asks for **a node's parent by ID** yet rarely lists children. Should you prefer a parent array or storing only children per node? What if you instead need to list children of millions of nodes continuously?

**Hint:** Parent array + ID map suits walking upward. When frequent child traversal is needed, add children lists or build a child index; avoid repeatedly scanning the whole parent array.

### Exercise 14 — Cycle Check When Moving a Branch

In the sample tree, can B be moved under G? Can B be moved under H? Why?

**Hint:** G is not in subtree B, so moving under G is structurally valid if business rules allow; H is a descendant of B, so moving B under H creates a cycle.

### Exercise 15 — Cost When Node Reference Is Held

In an implementation storing parent and a children list, if you already hold a reference to F, what is the time complexity to get its parent and check whether F is a leaf? Does listing F's siblings have the same cost?

**Hint:** Getting parent and checking leaf are both O(1); listing siblings must scan B's children list, costing O(degree(B)).

### Exercise 16 — Building a Leaf Finder

Write a Python function returning a list of **leaf labels** in DFS preorder by traversing from the root. Analyze time and space if the tree has n nodes and height h.

**Hint:** Visit each node once; check **not node.children** and append the label to the output. Time O(n), stack O(h+1), output holds O(L) labels.

### Exercise 17 — Full Binary Tree

A non-empty binary tree has exactly 12 internal nodes, and every internal node has exactly two children. How many leaves does it have? How many total nodes?

**Hint:** L=I+1=13; n=I+L=25. Does not apply if internal nodes are allowed to have just one child.

### Exercise 18 — Validating Input Data

A set of 7 nodes has valid parent IDs for all nodes except one, yet two branches form a cycle disconnected from the root. Is checking **edge count equals n−1** enough to accept it?

**Hint:** No. You must check acyclicity, connectivity from root, and ensure each node has exactly one parent.

### Exercise 19 — Traversing a Very Wide Tree

A tree has a root and one million children that are all leaves. Compare auxiliary space of **recursive DFS processing one child at a time**, **explicit-stack DFS pushing all children**, and **queue-based BFS**.

**Hint:** Recursive DFS has tiny depth (root and one child); excluding output, stack frames are O(1). The other two can hold O(n) references simultaneously. Distinguish **height** from **width**.

### Exercise 20 — Implementing the Mini Project

Implement OrganizationTree from Section 21, and add tests: add 5 departments, perform a valid branch move, attempt a cycle-creating move, delete a subtree, look up a non-existent ID, and verify links in by_id remain consistent.

**Hint:** Verify that the **count of nodes reachable from root** matches the ID count in by_id after every operation; note that deleting a subtree must remove **all descendant IDs**, not just the branch root's ID.

## 23. Implementation and Representation Checklist

When encountering a hierarchical problem, check:

1. **Is the structure truly a tree?** Does every non-root node have exactly one parent, is there a unique root, no cycles, and are all nodes reachable from the root?
2. **Are empty trees allowed?** If so, how are they represented and how does the API inspect the root?
3. **Are children ordered?** If order matters, store and traverse in a defined order.
4. **Child count limit?** General tree or binary tree with two left/right positions?
5. **Leaf definition:** A node with no children, not "a node on the bottom row" in a drawing.
6. **Internal node definition:** Has at least one child, including having just one child.
7. **Siblings:** Only distinct nodes sharing the same direct parent.
8. **Root:** Has no parent; can be a leaf when the tree has only one node.
9. **Height and depth:** Counting edges or nodes? Levels 0-based or 1-based?
10. **Ancestor relationship:** Does it include the node itself or not?
11. **Representation:** Need parent links, children lists, a parent array, or first-child/next-sibling?
12. **Cost:** Have you distinguished already holding a reference from searching by name/ID?
13. **Updates:** Do attach, detach, or subtree moves keep bidirectional links synced and prevent cycles?
14. **Traversal:** DFS or BFS? What memory demands do height h and width w create?
15. **Identity:** Are two nodes with the same name the same object? Need an ID → node hash map?
16. **Invariants and testing:** Have you tested empty, single-node, chain, star, invalid parent attachment, and cycle creation cases?

## 24. Summary

In a **rooted tree**, foundational roles are defined from hierarchical links:

- **Root** is the parentless node of a non-empty tree.
- **Parent** and **child** are direct relationships across a single edge.
- **Siblings** are **distinct** nodes sharing the same direct parent.
- **Leaf** is a node with **no children**, including the root of a single-node tree.
- **Internal node** is a node with **at least one child**.
- **Ancestors/descendants** are multi-edge relationships; a **subtree** consists of a node and all its descendants.

The invariants of **one root, exactly one parent per non-root node, connectivity, and acyclicity** distinguish trees from other graph types. With n nodes, a non-empty tree has **n−1 edges**. Node depth counts edges from the root down to the node, while height counts the longest path from the node down to a leaf under the stated convention.

When implementing, choose among storing **parent, children, a parent array, or first-child/next-sibling links** based on the queries and updates to support. DFS, BFS, recursion, queues, and stacks can all traverse a tree, yet **time and space** also depend on node count, height, width, and output construction. A solid grasp of these six core roles prepares you for **binary trees, search trees, heaps, and graphs** without confusion over structure or complexity.
