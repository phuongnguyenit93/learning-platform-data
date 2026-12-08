# Non-Recursive Traversal Using an Explicit Stack

When traversing a tree **recursively**, the code is usually very short: visit the current node, call the function on the left subtree, and then call it on the right subtree. However, each function call requires a **call frame** to remember where to return. On very deep trees, the call stack can exceed the runtime's limit. We can replace recursive calls with an **explicit stack** holding the nodes or state frames to be processed.

This lesson belongs to the **Tree Traversal and Transformation** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The focus is traversing trees in **preorder**, **inorder**, and **postorder** using loops and a stack; simulating recursion state, proving invariants, analyzing complexity, and using traversal results for tree transformations. This knowledge connects **trees** with **stacks, queues, arrays, linked lists, hash tables, and graphs**, while showing when iterative DFS is preferable to recursive DFS or BFS.

## 1. The Problem and Three Depth-First Traversal Orders

Consider a finite binary tree:

~~~text
                  A
                 / \
                B   C
               / \   \
              D   E   F
~~~

Each node has at most two references, **left** and **right**. Traversing a tree means **visiting every node according to an ordering rule**, whether to collect values, compute results, or update data.

For the tree above:

| Traversal type | Rule at each node | Result sequence |
| --- | --- | --- |
| **Preorder** | Current node → left subtree → right subtree | **A, B, D, E, C, F** |
| **Inorder** | Left subtree → current node → right subtree | **D, B, E, A, C, F** |
| **Postorder** | Left subtree → right subtree → current node | **D, E, B, F, C, A** |

These rules apply to **any** binary tree; values do not need to be sorted. If the tree is a **binary search tree (BST)** satisfying the key-ordering invariant, inorder typically yields keys in non-decreasing order; however, **inorder does not sort an arbitrary tree**.

All three are forms of **depth-first search (DFS)**. When converting from recursion to a loop, the crucial part is not merely swapping a function call for a push, but preserving the **processing order and return points**.

## 2. What Does an Explicit Stack Replace in Recursion?

Look at the recursive version of preorder:

~~~python
def preorder_recursive(node):
    if node is None:
        return
    print(node.value)
    preorder_recursive(node.left)
    preorder_recursive(node.right)
~~~

When executing **preorder_recursive(B)**, the program must remember that **after finishing B** it must return to A to process C. That state is stored in the runtime's **call stack**.

In the iterative version, we explicitly store pending work:

~~~text
Start:
    stack = [A]                  (top is on the right)

Pop A, record A, push C then B:
    stack = [C, B]
                  ▲ will process B next

Pop B, record B, push E then D:
    stack = [C, E, D]
                     ▲ will process D next

Pop D, record D:
    stack = [C, E]
...
~~~

**A stack is LIFO:** the last element pushed is popped first. Because we want to traverse **left before right**, in preorder we must **push the right node first, and the left node second**.

### Pending Nodes vs. State Frames

There are two ways to store information on an explicit stack:

1. **Store only node references:** suitable when encountering a node means it can be processed immediately, as in preorder.
2. **Store `(node, state)` frames:** needed when you must remember whether you are **before traversing the left child**, **between the two subtrees**, or **after traversing the right child**. This simulates recursive calls more directly.

When studying algorithms, clarify **what each stack entry represents**. If you store only nodes when the algorithm needs to return and process a node after a subtree, you will lack the state needed to know when it is ready.

## 3. Data Model, Assumptions, and Complexity Notation

We use a minimal Python class:

~~~python
class TreeNode:
    def __init__(self, value, left=None, right=None):
        self.value = value
        self.left = left
        self.right = right


def make_demo_tree():
    return TreeNode(
        "A",
        TreeNode("B", TreeNode("D"), TreeNode("E")),
        TreeNode("C", None, TreeNode("F")),
    )


root = make_demo_tree()
~~~

A **valid binary tree** in this lesson satisfies these invariants:

- **root** is None if the tree is empty, or references a root node.
- Each node's **left/right** is None or references a child node.
- There are no **cycles** along child links.
- Every non-root node has exactly **one parent**, and no child node is shared across multiple branches.
- Every node in the tree is reachable from root, and every node is encountered exactly once in a full traversal.

Let:

- **n:** actual number of nodes in the tree.
- **h:** number of nodes on the longest path from the root to a leaf, i.e., **height in number of nodes**; an empty tree has **h = 0**, a single node has **h = 1**.
- **w:** maximum number of nodes at any level, used when comparing with BFS.

A balanced tree typically has h **O(log n)**; a chain-skewed tree can have **h = n**. Stack space conclusions must account for **h**, not only n.

**Note:** if links form a **graph with cycles or shared nodes**, a tree algorithm without a visited set can loop, duplicate outputs, or fail to terminate. We examine that case in the testing and applications sections.

