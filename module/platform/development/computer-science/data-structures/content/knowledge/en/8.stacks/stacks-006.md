# Converting Recursion to an Explicit Stack

> **Chapter:** Stacks  
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

When a function calls itself, the program must remember the calls waiting to finish. That information is normally kept on the **call stack**. You can convert most recursive algorithms into iterative form by creating an **explicit stack** and pushing work states onto it.

This conversion is not merely "replacing `recursive_call()` with `stack.append()`". If a call still has work to do **after the child call returns**, you must also remember the resumption point, local variables, and sometimes return values. This lesson explains that conversion workflow, from simple problems to tree traversals, graph DFS, and multi-branch algorithms.

In `COMPUTER_SCIENCE_DATA_STRUCTURES`, stacks are one of the core building blocks alongside arrays, linked lists, queues, hash tables, trees, heaps, and graphs. Understanding how to convert recursion into a stack helps analyze **invariants, time, and space**, rather than merely writing code without function calls.

## 1. Why Does Recursion Need a Stack?

Consider the factorial function:

```python
def factorial(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n <= 1:
        return 1
    return n * factorial(n - 1)
```

When running `factorial(4)`, the outer call cannot multiply by `4` until `factorial(3)` returns. Similarly, `factorial(3)` waits on `factorial(2)`.

```text
Descending (pushing calls):
factorial(4)
  └─ factorial(3)
       └─ factorial(2)
            └─ factorial(1)  → 1

Returning (popping in LIFO order):
factorial(2) → 2 × 1  = 2
factorial(3) → 3 × 2  = 6
factorial(4) → 4 × 6  = 24
```

Each active call has a **call frame** holding the information needed to resume after its child call finishes. Depending on language and runtime, a frame may store:

- **Arguments and local variables:** e.g., `n = 4`.
- **Resumption point:** needing to multiply by `n` after receiving the child's result.
- **Intermediate results:** values already computed from an earlier branch.
- **Return control info:** the location where execution resumes after the call.

The stack operates in **LIFO** (*last in, first out*) order: the frame added last is completed and removed first.

An **explicit stack** uses the same basic operations:

| Operation | Meaning | Python `list` example |
|---|---|---|
| `push(x)` | Place new work on top | `stack.append(x)` |
| `pop()` | Retrieve the top work item | `stack.pop()` |
| `peek()` | Inspect the top item without removing | `stack[-1]` |
| Empty check | Check whether pending work remains | `while stack:` |

With a Python `list`, appending/popping at the end costs **amortized `O(1)`** for `append` and `O(1)` for end `pop()` under typical models; during a buffer expansion, `append` can cost more. A stack can also be backed by a linked list, depending on the workload.

### 1.1. How Do the Call Stack and Explicit Stack Differ?

The **call stack** is managed by the runtime during recursive calls. The programmer does not directly control the exact layout of each frame. An **explicit stack** is a data structure managed by the programmer (such as a `list` of frame objects in Python).

Switching to an explicit stack helps avoid **language/runtime recursion depth limits**, makes pending states easy to inspect, and lets you pause and resume an algorithm at will. However:

- It **does not eliminate** the need to store pending states; space can still grow with problem depth.
- It **does not automatically lower** the algorithm's time complexity.
- An explicit stack is usually allocated in the program's object memory and can still run out of memory.
- Actual cost depends on frame representation, allocation overhead, and runtime environment.

## 2. Conversion Principle: From a Call to a Work Record

For a general recursive function, treat each call as a **frame** holding at least three groups of information:

```text
Frame = {
    arguments,      # call inputs
    locals,         # local data needed on return
    phase           # current step within the function
}
```

The main loop then usually takes the form:

```text
stack = [frame_for_initial_call]

while stack is not empty:
    frame = stack[-1]

    if frame is at base case:
        compute this call's result
        pop frame
        pass result to parent call (if any)

    else if frame needs a child call:
        save phase / data needed after child returns
        push child call frame

    else:
        use child call results to finish frame
        pop frame and pass result upward
```

### 2.1. Six Steps to Convert a Function

