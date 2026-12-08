# Morris Traversal with Temporary Threads and Safe Usage Conditions

When running an inorder traversal of a binary tree, the familiar approaches use recursion or a stack to remember nodes to return to. Yet if the tree is very deep, you can use **Morris traversal**: temporarily create a link from the rightmost node of the left subtree back to the parent node, then follow that link to return after finishing the left branch.

This achieves **`O(n)` time and `O(1)` auxiliary memory** for the traversal itself, with one crucial caveat: the algorithm **mutates the tree's `right` pointers while running**. If it exits early, raises an exception, pauses inside a generator, or lets another thread read the tree midway, the tree may still contain temporary threads and violate standard tree invariants.

This lesson belongs to the **Tree Traversal and Transformation** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data-structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, covering invariants, operations, and time/memory complexity to choose the right structure. Here we focus on **how Morris traversal uses temporary links in place of a stack** and the conditions required to guarantee those links are safely restored.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish inorder and preorder traversal implemented via recursion, explicit stack, or Morris traversal.
2. Identify the **inorder predecessor** of a node with a left subtree.
3. Explain how to create and remove a **temporary thread** from the predecessor back to the current node.
4. Implement Morris inorder and preorder using **identity** comparison to recognize temporary threads.
5. Explain why Morris traversal runs in `O(n)` time and `O(1)` auxiliary memory.
6. State the safety preconditions: valid binary tree, permission to mutate links, exclusive access, and completing the pass to remove all threads.
7. Recognize the hazards of early returns, throwing callbacks, paused generators, concurrent access, and structure-dependent metadata.
8. Choose among Morris, explicit stack, and recursion based on memory limits, immutability, and early-exit requirements.

## 2. The Traversal Problem and Stack Cost

In a binary tree, each node has at most two links: `left` and `right`.

```text
                 4
               /   \
              2     6
             / \   / \
            1   3 5   7
```

Three basic DFS traversal orders:

| Traversal type | Processing order | Result on tree above |
|---|---|---|
| **Preorder** | Node → Left → Right | `4, 2, 1, 3, 6, 5, 7` |
| **Inorder** | Left → Node → Right | `1, 2, 3, 4, 5, 6, 7` |
| **Postorder** | Left → Right → Node | `1, 3, 2, 5, 7, 6, 4` |

Recursion uses the **call stack** to remember return points. An iterative DFS typically uses a program-managed stack. Both can require `O(h)` auxiliary memory, where `h` is tree height:

- A balanced tree has `h = O(log n)`.
- A chain-skewed tree has `h = Θ(n)`.

Morris traversal repurposes otherwise `null` right-child pointers to temporarily store return paths. As a result, it needs neither a recursion stack nor an explicit stack.

## 3. Which Node Is the Inorder Predecessor?

For a node `current` that has a left subtree, its **inorder predecessor** is the **rightmost node in `current`'s left subtree**.

```text
             8  ◀── current
            /
           4
          / \
         2   6
            / \
           5   7  ◀── predecessor

predecessor(current=8) = 7
```

Because inorder finishes the entire left subtree before visiting `current`, the predecessor is the very last node visited in that left branch. After visiting the predecessor, the algorithm must return to `current`, visit it, and move into its right subtree.

In a standard binary tree, the predecessor's `right` link is `null`: it has no right child in the original tree. Morris exploits that empty slot to store the return link.

## 4. The Morris Idea: Turning a Null Link into a Temporary Return Thread

Suppose `current` has a left subtree and `pred` is its inorder predecessor.

**First encounter:** if `pred.right` is `null`, temporarily set:

```text
pred.right = current
```

Then descend to `current.left`. This new link is called a **thread**: once the left branch finishes and reaches `pred`, the algorithm follows `pred.right` back up to `current`.

**Second encounter:** when returning to `current` via the thread, we observe `pred.right is current`. We must then **remove the thread** by setting:

```text
pred.right = null
```

Then process `current` and move to `current.right`.

```text
Before creating thread:            While traversing left branch:

       current                            current
       /                                  /
      ...                                ...
       \                                /
       pred                            pred
       right = null                    right ─────▶ current

After returning:

       current
       /
      ...
       \
       pred
       right = null       (thread removed)
```