## 4. Iterative Preorder: The Stack Stores Nodes About to Be Processed

**Preorder** follows the rule **node – left – right**. Since we process a node immediately upon popping it, we only need to store waiting nodes.

### Algorithm

~~~text
preorder(root):
    if root is empty: return empty result
    stack = [root]
    result = []

    while stack is not empty:
        node = stack.pop()
        result.append(node.value)

        if node.right exists:
            stack.push(node.right)
        if node.left exists:
            stack.push(node.left)

    return result
~~~

### Python Implementation

~~~python
def preorder_iterative(root):
    if root is None:
        return []

    result = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

    return result


assert preorder_iterative(make_demo_tree()) == [
    "A", "B", "D", "E", "C", "F"
]
assert preorder_iterative(None) == []
~~~

**Why push right before left?** The stack pops the **most recently pushed** node. If you push left before right, the example tree visits **A, C, F** before B, which is no longer the specified left-before-right preorder.

### Loop Invariant

Before each iteration:

- Nodes already appended to **result** have been visited exactly once in preorder for the completed portion of the tree.
- **stack** holds the roots of pending subtrees/tasks; the **top of the stack** is the next task in preorder.
- No node already in `result` remains pending on the stack as an unprocessed task.

When popping node X, we record X before its descendants; then pushing right and left places the left subtree next in line. Thus the node–left–right rule holds. Since every node of a valid tree is pushed and popped once, the loop finishes in n iterations.

**Cost:** **O(n)** time, because each node is processed once. Auxiliary stack memory is **O(h)** for a binary tree, since each level along the current path has at most one waiting sibling branch; for a skewed tree, h = n. The **result** array holds n values and uses **O(n) output memory** beyond the stack.

## 5. Iterative Inorder: Go All the Way Left, Then Backtrack

**Inorder** follows the rule **left – node – right**. We **cannot process a node when we first encounter it**, because we must finish its entire left subtree first.

We maintain:

- **current:** the node currently descending down a left branch.
- **stack:** nodes waiting to be revisited after their left branch finishes.

~~~text
Given tree:
       A
      / \
     B   C
    / \
   D   E

Go down left branch:
    push A
    push B
    push D
    current = null

Pop D, visit D.
Pop B, visit B, then move to E.
Pop E, visit E.
Pop A, visit A, then move to C.
...
~~~

### Python Code

~~~python
def inorder_iterative(root):
    result = []
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        result.append(current.value)
        current = current.right

    return result


assert inorder_iterative(make_demo_tree()) == [
    "D", "B", "E", "A", "C", "F"
]
assert inorder_iterative(None) == []
~~~

**Why does the outer loop condition use "`current` is not None OR `stack` is not empty"?** When `current` reaches the end of a left branch and becomes None, parent nodes still wait in `stack`. Using only **current is not None** would stop the algorithm prematurely.

### Inorder Stack Invariant

Every node remaining in `stack` is **waiting to be visited after its left subtree completes**. The top of the stack is the closest ancestor to return to. After popping and visiting node X, we move to `X.right`, because inorder must traverse the **right subtree after visiting X**.

No separate "visited" flag is needed: alternating between **descending left**, **popping to process**, and **switching to right** encodes the stages cleanly.

**Cost:** O(n) time; each node is pushed and popped once. The stack holds at most one ancestor path, so **O(h) auxiliary memory**; `result` takes another O(n). On a valid BST, inorder output checks key ordering, though that property does not hold for arbitrary trees.

## 6. Postorder: Why Is It Harder Than Preorder and Inorder?

**Postorder** follows the rule **left – right – node**. A node is processed **only after both of its subtrees have been processed**.

~~~text
         A
        / \
       B   C

Correct postorder: B, C, A.

If we pop A and record A immediately like preorder:
    A, ...              (wrong)

If we go left, pop B, then pop A immediately:
    B, A, C             (wrong because C has not been processed)
~~~

When returning to A from the left branch, we must know **whether the right branch has already been processed**. That is extra state compared to inorder.

There are three common approaches:

1. **Two stacks:** easy-to-follow operations, but stores an extra O(n) nodes.
2. **One stack and `last_visited`:** keeps only O(h) pending references, though the condition is subtler.
3. **State frames `(node, phase)`:** directly simulates recursion; easily unifies all three orders.

All three can achieve **O(n) time** for an n-node tree, differing in space, operation count, and extensibility to tree transformations.

## 7. Postorder with Two Stacks

Idea: the first stack generates **node – right – left** order, and the second stack reverses that order to obtain **left – right – node**.

~~~text
Tree: A(B(D,E), C(_,F))

First stack pop order:
    A, C, F, B, E, D

Reversed via second stack:
    D, E, B, F, C, A
~~~

### Python Implementation

