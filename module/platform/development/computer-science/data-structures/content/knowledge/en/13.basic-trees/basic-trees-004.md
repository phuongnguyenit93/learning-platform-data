# Ordered Trees, Unordered Trees, and Forests

A **tree** represents a hierarchical relationship: each node can have child nodes and, except for the root, has one parent node. For example, folders have subfolders, organizations have subordinate departments, or program syntax has component expressions. However, when designing a tree, the question "which node is a child of which node?" is **not enough**. We also need to know **whether the order among child nodes is meaningful**, and whether the data consists of **a single tree** or **multiple separate trees**.

This lesson belongs to the **Basic Trees** chapter of the data structures module. The focus is on distinguishing **ordered trees**, **unordered trees**, and **forests**, then connecting these models to invariants, memory representations, traversals, and complexity. These concepts form the groundwork before studying binary trees, search trees, heaps, tries, and many parent–child-based structures.

After this lesson, you will be able to:

1. Determine when sibling order is part of the data structure and when it is not.
2. Describe a forest as multiple disjoint trees and verify invariants on nodes, edges, parents, and roots.
3. Represent ordered trees with a children list, unordered trees with a children set, or use **first-child/next-sibling**.
4. Traverse trees and forests, compute depth/height, and merge or split trees without creating cycles or multiple parents.
5. Analyze differences in output order, correctness, and time/space cost.

## 1. Reviewing the Rooted Tree Model

In this lesson, unless stated otherwise, "tree" means a **rooted tree**. A finite rooted tree consists of a non-empty set of nodes `V`, a designated node `root`, and **parent → child** links. Every non-root node has **exactly one parent**; following edges downward from the root reaches every node; there are no cycles.

Example:

```text
                    A               ← root
                  /   \
                 B     C             ← children of A
                / \     \
               D   E     F           ← leaves

Parent → child edges:
A → B, A → C, B → D, B → E, C → F.
```

Core concepts:

| Term | Meaning | Example |
| --- | --- | --- |
| **Root** | Node with no parent | A |
| **Parent** | Node directly above | B is the parent of D |
| **Child** | Node directly below | D and E are children of B |
| **Siblings** | Nodes sharing the same parent | B and C |
| **Leaf** | Node with no children | D, E, F |
| **Out-degree of a node** | Number of direct children of the node | A has 2 children; C has 1 |
| **Depth** | Number of edges from root to node | depth(A)=0; depth(F)=2 |
| **Height** | Number of edges on longest path from node to a descendant leaf | height(A)=2; height(D)=0 |
| **Subtree** | A node together with all of its descendants | Subtree rooted at B consists of B, D, E |

**Height convention:** height is counted in **edges** here, so a single-node tree has height 0. Some references count **nodes on the path**, in which case the result is larger by 1; always state your convention when solving problems.

For a tree with n nodes, the edge count is always:

\[
\boxed{|E|=n-1.}
\]

Because every non-root node has exactly one incoming edge from a parent, and there is only one root, the edge count is exactly n−1. This property along with connectivity/acyclicity helps verify whether data truly forms a tree.

### Rooted vs. Undirected Trees

In graph theory, an **undirected tree** is a connected, acyclic undirected graph. On its own, it **has no chosen root**, so there is no notion of parent or child yet. Only after picking one vertex as the root do we orient relationships downward from parent to child.

In this lesson, **ordered and unordered trees** are primarily examined as **two variants of rooted trees**. Do not confuse "unordered" with "unrooted": an unordered tree can still have a clear root A, parent B, and descendant D.

## 2. Ordered Trees: Position Among Children Is Data

An **ordered rooted tree** (also called a *plane tree* in many contexts) is a rooted tree in which **each node's list of children has an order from first to last**. Two trees differing only in sibling positions can still be **two distinct ordered trees**.

Consider the same nodes A, B, C, D, E, F:

```text
Tree T1:                              Tree T2:

         A                                    A
       /   \                                /   \
      B     C                              C     B
     / \     \                            /     / \
    D   E     F                          F     E   D

T1:
children(A) = [B, C]
children(B) = [D, E]
children(C) = [F]

T2:
children(A) = [C, B]
children(B) = [E, D]
children(C) = [F]
```

Both trees have the **exact same parent–child relationships**: A is still parent of B and C; B is still parent of D and E; C is still parent of F. Yet T1 and T2 **differ if child order matters**, because the first child of A and of B are not the same.

We can define an ordered tree recursively:

> An ordered tree consists of a **root** and an **ordered sequence** of zero or more ordered subtrees.

This means **the i-th child** is a valid concept. Operations like "insert new child at position 2", "move C ahead of B", or "get the last child" all have well-defined semantics.

### Application Examples

- **Syntax trees (AST):** in the expression `a - b`, the left and right operands have distinct roles. Swapping them can change the expression's meaning.
- **HTML DOM:** the order of child elements can affect display order and reading order.
- **Document outlines:** Section 1, Section 2, Section 3 must appear in sequence.
- **Multi-level menus:** a menu item's position in the UI is part of the data.

**Note:** "ordered" here means **having a position in the sibling list**, not necessarily that key values are **sorted in ascending order**.

## 3. Unordered Trees: Only the Set of Children Matters

An **unordered rooted tree** still has a root, parent–child relationships, leaves, and subtrees. The difference is that **the relative position among children of the same parent is not treated as a semantic property**.

With root A and two children B, C, we only care about:

\[
\operatorname{children}(A)=\{B,C\}.
\]

These two drawings:

```text
        A                         A
       / \                       / \
      B   C                     C   B
```