The temporary link makes the pointer graph **briefly cyclic**: from `current` down the left subtree to `pred`, then `pred.right` back to `current`. The algorithm controls that cycle by precisely detecting `pred.right is current` and removing it on the second visit.

**Morris allocates no new nodes.** It temporarily mutates an existing pointer field and restores its original value afterward.

## 5. Visiting a Node with a Left Subtree Twice

In Morris inorder, each `current` node with a left child passes through two states:

| State | Condition | Action |
|---|---|---|
| Thread not yet created | `pred.right is None` | Set `pred.right = current`, move to `current.left` |
| Return thread already present | `pred.right is current` | Remove thread, visit `current`, move to `current.right` |

If `current.left is None`, no predecessor search is needed: visit `current` immediately and move to `current.right`. That right link may be a real right child or a previously installed thread; the loop simply continues on whatever node it points to.

### Why Compare by Identity?

In Python, write `pred.right is current`, not `pred.right == current`. Morris needs to know **whether the link points to the exact `current` object**. Two distinct nodes can hold the same value, or a class might implement `__eq__` so distinct nodes compare equal by content. Value equality does not prove `pred.right` is the return thread to `current`.

In C/C++, comparing pointers `pred->right == current` likewise compares object identity by address.

## 6. Tracing Morris Inorder on a Small Tree

Consider the tree:

```text
                 4
               /   \
              2     6
             / \   / \
            1   3 5   7
```

Step by step:

1. `current=4`: predecessor of `4` is `3`. `3.right` is null; create thread `3.right=4`; move to `2`.
2. `current=2`: predecessor is `1`. Create thread `1.right=2`; move to `1`.
3. `current=1`: no left child; visit `1`, follow `1.right` to `2` (thread).
4. `current=2`: predecessor `1` has `right is 2`; remove thread, visit `2`, move to `3`.
5. `current=3`: no left child; visit `3`, follow `3.right` to `4` (thread).
6. `current=4`: predecessor `3` has `right is 4`; remove thread, visit `4`, move to `6`.
7. `current=6`: predecessor is `5`. Create thread `5.right=6`; move to `5`.
8. `current=5`: visit `5`, follow thread back to `6`.
9. `current=6`: detect and remove thread `5.right=6`; visit `6`, move to `7`.
10. `current=7`: visit `7`; move to null and finish.

```text
Threads created:
    1.right ──temporary──▶ 2
    3.right ──temporary──▶ 4
    5.right ──temporary──▶ 6

Every thread is removed before the algorithm finishes:
    1.right = null
    3.right = null
    5.right = null

Inorder sequence: 1, 2, 3, 4, 5, 6, 7
```

Notice that `1`, `3`, and `5` had no real right children in the original tree. Their right pointers were borrowed strictly as return paths and restored to `null`.

## 7. Morris Inorder Algorithm

Pseudocode:

```text
morris_inorder(root):
    current = root

    while current != null:
        if current.left == null:
            visit(current)
            current = current.right
        else:
            pred = current.left
            while pred.right != null and pred.right != current:
                pred = pred.right

            if pred.right == null:
                pred.right = current       // Create thread.
                current = current.left
            else:
                pred.right = null          // Remove thread.
                visit(current)
                current = current.right
```

Key properties:

- **No stack or recursion.**
- Whenever a return path is needed, find the predecessor and use its `right` field.
- Once the thread brings us back to `current`, remove it **before continuing**.
- Visit order is **left → node → right**, exact inorder.

## 8. Python Implementation: Morris Inorder

Using a simple node class:

```python
from dataclasses import dataclass


@dataclass(eq=False)
class Node:
    value: int
    left: "Node | None" = None
    right: "Node | None" = None


def morris_inorder(root: Node | None) -> list[int]:
    result = []
    current = root

    while current is not None:
        if current.left is None:
            result.append(current.value)
            current = current.right
            continue

        predecessor = current.left
        while (
            predecessor.right is not None
            and predecessor.right is not current
        ):
            predecessor = predecessor.right

        if predecessor.right is None:
            # First visit: create return path to current.
            predecessor.right = current
            current = current.left
        else:
            # Second visit: remove temporary thread before moving on.
            predecessor.right = None
            result.append(current.value)
            current = current.right

    return result


root = Node(
    4,
    left=Node(2, Node(1), Node(3)),
    right=Node(6, Node(5), Node(7)),
)

print(morris_inorder(root))  # [1, 2, 3, 4, 5, 6, 7]

# After completion, original links are restored.
assert root.left.right.value == 3
assert root.left.right.right is None
assert root.right.left.right is None
```