~~~python
def postorder_two_stacks(root):
    if root is None:
        return []

    first = [root]
    second = []

    while first:
        node = first.pop()
        second.append(node)

        # Push left first, then right:
        # on the first stack, the right branch will be processed first.
        if node.left is not None:
            first.append(node.left)
        if node.right is not None:
            first.append(node.right)

    result = []
    while second:
        result.append(second.pop().value)
    return result


assert postorder_two_stacks(make_demo_tree()) == [
    "D", "E", "B", "F", "C", "A"
]
~~~

**Short proof:** `first` visits in node–right–left order. `second` completely reverses that order when popped, so every node appears after both subtrees, and the left branch appears before the right branch.

**Complexity:** O(n) time, **O(n) auxiliary memory** because `second` holds all n node references. Its advantage is simplicity and fewer tricky conditions when first learning postorder.

## 8. Postorder with One Stack and a `last_visited` Pointer

To reduce auxiliary stack memory to **O(h)**, we can maintain:

- **current:** node descending down the left branch.
- **stack:** ancestor path and pending nodes.
- **last_visited:** the most recently **completed** node.

When `current` is None, inspect the node **peek** at the top of the stack:

1. If `peek` has an **unfinished right subtree**, move into the right branch.
2. If `peek` **has no right subtree**, or its right branch **is already finished**, pop `peek`, record it in the result, and update `last_visited`.

### Python Implementation

~~~python
def postorder_one_stack(root):
    result = []
    stack = []
    current = root
    last_visited = None

    while current is not None or stack:
        if current is not None:
            stack.append(current)
            current = current.left
        else:
            peek = stack[-1]

            if (peek.right is not None
                    and last_visited is not peek.right):
                # peek's right subtree is not finished yet.
                current = peek.right
            else:
                # Both subtrees are done.
                result.append(peek.value)
                last_visited = stack.pop()

    return result


assert postorder_one_stack(make_demo_tree()) == [
    "D", "E", "B", "F", "C", "A"
]
assert postorder_one_stack(TreeNode("X")) == ["X"]
assert postorder_one_stack(None) == []
~~~

### Why Compare by Node Identity?

The condition **last_visited is peek.right** asks whether the right child object is the **most recently completed** node. Do not replace it with **last_visited.value == peek.right.value**: two distinct nodes can hold the exact same value. The algorithm relies on **node identity**, not label uniqueness.

~~~text
         A
        / \
       X   X

Two X nodes have the same value.
They are still two distinct objects and both must be visited.
~~~

### Why Doesn't It Loop Infinitely Into the Right Subtree?

Suppose `peek`'s entire right branch has finished. The root of the right branch is the last node visited in postorder within that branch, so **last_visited is literally peek.right**. The condition to enter the right branch therefore becomes false, allowing `peek` to be popped and visited. Conversely, if the right branch is not finished yet, the algorithm sets `current` to it to process it first.

**Auxiliary memory:** the stack stores nodes along the current path plus a few pointer variables, i.e., **O(h)**. On a skewed tree h = n it still takes O(n), though unlike recursion it avoids creating a new function call per node.

## 9. General Recursion Simulation Using State Frames

Instead of writing three separate algorithms, we can store a **(node, phase)** frame on the stack. For a binary tree, each node has three moments:

~~~text
phase 0: left subtree not yet processed
         ├─ if preorder: visit node here
         └─ enter left

phase 1: left done, right not yet processed
         ├─ if inorder: visit node here
         └─ enter right

phase 2: both left and right done
         └─ if postorder: visit node here
~~~

Each frame remembers "**when returning to `node`, which phase to resume at**," matching what the call stack keeps during recursion.

~~~python
def traverse_with_frames(root, order):
    if order not in ("pre", "in", "post"):
        raise ValueError("order must be pre, in, or post")

    result = []
    stack = [] if root is None else [(root, 0)]

    while stack:
        node, phase = stack.pop()

        if phase == 0:
            if order == "pre":
                result.append(node.value)

            # When returning, resume at phase 1.
            stack.append((node, 1))
            if node.left is not None:
                stack.append((node.left, 0))

        elif phase == 1:
            if order == "in":
                result.append(node.value)

            stack.append((node, 2))
            if node.right is not None:
                stack.append((node.right, 0))

        else:  # phase == 2
            if order == "post":
                result.append(node.value)

    return result


root = make_demo_tree()
assert traverse_with_frames(root, "pre") == [
    "A", "B", "D", "E", "C", "F"
]
assert traverse_with_frames(root, "in") == [
    "D", "B", "E", "A", "C", "F"
]
assert traverse_with_frames(root, "post") == [
    "D", "E", "B", "F", "C", "A"
]
~~~

### State-Frame Invariant