are considered the **same unordered tree structure** provided the corresponding nodes, labels, and parent–child relationships are unchanged. Conversely, in an ordered tree, `[B,C]` and `[C,B]` are two distinct child sequences.

### What "Unordered" Does NOT Mean

- **It does not mean unstructured:** B and C still have parent A.
- **It does not mean ancestor relationships can be ignored:** moving B from under A to under another node changes the tree.
- **It does not mean key values are incomparable:** nodes can still hold numbers or strings; it simply **does not use sibling order as a logical property**.
- **It does not mean machine traversal order is completely random:** an implementation still stores children in some way; however, that order **is not treated as a guarantee of the model**.

Application examples:

- **Task group hierarchies** where listing sub-groups earlier or later does not alter organizational relationships.
- **Topic taxonomies** when display order is not managed data.
- **Permission hierarchies** where a group's permissions do not depend on whether a sibling group comes before or after it.

An implementation using a `set` to store children can support checking whether a node is a direct child relatively fast on average, yet **does not automatically ensure tree validity**: you must still forbid a node from having two parents and forbid cycles.

### Ordered Trees vs. Binary Search Trees

These are two different properties:

| Concept | Primary constraint |
| --- | --- |
| **Ordered tree** | **Child positions** are distinguished: first child, second child, ... |
| **Binary search tree (BST)** | Enforces **key-comparison rules** among left subtree, root node, and right subtree |
| **Binary tree** | Each node has at most two **left/right** slots; missing left child differs from missing right child |

A BST typically uses a binary tree with left/right children, yet **not every ordered tree is a BST**. A tree with ten children arranged in insertion order is a valid ordered tree, even if the values are not sorted ascending. Nor can one infer from the word "ordered" that key lookup is always O(log n): height and balance are separate issues.

## 4. Forests: Multiple Disjoint Trees

A **forest** is a collection of trees that **do not share nodes**, with no edges connecting different components. In undirected graphs, the equivalent definition is an **acyclic graph**; each connected component is a tree.

For a forest of **rooted trees**, we consider each component to have a chosen root:

```text
          Tree 1              Tree 2          Tree 3

            A                  G               K
          /   \                |
         B     C               H
        / \     \
       D   E     F

Roots of the forest: [A, G, K]
Components:          {A,B,C,D,E,F}, {G,H}, {K}
```

A **single-node tree** like K is still a valid tree in the forest. An **empty forest** (no trees, no nodes) is also commonly accepted, even though Section 1 stipulated that a rooted tree has at least one node.

If a forest has `n` nodes and `r` non-empty trees (components), the total edge count is:

\[
\boxed{|E|=n-r.}
\]

Proof: if the j-th tree has `n_j` nodes, it has `n_j-1` edges. Summing over r trees:

\[
|E|=\sum_{j=1}^{r}(n_j-1)
=\left(\sum_{j=1}^{r}n_j\right)-r
=n-r.
\]

For example, the forest above has `n=6+2+1=9` nodes and `r=3` roots, so `|E|=9-3=6` edges. Indeed, tree A has 5 edges, tree G has 1 edge, and tree K has 0 edges.

### Ordered Forests vs. Unordered Forests

When **subtrees within each tree are ordered**, we still need to clarify whether **the rooted trees in the forest are ordered**:

- **Ordered forest:** an ordered **sequence** of rooted trees, such as `[T_A,T_G,T_K]`.
- **Unordered forest:** a **set** of rooted tree components; changing the listing order of components does not alter semantics.

These two levels of ordering can be specified independently. For example, a system might have multiple projects (project order irrelevant) while steps within each project (subtask order relevant) are ordered. When designing an API, state clearly whether sibling order **and** root-tree order are meaningful.

### Rooting an Undirected Forest

An acyclic undirected graph can have multiple components; that is an **undirected forest**. To represent it in `parent/children` form, you must **pick one root per component**. Different root choices can alter parent–child directions, even though the original undirected edges remain unchanged.

Therefore, do not assume an undirected forest has a single automatically determined list of roots. The root list is an added part of the **rooted forest model**.

## 5. Distinguishing the Structures Through an Example

Consider data consisting of:

```text
           A                 H
         /   \               |
        B     C              I
       / \   / \
      D   E F   G
```

We have **a forest of two trees**, if A and H are two independent roots. In the tree rooted at A:

| Question | Ordered tree, e.g., [B,C] and [D,E] | Unordered tree |
| --- | --- | --- |
| Is B a child of A? | Yes | Yes |
| Who is the first child of A? | B | Not a specified logical property |
| Does swapping B and C change the tree? | Yes, if child positions are stored | No, if parent–child relations and labels remain |
| Does deleting edge A→B leave one tree? | No, two components remain unless reattached | Same as ordered tree |
| How many components does the forest have? | 2 | 2 |
| Does DFS have a fixed order? | Can be fixed by children order | Must pick an auxiliary order for execution |

**Key point:** sibling order **does not change node count, edge count, or ancestor relationships**. It affects **positional semantics**, traversal sequences, structural comparison of two ordered trees, and serialization.

## 6. Structural Invariants of Trees and Forests

Whether using arrays or pointers, a rooted tree or rooted forest representation must uphold these rules:

| Invariant | Meaning | If violated |
| --- | --- | --- |
| **One root per tree** | Root has no parent; every other node has one parent | Orphan nodes or multiple roots in one component may appear |
| **One parent per non-root node** | No two independent paths from root to the same node | Structure is no longer a pure tree |
| **No cycles** | Cannot walk from a node back to itself via parent→child links | Traversals may loop infinitely |
| **Disjoint forest components** | A node cannot belong to two trees simultaneously | Structure is a DAG or node-sharing graph, no longer a forest |
| **Consistent child ordering** | For ordered trees, each children list defines unique positions | Reordering alters logical data |
| **Matching parent and child info** | If both parent and children are stored, both sides must sync | Top-down traversal and bottom-up parent walks conflict |
| **Accurate root set** | Every parentless node belongs to a unique root of the forest | Missing components or duplicate roots |

Three invalid configurations:

```text
Invalid 1 — One node with two parents:   Invalid 2 — Contains a cycle:
A → C ← B                                 A → B → C
                                          ↑       |
                                          └───────┘

Invalid 3 — Same node appears in two trees:
root A → X ← root B
```

These structures can be meaningful as **graphs** or **DAGs**, yet fail the definition of a **forest of rooted trees** studied here. If an organization allows employees to have two direct managers, a single-parent model may be unsuitable; consider a directed graph instead.

### Edge Count Is Necessary but Not Sufficient

A structure with n nodes, r "claimed roots", and n−r edges **is not automatically a rooted forest**. You still must verify acyclicity, connectivity of each component, and parent counts. For instance, there could be a cycle in one group and another isolated node while the total edge count happens to equal n−r for a misreported r.

**Practical check:** starting from each root, traverse nodes with a `visited` set; if you encounter an already visited node within a disallowed branch/group, or detect mismatched parent links, report the structure as invalid. Finally, every node in the managed domain must be visited exactly once.

## 7. Memory Representations

One tree model can have multiple physical storage layouts. Choosing a representation should depend on: do you need fast parent lookups, positional child insertion, child lookup by label, and is child order part of the logical contract?

### 7.1. Each Node Holds a Children List

This is the natural choice for **ordered trees**:

```text
Node:
    value
    children = [child_0, child_1, ..., child_(d-1)]
```

For the tree in Section 1:

```text
A.children = [B, C]
B.children = [D, E]
C.children = [F]
D.children = E.children = F.children = []
```

If `children` is a **dynamic array**, getting the i-th child takes O(1) after bounds checks; appending at the end is typically O(1) **amortized**; inserting in the middle of d elements may shift O(d). If a **linked list** stores siblings, inserting after a known sibling node can be O(1) while accessing the i-th child requires O(i) traversal.

An **unordered tree** can still store children in a list for coding convenience. When doing so, **position in the list is merely an implementation detail** and must not be used as an equality criterion or to dictate output if the contract does not promise ordering.

### 7.2. Each Node Holds a Children Set

If sibling order does not matter, you can use:

```text
Node:
    value
    children = {child_A, child_B, ...}
```

A set prevents the same **node identity** from appearing twice among **one parent's** children, yet does not by itself stop that node from appearing in the child sets of **two different parents**. The structure must still manage ownership and check for cycles.

| Children list | Children set |
| --- | --- |
| Distinguishes 1st child, 2nd child, ... | No semantic notion of i-th child |
| Can contain the same reference twice unless checked | Deduplicates by element equality/hash rules |
| Traverses in list order | Traverses in internal set order, which must not be treated as semantic |
| Inserts at a specified index | Adds/removes membership, no positional index |

**Be careful how equality is defined:** in Python, if nodes are hashed/compared by `value`, two distinct nodes with the same label could be treated as a single element in a set. When **node identity** must be distinguished, use identity-based equality, unique IDs, or an explicit identifier model.

### 7.3. First-Child / Next-Sibling

The **first-child/next-sibling** representation requires only **two links** per node:

- `first_child` points to the first child, or null if childless.
- `next_sibling` points to the next sibling, or null if it is the last child.

```text
Logical ordered tree:

        A
      / | \
     B  C  D
    / \
   E   F

Links:
A.first_child = B
B.next_sibling = C
C.next_sibling = D
D.next_sibling = null

B.first_child = E
E.next_sibling = F
F.next_sibling = null
```

To iterate over A's children, start at `A.first_child` and follow `next_sibling` until null. For a node with d children, getting the **i-th child** in this representation usually traverses O(i) sibling links, unlike a children array with O(1) indexed access.

First-child/next-sibling encodes a **general ordered tree** into a form with at most two outgoing links per node. However, that **does not mean** the original general tree becomes a **binary search tree**: the left/right pointers in this encoding mean "first child" and "next sibling", not a key comparison rule.

An **ordered forest** can also be encoded by chaining `next_sibling` across roots. For example, `A.next_sibling=G`, `G.next_sibling=K` represents the root sequence `[A,G,K]`. When doing so, clearly distinguish **a node's sibling within a tree** from **a link chaining forest roots** by context.

For unordered trees, you can still *choose* an arbitrary storage order and encode with two pointers, yet that order **does not become a semantic property** of the original tree.

### 7.4. Parent Array and Adjacency Lists

When each node has an ID from 0 to n−1, you can store:

```text
parent[i] = ID of i's parent node
parent[i] = -1 if i is the root of a tree
```

Forest example:

```text
ID:          0  1  2  3  4  5  6
Label:       A  B  C  D  E  F  G
parent:     -1  0  0  1  1  2 -1

Tree A: A→{B,C}, B→{D,E}, C→{F}
Tree G: G alone
```

The advantage is **O(1)** parent lookup for node i if `parent` is indexed, and finding forest roots by listing entries where parent = −1. Yet a parent array **does not store sibling order**. Finding all children of A by scanning the whole array takes O(n) unless a reverse index `children[A]` is built.