`result` is the output list, so the output itself occupies `O(n)` memory. **Morris traversal's auxiliary memory** is `O(1)` excluding output storage; variables `current`, `predecessor`, and a few temporary references are constant in count.

To realize that memory advantage, `result.append(...)` can be replaced with an in-place operation, provided the callback **does not raise exceptions, does not stop early, and does not inspect tree structure while threads exist**. That safety requirement is analyzed in detail below.

## 9. Morris Preorder: Visiting the Node When Creating the Thread

Preorder follows **node → left → right**. Morris preorder uses the exact same predecessors and thread creation/removal; only the visit timing changes:

- If `current.left is None`, visit `current` and move right.
- If `current` has a left subtree and `pred.right is None`, **visit `current` right before creating the thread**, then move left.
- If the thread already exists, remove it and move right; **do not visit `current` again**.

```text
morris_preorder(root):
    current = root

    while current != null:
        if current.left == null:
            visit(current)
            current = current.right
        else:
            pred = current.left
            while pred.right != null and pred.right != current:
                pred = pred.right

            if pred.right == null:
                visit(current)             // Preorder: visit on first encounter.
                pred.right = current
                current = current.left
            else:
                pred.right = null
                current = current.right
```

On the tree from Section 6, the output is `4, 2, 1, 3, 6, 5, 7`.

```python
def morris_preorder(root: Node | None) -> list[int]:
    result = []
    current = root

    while current is not None:
        if current.left is None:
            result.append(current.value)
            current = current.right
            continue

        predecessor = current.left
        while (
            predecessor.right is not None
            and predecessor.right is not current
        ):
            predecessor = predecessor.right

        if predecessor.right is None:
            result.append(current.value)
            predecessor.right = current
            current = current.left
        else:
            predecessor.right = None
            current = current.right

    return result


print(morris_preorder(root))  # [4, 2, 1, 3, 6, 5, 7]
```

A common bug is **visiting the node on both encounters**. Preorder visits only when installing the thread on the first encounter; the second encounter only removes the thread and moves on.

## 10. Why Does Morris Traversal Run in O(n) Time?

Look at the predecessor search loop:

```text
predecessor = current.left
while predecessor.right is not null
      and predecessor.right is not current:
    predecessor = predecessor.right
```

A nested loop inside an outer loop might look like `O(n²)`. Yet the total number of right-link steps across the entire traversal is **linearly bounded**:

1. Each node is processed a finite number of times in the procedure: in inorder, it is visited either when it has no left child or when returning via its thread.
2. Each thread is created at most once and removed exactly once.
3. Finding predecessors walks right spines inside left subtrees; these paths do not cause the entire tree to be re-scanned for every node.
4. Total edge and thread traversals across the full run are bounded by a constant multiple of the number of nodes/edges.

Hence:

\[
T(n)=O(n).
\]

On an `n`-node tree, every node must be visited at least once, giving lower bound `\Omega(n)`. Combining both:

\[
\boxed{T(n)=\Theta(n).}
\]

### Auxiliary Memory

Morris retains only a fixed number of pointers and loop variables:

\[
\boxed{S_{\mathrm{aux}}(n)=O(1).}
\]

This excludes any output list if collecting all values, as well as memory used by callbacks or external structures. If the code returns an `n`-element list like the Python examples above, the function uses `O(n)` output space; only **Morris control state** is `O(1)`.

## 11. Why Are Temporary Links Restored When Traversal Completes?

Morris inorder relies on two states for each predecessor:

1. **Before the first encounter:** `pred.right` is `None`. This is an empty right link in the original tree.
2. **After the first encounter:** `pred.right` points to `current`. Upon reaching `pred`, the algorithm follows this link back to `current`.
3. **Second encounter:** the algorithm detects `pred.right is current`, resets it to `None`, and then moves on.

Every thread is created upon entering a left subtree and removed when returning via that very thread. When the loop terminates normally (`current is None`), **no threads created by the algorithm remain**.