Every frame on the stack is **a scheduled return** to a node at a specific phase. When processing phase 0, we place the phase 1 frame underneath the left subtree's work; once the left subtree finishes, phase 1 sits on top again. Likewise, phase 2 is placed underneath the right subtree's work.

Therefore at any moment, **the order of work on the stack matches the recursive call sequence**. A node can appear as frames at different moments, yet is **recorded in the result once** according to the chosen `order`.

Each node passes through at most three phases, so **O(n) time**. Pending frames belong to ancestor paths along the DFS walk, so **O(h) stack memory** for binary trees; `result` remains O(n).

**Tradeoff:** this version involves extra tuples, phase branches, and push/pop operations compared to specialized algorithms. In return, it is transparent when simulating the **return state** of recursion and very useful for implementing post-child transformations.

## 10. Multi-Way Trees: Push Children in Reverse Order

A **general (n-ary) tree** can have 0, 1, or many children, usually stored in an ordered list:

~~~text
               A
            /  |  \
           B   C   D
          / \      |
         E   F     G
~~~

To achieve **left-to-right preorder**: A, B, E, F, C, D, G, we must push children **from right to left** because the stack is LIFO.

~~~python
class NaryNode:
    def __init__(self, value, children=None):
        self.value = value
        self.children = [] if children is None else list(children)


def preorder_nary(root):
    if root is None:
        return []
    result = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)
        for child in reversed(node.children):
            stack.append(child)

    return result


tree = NaryNode("A", [
    NaryNode("B", [NaryNode("E"), NaryNode("F")]),
    NaryNode("C"),
    NaryNode("D", [NaryNode("G")]),
])
assert preorder_nary(tree) == ["A", "B", "E", "F", "C", "D", "G"]
~~~

For **postorder on a multi-way tree**, we can store **unexpanded/expanded** tasks:

~~~python
def postorder_nary(root):
    if root is None:
        return []

    result = []
    stack = [(root, False)]

    while stack:
        node, expanded = stack.pop()
        if expanded:
            result.append(node.value)
        else:
            # Completion step for node must sit below all children.
            stack.append((node, True))
            for child in reversed(node.children):
                stack.append((child, False))

    return result


assert postorder_nary(tree) == ["E", "F", "B", "C", "G", "D", "A"]
~~~

**Complexity:** each node is handled a finite number of times, so O(n) time. With maximum branching factor **b**, the frontier stack can take **O(bh)**; without a bound on b, a node with n−1 children can put O(n) tasks on the stack. You can use a **frame storing a next-child iterator/index** to keep only O(h) active frames, at the cost of managing per-node progress.

**Inorder has no single definition for multi-way trees** without specifying between which child groups the node is visited. Preorder and postorder extend naturally; inorder requires a tree-specific specification.

## 11. In-Place Tree Transformation: Mirroring with Iterative DFS

Traversal does not have to be **read-only**. We can update each node's links, as long as we preserve paths to nodes that still need processing.

An example is **swapping left/right** at every node to produce a **mirror tree**:

~~~text
Before:                     After:

       A                         A
      / \                       / \
     B   C                     C   B
    / \   \                   /   / \
   D   E   F                 F   E   D
~~~

This is a **mirror** operation on an arbitrary binary tree—**not** a tree-balancing operation and not a transformation that preserves **BST** invariants in general.

### Implementation with an Explicit Stack

~~~python
def mirror_in_place(root):
    if root is None:
        return None

    stack = [root]

    while stack:
        node = stack.pop()
        node.left, node.right = node.right, node.left

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

    return root


tree = make_demo_tree()
mirror_in_place(tree)
assert preorder_iterative(tree) == [
    "A", "C", "F", "B", "E", "D"
]
assert inorder_iterative(tree) == [
    "F", "C", "A", "E", "B", "D"
]

# Mirroring a second time restores the original links.
mirror_in_place(tree)
assert preorder_iterative(tree) == [
    "A", "B", "D", "E", "C", "F"
]
~~~

**Why does swapping not lose nodes?** After the swap, both child references still exist on the two fields of the same node; we only exchanged their slots rather than overwriting one link and losing the other. Both children are pushed onto the stack after swapping, so both are still traversed.

**Cost:** each node is popped once and swaps two references in O(1), totaling **O(n)** time and **O(h)** stack memory for binary trees. No new data nodes are allocated.

If you want an **independent mirrored tree** without mutating the source, you must allocate new nodes or use an appropriate immutable/persistent representation. Allocation and output space are then typically **O(n)**.

## 12. Computing Bottom-Up Information: Using Postorder

Some values at a node can only be determined **after knowing the results of all its subtrees**:

- **Subtree node count** at X: \(size(X)=1+size(X.left)+size(X.right)\).
- **Height** at X: \(height(X)=1+\max(height(X.left),height(X.right))\).
- **Sum of values** at X when nodes hold numbers: \(sum(X)=value(X)+sum(left)+sum(right)\).
- **Expression tree evaluation**: requires both operand values before computing the parent operator.

