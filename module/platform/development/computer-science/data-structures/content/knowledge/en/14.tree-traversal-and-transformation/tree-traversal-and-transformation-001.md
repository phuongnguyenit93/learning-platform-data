# Preorder, Inorder, Postorder, and the Meaning of Node Processing Order

In the **Tree Traversal and Transformation** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, once you know a tree is built from nodes and parent–child links, you need to answer the question: **Should the parent node be processed before, between, or after its child nodes?** On the same tree, simply changing when the node is processed yields three different traversal orders: **preorder**, **inorder**, and **postorder**.

These are not merely three ways to print a list of nodes. The traversal order determines which data is **already available** at the time of processing: information from the parent, the result of the left subtree, or the results of both subtrees. Choosing the right order makes it straightforward to write and prove algorithms for computing height, evaluating expressions, copying or transforming trees, querying search trees, and freeing structures.

This lesson uses an **ordered left/right binary tree** as its main model. We will analyze invariants, write recursive and iterative Python code, compare time/space complexity, and connect with arrays, linked lists, stacks, queues, hash tables, heaps, and graphs to determine when each traversal order fits best.

## 1. Binary Trees and the Meaning of Left/Right Order

A **binary tree** is a hierarchical structure in which each node has at most **two child slots**: `left` and `right`. Each slot can hold another node or be empty. Under the standard tree model, a node cannot be the child of multiple parents, and there are no cycles.

We will use the following sample tree throughout this lesson:

```text
                    A
                  /   \
                 B     C
                / \     \
               D   E     F
```

The links are:

- `A.left = B` and `A.right = C`.
- `B.left = D` and `B.right = E`.
- `C.left = None` and `C.right = F`.
- `D`, `E`, and `F` are **leaves**: they have no children.

The tree has six nodes. The **left-before-right** order is part of the specification; swapping the two children does not preserve the traversal order, even though the set of values remains `{A,B,C,D,E,F}`.

### 1.1. Foundational Concepts

| Concept | Meaning in this lesson |
|---|---|
| **Root** | The top/initial node of the tree: `A`. |
| **Parent** | A node with a link leading to a child node; `B` is the parent of `D` and `E`. |
| **Left subtree** | The tree starting from `node.left`, which may be empty. |
| **Right subtree** | The tree starting from `node.right`, which may be empty. |
| **Leaf** | A node with neither child. |
| **Depth** | The number of edges from the root to the node; the root has depth 0. |
| **Height** | In this lesson, `h` is the **number of nodes on the longest path from the root to a leaf**; an empty tree has `h=0`, and a single-node tree has `h=1`. |
| **Visit / process a node** | The work performed at a node: recording a value, summing, checking a condition, updating structure, etc. |

The definition of height should be stated explicitly. Some references define height as the **number of edges** on the longest path, which can differ by exactly one from the convention `h` used here. The Big-O conclusions remain unchanged.

### 1.2. Structural Invariants Before Traversal

For a standard linked tree:

1. `root` may be `None` (an empty tree).
2. Every node in the tree is reached via **a single path from the root**.
3. There are no cycles pointing back to an ancestor.
4. A node is identified by **object/node identity**, not solely by value: two distinct nodes may share the same value `5`.
5. Left and right child positions remain stable during traversal, unless the algorithm has an explicit transformation rule.

If the links form a **graph with cycles** or **subtrees shared across multiple parents**, pure tree-traversal code may loop infinitely or process the same object multiple times. In such cases, the semantics must be redefined, and a `visited` set may be needed as in graph traversal.

## 2. Three DFS Rules on the Same Node

Preorder, inorder, and postorder are all forms of **depth-first traversal (DFS)** on a binary tree. The difference lies in when `visit(node)` is invoked relative to the two subtrees.

| Traversal type | Rule | Pattern | When the parent node is processed |
|---|---|---|---|
| **Preorder** | **Node → Left → Right** | Preorder / NLR | Before processing either subtree. |
| **Inorder** | **Left → Node → Right** | Inorder / LNR | After the left subtree and before the right subtree. |
| **Postorder** | **Left → Right → Node** | Postorder / LRN | After processing both subtrees. |

The letter `N` stands for processing the **current node** (*node*), `L` stands for traversing the **left subtree** (*left*), and `R` stands for traversing the **right subtree** (*right*).

### 2.1. Results on the Sample Tree

```text
                    A
                  /   \
                 B     C
                / \     \
               D   E     F

Preorder:  A → B → D → E → C → F
Inorder:   D → B → E → A → C → F
Postorder: D → E → B → F → C → A
```

**Manual check:**

- Preorder processes `A` immediately, then the entire `B` subtree, then the `C` subtree.
- Inorder processes the entire `B` subtree, then `A`, then the entire `C` subtree.
- Postorder finishes the `B` subtree and the `C` subtree first, and finally processes `A`.

All three results perform **exactly six node visits**. Changing the order neither drops nor duplicates nodes if the algorithm is correct and the tree is not modified during traversal.

### 2.2. Single Leaf or Empty Tree

A leaf node `D` has two empty subtrees. All three orders simply produce `D`. For `root=None`, there is nothing to process. These are the **base cases** of the recursive algorithm.

## 3. Preorder Traversal: Process the Parent, Then Pass Down to Children

Rule:

```text
preorder(node):
    if node is empty: return
    visit(node)
    preorder(node.left)
    preorder(node.right)
```