For an **undirected forest** before choosing roots, we usually have an **adjacency list** of an acyclic graph. Picking one root per component and running DFS/BFS to build `parent` turns it into a rooted forest; traversal order depends on the adjacency list and vertex processing rules.

### 7.5. Representation Comparison

| Representation | Preserves sibling order naturally? | Get i-th child | Find parent | Metadata memory |
| --- | --- | --- | --- | --- |
| Node + **dynamic array children** | Yes | O(1) given parent node | Must store parent or search from root | Total child refs O(n), plus spare capacity |
| Node + **set children** | Not by default | No semantic i-th child operation | Needs separate parent for speed | O(n) refs/elements, usually extra hash overhead |
| **First-child/next-sibling** | Yes, along sibling chain | O(i) | Needs separate parent or search | Two links per node, O(n) |
| **Parent array** | Not stored automatically | Needs children index or O(n) scan | O(1) | One parent entry per node, O(n) |
| **Undirected adjacency list** | Neighbor order depends on representation | Not a children list until rooted | Undefined until rooted | O(n+e), for forest e=n-r |

All of these can store O(n) total link info for **a valid forest** without excessive waste, since edge count is n−r. However, per-node allocation overhead, hash sets, spare capacity, and payloads can cause actual memory usage to vary widely.

## 8. Traversing Ordered Trees and Forests

**Traversal** means visiting nodes according to a rule. If a tree is ordered, child order determines a specific output order. If a tree is unordered, DFS/BFS can still be run, yet the output sequence depends on the **chosen execution order**; two valid runs can produce different listing orders.

For the tree:

```text
          A
        /   \
       B     C
      / \     \
     D   E     F
```

assuming children are read left to right:

| Traversal type | Rule | Output |
| --- | --- | --- |
| **Preorder DFS** | Visit node first, then each subtree in turn | A, B, D, E, C, F |
| **Postorder DFS** | Visit all subtrees first, then the node | D, E, B, F, C, A |
| **Level-order BFS** | Visit by increasing distance from root | A, B, C, D, E, F |

**There is no default inorder definition for a general tree with arbitrary child counts.** Standard *inorder* applies directly to **binary trees** with distinct left/right positions. An n-ary tree problem may define its own variant, yet must state it clearly.

### Traversing a Forest

For an ordered forest `[T_A,T_G,T_K]`, two BFS conventions must be distinguished:

1. **Per-tree traversal:** finish BFS on T_A completely, then T_G, then T_K.
2. **Multi-source BFS:** enqueue all roots at the start, visiting all roots first before moving to depth-1 nodes across trees.

Both are valid if specified clearly, yet produce **different orders**. For preorder DFS of an ordered forest, one typically traverses **the entire first tree**, then the next tree.

### Python Code: Creating a Forest and Traversing by Child Order

The snippet below uses `dataclass(eq=False)` so **two different node objects are still distinguished by identity**, even with identical labels. `children` is a list: element order in the list defines sibling order.

```python
from collections import deque
from dataclasses import dataclass, field


@dataclass(eq=False)
class Node:
    label: str
    children: list["Node"] = field(default_factory=list)


# First tree: A(B(D,E), C(F))
d, e, f = Node("D"), Node("E"), Node("F")
b = Node("B", [d, e])
c = Node("C", [f])
a = Node("A", [b, c])

# Second and third trees.
h = Node("H")
g = Node("G", [h])
k = Node("K")
forest = [a, g, k]


def preorder_forest(roots):
    result = []
    for root in roots:  # Finish each tree in root order.
        stack = [root]
        while stack:
            node = stack.pop()
            result.append(node.label)
            # LIFO stack: push last child first so first child pops first.
            stack.extend(reversed(node.children))
    return result


def postorder_forest(roots):
    result = []
    for root in roots:
        stack = [(root, False)]
        while stack:
            node, expanded = stack.pop()
            if expanded:
                result.append(node.label)
            else:
                stack.append((node, True))
                for child in reversed(node.children):
                    stack.append((child, False))
    return result


def bfs_each_tree(roots):
    result = []
    for root in roots:
        pending = deque([root])
        while pending:
            node = pending.popleft()
            result.append(node.label)
            pending.extend(node.children)
    return result


def bfs_all_roots(roots):
    result = []
    pending = deque(roots)  # Multi-source BFS, differs from per-tree BFS.
    while pending:
        node = pending.popleft()
        result.append(node.label)
        pending.extend(node.children)
    return result


print(preorder_forest(forest))
# ['A', 'B', 'D', 'E', 'C', 'F', 'G', 'H', 'K']

print(postorder_forest(forest))
# ['D', 'E', 'B', 'F', 'C', 'A', 'H', 'G', 'K']

print(bfs_each_tree(forest))
# ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'K']

print(bfs_all_roots(forest))
# ['A', 'G', 'K', 'B', 'C', 'H', 'D', 'E', 'F']
```

For a **valid forest** with n nodes, each algorithm above visits every node exactly once, taking **O(n)** time. Because each tree has n−1 edges and a forest has n−r edges, total child inspections remain linear.

**Auxiliary space:** DFS uses a stack that can hold O(n) references in the worst case; with recursive DFS, call depth is O(h) for height h. BFS uses a queue that can hold the nodes of one level (or active roots and levels), also O(n) worst case. The `result` list stores n labels, so if **including output**, every list-returning example uses an extra O(n) space.

### Cycle Checking When Data Is Untrusted

The traversal functions above **assume the input is already a valid forest**. If cycles exist or a node is referenced in multiple trees, they may repeat nodes or fail to halt. When accepting external data, validate the structure first:

```python
def validate_forest(roots):
    seen = set()
    for root in roots:
        stack = [root]
        while stack:
            node = stack.pop()
            if node in seen:
                raise ValueError(
                    "A node is repeated, has multiple parents/roots, or forms a cycle"
                )
            seen.add(node)
            stack.extend(node.children)
    return len(seen)


print(validate_forest(forest))  # 9
```

This validation function guarantees **no duplicate nodes along paths from the provided root set**, and terminates if the reachable graph is finite. It does not detect nodes **lying outside all listed trees** if the program tracks them in a separate pool. To verify the full node domain, compare the visited count/IDs against the expected node set.

## 9. Adding, Splitting, and Merging Trees and Forests

Structural operations often modify **parent–child links**. Because a forest cannot contain cycles or two-parent nodes, every merge/split must state **validity conditions**.

### 9.1. Merging Multiple Trees Under a New Root

Given an ordered forest `[T_A,T_G,T_K]`, create a new node R and set:

```text
          R
        / | \
       A  G  K
       |  |  |
  trees A  G  K
```

We then get **a single tree rooted at R**, with `children(R)=[A,G,K]` in the chosen order. With n initial nodes and r trees, the new tree has `n+1` nodes and `(n+1)-1=n` edges: we added **r edges** from R to the r old roots, matching `(n-r)+r=n`.

Illustrative code:

```python
new_root = Node("R", list(forest))  # Copy the roots list.
combined = [new_root]
print(preorder_forest(combined))
# ['R', 'A', 'B', 'D', 'E', 'C', 'F', 'G', 'H', 'K']
```

**Condition:** node R must be new and not already inside any of the trees; input components must not share nodes. Otherwise, the operation could create cycles or multi-parent nodes. Creating the list of `r` children to attach to R needs O(r) slots; **all n nodes do not have to be copied** if only references are linked.

### 9.2. Removing a Root to Obtain a Forest

If **root node A** of a tree is removed while **keeping its subtrees**, A's direct children become **the new roots** of a forest:

```text
Before:                         After removing A:

       A                           B          C
      / \                         / \          \
     B   C                       D   E          F
    / \   \
   D   E   F

Forest with two trees rooted at B and C.
```

If A has d children, this operation creates d subtrees. In a forest containing other components, removing root A of one component **replaces that component with d subtrees**. The new component count is `r-1+d` when removing the root of one component in an r-tree forest.

For an **ordered forest**, the new roots usually preserve the original `children(A)` order. For an unordered forest, listing order of B and C carries no meaning.

### 9.3. Cutting a Subtree from Its Parent

To detach the subtree rooted at B from tree A:

```text
Before: A(B(D,E), C(F))

After removing link A → B:

Component 1: A(C(F))
Component 2: B(D,E)
```

One tree becomes **two trees**; nodes inside subtree B **are not lost** and retain their internal parent–child links. If `parent` is stored, set `parent(B)=null`. If `children(A)` is a list, remove B's exact entry so no stale reference remains.

**Unlinking cost** depends on representation: given parent A and B's position in a list, removing the element can cost O(degree(A)) due to shifting siblings after B; using a linked list when already holding the preceding node makes removal O(1). If **B must be located** from the root without an index, finding it first may take O(n).

### 9.4. Attaching a Subtree Under a New Parent

To move the entire subtree rooted at B to become a child of G:

1. Ensure B is the root of the tree to move or detach B from its old parent.
2. Verify G **is not inside subtree B**; if G is a descendant of B, attaching B under G creates a cycle.
3. Verify B does not remain a child of another parent.
4. Add B to G's children (for an ordered tree, choose the **insertion position**).
5. If storing parent/root set or caching sizes/heights, update relevant metadata.

Checking "is G a descendant of B?" may require traversing subtree B in **O(k)** where k is the subtree's node count, unless an ancestor index is maintained. Thus, **an O(1) pointer assignment does not mean the full valid move operation costs O(1)**.

### 9.5. Deleting an Internal Node Has Multiple Interpretations

For node B with two children D, E, "deleting B" can carry several meanings:

- **Delete the entire subtree B:** B, D, E all disappear from the structure.
- **Delete only B, promoting D and E to children of A:** must define where D, E are inserted into A's children if ordered.
- **Delete only B, splitting D and E into independent components:** the number of trees in the forest changes.

Never implement one of these three options without publishing the exact specification, because they preserve different nodes and affect component counts, order, and memory differently.

## 10. Comparing Two Trees and Serialization

When storing or transmitting tree data, "are two trees equal?" is a question requiring a **specification**. There are at least three common interpretations:

1. **Same node object:** two variables point to the exact same node in memory. This is **identity**.
2. **Same labels and same parent–child relationships:** two separate sets of objects representing the same labeled hierarchy.
3. **Same tree shape, ignoring labels:** considering only branching structure.

In an **ordered tree**, when comparing structurally, the **i-th child** must match the **i-th child**. In an **unordered tree**, child groups can be **paired under a suitable permutation**, as long as the root, labels (if considered), and subtree structures match.

### Example: Reordering Without Changing Parent–Child Relations

```text
Tree P:               Tree Q:

    A                     A
   / \                   / \
  B   C                 C   B
  |                         |
  D                         D

P.children(A) = [B,C]
Q.children(A) = [C,B]
```

Viewed as **labeled ordered trees**, P and Q are **different** because B and C swapped positions. Viewed as **labeled unordered trees**, they are **structurally equivalent**: A is still parent of B and C, and B is still parent of D.