These are **bottom-up** computations: left–right–node postorder is a natural fit.

### Non-Recursive Example Computing Subtree Sizes

We use a **(node, ready)** stack. On the first pass (`ready=False`), push the node back with **ready=True** underneath the work for both children; on the later pass once both children are done, compute the size:

~~~python
def subtree_sizes(root):
    if root is None:
        return {}

    sizes = {}
    stack = [(root, False)]

    while stack:
        node, ready = stack.pop()

        if ready:
            left_size = sizes.get(node.left, 0)
            right_size = sizes.get(node.right, 0)
            sizes[node] = 1 + left_size + right_size
        else:
            stack.append((node, True))
            if node.right is not None:
                stack.append((node.right, False))
            if node.left is not None:
                stack.append((node.left, False))

    return sizes


tree = make_demo_tree()
sizes = subtree_sizes(tree)
assert sizes[tree] == 6
assert sizes[tree.left] == 3
assert sizes[tree.right] == 2
assert sizes[tree.left.left] == 1
~~~

**Invariant:** when processing a **(node, True)** frame, results for every direct subtree have already been computed and stored in **sizes**. Placing the completion frame below the child frames ensures the parent's computation never runs too early.

**Cost:** O(n) time. The traversal stack takes O(h) auxiliary space in binary trees, while the **sizes** dictionary stores one result per node and therefore takes **O(n) additional memory**. If you only need the size or height of the **entire tree** without per-node results, you can choose another algorithm to reduce result storage.

**Key-type assumption:** `TreeNode` here does not override equality/hash, so node objects can serve as dictionary keys by identity. With a custom node type that defines equality without being hashable, store results by a **stable ID** or use another structure.

## 13. Expression Trees: Using Postorder and a Value Stack

A clear application of **postorder** is evaluating an arithmetic expression tree. Leaves hold numbers; internal nodes hold operators needing **two child results**.

~~~text
           *
          / \
         +   -
        / \ / \
       2  3 9  4

Postorder: 2, 3, +, 9, 4, -, *
Result: (2 + 3) * (9 - 4) = 25.
~~~

Using two stacks, one holds **(node, ready)** to run postorder; the other holds **computed subexpression values**:

~~~python
def evaluate_expression(root):
    if root is None:
        raise ValueError("Empty expression tree")

    work = [(root, False)]
    values = []

    while work:
        node, ready = work.pop()

        if not ready:
            work.append((node, True))
            if node.right is not None:
                work.append((node.right, False))
            if node.left is not None:
                work.append((node.left, False))
            continue

        if isinstance(node.value, (int, float)):
            if node.left is not None or node.right is not None:
                raise ValueError("Numeric node must be a leaf")
            values.append(node.value)
        else:
            if (node.value not in ("+", "-", "*")
                    or node.left is None
                    or node.right is None
                    or len(values) < 2):
                raise ValueError("Invalid expression tree")

            right = values.pop()
            left = values.pop()
            if node.value == "+":
                values.append(left + right)
            elif node.value == "-":
                values.append(left - right)
            else:
                values.append(left * right)

    if len(values) != 1:
        raise ValueError("Invalid expression")
    return values[0]


expression = TreeNode(
    "*",
    TreeNode("+", TreeNode(2), TreeNode(3)),
    TreeNode("-", TreeNode(9), TreeNode(4)),
)
assert evaluate_expression(expression) == 25
~~~

**Operand pop order matters:** the value stack holds **the left result followed by the right result**; the right operand must be popped **first**, and then the left operand. For subtraction or division, reversing them gives a different result.

The example handles only binary operators **+, −, ×** and numeric leaves. A general expression tree needs a clear contract for unary operators, division by zero, data types, operator precedence (already encoded by tree structure), and error reporting.

Total time is O(n) assuming O(1) numeric operations in the model; the two stacks take O(h) for binary traversal work and **O(h)** for pending subexpression values on binary operator trees, though real memory depends on the type and size of intermediate values.

## 14. Recursion vs. Explicit Stack

Recursion is often easy to write because program structure mirrors tree structure directly. An explicit stack reveals the state that the runtime would otherwise keep implicitly.

| Criterion | Recursive traversal | Iterative traversal with stack |
| --- | --- | --- |
| How state is kept | Runtime call frames | Nodes/frames managed by the programmer |
| Time to traverse n nodes | O(n) | O(n), often with explicit push/pop overhead |
| Deepest-path memory | O(h) call stack | O(h) stack with a suitable binary algorithm |
| Very deep skewed trees | May exceed recursion/call-stack limits | Does not depend on per-node call depth limits |
| Readability on simple problems | Usually very concise | Adds loops, state variables, and branches |
| Early stop / pause / incremental traversal | Needs return values or generators | Can directly hold the stack and iterator state |
| Bugs from processing order | Wrong call order | Wrong push order or visit timing |

