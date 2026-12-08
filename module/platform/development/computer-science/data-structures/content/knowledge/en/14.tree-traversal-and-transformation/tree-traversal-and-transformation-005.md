# Lazy Tree Iterators and State Retained Between Yields

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Building a data-structures foundation across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learning invariants, operations, and time/memory complexity to choose the right structure for each problem.  
> **Chapter:** Tree Traversal and Transformation

## Learning Objectives

After this lesson, you will be able to:

1. Explain a **lazy iterator** and why it yields one element on demand instead of eagerly building a result list up front.
2. Describe the **iterator protocol**: current state, fetching the next element, termination, and the role of `StopIteration`.
3. Identify the state that must be retained between consecutive yields for **preorder, inorder, postorder, and level-order**.
4. Implement traversals as **generators** or explicit iterator classes using **stacks** and **queues**.
5. Analyze total time, auxiliary memory, early-stopping cases, and the cost if callers convert output into a list.
6. Define the API contract when a tree mutates during traversal, and identify risks of skipping nodes, duplicating visits, or retaining unintended references.

## 1. The Problem: You Do Not Always Need to Materialize the Entire Output

Given a binary tree:

~~~text
             A
           /   \
          B     C
         / \   /
        D   E F
~~~

A traversal produces the sequence:

| Traversal type | Value sequence |
| --- | --- |
| **Preorder (N-L-R)** | A, B, D, E, C, F |
| **Inorder (L-N-R)** | D, B, E, A, F, C |
| **Postorder (L-R-N)** | D, E, B, F, C, A |
| **Level-order (by level)** | A, B, C, D, E, F |

An **eager** approach traverses the whole tree and stores all values in a list:

~~~python
result = list(preorder_values(root))
~~~

That makes sense when the program needs the full sequence multiple times. Yet in many scenarios you need only the first element, the first 10 results, or to stop as soon as a matching element is found. In those cases, a **lazy iterator** retains just enough state to determine the next element, producing and returning it only when requested by the caller.

~~~text
Caller                    Lazy Iterator
    |                           |
    |---- next() -------------->|
    |<--- A --------------------|
    |                           | retains remaining state
    |---- next() -------------->|
    |<--- B --------------------|
    |                           | retains remaining state
    |---- next() -------------->|
    |<--- D --------------------|
~~~

**Key idea:** An iterator does not need to store the entire output sequence. It needs to store **nodes that cannot yet be returned but may be needed in the future**, along with control variables to resume in the right order.

## 2. An Iterator Is a Stateful Object

An **iterator** lets you retrieve elements sequentially. Each time the next element is requested:

1. Inspect the current state.
2. Determine the next element according to the traversal rule.
3. Update the state so the following call resumes at the right place.
4. Return one element.

When no elements remain, the iterator signals **exhaustion**.

### 2.1. State Is More Than Just "Current Node"

For tree traversal, storing only a pointer to the current node is usually not enough:

- **Preorder:** Must remember unvisited branches; typically maintains a stack of waiting nodes.
- **Inorder:** Must remember the left descent path and nodes to revisit; maintains a stack plus a `current` pointer.
- **Postorder:** Must know how far left/right subtrees have progressed; maintains a stack plus the most recently completed node.
- **Level-order:** Must remember nodes at upcoming levels in FIFO order; maintains a queue.

The state is a **sufficient summary of traversal history**. It does not need every step already taken, only enough information to find the next element without restarting from the root.

### 2.2. Python's Iterator Protocol

In Python, an iterator supports:

- **iter(obj)** to obtain an iterator.
- **next(iterator)** to fetch the next element.
- When exhausted, `next` raises **StopIteration**.

~~~python
it = iter(["A", "B"])

assert next(it) == "A"
assert next(it) == "B"

try:
    next(it)
except StopIteration:
    print("No more elements")
~~~

For an iterator itself, calling `iter(it)` typically returns `it` itself. An iterator is a forward-only stream; it does not automatically rewind once consumed.

### 2.3. Single-Pass Iterators vs. Iterables Creating New Iterators

Distinguish between:

- **Iterable:** An object capable of creating iterators, e.g., a tree with an `__iter__` method.
- **Iterator:** An object holding active traversal state and consumed incrementally.

A Python generator is an iterator. Calling a generator function twice creates **two independent iterators**:

~~~python
first = preorder_values(root)
second = preorder_values(root)

# first and second have independent states.
~~~

Reusing `first` after it is exhausted will not restart from the beginning. To traverse again, construct a fresh iterator from the tree.

## 3. Tree Model Used in This Lesson

Examples use a binary tree without parent pointers:

~~~python
class Node:
    __slots__ = ("value", "left", "right")

    def __init__(self, value, left=None, right=None):
        self.value = value
        self.left = left
        self.right = right


root = Node(
    "A",
    left=Node("B", Node("D"), Node("E")),
    right=Node("C", Node("F"), None),
)
~~~

Assumptions:

1. The structure is a **binary tree**: each node has at most one left child and one right child.
2. The tree has no cycles, and each non-root node has exactly one parent.
3. Links do not change while a traversal is in progress, unless the API defines another policy.
4. Iterators yield `node.value`; if two nodes hold the same value, they are still two distinct nodes and must both be visited.

~~~text
             A
           /   \
          B     C
         / \   /
        D   E F
~~~

The following examples use this same tree to compare orders and retained states across the four iterators.

## 4. Preorder Iterator: Keeping Pending Nodes on a Stack

**Preorder (N-L-R)** processes the current node, left subtree, then right subtree. On the sample tree, the order is **A, B, D, E, C, F**.

### 4.1. Iterative Idea

Using a LIFO stack:

1. Push `root` onto the stack.
2. Pop a node from the stack and yield its value.
3. Push the **right child first**, then the **left child**.
4. Because the stack is LIFO, the left child sits on top and is processed before the right child.

~~~text
Initially:
    stack = [A]            (top is on the right)

Pop A, push C then B:
    stack = [C, B]
    next element: B

Pop B, push E then D:
    stack = [C, E, D]
    next element: D
~~~

### 4.2. Preorder Generator

~~~python
def preorder_values(root):
    if root is None:
        return

    pending = [root]
    while pending:
        node = pending.pop()

        # Push right first so left is popped first.
        if node.right is not None:
            pending.append(node.right)
        if node.left is not None:
            pending.append(node.left)

        yield node.value
~~~

### 4.3. State Retained Between Yields

When the generator pauses at `yield`, it retains:

- Stack `pending`: unyielded nodes in LIFO order.
- The generator's execution position: resumes right after `yield`.
- Local variables needed for subsequent steps.

After `next` returns **A**, the stack is already `[C, B]`. The next call does not revisit the root; it pops B and continues.

**Invariant:** The stack holds the roots of unprocessed branches; popping a node and pushing right-before-left ensures N-L-R order.

## 5. Inorder Iterator: Keeping the Left Path with a Stack and `current`

**Inorder (L-N-R)** processes the left subtree, current node, then right subtree. On the sample tree, the order is **D, B, E, A, F, C**.

### 5.1. Why Is a Stack Needed?

When descending left from `root`, we cannot yield parent nodes immediately because we must wait for their left subtrees to finish. We need to save the path so that upon reaching the leftmost node, we can **return to the parent**.

We keep:

- **current:** The node currently descending downward.
- **pending:** Stack of nodes visited along the path but not yet yielded.

### 5.2. Inorder Generator

~~~python
def inorder_values(root):
    pending = []
    current = root

    while current is not None or pending:
        # Push the entire current left path onto the stack.
        while current is not None:
            pending.append(current)
            current = current.left

        # The top node is the leftmost unprocessed node.
        current = pending.pop()
        yield current.value

        # After yielding, continue with the right subtree.
        current = current.right
~~~

### 5.3. State Trace

~~~text
Descend from A to B to D:
    pending = [A, B, D]
    current = None

Pop D:
    pending = [A, B]
    yield D

Continue:
    current = D.right = None
    pop B, yield B
    then current = B.right = E

Descend left of E (none):
    pop E, yield E
~~~

After yielding a node, the iterator has not yet descended into its right subtree. It retains `current = node.right` so that the next call enters the right branch and pushes its left path.

**Invariant:** The stack contains the path from the root to pending ancestors; each node is popped/yielded once, and before yielding a node its left subtree has already been processed.

## 6. Postorder Iterator: Remembering Whether the Right Subtree Is Done

**Postorder (L-R-N)** processes the left subtree, right subtree, then current node. On the sample tree, the order is **D, E, B, F, C, A**.