1. **Identify base cases**: which calls return immediately without spawning child calls?
2. **List parameters and variables to retain**: after child calls return, which values does the parent still need?
3. **Number the states** (*phase* or *program counter*): before the first child call, waiting for the first child result, waiting for the second child result, etc.
4. **Choose how to pass results**: use a `last_return` variable, store into the parent frame, or emit `EXIT` events for deferred processing.
5. **Replace child calls with `push`**: update parent state **before** pushing the child frame onto the stack; the child frame runs first by LIFO.
6. **Define invariants and termination**: an empty stack means all work is done; every frame must progress toward a terminable state.

Not every recursive function needs a complex frame. If a function calls a child and has no remaining work afterward, each stack entry may need only the **input**. If it performs postorder work or combines two child results, frames must store **resumption points and intermediate results**.

### 2.2. Simulation Invariant to Preserve

A crucial invariant is:

> The frames in the explicit stack represent the exact recursive calls that have **started but not yet finished**, ordered from outermost call to innermost call. The top frame is the work to execute next.

Each `push` simulates a deeper call. Each `pop` simulates a function returning. For algorithms with work both before and after child calls, the `phase` field lets execution return to the **exact resumption point** instead of repeating prior steps.

## 3. Simple Example: Factorial and Pending Data

The factorial function at the start has one pending operation: **multiply by `n` after the child call returns**. It can be simulated with a stack holding only the numbers to multiply on the way back:

```python
def factorial_explicit_stack(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    pending = []
    for k in range(n, 1, -1):
        pending.append(k)       # pending work after child call returns

    result = 1                  # result of base case n <= 1
    while pending:
        k = pending.pop()       # successively 2, 3, ..., n
        result *= k

    return result


assert factorial_explicit_stack(0) == 1
assert factorial_explicit_stack(1) == 1
assert factorial_explicit_stack(4) == 24
assert factorial_explicit_stack(6) == 720
```

For `n = 4`:

| Step | Stack `pending` (bottom → top) | `result` |
|---|---|---:|
| Downward calls simulated | `[4, 3, 2]` | 1 |
| Pop `2` | `[4, 3]` | 2 |
| Pop `3` | `[4]` | 6 |
| Pop `4` | `[]` | 24 |

Each item `k` represents the job "after `factorial(k-1)` returns, multiply by `k`". The pop order `2,3,4` matches the order in which recursive calls complete on return.

**Complexity under a unit-cost multiplication model:** `O(n)` multiplications and `O(n)` auxiliary stack space. For very large integers, multiplication cost depends on bit length; `O(n)` here refers to the **operation count**, not exact bit-level runtime.

### 3.1. When a Plain Loop Replaces It Entirely

Factorial also has a cleaner loop version:

```python
def factorial_loop(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    result = 1
    for k in range(2, n + 1):
        result *= k
    return result
```

This loop needs no list of numbers to multiply; auxiliary space is `O(1)` in algorithm variables, ignoring storage for the large integer output. **Not every recursive algorithm can collapse the stack into a few variables like this.**

When a problem has branching children and post-return work, we need the more general simulation below.

## 4. Full Example: Fibonacci with Frames, Phases, and Return Values

Consider the direct recursive Fibonacci definition:

```python
def fibonacci_recursive(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n <= 1:
        return n
    return fibonacci_recursive(n - 1) + fibonacci_recursive(n - 2)
```

A call `fib(n)` with `n > 1` must evaluate **two** child calls and add their results only when both complete. Hence a frame needs to store:

- `n`: argument of the current call;
- `phase`: whether the first/second child has been called;
- `left`: result of `fib(n-1)` once returned.

We adopt the convention:

| `phase` | Meaning | Next action |
|---:|---|---|
| 0 | First child not called yet | Set `phase=1`, then push `fib(n-1)` |
| 1 | First child just returned | Save result in `left`, set `phase=2`, push `fib(n-2)` |
| 2 | Second child just returned | Add `left + last_return`, pop frame |
| Base case `n≤1` | No child calls | Return `n` and pop frame |

```python
from dataclasses import dataclass


@dataclass
class FibFrame:
    n: int
    phase: int = 0
    left: int = 0


def fibonacci_explicit_stack(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    stack = [FibFrame(n)]
    last_return = 0

    while stack:
        frame = stack[-1]

        if frame.n <= 1:
            last_return = frame.n
            stack.pop()
        elif frame.phase == 0:
            frame.phase = 1
            stack.append(FibFrame(frame.n - 1))
        elif frame.phase == 1:
            frame.left = last_return
            frame.phase = 2
            stack.append(FibFrame(frame.n - 2))
        else:
            last_return = frame.left + last_return
            stack.pop()

    return last_return


assert [fibonacci_explicit_stack(i) for i in range(8)] == [
    0, 1, 1, 2, 3, 5, 8, 13
]
```