**Meaning:** at the moment `visit(node)` runs, we have arrived at the parent node but **have not yet processed its subtrees** with the same algorithm. This fits **top-down** tasks, where a decision or context from the parent needs to be passed down to its children.

### 3.1. Illustration of Call Order

```text
preorder(A)
  visit A
  preorder(B)
    visit B
    preorder(D)
      visit D
    preorder(E)
      visit E
  preorder(C)
    visit C
    preorder(F)
      visit F

Result: A, B, D, E, C, F
```

Each time the algorithm enters a node, it processes that node immediately and goes all the way down the left branch first. Only after finishing the left branch does it move to the right branch.

### 3.2. Suitable Use Cases

- **Printing a hierarchical outline:** printing a directory before printing the items inside it, or displaying an organizational chart parent-first.
- **Passing attributes from parent to child:** computing paths from the root, depth, inherited permissions, or coordinate transforms in a scene graph.
- **Initializing or cloning the parent node first:** allocating the new node before building its subtrees in turn.
- **Prefix notation:** operators are written before their operands in an expression tree.

Example recording `(value, depth)` pairs in preorder:

```python
def preorder_with_depth(root):
    result = []

    def walk(node, depth):
        if node is None:
            return
        result.append((node.value, depth))
        walk(node.left, depth + 1)
        walk(node.right, depth + 1)

    walk(root, 0)
    return result
```

For the sample tree, the result is:

```text
[("A",0), ("B",1), ("D",2), ("E",2), ("C",1), ("F",2)]
```

The parent's `depth` must be known before computing `depth+1` for its children. Thus, preorder traversal naturally reflects a **parent → child information flow**.

### 3.3. Not Every Tree Task Should Use Preorder

If you need to know the **subtree height** or the total number of **already processed nodes in both subtrees**, that result is not yet available when visiting the parent in a standard single-pass preorder traversal. You could design another algorithm or run an additional traversal, but **postorder** is the more natural fit.

## 4. Inorder Traversal: Process the Parent Between Left and Right

Rule:

```text
inorder(node):
    if node is empty: return
    inorder(node.left)
    visit(node)
    inorder(node.right)
```

**Meaning:** when the node is processed, its entire left subtree has already been traversed, while its right subtree has not yet been traversed. This order is fundamental for **binary search trees (BSTs)** and infix expression formatting.

### 4.1. Trace on the Sample Tree

```text
inorder(A):
    inorder(B):
        inorder(D): visit D
        visit B
        inorder(E): visit E
    visit A
    inorder(C):
        inorder(None): do nothing
        visit C
        inorder(F): visit F

Result: D, B, E, A, C, F
```

### 4.2. Why Does Inorder on a BST Yield Keys in Sorted Order?

A **valid BST** with distinct keys under this example's policy maintains the invariant:

- Every key in `node`'s left subtree is **less than** `node.key`.
- Every key in `node`'s right subtree is **greater than** `node.key`.
- Both subtrees also satisfy the BST invariant.

When traversing **Left → Node → Right**, we encounter the smaller keys first, then the key at the node, and then the larger keys. Applying the same reasoning to every subtree produces the keys in **ascending order**.

BST example:

```text
                       8
                     /   \
                    3     10
                   / \      \
                  1   6      14
                     / \     /
                    4   7   13

Inorder:
1 → 3 → 4 → 6 → 7 → 8 → 10 → 13 → 14
```

This property comes from the **BST invariant combined with inorder**, not because inorder itself "sorts" data.

**Counterexample:** on the letter tree `A/B/C/D/E/F` from the beginning of the lesson, inorder produces `D,B,E,A,C,F`, which is not alphabetical order. If a binary tree does not satisfy the search-tree invariant, inorder **does not guarantee sorted output**.

### 4.3. When to Use Inorder?

- Outputting BST keys **in sorted order** without making a copy and sorting it.
- Retrieving the **minimum / successor / maximum** element of a search tree.
- Traversing a key range by **pruning** irrelevant branches in a BST.
- Generating the **infix** form of a binary expression tree.

For expressions, raw inorder is not enough to preserve meaning when operator precedence matters. For instance, `A + B * C` and `(A + B) * C` may require parentheses when rendered. A later section shows how to generate **parenthesized** infix expressions.

### 4.4. Inorder Has No Single Standard Meaning for Multi-Way Trees

Preorder and postorder extend naturally to **trees with ordered child lists**: process the parent before all children or after all children.

For **inorder**, you must know **between which subtrees to process the parent**. In a binary tree, that position is uniquely determined by the two left/right branches. For a node with 3, 4, or more children, there is no single default inorder rule shared across all literature and APIs.

## 5. Postorder Traversal: Finish Children Before Processing the Parent

Rule:

```text
postorder(node):
    if node is empty: return
    postorder(node.left)
    postorder(node.right)
    visit(node)
```

**Meaning:** at the moment `visit(node)` runs, both subtrees have already been processed. You can use the results computed from the children to build the parent node's result. This is **bottom-up** thinking.

### 5.1. Trace on the Sample Tree

```text
postorder(A):
    postorder(B):
        postorder(D): visit D
        postorder(E): visit E
        visit B
    postorder(C):
        postorder(F): visit F
        visit C
    visit A

Result: D, E, B, F, C, A
```

### 5.2. Subtree Aggregation Problems

The height (measured in number of nodes) of a binary tree satisfies:

\[
height(node)=
\begin{cases}
0,& node=None,\\
1+\max(height(node.left),height(node.right)),& node\ne None.
\end{cases}
\]