This requires the loop to run to completion. If control exits mid-traversal, the "create a thread then remove it later" pairing breaks down.

### Structure Is Restored, Not Arbitrary External Mutations

Morris restores only the `right` link fields it temporarily modified. If a callback alters `left`, `right`, deletes nodes, or modifies metadata, Morris is not responsible for undoing those changes. To preserve structural restoration guarantees, **do not mutate the tree in other ways while Morris is running**.

## 12. First Safety Condition: Valid Binary Tree Structure

Basic Morris traversal assumes:

- Every node has readable and writable `left` and `right` fields.
- Input is a **proper binary tree**: no pre-existing cycles, no child node shared across multiple parents.
- `right` links used for predecessors start as `None`.
- The algorithm has permission to modify those links.

It cannot be applied unmodified to n-ary trees lacking left/right fields, cyclic graphs or DAGs with shared nodes, already-threaded trees using another convention unless existing threads are distinguished, or sentinel-based structures unknown to the algorithm.

If input violates this model, use an explicit stack, recursion, or a traversal built for the actual structure.

## 13. Second Safety Condition: Permission to Mutate and Restore Links

While Morris runs, a `right` field that was `None` temporarily points upward to an ancestor. Therefore:

- The tree cannot be an **immutable/persistent** structure forbidding mutation.
- Not every `right` pointer observed mid-traversal can be treated as a real child edge.
- You must have write access to the `right` fields used as threads.
- No concurrent operation may modify those fields simultaneously.
- Once the algorithm completes normally, threads must all be removed.

If the node type tracks `parent`, `height`, `subtree_size`, checksums, or structure-derived metadata, temporary threads can render that metadata **temporarily inconsistent during traversal**. Basic Morris does not update auxiliary fields because it uses threads strictly for control flow.

**Example:** another routine computing height by walking `right` pointers while Morris is running could hit an ancestor return thread and loop wrongly. Even though Morris removes threads upon completion, mid-traversal concurrent reads remain unsafe.

## 14. Third Safety Condition: Never Exit Early While Threads Remain

This is a practical hazard often overlooked. Consider:

```python
def unsafe_find(root, target):
    current = root
    while current is not None:
        if current.left is not None:
            predecessor = current.left
            while (
                predecessor.right is not None
                and predecessor.right is not current
            ):
                predecessor = predecessor.right

            if predecessor.right is None:
                predecessor.right = current
                current = current.left
                continue

            predecessor.right = None
            if current.value == target:
                return current  # DANGEROUS: other threads may still exist.
            current = current.right
        else:
            if current.value == target:
                return current  # Ancestor threads may still exist here too.
            current = current.right
```

This function can return while one or more ancestor threads remain unremoved. The tree is left with temporary cycles, causing future normal traversals to loop infinitely or read wrongly.

**Never insert an early `return` inside a Morris loop merely because a target was found.** If early stopping is needed, you must have a mechanism to **clean up all active threads** before returning—which requires dedicated design and verification not present in basic Morris.

A simpler option is to **finish the traversal loop while stopping result collection** once the target is found. That leaves the tree completely restored, at the expense of not saving the remaining traversal steps.

## 15. Callbacks, Exceptions, and Generators Can Leave Temporary State Behind

### Throwing Callbacks

If code invokes `visit(node)` mid-Morris and the callback raises an exception, the loop aborts. Threads already installed but not yet revisited remain in the tree.

```python
def visit(node):
    if node.value == 4:
        raise RuntimeError("Processing error")
```

If `visit` is invoked while an ancestor's thread exists, the exception unwinds out of the function and **never reaches the thread-removal step**. Do not pass arbitrary exception-throwing callbacks into Morris without a proven cleanup strategy.

### Generator `yield` Exposes Intermediate State

A generator function might `yield node.value` while Morris holds active threads. At `yield`, execution **pauses** while the tree still carries temporary links. The caller could inspect the tree while paused, pull a few items and discard the generator, or close/cancel the task before completion.

If the generator is abandoned mid-way, code after `yield` never executes to remove threads. Therefore, **do not turn Morris into a plain generator** unless you implement and thoroughly test a close/cancellation cleanup protocol.

### Can `try/finally` Fix It?