**Do not compare only label sets.** For instance, tree A→B→C and a tree where A has two children B, C both have label set {A,B,C}, yet their parent–child relationships differ so they are not the same unordered tree.

### Python Code: Labeled Structural Signature

With comparable string labels, we can build a **recursive canonical signature** (*canonical representation*) from the tree structure:

```python
def canonical(node, ordered=True):
    child_forms = [canonical(ch, ordered) for ch in node.children]
    if not ordered:
        child_forms.sort()  # Ignore sibling order.
    return (node.label, tuple(child_forms))


p = Node("A", [
    Node("B", [Node("D")]),
    Node("C"),
])
q = Node("A", [
    Node("C"),
    Node("B", [Node("D")]),
])

print(canonical(p, ordered=True) ==
      canonical(q, ordered=True))     # False
print(canonical(p, ordered=False) ==
      canonical(q, ordered=False))    # True
```

The function above is an **illustration for finite, acyclic trees with string labels**, not an optimal algorithm suite for huge datasets. On deep trees, recursion can exceed call limits; sorting nested signatures carries substantial comparison cost. If you only want to compare **shape, ignoring labels**, construct the signature from child structures without storing `node.label`.

For an **unordered forest**, you must also ignore the order among root trees. One way to build a logical signature is to compute the unordered signature for each tree and then **sort the collection of root signatures**; if two components are identical, keep **both occurrences** rather than collapsing them into a deduplicated set.

### Serializing an Ordered Tree

A compact notation for the tree in Section 1 is:

```text
A(B(D,E),C(F))
```

When transmitting real data, avoid ambiguity with delimiters inside labels and preserve structure with an explicit format. For example, nested JSON representation for an ordered tree:

```python
import json


def to_nested(node):
    return [
        node.label,
        [to_nested(child) for child in node.children],
    ]


encoded = json.dumps(
    [to_nested(root) for root in forest],
    ensure_ascii=False,
)
print(encoded)
# [["A", [["B", [["D", []], ["E", []]]], ["C", [["F", []]]]]],
#  ["G", [["H", []]]], ["K", []]]
```

**This format stores root-tree order and child order.** If the logical object is an **unordered forest**, the same data can be written out in a different list order yet still represent the same forest. To make output files **deterministic across runs**, use a normalization rule (e.g., based on labels/IDs or structural signatures) rather than relying arbitrarily on set iteration order.

Another issue is **duplicate labels**: two nodes might both have label "B". Serializing by `label` still captures two distinct node positions in the nested tree, yet if you need to reference a specific node from elsewhere, a **stable ID** may be required. Display labels and node identifiers should not be conflated unintentionally.

## 11. Time and Space Analysis

Let:

- `n`: total number of nodes in the tree or forest;
- `r`: number of tree components;
- `d`: number of children of the node being operated on;
- `h`: relevant tree height, in edges.

For a valid forest, edge count `e=n-r`. Thus, visiting all nodes and parent–child links typically takes O(n) time.

| Operation | Representation/assumption | Typical time | Auxiliary space |
| --- | --- | --- | --- |
| Get root of a known tree | Stored root reference | **O(1)** | O(1) |
| Get i-th child | `children` is dynamic array and i valid | **O(1)** | O(1) |
| Get i-th child | `first_child/next_sibling` | **O(i)** | O(1) |
| Append child at end | Dynamic array has capacity or geometric growth | **O(1) amortized** | Potentially O(d) temporarily on resize |
| Insert child at index i | Dynamic array shifts trailing children | **O(d)** worst case | O(1) excluding buffer |
| Check direct child | Hash set of children, good hash | **O(1) average/expected** | O(1) |
| Find node by label without index | Traverse all nodes if needed | **O(n)** worst case | Depends on traversal |
| DFS or BFS over entire forest | Valid forest, each edge inspected once | **O(n)** | O(n) worst case |
| Count nodes in entire forest | No size metadata stored | **O(n)** | Potentially O(n) |
| Count tree components | Maintaining `roots` list | **O(1)** if length available | O(1) |
| Merge r trees under new root | Create list of r child refs | **O(r)** | O(r) for children list |
| Detach subtree given parent & index | Remove entry from children array | **O(d)** worst case | O(1) excluding buffer |
| Check subtree move for cycles | No ancestor index | Potentially **O(k)** on k-node subtree | Depends on traversal |

**Do not confuse O(1) link modification with O(1) total operation.** If you must find the parent, verify tree membership, detect descendants, or update size counters at every ancestor, total cost can be much higher.

### Subtree Size and Height

A node can store `subtree_size` and `height` metadata:

\[
\operatorname{subtree\_size}(v)
=1+\sum_{c\in children(v)}\operatorname{subtree\_size}(c).
\]

\[
\operatorname{height}(v)=
\begin{cases}
0, & \text{if }v\text{ has no children},\\
1+\max_{c\in children(v)}\operatorname{height}(c), & \text{otherwise}.
\end{cases}
\]

For a forest, total node count is the sum of `subtree_size` at the roots; maximum height across components is `max(height(root))` if non-empty. For an empty forest, define the height value separately (typically undefined or by app convention).

**Reordering children does not change size or height.** However, attaching or detaching subtrees can change this metadata along the ancestor path; if cached, update them to avoid returning stale data.

### Representation Memory

A forest with n nodes and r trees has n−r parent–child links. A `children` representation using lists at each node stores a total of **n−r child references**, plus n node objects and per-list metadata. Hence, model memory is typically **O(n)** excluding arbitrarily sized payloads and assuming spare capacity is reasonably bounded.