We need the height of both the left and right subtrees **before computing the parent's height**. The natural recursive code is:

```python
def height(root):
    if root is None:
        return 0

    left_height = height(root.left)
    right_height = height(root.right)
    return 1 + max(left_height, right_height)
```

The `return` step at the parent node happens **after** both recursive calls finish, matching the postorder idea.

Similarly, if nodes store numbers:

\[
sum(node)=node.value+sum(node.left)+sum(node.right).
\]

`sum(None)=0`. There is no need to re-traverse the tree for each parent node; a single postorder pass computes the result in Θ(n) time.

### 5.3. Suitable Use Cases

- Computing **size, sum, height, or optimal values** for each subtree.
- **Evaluating expression trees:** operands must be evaluated before applying the parent operator.
- **Deleting/freeing subtrees:** processing child nodes before releasing the parent node, especially in languages with manual memory management.
- **Bottom-up tree transformations:** merging, simplifying expressions, computing aggregated attributes, or compressing trees.
- Generating **postfix (RPN) expressions**, where operators follow their operands.

Not every postorder algorithm needs to **build an array of the traversal order**. Many algorithms compute a value and return it up through recursive calls, using the call stack as the control structure.

## 6. Baseline Python Implementation: One Tree, Three Orders

To observe them directly, let us define a generic binary tree node. `value` can be a string, number, or expression token; the traversal examples only read values.

```python
from __future__ import annotations
from dataclasses import dataclass
from typing import Iterator


@dataclass(slots=True)
class Node:
    value: object
    left: Node | None = None
    right: Node | None = None


def preorder(root: Node | None) -> Iterator[object]:
    if root is None:
        return
    yield root.value
    yield from preorder(root.left)
    yield from preorder(root.right)


def inorder(root: Node | None) -> Iterator[object]:
    if root is None:
        return
    yield from inorder(root.left)
    yield root.value
    yield from inorder(root.right)


def postorder(root: Node | None) -> Iterator[object]:
    if root is None:
        return
    yield from postorder(root.left)
    yield from postorder(root.right)
    yield root.value


root = Node(
    "A",
    Node("B", Node("D"), Node("E")),
    Node("C", None, Node("F")),
)

assert list(preorder(root)) == ["A", "B", "D", "E", "C", "F"]
assert list(inorder(root)) == ["D", "B", "E", "A", "C", "F"]
assert list(postorder(root)) == ["D", "E", "B", "F", "C", "A"]

assert list(preorder(None)) == []
assert list(inorder(None)) == []
assert list(postorder(None)) == []
```

Here we use **generators** (`yield`) instead of collecting every element into a list right away. The caller can consume results as a stream, for example:

```python
for label in preorder(root):
    print(label)
```

This avoids creating a **list of `n` values** when each value only needs to be processed once. Still, a recursive generator keeps the active call frames along the path from the root to the current node: coordination memory is O(h), not O(1) for every tree shape.

### 6.1. Do Not Confuse Value with Node Identity

Suppose both the left child and right child of the root have `value=5`. The algorithm must still visit **two distinct nodes**. If you write a traversal that deduplicates based on a set of seen values, you can skip valid nodes.

In a proper tree, **no visited set is needed** because every node has a single path from the root. `visited` is normally for graphs with cycles or shared node links, and using it also changes semantics if every **occurrence** in a shared structure must be processed.

## 7. Non-Recursive Traversal: Managing the Stack Manually

Recursion is easy to read, but on a deep tree the number of call frames can grow large. We can convert DFS algorithms into loops using an **explicit stack**. Choosing the push order is critical because a stack follows **LIFO**.

### 7.1. Preorder Using One Stack

We want `Node → Left → Right`. After popping a node from the stack, we need to enter **left first**. Therefore, we must **push the right child before pushing the left child**:

```python
def preorder_iter(root):
    if root is None:
        return

    pending = [root]
    while pending:
        node = pending.pop()
        yield node.value

        if node.right is not None:
            pending.append(node.right)
        if node.left is not None:
            pending.append(node.left)


assert list(preorder_iter(root)) == list(preorder(root))
```

For example, when popping `A`, the stack receives `C` first and then `B`; due to LIFO, `B` is popped first. If you reverse the push order, you get **Node → Right → Left**, not the defined preorder.

**Stack invariant:** the waiting nodes in `pending` are the roots of unprocessed subtrees; the top of the stack is the next node to process to produce the exact preorder sequence.

### 7.2. Inorder Using a Stack and a `current` Pointer

Inorder traversal requires going **all the way down the left branch** before processing the parent node. A loop can simulate that behavior:

```python
def inorder_iter(root):
    pending = []
    current = root

    while current is not None or pending:
        while current is not None:
            pending.append(current)
            current = current.left

        current = pending.pop()
        yield current.value
        current = current.right


assert list(inorder_iter(root)) == list(inorder(root))
```

Step-by-step meaning:

1. Go all the way left, saving ancestors we need to return to.
2. When there is no left child left, pop the nearest ancestor and process it.
3. Move to the right subtree of the node just processed.
4. Repeat until there is no current node and the stack is empty.

**Stack invariant:** a node on the stack has not yet been processed, and we are currently processing / have already processed its left subtree before returning to that node.

### 7.3. Postorder Using `(node, ready)` Pairs

For `Left → Right → Node`, we cannot process a node the first time it is popped. One clear approach is to put nodes on the stack with **two states**:

- `ready=False`: we still need to schedule processing of both subtrees first.
- `ready=True`: both subtrees have already had their turn, so the node can now be processed.

```python
def postorder_iter(root):
    if root is None:
        return

    pending = [(root, False)]

    while pending:
        node, ready = pending.pop()

        if node is None:
            continue

        if ready:
            yield node.value
        else:
            # Push "process node" first so it sits below the child tasks.
            pending.append((node, True))
            pending.append((node.right, False))
            pending.append((node.left, False))


assert list(postorder_iter(root)) == list(postorder(root))
```

Because of LIFO, the left-child task ends up on top, followed by the right-child task, and finally `(node, True)`. This is an explicit version of the **LRN** order.

This approach does not modify the tree structure; auxiliary memory is O(h) for a binary tree of height `h`, counting pending tasks. If you store **all results in a list**, add O(n) output memory.

### 7.4. "Non-Recursive" Does Not Automatically Mean O(1) Memory

A loop using an explicit stack typically holds O(h) waiting entries, similar to the call frames of the recursive version. It avoids the language's recursion limit and gives explicit progress control, but it does not automatically reduce memory cost to O(1).

Specialized techniques such as **Morris traversal** reuse temporary links inside the tree to reduce auxiliary memory to O(1) for certain traversals. However, that technique **temporarily mutates pointers**, requires exact restoration even under errors, and is unsuitable for immutable trees or concurrent readers. You do not need it to understand the three fundamental orders.

## 8. Correctness Proof and Complexity

### 8.1. Proof by Structural Induction

For each recursive algorithm, consider a tree `T` with root `r`, left subtree `L`, and right subtree `R`.

**Base case:** an empty tree has no nodes, and the algorithm emits no values; this holds for any order.

**Inductive hypothesis:** the recursive calls on `L` and `R` produce the exact desired order for each subtree.

**Inductive step:**

- Preorder emits `r`, then the preorder result of `L`, then the preorder result of `R`: exact NLR.
- Inorder emits the inorder of `L`, then `r`, then the inorder of `R`: exact LNR.
- Postorder emits the postorder of `L`, then the postorder of `R`, then `r`: exact LRN.

The three parts share no nodes in a valid tree; hence every node is processed exactly once, in the right order. For the iterative versions, the stack stores the exact **remaining work** in the reverse order of LIFO pops; each step can be matched against the corresponding recursive call.

### 8.2. Time

Let `n` be the number of nodes. When processing one node takes O(1):

\[
T(n)=T(n_L)+T(n_R)+O(1),
\]

where `n_L+n_R=n-1`. Because each node generates only a constant amount of work, the total time for all three traversal types is:

\[
\boxed{T(n)=\Theta(n)}.
\]

This applies to both the recursive and iterative versions shown above, assuming the visit operation is simple. If `visit(node)` copies a long string, searches a large list, or sorts data, you must **add the separate cost** of that processing.

If the goal is to **output `n` values**, outputting them also requires Ω(n) work and O(n) result space if all are kept in memory.

### 8.3. Auxiliary Memory and Tree Height

| Tree shape | Height `h` (in nodes) | Recursive / explicit stack | Total traversal time |
|---|---:|---:|---:|
| Empty tree | 0 | O(1) | O(1) |
| Single-node tree | 1 | O(1) | Θ(1) |
| Height-balanced binary tree | Θ(log n) | O(log n) | Θ(n) |
| Completely skewed chain (like a linked list) | Θ(n) | O(n) | Θ(n) |

The **auxiliary memory complexity is O(h)** for the algorithms in this lesson, excluding the output list. In the worst case `h=n`, memory can be O(n). For a height-balanced tree, memory is only O(log n).

Python enforces a recursion depth limit; on a very skewed tree, a recursive function can hit `RecursionError`. The iterative version managing an explicit stack avoids that call-frame limit, though it still allocates O(h) memory for pending nodes.

## 9. Postorder for Bottom-Up Property Computation

Subtree aggregation algorithms are a key illustration of why processing order matters. Let us apply this to the integer BST from Section 4.

### 9.1. Computing Node Count, Sum, and Height in One Pass

```python
def aggregate(root):
    """Return (node_count, value_sum, height_in_nodes)."""
    if root is None:
        return 0, 0, 0

    left_count, left_sum, left_height = aggregate(root.left)
    right_count, right_sum, right_height = aggregate(root.right)

    count = 1 + left_count + right_count
    total = root.value + left_sum + right_sum
    h = 1 + max(left_height, right_height)
    return count, total, h


bst = Node(
    8,
    Node(3, Node(1), Node(6, Node(4), Node(7))),
    Node(10, None, Node(14, Node(13))),
)

assert list(inorder(bst)) == [1, 3, 4, 6, 7, 8, 10, 13, 14]
assert aggregate(bst) == (9, 66, 4)
```

Each node makes recursive calls on its two children **once**, then combines the results in O(1). Thus total time is Θ(n), and auxiliary memory is O(h).

If instead you "call a function that traverses the entire subtree at every node to recount," you process the same nodes repeatedly. On a skewed tree, repeatedly recomputing subtree sizes like that can incur total work `1+2+\dots+n=\Theta(n^2)`. **Returning child results up to the parent** avoids redundant work.

### 9.2. Aggregating Differs from Printing Postorder

The `aggregate` function **does not print** nodes in the order `D,E,B,...`. It processes the subtrees before computing the result at the parent: that is the **algorithmic meaning of postorder**. A traversal algorithm does not have to produce a sequence of labels; it can produce a value, a state, or a new tree.