### 4.1. Why Does `last_return` Never Get Mixed Up?

The loop always processes the **top frame**. When a child frame completes and is popped, `last_return` holds the value it just returned. The parent frame is now on top:

- If the parent is in `phase=1`, the newly returned value is the first child's result; store it in `frame.left`.
- If the parent is in `phase=2`, `frame.left` already holds the first child's result, and `last_return` is the second child's result; add them and pass upward to the next parent.

**Updating `phase` before pushing the child** is critical. Forgetting to update it would make the parent frame repeat its first child call forever once the child returns.

### 4.2. Converting Recursion Does Not Automatically Improve the Algorithm

The code above **mirrors the exact call tree of naive Fibonacci**, which repeats many subproblems. Its runtime still grows exponentially (`Θ(φ^n)` under unit-cost integer addition, with `φ = (1+√5)/2`) and stack depth is `O(n)`.

If you only need the Fibonacci number, a two-variable iterative solution achieves `O(n)` additions and `O(1)` auxiliary space:

```python
def fibonacci_linear(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a
```

This speedup comes from **changing the algorithm**, not merely from using an explicit stack. If you execute the exact same child calls, total computation does not shrink.

## 5. Binary Trees: Simulating Work Before and After Child Calls

A very common example is **postorder** traversal: process the left subtree, then the right subtree, and finally the current node.

```python
def postorder_recursive(root) -> list[str]:
    output = []

    def visit(node) -> None:
        if node is None:
            return
        visit(node.left)
        visit(node.right)
        output.append(node.value)

    visit(root)
    return output
```

If you only push nodes onto a stack without tracking state, you easily end up processing nodes **before** their subtrees, yielding preorder instead of postorder.

### 5.1. `ENTER` / `EXIT` Event Pairs

The solution is to put two kinds of tasks on the stack:

- `ENTER(node)`: still need to explore this node's subtrees.
- `EXIT(node)`: subtrees are finished; ready to process this node.

Because a stack is LIFO, to execute **left → right → node**, you must **push in reverse order**:

```text
When ENTER(node) is popped:
    push EXIT(node)
    push ENTER(node.right)
    push ENTER(node.left)

Execution order:
    ENTER(left), ... , ENTER(right), ... , EXIT(node)
```

### 5.2. Complete Python Code

```python
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TreeNode:
    value: str
    left: TreeNode | None = None
    right: TreeNode | None = None


def postorder_explicit_stack(root: TreeNode | None) -> list[str]:
    output: list[str] = []
    stack: list[tuple[TreeNode | None, bool]] = [(root, False)]

    while stack:
        node, exiting = stack.pop()

        if node is None:
            continue

        if exiting:
            output.append(node.value)
        else:
            stack.append((node, True))          # process after both children
            stack.append((node.right, False))  # right child runs later
            stack.append((node.left, False))   # left child runs first

    return output


#          A
#        /   \
#       B     C
#      /
#     D

tree = TreeNode(
    "A",
    left=TreeNode("B", left=TreeNode("D")),
    right=TreeNode("C"),
)

assert postorder_explicit_stack(tree) == ["D", "B", "C", "A"]
assert postorder_explicit_stack(None) == []
```

The code assumes a **finite, acyclic tree**; on a cyclic graph, blindly pushing child links would fail to terminate. Traversing a graph requires tracking visited vertices or traversal states.

### 5.3. Tracing Event Emission Order

For the tree above:

```text
            A
           / \
          B   C
         /
        D

ENTER(A)
  ENTER(B)
    ENTER(D)
    EXIT(D)    → emit D
  EXIT(B)      → emit B
  ENTER(C)
  EXIT(C)      → emit C
EXIT(A)        → emit A
```

**Complexity:** each node is popped once for ENTER and once for EXIT, giving `O(n)` total time excluding per-node work. At any moment, the stack holds pending branches/tasks bounded by `O(h)` for a binary tree under this push scheme, where `h` is tree height; the `output` list uses an extra `O(n)` space.