`try/finally` ensures cleanup code runs, yet **`finally` by itself does not know which predecessors currently hold threads**. For `finally` to restore links accurately, the algorithm would need to track or reconstruct all active threads. Keeping a list of active threads takes `O(h)` memory, defeating Morris's `O(1)` memory advantage.

Never add a speculative `finally: root = rebuild(root)` or blindly clear `right=None`: that would erase **real right children** and corrupt data.

## 16. Concurrent Access: The Tree Is Unsafe for Other Readers Mid-Traversal

Morris temporarily turns some `right` pointers into return paths to ancestors. Thus, while running:

- Another thread running DFS/BFS could follow a thread into a cycle.
- A thread mutating left/right children could invalidate predecessors.
- Queries on parent/children/height could observe inconsistent state.
- In languages with data-race memory models, unsynchronized reads/writes on the same field cause undefined behavior.

When using Morris in a multi-threaded system, acquire **exclusive access to the entire tree for the full duration of thread creation and removal**, such as holding an appropriate write lock. Per-node locking or locking only during thread writes is insufficient if readers can still walk the tree.

If multiple concurrent readers are required, immutable/persistent structures or non-mutating stack traversals are usually far more suitable.

## 17. Trees with Parent Pointers or Metadata: When to Avoid Morris

Basic Morris modifies only `right`, leaving `parent` untouched. If nodes store `left`, `right`, and `parent`, then `predecessor.right = current` **does not update `predecessor.parent` to `current`**. While the thread exists, `parent` and `children` relationships are inconsistent.

Likewise, if nodes store `subtree_size`, `height`, `depth`, subtree hash/Merkle digests, Euler-tour indices, or ancestor tables, those fields reflect the original tree rather than temporary threads. Morris is not a logical tree transformation; it temporarily borrows pointers for traversal control.

**Consider Morris only when temporary links cannot be observed by other logic**, or when the tree has no secondary invariants broken in ways that matter to the application. Otherwise, an explicit stack is much easier to keep safe.

## 18. Comparing Morris, Explicit Stack, and Recursion

| Criterion | Recursion | Explicit stack | Morris |
|---|---|---|---|
| Traversal order | Easy to express | Requires explicit state | Uses threads to return |
| Time | `O(n)` | `O(n)` | `O(n)` |
| Auxiliary memory | `O(h)` call stack | `O(h)` stack in typical DFS | `O(1)` control state |
| Mutates input tree | No | No | **Yes, temporarily** |
| Early stopping | Natural | Natural | Dangerous while threads exist |
| Callbacks/exceptions | Easier to manage | Easier to manage | Risks leaving dangling threads |
| Concurrent reads | Safe if read-only | Safe if read-only | Unsafe while threads exist |
| Immutable trees | Works | Works | Not usable directly |

Morris shines when **auxiliary memory is a strict bottleneck** and you can guarantee exclusive access and full completion without interruption. When maintainability, early cancellation, or shared read access matters more, an explicit stack is usually the pragmatic choice.

## 19. Postorder Morris and Why It Is More Complex

Morris inorder and preorder install a thread from predecessor to `current` and visit the node at the right moment. **Postorder (left → right → node)** is harder because it must process nodes along the right boundary of a left subtree upon returning.

A classic approach:

1. Create a **dummy root** with `left = root` so the original root is handled uniformly.
2. Install threads from predecessor to `current` just like Morris inorder.
3. Upon returning, **temporarily reverse the right links along the boundary** from `current.left` to the predecessor.
4. Visit nodes in reverse from the predecessor back up to `current.left`.
5. Reverse the boundary back to restore it, then remove the thread.

```text
Right boundary of left subtree:

        current
        /
       L
        \
         A
          \
           B
            \
             pred ──thread──▶ current

Temporarily reverse boundary to visit:

pred → B → A → L

After visiting, reverse back:
L → A → B → pred

Then remove pred.right = current.
```

Morris postorder still achieves `O(n)` time and `O(1)` auxiliary space, yet boundary reversal and restoration are notably more error-prone. If your goal is learning temporary threading and safety invariants, **inorder is the clearest baseline**; implement postorder only alongside dedicated invariant tests for the boundary-reversal step.

## 20. Testing: Do Not Check Only Output Order