## 10. Preorder for Passing State Top-Down

Suppose each node has a weight and we want the sum of weights from the root to that node. When reaching a child, we must already know the path sum up to its parent.

```python
def root_to_node_sums(root):
    result = []

    def walk(node, inherited):
        if node is None:
            return

        current = inherited + node.value
        result.append((node.value, current))

        walk(node.left, current)
        walk(node.right, current)

    walk(root, 0)
    return result


numeric_tree = Node(
    5,
    Node(2, Node(1), Node(3)),
    Node(8),
)

assert root_to_node_sums(numeric_tree) == [
    (5, 5),
    (2, 7),
    (1, 8),
    (3, 10),
    (8, 13),
]
```

Here `inherited` is information from ancestors; `current` must be computed **before** being passed down to the two subtrees. Preorder fits this dependency direction.

If we change the requirement to "the sum of **all nodes in the subtree** at each position," we need to compute both subtrees first; that is a bottom-up problem suited to postorder.

### 10.1. When Both Top-Down and Bottom-Up Information Are Needed

Some complex problems require knowing:

- Information from a node's ancestors.
- Aggregated information within the subtree.
- Information from the part of the tree **outside** that subtree.

These may require **two passes**: a postorder pass to compute subtree information and a preorder pass to propagate information from parents. For example, *rerooting dynamic programming* on trees often uses this pattern. Do not force everything into a single order when data dependencies require multiple passes.

## 11. Expression Trees: Prefix, Infix, and Postfix

A classic application is the **expression tree**. Every binary operator is an internal node, and operands are leaves.

Consider the expression:

\[
(3+4)\times(5-2).
\]

Tree representation:

```text
                  *
                /   \
               +     -
              / \   / \
             3   4 5   2
```

The three traversal orders yield three notations:

| Traversal type | Token sequence | Expression form |
|---|---|---|
| **Preorder** | `* + 3 4 - 5 2` | **Prefix**: operator precedes both operands. |
| **Inorder** | `3 + 4 * 5 - 2` | **Infix**: operator lies between the two operands; needs **parentheses** to preserve tree structure. |
| **Postorder** | `3 4 + 5 2 - *` | **Postfix (RPN)**: operator appears after both operands. |

The raw inorder token string `3 + 4 * 5 - 2` **does not preserve the structure** if evaluated under standard precedence rules. The accurate infix form for this tree is:

```text
((3 + 4) * (5 - 2))
```

### 11.1. Implementation and Verification in Python

```python
expr = Node(
    "*",
    Node("+", Node(3), Node(4)),
    Node("-", Node(5), Node(2)),
)

prefix = " ".join(str(token) for token in preorder(expr))
postfix = " ".join(str(token) for token in postorder(expr))

assert prefix == "* + 3 4 - 5 2"
assert postfix == "3 4 + 5 2 - *"


def infix_tokens(node):
    if node is None:
        return

    if node.left is None and node.right is None:
        yield str(node.value)
        return

    if node.left is None or node.right is None:
        raise ValueError("Binary operator must have two children")

    yield "("
    yield from infix_tokens(node.left)
    yield f" {node.value} "
    yield from infix_tokens(node.right)
    yield ")"


assert "".join(infix_tokens(expr)) == "((3 + 4) * (5 - 2))"
```

Here we use a generator and `join` when emitting infix so we avoid repeatedly creating intermediate string copies via repeated concatenation. For tokens with total character length `L`, text output work also depends on `L`, not just the node count.

### 11.2. Evaluating an Expression with Postorder

Because an operator needs the values of its two operands, we evaluate the subtrees first:

```python
def evaluate_expression(node):
    if node is None:
        raise ValueError("Expression is missing a node")

    # Restricted example: leaves are integers, internal nodes are +, -, *.
    if node.left is None and node.right is None:
        if not isinstance(node.value, int):
            raise ValueError("Leaf must hold an integer")
        return node.value

    if node.left is None or node.right is None:
        raise ValueError("Binary operator must have both children")

    left_value = evaluate_expression(node.left)
    right_value = evaluate_expression(node.right)

    if node.value == "+":
        return left_value + right_value
    if node.value == "-":
        return left_value - right_value
    if node.value == "*":
        return left_value * right_value
    raise ValueError("Unsupported operator")


assert evaluate_expression(expr) == 21
```

The calculation is correct not because we **print** postfix notation, but because of the **dependency order**: the values of both subtrees are computed before applying the parent node's operator.

If division, exponentiation, or unary operators are allowed, operator type specifications and evaluation rules must be added. The example here intentionally restricts itself to three binary operators.

### 11.3. Postfix and Stacks

A postfix sequence can be evaluated with a **stack**: read tokens left to right, push operands; when encountering a binary operator, pop the **right operand first**, then the left operand, compute, and push the result. This shows the connection between tree traversal and linear structures.

```python
def evaluate_postfix(tokens):
    pending = []

    for token in tokens:
        if isinstance(token, int):
            pending.append(token)
            continue

        if len(pending) < 2:
            raise ValueError("Missing operand")

        right = pending.pop()
        left = pending.pop()

        if token == "+":
            pending.append(left + right)
        elif token == "-":
            pending.append(left - right)
        elif token == "*":
            pending.append(left * right)
        else:
            raise ValueError("Invalid operator")

    if len(pending) != 1:
        raise ValueError("Invalid postfix expression")
    return pending[0]


assert evaluate_postfix(list(postorder(expr))) == 21
```