This traversal is easier to get wrong because when a node sits at the top of the stack, we must know whether its right subtree has already been processed.

### 6.1. One Stack and `last_visited`

We retain:

- **pending:** Nodes waiting to complete.
- **current:** Branch currently descending.
- **last_visited:** The most recently completed node.

If the top node has a right child and that right child is not the most recently completed node, descend into the right child. Otherwise, pop and yield the parent node.

~~~python
def postorder_values(root):
    pending = []
    current = root
    last_visited = None

    while current is not None or pending:
        if current is not None:
            pending.append(current)
            current = current.left
        else:
            node = pending[-1]

            if (node.right is not None
                    and last_visited is not node.right):
                current = node.right
            else:
                node = pending.pop()
                last_visited = node
                yield node.value
~~~

### 6.2. Why Compare by Node Identity?

Two distinct nodes can hold the same value. What we need to know is whether **that specific right child object** has finished, so we use an identity check:

~~~python
last_visited is node.right
~~~

Do not use node values in place of an identity check.

### 6.3. Postorder Invariant

When a node is yielded:

- Its left subtree has been completely traversed.
- If it has a right subtree, that right subtree has also been completely traversed.
- The node itself is popped from the stack and becomes `last_visited`.

Thus L-R-N order is maintained without storing the entire output.

**Alternative:** Using two stacks to build the reversed order and then reversing the output typically requires O(n) auxiliary memory and is inconvenient for lazy yielding when the full result structure must be built before output begins.

## 7. Level-Order Iterator: Keeping Nodes FIFO in a Queue

**Level-order traversal** processes nodes level by level, left to right within each level. It uses a queue:

1. Enqueue `root`.
2. Dequeue the front node and yield its value.
3. Enqueue its left child and then its right child if they exist.
4. Repeat until the queue is empty.

~~~python
from collections import deque


def levelorder_values(root):
    if root is None:
        return

    pending = deque([root])
    while pending:
        node = pending.popleft()

        if node.left is not None:
            pending.append(node.left)
        if node.right is not None:
            pending.append(node.right)

        yield node.value
~~~

### State Trace

~~~text
Start: queue = [A]

Dequeue A, enqueue B then C:
    queue = [B, C]
    yield A

Dequeue B, enqueue D then E:
    queue = [C, D, E]
    yield B

Dequeue C, enqueue F:
    queue = [D, E, F]
    yield C
~~~

**Invariant:** The queue contains discovered but unyielded nodes, ordered by level and left-to-right. Because the queue is FIFO, all nodes on shallower levels are yielded before nodes on deeper levels.

## 8. Summary Table of the Four Iterators

| Traversal type | State structure | Child order | Output on sample tree |
| --- | --- | --- | --- |
| **Preorder** | Stack of waiting nodes | Node, left, right | A, B, D, E, C, F |
| **Inorder** | Left-path stack + `current` | Left, node, right | D, B, E, A, F, C |
| **Postorder** | Stack + `current` + `last_visited` | Left, right, node | D, E, B, F, C, A |
| **Level-order** | Queue of waiting nodes | Level by level, left before right | A, B, C, D, E, F |

The difference does not lie in `yield`—all four can use `yield`—but in the **state structure sufficient to determine the next element**.

## 9. Generators vs. Explicit Iterator Classes

### 9.1. A Generator Is a Concise Way to Write a Stateful Iterator

When Python calls a function containing `yield`, it returns a generator. The function body does not run to completion immediately; it runs up to `yield`, returns a value, and pauses.

~~~python
def values():
    print("start")
    yield 10
    print("resume")
    yield 20


it = values()       # Does not print "start" yet.
assert next(it) == 10
# Now "start" is printed.
assert next(it) == 20
# Second next() prints "resume".
~~~

The generator automatically preserves **local variables, execution position, and the stack/queue** inside its frame between `next` calls. The author does not need to maintain a manual program counter variable.

### 9.2. Implementing an Explicit Preorder Iterator Class

To see the state explicitly, we can implement the iterator as a class:

~~~python
class PreorderIterator:
    def __init__(self, root):
        self._pending = [] if root is None else [root]

    def __iter__(self):
        return self

    def __next__(self):
        if not self._pending:
            raise StopIteration

        node = self._pending.pop()
        if node.right is not None:
            self._pending.append(node.right)
        if node.left is not None:
            self._pending.append(node.left)
        return node.value