A buggy Morris traversal can return the exact right sequence while forgetting to remove a thread in an edge case. Tests must verify **both output values and post-traversal tree structure**.

Cases to include:

1. Empty tree.
2. Single-node tree.
3. Left-only chain.
4. Right-only chain.
5. Balanced tree with both children at multiple levels.
6. Skewed tree with multiple levels having left subtrees.
7. Trees where a predecessor lies deeper along a right spine during predecessor search.
8. Running inorder then preorder on the same tree and verifying links stay intact.
9. Comparing outputs against recursive/stack reference traversals.
10. Verifying every thread is removed after normal completion.

### Checking Links via Snapshots

On small trees, record all edges beforehand:

```python
def snapshot_links(root: Node | None):
    result = {}
    stack = [] if root is None else [root]
    while stack:
        node = stack.pop()
        result[id(node)] = (
            id(node.left) if node.left is not None else None,
            id(node.right) if node.right is not None else None,
        )
        if node.left is not None:
            stack.append(node.left)
        if node.right is not None:
            stack.append(node.right)
    return result


before = snapshot_links(root)
inorder = morris_inorder(root)
after = snapshot_links(root)

assert inorder == [1, 2, 3, 4, 5, 6, 7]
assert before == after
```

The snapshot helper uses a stack and `O(n)` memory **strictly for testing**. Do not count test instrumentation toward Morris traversal's auxiliary space.

### Differential Testing Against Reference Implementations

Generate random valid binary trees, compute inorder via recursion or a stack, and compare with Morris. After every run, confirm the left/right link snapshot matches the original. This catches both ordering bugs and failure to restore links.

**Do not run the snapshot check mid-Morris:** temporary threads make the structure temporarily non-tree-like, and a DFS snapshot without `seen` would loop infinitely.

## 21. Common Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Failing to find the rightmost node of the left subtree as predecessor | Places thread in wrong spot, skipping or repeating nodes | Walk `right` until null or pointing back to `current` |
| Not distinguishing a thread from a real right child | Creates duplicate threads or takes wrong branch | Check `pred.right is current` |
| Using value equality instead of identity | Distinct nodes with equal content get confused | Use pointer/identity comparison |
| Forgetting to remove the thread on the second visit | Leaves cycles in tree afterward | Set `pred.right = None` before moving on |
| Visiting inorder node on the first encounter | Breaks inorder sequence | Visit only when no left child or when removing thread |
| Visiting preorder node on both encounters | Node processed twice | Preorder visits only when installing the thread |
| Returning immediately upon finding a value | Ancestor threads remain dangling | Finish traversal to clean up, or use another algorithm |
| Passing callbacks that may throw exceptions | Loop aborts with unremoved threads | Avoid uncontrolled callbacks or provide proven cleanup |
| Yielding from a generator and abandoning early | Tree left in temporary threaded state | Avoid plain generators or provide full cleanup protocol |
| Allowing concurrent reads while running | Readers hit temporary cycles | Hold exclusive lock over entire tree |
| Running on immutable trees | Cannot install threads | Use stack or recursion |
| Running on DAGs/shared-node structures | Predecessor/unique-path assumptions break | Use graph algorithms |
| Ignoring parent pointers or metadata | Secondary invariants break during traversal | Avoid Morris if metadata must stay continuously consistent |

## 22. Practice Exercises

**Exercise 1 — Finding predecessor.** In a tree with root `8`, left `4`, right `12`, where `4` has right `6` and `6` has right `7`, which node is the inorder predecessor of `8`?

**Hint:** The rightmost node in the left subtree is `7`.

**Exercise 2 — First encounter.** With `current=8` and predecessor `7`, if `7.right is None`, what does Morris inorder do next?

**Hint:** Set `7.right = 8` as a thread, then move down to `8.left`.

**Exercise 3 — Second encounter.** When returning to `current=8` and finding `7.right is current`, what must happen before moving to the right subtree?

**Hint:** Remove the thread with `7.right = None`, visit `8`, then move to `8.right`.

**Exercise 4 — Identity check.** Two distinct nodes share `value=5`, and the node class defines `__eq__` comparing only `value`. Why must thread detection use `is`?

**Hint:** The thread must point to the exact `current` object; two value-equal nodes are not necessarily the same object.