With `n` tokens, the program reads each token once and performs a finite number of stack operations per token: O(n) time; maximum stack space is O(n) in the general case.

## 12. Tree Transformation: Operation Order Can Affect Correctness

In a **read-only** algorithm, all three orders visit the same set of nodes, differing only in output order. However, in a **structure-modifying** algorithm, when links are changed can determine whether you can still reach the subtrees.

### 12.1. Mirroring a Tree (Mirror)

Mirroring a binary tree means **swapping `left` and `right` at every node**. This can be done in postorder:

```python
def mirror_postorder(node):
    if node is None:
        return

    mirror_postorder(node.left)
    mirror_postorder(node.right)
    node.left, node.right = node.right, node.left


sample = Node(
    "A",
    Node("B", Node("D"), Node("E")),
    Node("C", None, Node("F")),
)

mirror_postorder(sample)

assert list(preorder(sample)) == ["A", "C", "F", "B", "E", "D"]

# Mirroring again restores the original order.
mirror_postorder(sample)
assert list(preorder(sample)) == ["A", "B", "D", "E", "C", "F"]
```

Here, each node waits until both subtrees **have already been mirrored** before swapping its two links. A preorder version can also be correct if it **swaps first and then recurses on the links after the swap**. The key point is not that "mirroring strictly requires postorder," but that **both subtrees are preserved completely during the operation**.

### 12.2. Detaching / Freeing Nodes

In a language with manual memory management, freeing an entire tree can process **children before the parent**:

```text
destroy(node):
    if node == null: return
    destroy(node.left)
    destroy(node.right)
    free(node)
```

If you call `free(node)` first and then try to read `node.left` or `node.right`, the program risks accessing freed memory. Postorder accurately reflects this dependency.

In Python, **clearing links does not mean freeing objects immediately**. Objects may still be referenced by other variables; reclamation timing depends on memory management. A simple example:

```python
def detach_subtree(root):
    if root is None:
        return

    detach_subtree(root.left)
    detach_subtree(root.right)

    root.left = None
    root.right = None
```

This function detaches child links bottom-up, but it should not be advertised as a `free` function that guarantees freeing every node in Python. Moreover, if the tree might be used elsewhere, mutating links creates observable side effects on shared references.

### 12.3. Avoid Mutating Links Currently Used for Traversal

Suppose an algorithm is running a preorder traversal:

```text
visit(node)          ← modifies node.left right here
walk(node.left)      ← may no longer be the original subtree
walk(node.right)
```

If `visit` replaces or deletes the left child, nodes from the old subtree can be skipped. If `visit` creates a cycle, the algorithm can even loop infinitely.

How to handle this depends on the specification:

- **Traverse over an initial snapshot:** save references to the children before modifying if you still need to process them; or create a structural copy when isolation is required.
- **Traverse the post-transformation structure:** explicitly design when swaps happen and the order in which new children are visited.
- **Construct a new immutable tree:** compute and return the resulting node instead of mutating the source tree in place.
- **Delete/prune subtrees:** clearly specify whether branches still need to be visited after pruning.

You cannot assume that changing `preorder` to `postorder` will automatically fix all mutation bugs. Write down the transformation's invariant and check exactly which links will still be read after each operation.

## 13. Preorder for Serializing Tree Structure

If you only store the preorder sequence of **values**, you generally **cannot uniquely reconstruct** the shape of an arbitrary binary tree.

Consider two trees:

```text
Tree 1:           Tree 2:

    A               A
   /                 \
  B                   B

Both have preorder: A, B
```

Therefore, to serialize an arbitrary tree using preorder, you can also store **markers for empty child positions**.

### 13.1. Preorder with Null Child Markers

```python
def serialize_preorder(node):
    if node is None:
        yield None  # Marker: no node at this position.
        return

    if node.value is None:
        raise ValueError("This example reserves None as the empty-child marker")

    yield node.value
    yield from serialize_preorder(node.left)
    yield from serialize_preorder(node.right)


encoded = list(serialize_preorder(root))
assert encoded == [
    "A", "B", "D", None, None, "E", None, None,
    "C", None, "F", None, None,
]
```

Every node has exactly two child slots, even if one slot is empty. For a binary tree with `n` nodes, the value + null-marker representation contains `n` node values and `n+1` empty-child markers, i.e., **`2n+1` tokens**. This is O(n) output data.

`None` is reserved as the marker in this example, so it cannot be used as a valid node payload without a separate **tag or escape** mechanism. In real formats, use a distinctly typed marker so it never collides with data.

### 13.2. Reconstructing the Tree in the Same Order

```python
def deserialize_preorder(tokens):
    iterator = iter(tokens)

    def build():
        try:
            value = next(iterator)
        except StopIteration as exc:
            raise ValueError("Missing tree structure token") from exc

        if value is None:
            return None

        left = build()
        right = build()
        return Node(value, left, right)

    reconstructed = build()

    # No trailing data may remain after constructing a tree.
    try:
        next(iterator)
    except StopIteration:
        return reconstructed

    raise ValueError("Trailing tokens after tree construction")


clone = deserialize_preorder(encoded)
assert list(preorder(clone)) == list(preorder(root))
assert list(inorder(clone)) == list(inorder(root))
```