**Do not call iterative DFS O(1) memory merely because it avoids recursion.** The explicit stack still stores paths and unfinished work. For a skewed tree with h = n, it can still require O(n) stack entries.

**Do not automatically assume loops are always faster than recursion** in every language. Frame creation, function calls, tuple allocations, compiler optimizations, and memory layout vary. The clearest guaranteed benefit is **explicit control over state** and avoiding recursion depth limits in runtimes like Python.

### Very Deep Trees

~~~python
def make_right_chain(length):
    root = None
    for value in range(length - 1, -1, -1):
        root = TreeNode(value, None, root)
    return root


deep_tree = make_right_chain(10_000)
values = preorder_iterative(deep_tree)
assert len(values) == 10_000
assert values[0] == 0
assert values[-1] == 9_999
~~~

This example **uses no recursion when building or traversing the tree**. It demonstrates handling a long chain of nodes without 10,000 nested function calls. For very large n, **storing an n-element result array** still takes O(n), even though the preorder frontier stack on a single chain holds very few items.

## 15. DFS with a Stack vs. BFS with a Queue

A **stack** and a **queue** determine the order in which pending work is taken:

- **Stack (LIFO)** performs DFS: go deep down one branch before returning to another.
- **Queue (FIFO)** performs BFS: process nodes level by level from the root downward.

~~~text
               A
              / \
             B   C
            / \   \
           D   E   F

DFS preorder: A, B, D, E, C, F
BFS level-order: A, B, C, D, E, F
~~~

~~~python
from collections import deque

def level_order(root):
    if root is None:
        return []

    result = []
    waiting = deque([root])
    while waiting:
        node = waiting.popleft()
        result.append(node.value)

        if node.left is not None:
            waiting.append(node.left)
        if node.right is not None:
            waiting.append(node.right)

    return result


assert level_order(make_demo_tree()) == [
    "A", "B", "C", "D", "E", "F"
]
~~~

| Criterion | Iterative DFS with stack | BFS with queue |
| --- | --- | --- |
| Order | Depth first, governed by push order | Level by level, closest to root first |
| Time to visit all n nodes | O(n) | O(n) |
| Auxiliary memory on binary trees | O(h) for the DFS algorithms in this lesson | O(w), where w is node count of widest level |
| Best fit | Nested structures, postorder, subtree operations, deep paths | Level queries, edge distances, level-by-level processing |

In a balanced binary tree, **h = O(log n)** whereas **w can be O(n)**; DFS generally saves auxiliary memory when simply visiting nodes. In a chain tree, **w = 1** while h = n; BFS keeps very few entries in its queue. Thus **DFS is not always more memory-efficient than BFS** across all tree shapes.

## 16. Lazy Traversal and Early Stopping with Generators

Not every problem needs an array of **n results** allocated immediately. If you want the first element matching a condition, you can **yield one element at a time** with a generator:

~~~python
def iter_preorder(root):
    if root is None:
        return

    stack = [root]
    while stack:
        node = stack.pop()

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

        yield node.value


tree = make_demo_tree()
iterator = iter_preorder(tree)
assert next(iterator) == "A"
assert next(iterator) == "B"

found = next(
    (value for value in iter_preorder(tree) if value == "E"),
    None,
)
assert found == "E"
~~~

**Benefit:** when reading only the first few nodes, you avoid allocating the full result array. Traversal memory is mainly the **O(h) frontier stack** for binary trees; yielded elements can be processed right away.

**Worst-case cost:** if the target element is near the end or absent, it may still traverse O(n) nodes. A generator **avoids pre-allocating n results**; it does not make search O(1).

### Structural Stability During Traversal

If the tree's **left/right** links are modified while a generator is paused at `yield`, subsequent outputs can deviate from the expected order. A newly attached node might even be skipped because old branches were already pushed onto the stack. Do not automatically treat a generator as an **immutable snapshot** of the tree.

For read-only traversals, document that the structure must remain unmodified throughout the traversal; if mutations are required, design versioning, snapshots, version-checking iterators, or an explicit mutation-safe strategy.

## 17. Tracking Root-to-Leaf Paths Using Enter/Exit Events

Sometimes the output is not just node values, but **root-to-leaf paths**. We can simulate **entering a node** and **exiting a node** using state frames:

~~~text
ENTER A -> path = [A]
ENTER B -> path = [A,B]
ENTER D -> path = [A,B,D] -> emit root-to-leaf path
EXIT  D -> path = [A,B]
ENTER E -> path = [A,B,E] -> emit root-to-leaf path
EXIT  E -> path = [A,B]
EXIT  B -> path = [A]
...
~~~