`first_child/next_sibling` uses at most two link references per node, also O(n). `parent[]` uses n parent entries and a root list. A hash-set children collection can add significant hash-table overhead; actual footprint depends on child count per node and allocator behavior.

**Do not claim every tree representation takes O(1) space** just because one node has few children. Total node count n can still be huge, and node payloads can occupy many more bytes than links.

## 12. Applications, Structure Choice, and Common Pitfalls

### 12.1. When Does Sibling Order Actually Matter?

| Application | Typically suitable model | Reason |
| --- | --- | --- |
| **DOM trees / UI hierarchies** | Ordered tree | Child order can affect layout, interaction, and accessibility |
| **Expression syntax trees** | Tree with fixed child positions | Left/right operands or argument order can change meaning |
| **Multi-level menus** | Ordered tree when display order matters | Need to move items up/down and insert by position |
| **Team/department hierarchies** | Unordered tree if peer order does not matter | Superior/subordinate relations are the primary data |
| **Folders and multiple drives** | Rooted forest; child order per contract | Multiple roots can exist, each folder holds child items |
| **Graph adjacency lists** | Not automatically a tree | A vertex can have multiple incoming paths and cycles |
| **Binary heap structure** | Binary tree with left/right positions | Must also satisfy heap property and specific shape rules |

**Note on directories:** a file system with *symbolic links*, hard links, or mounts can create a reference graph more complex than a pure tree. A forest model fits if we restrict to **ownership/path hierarchy under a chosen convention**, rather than blindly following every link type and assuming acyclicity.

### 12.2. Common Design Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Using a set while requiring the i-th child | No reliable notion of i-th position | Use a list or define an auxiliary ordering |
| Using a list while comparing unordered trees by position | Treats equivalent trees as different | Compare via relations/canonicalization independent of child permutations |
| Putting the same Node object in two parents' children | Creates multiple parents, breaks tree model | Transfer ownership, clone node/tree, or use a graph if sharing is intentional |
| Attaching a node as a child of its descendant | Creates a cycle | Check ancestor relationships before linking |
| Forgetting to remove an old root from `roots` when attaching under a parent | Root list becomes stale | Update root set together with parent–child links |
| Confusing BSTs with ordered trees | Imposes key comparison where none is required | Separate child-position constraints from key constraints |
| Counting an r-tree forest as a single tree | Wrongly uses n−1 edges | A forest has n−r edges |
| Unspecified traversal on an unordered tree while expecting fixed output | Tests fail due to different listing orders | Pick an explicit sort order or compare order-independently |
| Using inorder on an n-ary tree without defining it | Ambiguous result | Use preorder/postorder/BFS or specify extended inorder |
| Automatically dropping all leaves when deleting a parent | Loses more data than specified | Specify whether to delete subtree, promote children, or split into a forest |
| Treating node name/label as a unique identifier | Accidentally merges two nodes with the same label | Use IDs or object identity when needed |

### 12.3. Binary Trees Require Distinguishing Left and Right Positions

A node in a **binary tree** has at most two child positions: `left` and `right`. These two configurations:

```text
   A              A
  /                \
 B                  B
```

are **different** in the binary tree model: B is on the left in the first configuration and on the right in the second. Simply having "a children list containing one element B" is insufficient to distinguish them unless **left/right positions** or empty slots are recorded.

This highlights a subtle point: **an ordered binary tree does not just have two children when both are present**, it also distinguishes **missing left child** from **missing right child**. When converting to first-child/next-sibling, understand that **the two pointers encode two different relationships** and cannot arbitrarily replace a domain binary tree's left/right fields.

### 12.4. Model Selection Checklist

Before deciding on an ordered tree, unordered tree, or forest, answer:

1. **How many roots?** A single root or multiple independent components?
2. **Are roots already identified?** If the data is an acyclic undirected graph, pick a root per component when parent/children are needed.
3. **Do sibling positions carry meaning?** Need to swap, insert before/after, or serialize preserving order?
4. **Can a node have multiple parents?** If so, the problem is a DAG/graph, not a basic tree.
5. **Which operations must be fastest?** Get i-th child, check direct child, find parent, full traversal, split/merge subtrees?
6. **Are labels and IDs distinct?** Two nodes with the same label may need to exist independently.
7. **When deleting a node, what happens to its children?** Delete entire subtree, promote to parent, or detach subtrees into a forest?
8. **If output must be deterministic across runs, how is order defined?** Do not rely on incidental hash-set iteration order.

## 13. Self-Check Exercises

### Exercise 1 — Same Parent–Child Relations, Different Order?

Given tree P rooted at A, `children(A)=[B,C]`, `children(B)=[D]`. Tree Q rooted at A, `children(A)=[C,B]`, `children(B)=[D]`. Nodes with the same label represent corresponding positions and have no other children.

**Question:** Are P and Q considered the same ordered tree? The same labeled unordered tree?

**Answer:** **Not the same ordered tree**, because A's first child differs. **Same labeled unordered tree**, because the relationships A→B, A→C, and B→D still match.

### Exercise 2 — Computing Forest Edge Count

An undirected forest has 14 vertices and 4 connected components, each a tree. How many edges does the forest have? If an acyclic graph has 12 vertices and 9 edges, how many components does it have?

**Answer:** For `n=14, r=4`, there are `e=n-r=10` edges. For `n=12, e=9`, component count is `r=n-e=3`. The formula applies only when the data is truly an **acyclic forest**.

### Exercise 3 — Parent, Roots, and Depth

Given parent array:

```text
ID:       0  1  2  3  4  5  6
parent:  -1  0  0  1  1  2 -1
```