If the tree is skewed into a chain, `h = Θ(n)`. For a balanced tree, `h = Θ(log n)`. Both recursion and an explicit stack pay this depth cost when simulating a depth-first traversal.

## 6. Graph DFS: Storing Neighbor Iteration Progress

Trees have a clear parent–child structure; **graphs** can have cycles and multiple paths to the same vertex. **DFS** (*depth-first search*) must maintain a `visited` set so it never re-expands an already-processed vertex endlessly.

Assume `graph[v]` is an **ordered list** of neighbors of `v`, and every referenced vertex is a key in `graph`.

### 6.1. Recursive DFS

```python
def dfs_recursive(graph: dict[str, list[str]], start: str) -> list[str]:
    visited: set[str] = set()
    order: list[str] = []

    def visit(vertex: str) -> None:
        if vertex in visited:
            return

        visited.add(vertex)
        order.append(vertex)

        for neighbor in graph[vertex]:
            visit(neighbor)

    visit(start)
    return order
```

Unlike tree postorder, this function records a vertex upon **entering the call**. It then iterates through neighbors in order and must remember **which neighbor index it had reached** when control returns.

### 6.2. Frames with a Next-Neighbor Index

To preserve **the exact same DFS order as the recursive version**, store `next_index` in each frame:

```python
from dataclasses import dataclass


@dataclass
class DFSFrame:
    vertex: str
    next_index: int = 0


def dfs_explicit_stack(
    graph: dict[str, list[str]], start: str
) -> list[str]:
    visited = {start}
    order = [start]
    stack = [DFSFrame(start)]

    while stack:
        frame = stack[-1]
        neighbors = graph[frame.vertex]

        if frame.next_index == len(neighbors):
            stack.pop()  # exhausted all edges of this vertex
            continue

        neighbor = neighbors[frame.next_index]
        frame.next_index += 1  # save resumption index before descending

        if neighbor in visited:
            continue

        visited.add(neighbor)
        order.append(neighbor)
        stack.append(DFSFrame(neighbor))

    return order


graph = {
    "A": ["B", "C"],
    "B": ["C", "D"],
    "C": ["X"],
    "D": [],
    "X": [],
}

assert dfs_recursive(graph, "A") == ["A", "B", "C", "X", "D"]
assert dfs_explicit_stack(graph, "A") == ["A", "B", "C", "X", "D"]
```

**Invariant:** every vertex in `visited` was marked once; for each `DFSFrame(v,i)`, neighbors at indices `0..i-1` have been examined, while indices `i..len(graph[v])-1` remain unprocessed by that frame. When a child frame completes, the parent frame resumes directly at its saved `next_index`.

**Complexity:** each vertex is pushed once and each adjacency-list edge is inspected once, taking `O(V+E)` time for the subgraph reachable from `start`. The `visited` set uses `O(V)` space; the stack holds at most `O(V)` frames (each vertex on the active DFS branch appears once). When traversing only **one connected component or reachable region**, bounds can be stated in terms of vertices and edges actually examined.

### 6.3. Why `stack.extend(reversed(neighbors))` Is Not Always Strictly Equivalent

A common short variant is:

```python
stack = [start]
while stack:
    vertex = stack.pop()
    # process vertex ...
    for neighbor in reversed(graph[vertex]):
        stack.append(neighbor)
```

This pattern is only an **idea sketch**—it handles neither cycles nor duplicate vertices, so it **cannot be used directly** on general graphs. A `visited` policy is needed, and you must distinguish **marking on push** from **marking on pop**.

Consider the graph above:

```text
A: B, C
B: C, D
C: X
D: (no edges)
X: (no edges)
```

If you mark vertices as visited **immediately upon pushing all neighbors**, `C` gets marked while processing `A`; later when processing `B`, edge `B → C` is skipped, yielding `A, B, D, C, X` instead of the recursive order `A, B, C, X, D`.

If you mark on pop and allow multiple copies pending on the stack, a variant can reproduce preorder in many cases, but the number of **pending items** can grow to `O(E)`. To faithfully mirror recursive call progress with an `O(V)` stack bound, the **frame with a neighbor index** above is much easier to verify.