~~~python
def root_to_leaf_paths(root):
    if root is None:
        return []

    paths = []
    current_path = []
    stack = [(root, False)]   # False=ENTER, True=EXIT.

    while stack:
        node, leaving = stack.pop()

        if leaving:
            current_path.pop()
            continue

        current_path.append(node.value)
        stack.append((node, True))  # EXIT after children.

        if node.left is None and node.right is None:
            paths.append(current_path.copy())

        if node.right is not None:
            stack.append((node.right, False))
        if node.left is not None:
            stack.append((node.left, False))

    return paths


assert root_to_leaf_paths(make_demo_tree()) == [
    ["A", "B", "D"],
    ["A", "B", "E"],
    ["A", "C", "F"],
]
~~~

**Path invariant:** upon ENTER of a node, **current_path** holds its ancestors from root down to its parent. We append the node; the EXIT frame was pushed **before** child frames so it only runs after all subtrees complete, then pops the last node off the active path.

Both the state stack and **current_path** require only O(h) auxiliary memory on binary trees. However, if you need to **return all paths**, storing copies of every path costs space proportional to the **total length of all output paths**; a tree with many deep leaves can yield output larger than O(n). That is an output-requirement cost, not inherent to iterative DFS.

## 18. When Data Is Not Truly a Tree

The algorithms above assume a **finite acyclic tree with no shared nodes**. In real data, however, you may encounter:

~~~text
Erroneous cycle:
    A.left  -> B
    B.right -> A

Shared node (DAG):
    A.left  -> B
    A.right -> C
    B.left  -> D
    C.left  -> D
~~~

With a cycle, DFS without `visited` can run forever. In a DAG, the same node D can be traversed **twice** along two different paths, even though D is **a single object**.

### When Is `visited` Needed?

- If the spec guarantees a **tree** and structure is validated, `visited` is unnecessary, saving O(n) auxiliary memory.
- If the data is a **directed/undirected graph** and each vertex should be processed once, use **visited** keyed by vertex/node identity.
- If traversing to enumerate **all paths** in a graph, a global `visited` set can drop valid paths; use a different rule, such as tracking visited nodes on the current path to avoid cycles.

Example of preorder DFS on a potentially cyclic/graph structure visiting each node once:

~~~python
def preorder_unique_nodes(root):
    if root is None:
        return []

    result = []
    seen_ids = set()
    stack = [root]

    while stack:
        node = stack.pop()
        identity = id(node)
        if identity in seen_ids:
            continue

        seen_ids.add(identity)
        result.append(node.value)

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

    return result
~~~

This is **unique-node exploration DFS**, no longer tree preorder over independent subtrees if nodes are shared. `seen_ids` can take O(n) memory, and the algorithm must specify whether a node is allowed to appear in two branches.

**Do not use `node.value` for `visited`** when distinct nodes can share labels. Use node identity or a stable business ID matching "same vertex."

## 19. Testing and Common Pitfalls

### A Small Test Suite for Traversal Orders

~~~python
cases = [
    (None, [], [], []),
    (TreeNode("X"), ["X"], ["X"], ["X"]),
    (
        TreeNode("A", TreeNode("B"), TreeNode("C")),
        ["A", "B", "C"],
        ["B", "A", "C"],
        ["B", "C", "A"],
    ),
    (
        TreeNode("A", None, TreeNode("B", None, TreeNode("C"))),
        ["A", "B", "C"],
        ["A", "B", "C"],
        ["C", "B", "A"],
    ),
]

for tree, expected_pre, expected_in, expected_post in cases:
    assert preorder_iterative(tree) == expected_pre
    assert inorder_iterative(tree) == expected_in
    assert postorder_one_stack(tree) == expected_post
    assert postorder_two_stacks(tree) == expected_post
    assert traverse_with_frames(tree, "pre") == expected_pre
    assert traverse_with_frames(tree, "in") == expected_in
    assert traverse_with_frames(tree, "post") == expected_post

# Duplicate values in distinct nodes still count as separate visits.
same_values = TreeNode("X", TreeNode("X"), TreeNode("X"))
assert postorder_one_stack(same_values) == ["X", "X", "X"]
assert len(preorder_iterative(same_values)) == 3
~~~

For a valid binary tree, each traversal order must return **exactly n values**, including duplicate values. Reordering traversals must never drop or duplicate nodes. If the problem requires preserving **node identity**, also test lists of **node objects**, not only values.