Both serialize and deserialize take Θ(n) time in the number of nodes and O(h) stack memory when recursive, excluding the `2n+1` input or output tokens. For very deep trees, consider the recursion limit or an iterative format/algorithm.

If you are only given the **preorder and inorder** traversals of a tree with **pairwise distinct node values**, you can uniquely reconstruct the binary structure. However, if there are **duplicate values** or no way to distinguish node identities, uniqueness requires extra conditions; null markers are a direct way to encode the shape itself.

## 14. Distinguishing Pre/In/Postorder DFS from Level-Order Traversal

Another common tree traversal is **level-order traversal (BFS)**: visiting nodes in increasing order of depth, and within a level typically from left to right.

On the sample tree:

```text
                    A
                  /   \
                 B     C
                / \     \
               D   E     F

Level-order: A, B, C, D, E, F
Preorder:    A, B, D, E, C, F
```

### 14.1. BFS Using a Queue

```python
from collections import deque


def level_order(root):
    if root is None:
        return

    pending = deque([root])

    while pending:
        node = pending.popleft()
        yield node.value

        if node.left is not None:
            pending.append(node.left)
        if node.right is not None:
            pending.append(node.right)


assert list(level_order(root)) == ["A", "B", "C", "D", "E", "F"]
```

- Iterative DFS variants use a **stack** to prioritize going deep.
- BFS uses a **FIFO queue** to process layer by layer.
- Both generally take Θ(n) time.
- DFS uses O(h) auxiliary memory in the binary-tree implementations presented here.
- BFS uses O(w) queue memory at peak, where `w` is the maximum width of a level (in some queue analyses, waiting nodes may span two adjacent levels rather than one, which remains O(w) for binary trees since adjacent level sizes stay within a constant factor of `w`).

This connects directly to the **stack** and **queue** chapters: on the exact same tree, choosing LIFO or FIFO changes which nodes are prioritized for processing.

### 14.2. A Binary Tree Is Not a Binary Heap

A **binary heap** is usually stored in an **array** in level order to compute parent and child indices:

```text
left_child(i)  = 2*i + 1
right_child(i) = 2*i + 2
parent(i)      = (i-1)//2  for i > 0
```

This is the rule for a 0-indexed **complete binary tree** heap, not a formula for arbitrary linked trees.

A heap maintains a parent–child priority invariant, **not a BST invariant**. An inorder traversal of a heap **does not guarantee keys in ascending order**. If the goal is to repeatedly extract the smallest element, the heap `extract-min` operation is appropriate; do not expect a heap's inorder traversal to yield a sorted sequence.

### 14.3. Graphs and the Visited Set

A tree is a special case of a linked structure with no cycles and no shared children under our model. When traversing a **graph**, there may be:

- Cycles such as `A→B→C→A`.
- Multiple paths to the same vertex.
- Vertices unreachable from the starting point.

DFS/BFS on a graph usually maintains a **visited set**, implemented with a hash table or ID-indexed array, to avoid loops and handle reachable vertices properly. Complexity is then analyzed in terms of `V+E` rather than only node count `n` as in trees.

## 15. Guide for Choosing a Traversal Order by Goal

| Problem | Typical order choice | Core reason |
|---|---|---|
| Printing parent-before-child hierarchy | **Preorder** | Display/initialize parent before descending. |
| Passing depth, prefix path, inherited state | **Preorder** | Parent info is ready before processing children. |
| Iterating BST keys in ascending order | **Inorder** | BST invariant: left smaller than node, right larger than node. |
| Rendering parenthesized infix expressions | **Inorder**, plus parenthesizing logic | Operator sits between left and right subtrees. |
| Computing subtree size, sum, height | **Postorder** | Needs results from both children before computing parent. |
| Evaluating an expression tree | **Postorder** | Operands first, operator afterward. |
| Freeing a tree in manual-memory languages | **Postorder** | Use/process child links before freeing the parent. |
| Serializing a tree with null markers | **Preorder** | Record node then shape of both subtrees under a consistent rule. |
| Level-by-level traversal, shortest depth in unweighted tree | **Level-order/BFS** | Queue processes shallower levels first. |
| Updates needing info from both ancestors and subtrees | **Possibly multiple passes** | Postorder computes bottom-up, preorder propagates top-down. |

Do not pick an order merely because its name sounds fitting. **Write down the data dependencies explicitly**: what the parent node's result needs, when it is needed, and whether a node's action alters links that the rest of the traversal must visit.

## 16. Common Pitfalls