~~~

Usage:

~~~python
it = PreorderIterator(root)
assert iter(it) is it
assert next(it) == "A"
assert next(it) == "B"
assert next(it) == "D"
~~~

When the stack is empty, `__next__` raises **StopIteration**. This is Python's standard iterator-termination signal, not an application error inside a `for` loop.

### 9.3. Two Independent Iterators

~~~python
left_reader = PreorderIterator(root)
right_reader = PreorderIterator(root)

assert next(left_reader) == "A"
assert next(left_reader) == "B"
assert next(right_reader) == "A"
~~~

Each iterator has its own stack. Both read the same tree without interfering with each other's progress as long as the tree is not mutated.

**Note:** Two iterators are independent in traversal state, not two copies of the tree. They still reference shared node objects.

## 10. Do Lazy Iterators Actually Use Less Memory?

Let:

- **n:** Number of nodes in the tree.
- **h:** Tree height, measured in number of nodes on the longest path from root to leaf.
- **w:** Maximum width of the tree, i.e., maximum number of nodes on any level.

For the iterative traversals above:

| Traversal type | Total time | Max auxiliary state | Reason |
| --- | --- | --- | --- |
| **Preorder** | O(n) | O(h) | Stack holds pending branches |
| **Inorder** | O(n) | O(h) | Stack holds path and unyielded ancestors |
| **One-stack postorder** | O(n) | O(h) | Stack plus `last_visited` |
| **Level-order** | O(n) | O(w) | Queue holds part of nodes on adjacent levels |

Each node is pushed and popped from the stack/queue a constant number of times, so **total traversal time is O(n)**. For inorder and postorder, a single `next` call may walk a path of length O(h), yet summed across all yields, each link/node is processed a constant number of times; **amortized cost per element** is O(1).

### 10.1. Balanced Trees and Skewed Trees Have Different Memory Profiles

On a balanced tree, height is typically **O(log n)**:

~~~text
             A
           /   \
          B     C
         / \   / \
        D   E F   G
~~~

The DFS stack may need only O(log n) nodes. On a skewed tree:

~~~text
A
 \
  B
   \
    C
     \
      D
       \
        E
~~~

Height is O(n), so the DFS stack can grow to O(n). **O(h) does not always mean O(log n)**; it depends on tree shape.

For level-order, maximum queue size depends on **w**, not directly on height. A nearly full tree has a very wide bottom level, so the queue can hold O(n) nodes at once.

### 10.2. Lazy Iterators Do Not Store the Full Output

Compare:

~~~python
all_values = list(inorder_values(root))
~~~

with:

~~~python
for value in inorder_values(root):
    process(value)
~~~

In the first case, the result list requires **O(n)** memory beyond traversal state. In the second, if `process` does not itself accumulate all values, the traversal needs only O(h) or O(w) auxiliary state.

**Lazy does not mean O(1) memory.** It means you are not forced to build and retain the entire output sequence before the consumer processes it.

## 11. Early Stopping: Traversing Only What You Need

A clear advantage of lazy traversal is that the caller can stop as soon as enough results are obtained.

### 11.1. Taking the First k Elements

~~~python
from itertools import islice

first_three = list(islice(preorder_values(root), 3))
assert first_three == ["A", "B", "D"]
~~~

If only the first three elements are needed, preorder never has to process branches after D. This can yield substantial savings on large trees.

### 11.2. Finding the First Value Satisfying a Predicate

~~~python
def find_first(root, predicate):
    for value in inorder_values(root):
        if predicate(value):
            return value
    return None
~~~

The function stops as soon as a matching value is found. If none matches, it consumes the entire iterator.

In applications where **`None` is a valid node value**, returning `None` cannot distinguish "found a node whose value is `None`" from "not found." In such cases return `(found, value)`, a result object, or the node itself instead of just `value`.

### 11.3. Checking a Condition Without Building a List

~~~python
has_negative = any(
    value < 0 for value in preorder_values(root)
)
~~~

`any` stops at the first element making the condition true. Likewise, `all` stops at the first element making the condition false.

### 11.4. Early Stopping Does Not Rewind State

Once an iterator has yielded three elements, it sits at the fourth state. If you keep the iterator variable and use it again, the next call resumes from there:

~~~python
it = preorder_values(root)

assert next(it) == "A"
assert next(it) == "B"

remaining = list(it)
assert remaining == ["D", "E", "C", "F"]
~~~

To start over, call **preorder_values(root)** to create a fresh generator.

## 12. What Is the Iterator's State While Paused?

To design a lazy iterator, answer four questions:

1. **Which nodes have already been yielded?** Those nodes must not be yielded a second time.
2. **Which nodes have been discovered but not yet yielded?** They must be retained in the stack or queue.
3. **Which subtrees still remain to be processed?** These can be represented via untraversed links or state variables.
4. **Where does the next call resume?** Retain the current pointer, stack, queue, or completed-child state.

| Iterator | Typical minimal state | What must be known upon resume |
| --- | --- | --- |
| Preorder | Stack of pending nodes | Which branch to process next, left or right |
| Inorder | Ancestor stack + `current` | Descend left further or pop a node from stack |
| Postorder | Stack + `current` + `last_visited` | Whether the right child has finished |
| Level-order | Queue of pending nodes | Which node at the front of the level goes next |

A correct iterator does not need to store **the full history**, only enough state to preserve ordering without duplicating or skipping nodes.

### 12.1. Why Cannot Values Replace Node Identity?

~~~text
        root("A")
        /      \
   node("X")  node("X")
~~~

Two child nodes have the same value yet are two distinct objects. If an iterator uses a set of seen values to skip duplicates, it will miss a valid node.

In a standard tree, each node has a single path from `root`, so no visited set is needed. If the actual structure is a **DAG with shared nodes** or a cyclic graph, decide whether to traverse by **paths** or each **node object once**; when visiting each node once, key `visited` by node identity.

## 13. What If the Tree Mutates While the Iterator Is Active?

The iterators above assume **left/right links remain stable throughout traversal**. If the tree is modified between two `next` calls, behavior can change depending on mutation timing and retained state.

### 13.1. Mutations Can Cause Skipped or Extra Visits

For instance, preorder pushes right and left children onto the stack **before yielding the current node**. If the caller modifies a node's children after it has been processed, old references already on the stack may still be visited. If the caller modifies children of a node not yet processed, the iterator may observe the new links upon reaching it.

For inorder, an iterator may be holding a node on the stack and will read **right** after yielding it. Mutating `right` while paused can affect which branch is entered upon resume.

Thus, there is no "automatically right" behavior for arbitrary tree edits mid-traversal.

### 13.2. Three Common API Policies

**Disallow mutation during traversal:** Document that the tree must stay unchanged until the iterator finishes. This is the simplest contract for educational examples.

**Fail-fast:** The tree tracks a version/modification counter. The iterator records the version on creation; each `next` checks the current version. If the tree changed, raise an error such as `ConcurrentModificationError` depending on the API. This detects edits without attempting to repair the iterator.

**Snapshot:** Create a structural copy before traversing. The iterator walks the snapshot and is unaffected by edits to the original tree; the tradeoff is **O(n)** copy memory and time.

Never claim an iterator is **snapshot** or **fail-fast** unless the code implements that mechanism.

### 13.3. Mutating Values vs. Mutating Links

If an iterator yields **Node references**, callers can observe a new value on a retained node. If an iterator yields the **value read at yield time**, an already-yielded value does not change retroactively.

Modifying `left/right` links can change the **reachable node set**. Modifying payload only changes node data. An API should distinguish the two if applications depend on snapshot or fail-fast semantics.

## 14. Stopping, Closing, and Generator Lifecycles

A paused generator can hold references to:

- The stack or queue of pending nodes.
- The current node, last visited node, and other local variables.
- Objects referenced by those local variables.

If a tree is very large and the caller holds onto an unused generator, references inside its frame can keep parts of the tree alive.

### 14.1. Closing a Generator Explicitly

Python generators expose a **close()** method. Calling `close` raises `GeneratorExit` at the yield point and terminates the generator, letting the frame release local variable references upon exit.

~~~python
it = preorder_values(root)
first = next(it)

# No further traversal needed:
it.close()
~~~

If a generator uses external resources like files or cursors, manage them with **try/finally** or a context manager so resources close cleanly on completion, error, or early close.

### 14.2. Not Every Iterator Needs `close`