Do not confuse **DFS using a stack** with **BFS using a queue**: swapping a stack for a queue alters the exploration strategy, not merely an implementation detail.

## 7. Backtracking: You Must Also Simulate the Undo Step

Some recursive calls mutate shared state before going deeper, then **undo** those changes after the child call returns. If you only push inputs and forget the undo step, branches will pollute one another's state.

Consider listing subsets of `items`, ordered **exclude first, include second**:

```python
def subsets_recursive(items: list[str]) -> list[tuple[str, ...]]:
    result: list[tuple[str, ...]] = []
    path: list[str] = []

    def visit(i: int) -> None:
        if i == len(items):
            result.append(tuple(path))
            return

        visit(i + 1)             # branch excluding items[i]
        path.append(items[i])    # choose
        visit(i + 1)             # branch including items[i]
        path.pop()               # undo on return

    visit(0)
    return result
```

This can be simulated with a stack of **control events**:

- `VISIT(i)`: process the choice at index `i`.
- `CHOOSE(i)`: append `items[i]` to `path`.
- `UNDO`: remove the just-added item once the include branch finishes.

```python
def subsets_explicit_stack(items: list[str]) -> list[tuple[str, ...]]:
    result: list[tuple[str, ...]] = []
    path: list[str] = []
    stack: list[tuple[str, int]] = [("VISIT", 0)]

    while stack:
        action, i = stack.pop()

        if action == "CHOOSE":
            path.append(items[i])
        elif action == "UNDO":
            path.pop()
        else:  # VISIT
            if i == len(items):
                result.append(tuple(path))
                continue

            # Push in reverse execution order:
            # VISIT(exclude), CHOOSE, VISIT(include), UNDO
            stack.append(("UNDO", i))
            stack.append(("VISIT", i + 1))
            stack.append(("CHOOSE", i))
            stack.append(("VISIT", i + 1))

    return result


items = ["A", "B"]
expected = [(), ("B",), ("A",), ("A", "B")]
assert subsets_recursive(items) == expected
assert subsets_explicit_stack(items) == expected
```

**Invariant:** `path` always represents the active choices of the current branch; every `CHOOSE` event is paired with an `UNDO` after its include branch finishes. For an input of `n` elements, there are `2^n` subsets; merely building and storing all outputs can take `Θ(n·2^n)` worst-case time and space. Converting recursion to a stack does not remove the exponential nature of enumeration.

In problems like N-Queens or pathfinding with backtracking, a frame may also store the **next option to try**, applied state mutations, and restoration info. Sometimes it is simpler to give each frame an independent copy of the state; that simplifies undoing at the cost of much higher memory usage.

## 8. When Can the Stack Store Only Nodes, and When Must It Store Frames?

Different recursion patterns entail different simulation complexity:

| Recursion shape | Minimum stack item content | Examples |
|---|---|---|
| **Descend only**, process on pop; no need to resume at a specific line | Argument or pending node | Simple preorder-style DFS with suitable visited rules |
| **Process after descending** (*postorder*) | `ENTER/EXIT` events or expanded flag | Postorder tree traversal, computing results from children |
| **Multiple child calls, intermediate results** | Arguments, `phase`, locals, child results | Direct recursive Fibonacci, recursive-descent parsers |
| **Iterate over children in order** | Node + next child index or iterator | Adjacency-list DFS |
| **Mutate then undo state** | `CHOOSE/UNDO` events or frame holding restoration state | Subset generation, N-Queens, backtracking search |

What decides this is not the algorithm's name, but the question: **After the child call returns, what else must the parent call do?** If the answer is anything other than "nothing", represent that pending work explicitly.

## 9. Comparing Time and Space

Let `d` be maximum call depth, `n` be tree node count, and `V,E` be graph vertex and edge counts. The table assumes unit-cost basic operations.

| Problem | Recursion | Explicit stack | Work-storage space |
|---|---|---|---|
| Direct recursive factorial | `O(n)` calls | `O(n)` operations in simulation | `O(n)` frames/pending multipliers; optimized loop can use `O(1)` variables |
| Naive Fibonacci | Exponential | Still exponential if mirrored directly | `O(n)` by depth; DP can be much better |
| Binary tree postorder | `O(n)` | `O(n)` | `O(h)` stack, where `h` is height |
| Adjacency-list graph DFS | `O(V+E)` | `O(V+E)` with frame/iterator | `O(V)` visited + `O(V)` stack frames |
| Generate all subsets | At least exponential output count | Same if still outputting all subsets | Output can be `Θ(n·2^n)`, pending work typically `O(n)` |
| General recursion of depth `d` | Call stack typically `O(d)` | Explicit stack typically `O(d)` when mirrored closely | Constant factor per frame may differ |