Identify the roots, children of node 0, depth of node 5 (in edges), tree count, and edge count.

**Answer:** Roots are **0 and 6**; direct children of 0 are **1 and 2**; path to 5 is 0→2→5 so depth(5)=2. With `n=7, r=2`, there are `e=7-2=5` edges. **The parent array does not automatically store order** between children 1 and 2.

### Exercise 4 — Traversing an Ordered Tree

Given the tree:

```text
      A
    /   \
   B     C
  / \     \
 D   E     F
```

Write the **preorder**, **postorder**, and **level-order BFS** outputs, with left-to-right child order.

**Answer:**

- Preorder: **A, B, D, E, C, F**.
- Postorder: **D, E, B, F, C, A**.
- BFS: **A, B, C, D, E, F**.

If this is an unordered tree with no additional child-sorting rule, these three sequences are simply **one valid traversal order among others**, not necessarily the sole required output.

### Exercise 5 — One or Multiple Ways to BFS a Forest?

Ordered forest `[T_A,T_G]`, where T_A has root A, two children B,C, and B has child D; T_G has root G and child H. How does BFS output differ when **finishing each tree in turn** versus **putting all roots in the initial queue**?

**Answer:**

- Per-tree BFS: **A, B, C, D, G, H**.
- Multi-source BFS: **A, G, B, C, H, D**.

Both match a **corresponding specification**. Saying "BFS on a forest" alone is not enough to determine a single output sequence.

### Exercise 6 — First-Child / Next-Sibling

Node A has three ordered children `[B,C,D]`. Node B has two children `[E,F]`. Write the required `first_child` and `next_sibling` links.

**Answer:**

```text
A.first_child = B
B.next_sibling = C
C.next_sibling = D
D.next_sibling = null

B.first_child = E
E.next_sibling = F
F.next_sibling = null
```

Nodes C, D, E, F have no children so their `first_child=null`. Node A has no siblings in an independent tree so `A.next_sibling=null`.

### Exercise 7 — Removing a Root, Recounting Components

A forest has three components rooted at `[A,G,K]`, where A has two direct children B and C. If **only node A is removed** while keeping the two subtrees rooted at B and C, what are the new roots? How does the component count change?

**Answer:** For an ordered forest, the new root list can be **[B,C,G,K]** by replacing A with A's children. Component count increases from 3 to `3-1+2=4`. Descendant nodes under B and C remain intact.

### Exercise 8 — Detaching a Subtree

Tree `A(B(D,E),C(F))` is represented with children lists. If the entire subtree rooted at B is detached from A while keeping all nodes, what is the new structure? Are the three nodes B, D, E deleted?

**Answer:** We get a **two-tree forest**: `A(C(F))` and `B(D,E)`. No nodes are destroyed when the operation is **subtree detachment**; only edge A→B is removed. If `parent(B)` exists, set it to null and update the root list.

### Exercise 9 — Recognizing a DAG Instead of a Tree

Two roots A and B both hold a link to **the same node object X**. Is this structure a valid rooted forest? If the label X is the same yet they are **two independent node objects**, does the conclusion change?

**Answer:** When the same object X belongs to both components, **it is not a forest**, because X has two parents and two trees share a node. If there truly are **two distinct X objects**, each node belongs to only one tree and the structure can be a valid forest. **Duplicate label values do not mean duplicate node identities.**

### Exercise 10 — Not Confusing Ordered Trees with BSTs

A node holds value 50 and has three ordered children `[80,10,30]`. Is that tree a valid ordered tree? Can it be concluded to be a binary search tree?

**Answer:** **Yes**, a general ordered tree can have three children in any specified order. **It cannot be treated as a BST**, because a BST has at most two left/right slots and must satisfy key-comparison constraints.

### Exercise 11 — Height and Sibling Order

A tree has root A, two children B,C; B has two leaves D,E; C has no children. What is A's height in edges? If `children(A)=[B,C]` is changed to `[C,B]`, does the height change?

**Answer:** The longest path from A to D or E has **2 edges**, so height(A)=2. Changing sibling order **does not change height**, node count, edge count, or parent–child relationships.

### Exercise 12 — Choosing a Representation by Operation

A document editor must frequently access the **i-th child** of a section and insert new items at arbitrary positions; item order must be preserved. Among dynamic-array `children`, hash-set `children`, and first-child/next-sibling, which is the most reasonable starting choice?

**Answer hint:** **Dynamic array of children** is the natural choice because it preserves order and provides O(1) indexed access. Middle insertions may shift O(d) elements, yet a hash set has no i-th position, and first-child/next-sibling usually traverses O(i) to reach a child by index. When d is very large with constant middle insertions, consider a specialized sequence structure.

### Exercise 13 — Empty Forests and Isolated Single Nodes

In a forest with no nodes, what are the tree count and edge count? If a childless node K is added as an independent tree, how do the quantities change?

**Answer:** For an empty forest, `n=0, r=0, e=0`, and `e=n-r` still holds. After adding K: `n=1, r=1, e=0`. K is both **root** and **leaf**, and tree K's height is 0 under the edge-counting convention.

---

**Key takeaway:** **Ordered trees** treat child positions as data; **unordered trees** only care about parent–child relationships and do not treat sibling permutations as logical structural changes. A **forest** consists of multiple disjoint trees, which may or may not have roots and inter-component ordering per specification. For a forest with n nodes and r components, **the edge count is n−r**. When implementing, choose a representation suited to your operations, maintain **one parent per non-root node**, **no cycles**, **no node sharing across trees**, and specify whether **sibling order matters** before traversing, comparing, merging, or splitting trees.