### Table of Pitfalls and How to Prevent Them

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Preorder pushes left before right | Traverses right branch first | Push **right** first, **left** second |
| Inorder processes node immediately when pushed | Turns into preorder or mixed order | Go all the way left, **pop then visit** |
| Inorder loops only while `current` is not None | Stops while ancestors remain on stack | Loop while **current exists or stack is non-empty** |
| Postorder processes parent before right subtree | No longer postorder | Track `last_visited` or return phases |
| Comparing `last_visited` by value | Confuses two nodes with identical labels | Compare by **node identity**, e.g. `is` in Python |
| Forgetting `None` branches | Attribute error on `None` | Check root and children before pushing |
| Popping from the front of a list instead of the end | Can cost O(n) due to shifting | Implement stack with `append`/`pop` at the end |
| Assuming iterative stack is O(1) memory | Wrong estimates on deep trees | Analyze in terms of **h** and frontier |
| Storing all results while counting only stack space | Forgets output space | Separate **auxiliary space** and **output space** |
| Mutating child links before saving pending work | Loses part of the tree | Save references or swap safely |
| Traversing a cyclic structure as a tree | May loop infinitely | Validate tree or use `visited` with proper semantics |
| Using value-based `visited` | Skips distinct nodes with duplicate values | Use node ID/identity |
| Thinking inorder of any tree is ascending | Wrong conclusions about data | Only holds when BST satisfies key invariant |
| Thinking a generator is a snapshot | Wrong results if structure changes between `next` calls | Forbid mutations or use snapshot/versioning |

### Property-Based Checks

Beyond comparing output sequences, these properties help catch bugs:

1. **Exact node count:** every full-tree traversal returns n items (for a valid tree).
2. **Value preservation:** all traversal orders produce the same multiset of values despite different orderings.
3. **Single-node agreement:** on a one-node tree, all three outputs are identical.
4. **Double mirror:** `mirror(mirror(tree))` restores the original link structure.
5. **Bottom-up calculation:** `subtree_sizes(root)` equals n, and every leaf has `size = 1`.
6. **Iterative–recursive equivalence:** on small validated trees, cross-check the two independent methods.
7. **High-depth testing:** use a left or right chain longer than the standard recursion limit to verify iterative algorithms do not rely on the call stack.

## 20. Selection Workflow and Self-Check

When you need to traverse or transform a tree, follow this process:

1. **Identify input structure:** binary tree, multi-way tree, or graph with possible shared nodes? Is cycle checking needed?
2. **Fix processing order:** node before children (preorder), between left/right (inorder), after children (postorder), or level by level (BFS)?
3. **Define the stack work unit:** bare node, `(node, phase)`, `(node, expanded)`, or a frame holding a child iterator?
4. **Design push order:** remember **LIFO**; to traverse left before right, usually push right first.
5. **Write the invariant:** which unfinished tasks does the stack hold, when is each node visited, and what must be known upon returning to a parent?
6. **Clarify side effects:** read-only, updating `value`, swapping links, or building a new tree? Avoid losing paths to untraversed nodes.
7. **Analyze n, h, w, and output memory:** separate DFS stack, BFS queue, subtree value tables, and output sequences.
8. **Test edge cases:** empty, single node, skewed, balanced, duplicate values, multi-way, and non-tree structures.

### Self-Check Questions

1. For the tree `A(B(D,E),C(_,F))`, what are the preorder, inorder, and postorder sequences?
2. Why must iterative preorder **push right before left** to visit left first?
3. In iterative inorder, why must ancestors be saved while descending left? When are they popped and visited?
4. Why is postorder harder than preorder when using a single stack? What is the role of **last_visited**?
5. With two nodes having **equal values**, what bug occurs if you compare values to decide whether the right branch is finished?
6. In a **(node, phase)** frame, what three points of a recursive call do the phases represent?
7. A tree has n = 1,000,000 and height h = 30: what is the auxiliary space order in h for iterative preorder, and what is the result array size in n?
8. Why can two-stack postorder take O(n) auxiliary memory while the `last_visited` method typically takes only O(h)?
9. For multi-way trees, how do you ensure children are visited in their given order? When is an iterator frame needed?
10. Why are subtree size calculations or expression evaluations usually done in postorder?
11. Does in-place mirroring always preserve BST invariants? Why or why not?
12. If two branches point to the same node object, does a tree traversal without `visited` still guarantee visiting that object only once?
13. When is queue-based BFS preferable to stack-based DFS, even though both visit all n nodes in O(n)?
14. Why does a generator reduce output memory without automatically reducing worst-case search time below O(n)?

**Takeaway:** an **explicit stack** replaces the **pending work and return points** of recursive calls. For binary trees, **preorder** usually needs only a node stack pushing right before left; **inorder** descends all the way left before popping; **postorder** tracks whether the right subtree is complete or uses **state frames**. All three can traverse n nodes in **O(n) time and O(h) auxiliary stack space** with the right variant (while two-stack postorder uses O(n) auxiliary space). To transform trees safely, always preserve required references and tree invariants, and account separately for **stack cost, output data, and auxiliary metadata**.