**Changing representation is not changing search strategy.** Some algorithms can be improved with dynamic programming, pruning, or a different traversal order, but those are **separate algorithmic changes**. For example, using a hash table to memoize Fibonacci cuts duplicate calls; that is not an automatic byproduct of `push/pop`.

### 9.1. Deep Paths and Stack Overflow Errors

In Python, overly deep recursion often hits the recursion limit before finishing. An explicit stack backed by a `list` avoids **Python's function call-depth limit**, since the loop executes inside a single function call.

However, if an input generates millions of frames and each frame is an object, an explicit stack still consumes substantial memory and can trigger out-of-memory errors. You must also account for holding the graph, tree, `visited` set, and outputs—do not compare call-stack size in isolation against an object list.

In some languages or compilers, **tail-call optimization** can eliminate call-stack growth for certain recursive forms; standard Python does not guarantee this optimization in a way ordinary programs can rely on. Thus the benefit of conversion must be evaluated in your actual runtime environment.

## 10. Checklist for Verifying Conversion Correctness

Before replacing recursive code with iterative code in a project, verify four layers of properties.

### 10.1. Input–Output Behavior

- **Empty or base cases:** empty tree, empty list, `n=0` or `n=1`.
- **Small hand-traceable cases:** `factorial(4)=24`, `fib(7)=13`, postorder `D,B,C,A`.
- **Meaningful ordering:** DFS preserves neighbor order; subset enumeration follows the defined convention.
- **Invalid inputs:** negative numbers, missing graph keys, cyclic structures violating preconditions.

### 10.2. Frame Invariants

For every frame currently on the stack:

1. Arguments correspond to exactly one unfinished call.
2. `phase` accurately reflects completed steps and child calls.
3. Saved intermediate results are not overwritten before being consumed.
4. After a pop, the parent frame receives the right result or starts the right next step.

A useful debugging technique is printing the `ENTER/EXIT` event sequence and stack depth on small inputs, then comparing against the recursive version's entry/exit trace. Avoid printing full state on large inputs.

### 10.3. Termination Condition

A `while stack:` loop terminates only if finitely many work items are spawned and every frame eventually reaches a poppable state. Checking that `stack` is non-empty is **not enough** to prove termination.

Examples:

- Fibonacci: child calls take smaller arguments and stop at `n ≤ 1`; each frame has finitely many phases.
- Tree postorder: assumes a finite acyclic tree; each node emits finitely many events.
- Graph DFS: vertices are marked upon discovery and visited ones are not re-pushed; each edge is examined finitely many times.
- Backtracking: `i` increases up to `len(items)`, and undo events spawn no infinite branches.

### 10.4. Error Handling and State Mutation Rules

When recursion has `finally` blocks, state restoration, or exception handling, the converted code must model those as well. You cannot simply replace calls with `push` and omit cleanup required on early exit.

If **mid-execution cancellation** is supported, an explicit stack may also need a cleanup rule to unwind frames or restore state before returning. Matching normal outputs is insufficient if error behavior is also part of the algorithm's contract.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Pushing child nodes in the exact desired traversal order | Stack is LIFO, so processing order is reversed | Push in **reverse order** or store next child index |
| Storing only arguments without a resumption point | Parent does not know what to do after child returns | Add `phase`, intermediate results, or `EXIT` events |
| Failing to update `phase` before pushing child | On return, calls the exact same child forever | Store the new `phase` **before** `push` |
| Popping the parent frame too early | Loses local variables needed when child returns | Keep parent frame until finished |
| Forgetting to track `visited` on graph traversal | Cycles cause infinite loops or repeated expansion | Maintain visited set and a consistent marking point |
| Changing DFS marking timing while expecting the old order | Cross edges can alter preorder sequence | Use frames storing `next_index` when matching recursion |
| Using only `ENTER` state for postorder tree traversal | Processes parent before children or skips post-work | Add `EXIT` or `expanded` flag |
| Forgetting `UNDO` in backtracking | State from one branch leaks into the next | Pair every mutation with an undo step |
| Thinking an explicit stack uses `O(1)` space | Still must store pending frames | Bound space by depth or pushed items |
| Assuming converting to a stack is always faster | Algorithmic work may stay the same, and explicit frames add overhead | Analyze and benchmark on real workloads |
| Reading `last_return` at the wrong moment | Combines results from two child calls incorrectly | Read only right after the corresponding child frame is popped |
| Ignoring side effects/exceptions in recursion | Different behavior on errors or early exits | Model side effects, undo steps, and cleanup explicitly |