Pure in-memory iterators holding only a stack/queue in RAM generally do not need closing for correctness. `close` is helpful when you want to terminate a paused generator early and release its references/resources sooner.

Do not confuse **StopIteration** with **GeneratorExit**:

- `StopIteration` signals the iterator has run out of elements.
- `GeneratorExit` is raised when a generator is closed.

## 15. Common Pitfalls When Designing Lazy Iterators

1. **Storing only the last yielded node:** Not enough to remember pending branches; the next step may have to restart from root or skip nodes.
2. **Pushing left child before right in a preorder stack:** Because of LIFO, right is popped first, breaking N-L-R.
3. **Forgetting to set `current` to the right subtree in inorder:** After yielding a node, the iterator skips the entire right branch.
4. **Comparing `last_visited` by value:** Two nodes can share a value; compare by identity.
5. **Yielding the parent too early in postorder:** Both left and right children must be processed first.
6. **Using a stack for level-order:** A stack turns FIFO into LIFO, breaking level-by-level order.
7. **Building the result list up front:** Loses early-stopping benefits and raises memory to O(n).
8. **Assuming lazy always means O(1) memory:** The stack can be O(h), and the queue can be O(w).
9. **Reusing an exhausted generator:** Generators do not rewind; create a new iterator.
10. **Assuming two iterators share progress:** Two separately created generators have separate state even on the same tree.
11. **Mutating the tree without a contract:** Can skip nodes, revisit nodes, or enter unexpected branches.
12. **Confusing trees with graphs:** With cycles, traversal without `visited` can loop infinitely.
13. **Holding unused iterators for a long time:** The generator frame keeps references to waiting nodes.
14. **Catching `StopIteration` inside a `for` loop as an error:** `for` loops handle exhaustion automatically; catch it only when calling `next` manually.

## 16. Testing Iterators Across Tree Shapes

A correct iterator should be tested on varied shapes, not only balanced examples.

### 16.1. Empty Tree

~~~python
assert list(preorder_values(None)) == []
assert list(inorder_values(None)) == []
assert list(postorder_values(None)) == []
assert list(levelorder_values(None)) == []
~~~

### 16.2. Single-Node Tree

~~~python
single = Node("only")

assert list(preorder_values(single)) == ["only"]
assert list(inorder_values(single)) == ["only"]
assert list(postorder_values(single)) == ["only"]
assert list(levelorder_values(single)) == ["only"]
~~~

### 16.3. Left-Only or Right-Only Chains

~~~python
left_chain = Node("A", Node("B", Node("C")))
right_chain = Node("A", None, Node("B", None, Node("C")))

assert list(preorder_values(left_chain)) == ["A", "B", "C"]
assert list(inorder_values(left_chain)) == ["C", "B", "A"]
assert list(postorder_values(left_chain)) == ["C", "B", "A"]

assert list(preorder_values(right_chain)) == ["A", "B", "C"]
assert list(inorder_values(right_chain)) == ["A", "B", "C"]
assert list(postorder_values(right_chain)) == ["C", "B", "A"]
~~~

On skewed trees, h = n; this also verifies that iterative iterators do not depend on Python's recursion limit.

### 16.4. Duplicate Values on Distinct Nodes

~~~python
duplicates = Node("X", Node("X"), Node("X"))

assert list(preorder_values(duplicates)) == ["X", "X", "X"]
assert list(postorder_values(duplicates)) == ["X", "X", "X"]
~~~

If an iterator skips a node just because its `value` was already seen, it is no longer a tree traversal.

### 16.5. Testing Exhaustion and Independent State

~~~python
it = iter(preorder_values(single))
assert next(it) == "only"

try:
    next(it)
except StopIteration:
    pass
else:
    raise AssertionError("iterator should be exhausted")

again = iter(preorder_values(single))
assert next(again) == "only"
~~~

A new traversal creates a fresh iterator; the old iterator stays exhausted.

## 17. Choosing the Right Iterator and State Structure

| Need | Suitable iterator / structure | State to retain |
| --- | --- | --- |
| Process node before subtrees | Preorder | Stack of pending nodes |
| Binary search tree, ascending keys under comparator | Inorder | Left-path stack + `current` |
| Process subtrees before parent | Postorder | Stack + `current` + `last_visited` |
| Level-by-level processing, shortest edge distance | Level-order/BFS | FIFO queue |
| Only the first few results | Any suitable iterator + early stop | Traversal state at stop point |
| Multiple independent passes | New iterator per pass | Separate state per iterator |
| Immutable snapshot while tree mutates | Iterator over snapshot | Snapshot and traversal state |