**Exercise 5 — Preorder.** On the tree rooted at `4` with both subtrees from Section 2, when does Morris preorder visit node `4`?

**Hint:** On the first encounter, immediately before installing the thread from the left subtree's predecessor back to `4`.

**Exercise 6 — Complexity.** Morris inorder has a predecessor loop nested inside the `while` loop. Why is it not `O(n²)`?

**Hint:** Total steps across all links over the entire algorithm are amortized linear; each thread is created and removed once, and predecessor walks do not re-scan the whole tree per node.

**Exercise 7 — Memory.** A Morris function returns a list of `n` values. Is the function's total auxiliary memory `O(1)` or `O(n)`?

**Hint:** Morris control state is `O(1)`, while the output list takes `O(n)`. Saying `O(1)` excludes output storage.

**Exercise 8 — Early exit.** Why can `return node` right after finding a target corrupt the tree?

**Hint:** Threads installed at ancestors may not have been removed yet; breaking out skips the return visits needed to remove them.

**Exercise 9 — Generator.** A generator yields each value as Morris visits a node. What happens to the tree while the generator is paused?

**Hint:** Temporary links may still exist; callers reading the tree then see a structure that is temporarily not a clean tree.

**Exercise 10 — Parent pointers.** Why is Morris unsuitable if an application requires `parent` and `children` to describe the exact same structure at all times?

**Hint:** Setting `pred.right=current` does not update `pred.parent`; the two-way invariant is temporarily broken.

**Exercise 11 — Choosing an algorithm.** An immutable tree is read concurrently by multiple threads, and the app needs to find a node and stop immediately upon finding it. Choose Morris or stack?

**Hint:** Explicit stack or another non-mutating algorithm. Morris requires mutating links and is unsafe for immutable trees, concurrent reads, and early exits.

**Exercise 12 — Restoration testing.** Beyond comparing inorder output, what must you test to confirm Morris leaves no threads behind?

**Hint:** Take snapshots of `left/right` links before and after traversal, and assert they are identical upon completion.

## 23. Safe Morris Usage Checklist

Before choosing Morris traversal, verify:

1. **Valid structure:** Is the input a valid binary tree with no shared nodes or pre-existing cycles?
2. **Write permission:** Can `right` fields be temporarily modified and restored?
3. **No existing threads:** Does the tree avoid another threading convention unhandled by the algorithm?
4. **No concurrent readers:** Can the whole tree be locked/accessed exclusively during traversal?
5. **No competing structural edits:** Do callbacks or other tasks avoid modifying `left/right`?
6. **Runs to completion:** Are `return`, `break`, task cancellation, and abandoned generators prevented while threads exist?
7. **Exceptions controlled:** Are node visits guaranteed not to throw and exit before restoration?
8. **Compatible metadata:** Can parent pointers, heights, subtree sizes, and caches tolerate temporary threads?
9. **Output accounted separately:** If collecting `n` values, is it understood that output takes `O(n)` even though Morris state is `O(1)`?
10. **Restoration tested:** Are all left/right links verified identical before and after completion?
11. **Justified `O(1)` need:** Is avoiding stack memory important enough to accept the safety constraints of mutating the tree?

## 24. Summary

**Morris traversal** traverses a binary tree without an auxiliary stack by temporarily reusing the `null` right pointer of each **inorder predecessor** to point back to the parent. On the first visit to a predecessor, the algorithm installs a **thread** and descends into the left subtree; when the thread leads back up, it removes the link, visits the node in order, and proceeds right. Inorder visits upon returning; preorder visits upon initially installing the thread.

On a valid binary tree run to completion, Morris achieves **`Θ(n)` time and `O(1)` auxiliary memory**, excluding output storage. The tradeoff is **temporarily mutating tree structure**. It therefore requires write permission, exclusive access, no early exits or interrupting callbacks/generators while threads exist, and strict link restoration.

Morris is valuable when auxiliary memory limits truly matter and all safety conditions can be enforced. For immutable trees, concurrent readers, early-stopping queries, or trees whose parent pointers/metadata must stay continuously consistent, **an explicit stack is usually simpler and safer**. Understanding both the `O(1)` benefit and the mutability cost is key to selecting the right algorithm.