1. **Confusing NLR, LNR, and LRN.** Preorder: Node–Left–Right; inorder: Left–Node–Right; postorder: Left–Right–Node.
2. **Assuming all three orders produce the same sequence.** They usually share only the same *set of nodes* processed, not the same order.
3. **Assuming inorder is always sorted.** Sorted output holds only when the tree satisfies the appropriate BST invariant.
4. **Treating inorder as a universal rule for multi-way trees.** You must define where the parent is processed among multiple children.
5. **Picking preorder to compute subtree height without storing child results.** Aggregated values from both children are only complete after processing them.
6. **Using postorder for top-down state propagation without passing parameters.** Model the top-down dependency flow properly.
7. **Pushing left before right onto a preorder stack and expecting NLR.** Because of LIFO, it visits right first; push right first, then left.
8. **Skipping the `node is None` check.** On empty trees or missing children, accessing `node.left` unchecked causes errors.
9. **Ignoring recursion stack depth.** Time remains Θ(n), but a skewed tree can need O(n) stack space and exceed Python's recursion limit.
10. **Building a values list and forgetting output memory.** A generator can use O(h) coordination memory, whereas a result list of `n` values requires O(n) reference slots.
11. **Mutating subtrees during traversal without defining semantics.** This can skip nodes, repeat visits, or lose links to nodes.
12. **Using only node values as `visited` keys and dropping duplicates.** Distinct nodes are allowed to hold identical data.
13. **Applying tree algorithms to cyclic graphs.** This can loop infinitely; define `visited` and path rules.
14. **Generating infix expressions without parentheses and thinking they still represent the tree.** Operator precedence and associativity can alter meaning.
15. **Freeing the parent node first and then accessing children.** In manual-memory languages, this can be a use-after-free bug.
16. **Confusing BSTs and heaps.** Inorder traversal of a binary heap does not automatically produce ascending order.
17. **Repeatedly concatenating subtree result strings and ignoring cost.** Creating a new flattened string at every node can push total copying work to Θ(n²) on skewed trees; consider a builder or generator + `join`.
18. **Equating O(n) time with O(1) memory.** Time counts nodes processed; memory depends on height and how output is stored.

## 17. Self-Check

**Q1.** For tree `A` with left child `B` and right child `C`; `B` with left `D` and right `E`; `C` with right `F`, what is the preorder sequence?

**Answer:** `A,B,D,E,C,F`. Process root first, then finish the left subtree before the right subtree.

**Q2.** On the same tree, what are the inorder and postorder sequences?

**Answer:** Inorder: `D,B,E,A,C,F`. Postorder: `D,E,B,F,C,A`.

**Q3.** Why does inorder of a BST yield ascending data while inorder of an arbitrary binary tree might not?

**Answer:** A BST maintains left keys smaller than the node and right keys larger than the node in every subtree. Inorder traverses left–node–right exploiting that invariant; an arbitrary tree has no ordering relationship among positions.

**Q4.** To compute the height at each node from the results of both subtrees, which order should you use?

**Answer:** Postorder. The heights of both children must be known before computing `1+max(left_height,right_height)` at the parent.

**Q5.** To compute each node's depth while descending from the root, which traversal is easiest to express?

**Answer:** Preorder with a `depth` parameter passed from parent to child. Upon entering a node, record the current depth, then pass `depth+1` to both children.

**Q6.** Why must iterative preorder push the right child before the left child?

**Answer:** A stack pops the most recently pushed element first. Pushing right first and then left puts the left node on top so it is processed first.

**Q7.** A binary tree has `n` nodes and height `h`. How much time and auxiliary memory do the three basic traversals take?

**Answer:** Θ(n) time when each node visit is O(1); O(h) stack/recursion memory, excluding output storage. For a balanced tree, `h=Θ(log n)`; for a skewed tree, `h=Θ(n)`.

**Q8.** Why does the postfix expression `3 4 + 5 2 - *` evaluate to 21?

**Answer:** It computes `3+4=7`, `5-2=3`, and then `7*3=21`. Each expression tree operator is processed after both of its operands are available.

**Q9.** If you store only preorder `A,B`, can you uniquely reconstruct an arbitrary binary tree?

**Answer:** No. `A` could have `B` as its left child or as its right child; both have preorder `A,B`. You need additional structural information, such as markers for empty children, to reconstruct uniquely under the chosen format.

**Q10.** With `n` nodes, how many tokens does a preorder serialization with markers at all empty child slots contain?

**Answer:** `2n+1` tokens: `n` node values and `n+1` null markers in a valid binary tree.

**Q11.** When deleting a tree in a language that requires calling `free` on every node, why is postorder usually appropriate?

**Answer:** You need the parent's links to reach and process both subtrees before freeing the parent. Freeing the parent first and then reading `left/right` risks accessing invalid memory.

**Q12.** When swapping both children at every node to create a mirror image, is postorder mandatory?

**Answer:** No. Postorder is a natural option, but preorder can also be correct if you swap first and then continue along the new links. You must verify that no subtree is skipped or processed twice.

**Q13.** What auxiliary data structure distinguishes BFS on a tree from the three DFS traversals?

**Answer:** BFS uses a **FIFO queue** to prioritize nodes by level. Recursive or iterative DFS uses a **stack/LIFO** to go deep along branches. BFS auxiliary memory relates to width, while DFS relates to height in this tree model.

**Q14.** In a tree with two nodes carrying the same value `7`, should the second node be skipped just because value `7` was already seen?

**Answer:** No. Two distinct nodes can hold the same data; traversal must visit both. When traversing a graph with shared nodes, the visited set must track **node identity** or a clearly defined ID, not coincidentally equal payloads.

## Takeaways

- **Preorder (NLR): Node → Left → Right.** Ideal for processing parent before children, passing context top-down, displaying hierarchies, and prefix expressions.
- **Inorder (LNR): Left → Node → Right.** Especially useful on **BSTs**, where it outputs keys in sorted order; does not sort arbitrary trees.
- **Postorder (LRN): Left → Right → Node.** Ideal when both subtree results are needed first, such as computing height/sum, evaluating expressions, simplifying, or freeing a tree.
- All three visit each node once: **Θ(n) time** when node processing is O(1); **O(h) auxiliary memory** for recursion or an explicit stack, where `h` is tree height.
- For tree transformations, traversal order must go hand in hand with **link invariants, mutation handling rules, and node ownership**. The right data structure is chosen based on parent–child dependencies, time, and space—not just an algorithm's name.