### Example: Inorder on a Binary Search Tree

For a **binary search tree (BST)** where left keys are smaller than the node and right keys are larger under a comparator, inorder yields keys in ascending order:

~~~text
          8
        /   \
       3     10
      / \      \
     1   6      14

Inorder: 1, 3, 6, 8, 10, 14
~~~

This relies on the **BST invariant**, not a general property of all binary trees. Without key ordering, inorder is simply an L-N-R traversal convention.

## 18. Self-Check

**Q1.** How does a lazy iterator differ from an eager traversal that builds a list?

**Q2.** What information must an iterator retain so fetching the next element does not restart from `root`?

**Q3.** In stack-based preorder, why push the right child before the left child?

**Q4.** What two roles do `stack` and `current` solve in inorder?

**Q5.** What situation does `last_visited` distinguish in postorder?

**Q6.** Why can comparing `last_visited.value` with `node.right.value` be wrong?

**Q7.** Does level-order use a queue or a stack? Why?

**Q8.** State the total time and auxiliary memory complexity of inorder on an n-node tree of height h.

**Q9.** On a balanced tree, what is h typically in terms of n? On a skewed tree, what can h be?

**Q10.** Why does converting a generator to a list forfeit the memory benefit of lazy traversal?

**Q11.** If you only need the first three values of preorder, which Python tool limits the number of consumed elements?

**Q12.** Do two calls to a generator function create two generators that share progress?

**Q13.** If a node's `right` link changes while an inorder generator is paused after yielding that node, can the next `next` call be affected?

**Q14.** What problem can occur with an iterator lacking a visited set on a cyclic structure?

**Q15.** When should you choose fail-fast vs. snapshot?

**Q16.** Which references can an unused generator still retain if kept in a variable?

**Q17.** Why must two nodes with the same `value` still be yielded as two separate elements?

**Q18.** Does inorder on every binary tree always produce an ascending sequence?

<details>
<summary>Answer Hints</summary>

1. Lazy creates/yields one element on demand; eager builds and holds the entire sequence before the consumer processes it.
2. Discovered-but-unyielded nodes, current position, and information about remaining subtrees/branches.
3. A stack is LIFO; pushing right first leaves left on top to be popped first.
4. `stack` holds ancestors to return to; `current` tracks the descending branch or next right subtree.
5. Knowing whether the top node's right subtree has already been processed before yielding the parent.
6. Two distinct nodes can have the same `value`; compare object identity with `is`.
7. A FIFO queue to process nodes level by level; a stack descends deep along branches.
8. **O(n)** total time, **O(h)** auxiliary memory.
9. Balanced trees typically have h = O(log n); skewed trees can have h = O(n).
10. A list stores n additional output values, requiring O(n) memory beyond iterator state.
11. **itertools.islice(iterator, 3)**.
12. No. Each new generator has its own frame and state.
13. Yes. The generator reads the `right` link upon resuming after `yield`, so it may enter a new branch or miss the old one.
14. It can loop infinitely or revisit nodes; use `visited` by identity if the structure is really a graph.
15. Choose fail-fast to detect edits and refuse continuing; choose snapshot when results must reflect a point-in-time view, accepting copy cost.
16. The stack/queue of waiting nodes, `current`, `last_visited`, and local references in the frame.
17. Traversal visits **nodes**, not a set of unique values; two node objects occupy two distinct positions in the tree.
18. No. Only a BST with a suitable key invariant produces inorder in key order.

</details>

## Takeaways

A **lazy iterator** does not build the entire output sequence up front; it retains just enough state to yield each node when requested. **Preorder** typically keeps a stack of waiting branches, **inorder** keeps a left-path stack plus `current`, **postorder** tracks whether the right subtree is complete via `last_visited`, and **level-order** keeps a FIFO queue.

Each node is processed a constant number of times, so total time is **O(n)**. Traversal memory is typically **O(h)** for DFS variants and **O(w)** for level-order; converting to a list still requires **O(n)** output memory. Define mutation contracts clearly, distinguish node identity from value, and create a fresh iterator whenever an independent pass is needed.