## 12. Practice Exercises and Hints

**Exercise 1 — Pop order.** For `factorial(5)`, what numbers does the pending-multiplier version push, and in what order are they popped? Final result?

*Hint:* Pushes `5,4,3,2` (bottom to top), pops `2,3,4,5`; result `120`.

**Exercise 2 — Base cases.** Why must the frame-based Fibonacci version pop immediately when `n≤1`, and what value does `last_return` take for `n=0` and `n=1`?

*Hint:* Those cases spawn no child calls; they return `0` and `1` respectively to the waiting parent frame.

**Exercise 3 — Phases.** In `FibFrame(n)` with `n>1`, why must `phase=1` be set before pushing `fib(n-1)`? After that child returns, what must be saved?

*Hint:* Without updating phase, the frame pushes the same child again upon return. After the first child finishes, save `last_return` into `left`.

**Exercise 4 — Postorder.** Given the binary tree:

```text
       R
      / \
     P   Q
      \
       S
```

Write the postorder sequence and the event push order starting from `ENTER(R)`.

*Hint:* Postorder `S, P, Q, R`. From `ENTER(R)`, push `EXIT(R)`, `ENTER(Q)`, `ENTER(P)` so `P` is explored first.

**Exercise 5 — DFS.** With `A:[B,C]`, `B:[C,D]`, `C:[X]`, `D:[]`, `X:[]`, explain why frame `DFSFrame(B, 1)` needs to keep `next_index` while DFS explores deeply through `C`.

*Hint:* Once `C` and `X` finish, DFS returns to `B` and must continue to its next neighbor (`D`), not re-examine `C`.

**Exercise 6 — Complexity.** A binary tree has `n` nodes and height `h`. Compare stack space between recursive postorder and explicit-stack postorder, excluding the output array.

*Hint:* Both can use `O(h)` pending states. In a skewed tree, `h=Θ(n)`; in a balanced tree, `h=Θ(log n)`.

**Exercise 7 — Distinguishing two improvements.** Why is `fibonacci_explicit_stack(40)` still much slower than `fibonacci_linear(40)` even though the first makes no recursive calls?

*Hint:* The explicit version still walks the full call tree with overlapping subproblems; the linear version uses dynamic programming with two variables.

**Exercise 8 — Backtracking.** When enumerating subsets of `["A","B"]`, if you omit the `UNDO` event in the explicit version, how does `path` go wrong?

*Hint:* An element added in an earlier branch stays in `path` when returning to another branch, polluting subsequent subsets with extra elements.

**Exercise 9 — Termination.** Why does a `while stack:` loop fail to guarantee termination if each frame can push a copy of itself without changing state?

*Hint:* No progress measure is decreasing or state being consumed; the stack can generate infinite work.

**Exercise 10 — Choosing a structure.** An application needs DFS on a large, deep graph while matching the recursive adjacency-list visitation order. Propose a stack representation and list the main fields of each frame.

*Hint:* Use a stack of frames `(vertex, next_index)` and a `visited` set; increment `next_index` before descending. For a fixed adjacency list during traversal, time is `O(V+E)` and space is `O(V)` for stack frames and visited.

---

**Key takeaway:** Converting recursion to an explicit stack means **explicitly representing pending calls**. Simple tasks may need only arguments; algorithms with post-child work need **`phase`, intermediate results, or `ENTER/EXIT` events**. For DFS, track neighbor position and `visited`; for backtracking, ensure state restoration. An explicit stack gives control over deep traversal yet **does not automatically reduce** algorithmic operations or space: always verify invariants, execution order, termination, and complexity.
