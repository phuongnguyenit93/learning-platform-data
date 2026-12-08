# Recursion, the Call Stack, and Depth Limits

When traversing a directory tree, each directory may itself contain subdirectories. When computing a factorial, the solution for `n!` uses the result of `(n-1)!`. When parsing a nested parenthesized expression, an inner subexpression can follow the exact same rules as the whole expression. These problems share a common structure: **the problem can be expressed in terms of simpler instances of the same kind of problem**. That is the natural setting for **recursion**.

However, a self-calling function does not always halt, and each call typically requires an **execution frame** (*stack frame*) on the **call stack**. If call nesting depth grows too large, the program can hit runtime limits even when the algorithm is mathematically sound. To use recursion safely, programmers must understand **base cases, progress conditions, call–return mechanics, time cost, and memory cost**.

This lesson belongs to the **Functions and Modules** chapter of computer science fundamentals. Python examples illustrate the concepts; the principles connect to algorithms, tree/graph data structures, inductive proofs, process memory, operating systems, and organizing code across modules.

## Learning Objectives

After this lesson, you can:

1. Explain the differences between **direct recursion**, **indirect recursion**, **ordinary function calls**, and **loops**.
2. Trace stack frames, local parameters, call-descent order, and return order using tables or diagrams.
3. Identify **base cases** and **progress measures** to reason about program termination.
4. Prove correctness of a simple recursive algorithm by induction.
5. Analyze **call counts**, **maximum concurrent depth**, and **stack memory** without conflating them.
6. Understand `RecursionError` and Python's recursion limit; know when **not to blindly raise the limit**.
7. Distinguish tail recursion from tail-call optimization, and convert suitable problems to **loops** or an **explicit stack**.
8. Use recursion properly on trees, graphs, and nested data while handling cycles and untrusted inputs.

## 1. What Is Recursion?

**Recursion** is the technique of defining or solving a problem by applying **the same rule** to one or more **smaller subproblems** of that problem.

A recursive algorithm has three critical elements:

1. **Base case**: solved directly without further recursive calls.
2. **Recursive step**: invokes the same algorithm on a subproblem.
3. **Progress**: every chain of subsequent calls must move toward a base case along a well-ordered measure that cannot decrease forever.

Example factorial of a non-negative integer:

$$
0!=1,\qquad n!=n\cdot(n-1)! \quad(n\ge1).
$$

```python
def giai_thua(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n == 0:
        return 1
    return n * giai_thua(n - 1)


print(giai_thua(0))  # 1
print(giai_thua(4))  # 24
```

In this function:

- **Base case:** `n == 0` returns 1.
- **Recursive step:** `giai_thua(n - 1)`.
- **Progress:** for `n > 0`, the new argument is one smaller than the previous argument and stays non-negative.

**Merely calling the same function name is not enough for a valid recursive solution.** Omitting a base case or recursing with non-progressing data can prevent the algorithm from terminating.

### 1.1. Direct and Indirect Recursion

```python
def la_so_chan(n: int) -> bool:
    if n == 0:
        return True
    return la_so_le(n - 1)


def la_so_le(n: int) -> bool:
    if n == 0:
        return False
    return la_so_chan(n - 1)


print(la_so_chan(4))  # True
print(la_so_le(5))    # True
```

This two-function example **assumes** `n` is a non-negative integer. `la_so_chan` calls `la_so_le`, which in turn can call back into `la_so_chan`: that is **indirect recursion** (*mutual/indirect recursion*). Using different function names does not remove the need for base cases and progress.

In real software, validate the input domain in a shared entry function or at public boundaries. Calling this example with a negative integer makes `n` decrease endlessly without reaching 0.

### 1.2. How Does Recursion Differ from Loops?

| Mechanism | Recursion | Iteration (Loops) |
| --- | --- | --- |
| Repeating work | Function calls a function (possibly itself) | `for`, `while`, or equivalent loop construct |
| Intermediate state | Usually lives in each call frame | Usually maintained in loop variables |
| Stopping condition | Base case or branch that stops calling | Loop condition becomes false or exit statement |
| Processing semantics | Natural for hierarchical data and subproblem splitting | Natural for linear sequences of steps |
| Memory | May require call stack proportional to depth | Often uses less control memory, or uses an explicit stack |

**Recursion does not mean slow**, and **loops are not automatically more correct**. The choice depends on problem structure, memory requirements, depth, and ease of proof.

## 2. The Call Stack: State of Unfinished Calls

When a function calls another function, the program usually needs to remember **where it left off** to resume after the child call returns. The data needed for one active call is managed in an **execution frame** (*frame*).

Depending on the language, compiler, and runtime, a frame may contain or reference:

- The **parameters** and **local variables** of that call.
- The return address or continuation info to **resume execution** after the child call finishes.
- State for pending expressions, exception handling, and runtime bookkeeping.
- References to objects; **not every object itself lives directly inside the frame**.

Active frames follow **last-in, first-out (LIFO)** order: a new call appears on top; when it finishes, control returns to the waiting call immediately beneath it.

### 2.1. Tracing `giai_thua(3)`

```text
giai_thua(3)
  needs 3 * giai_thua(2)
    needs 2 * giai_thua(1)
      needs 1 * giai_thua(0)
        hits base case -> returns 1
      giai_thua(1) returns 1 * 1 = 1
    giai_thua(2) returns 2 * 1 = 2
  giai_thua(3) returns 3 * 2 = 6
```

**During descent**, the program creates child calls and preserves the pending state "waiting to multiply by `n`." **During ascent**, child calls return results, and each parent call finishes its remaining work.

### 2.2. Event-by-Event Call–Return Trace Table

| Event | Top active call | `n` in that call | Action | Return value if any |
| ---: | --- | ---: | --- | ---: |
| 1 | `giai_thua(3)` | 3 | Call `giai_thua(2)` | — |
| 2 | `giai_thua(2)` | 2 | Call `giai_thua(1)` | — |
| 3 | `giai_thua(1)` | 1 | Call `giai_thua(0)` | — |
| 4 | `giai_thua(0)` | 0 | Hit base case, return `1` | 1 |
| 5 | `giai_thua(1)` | 1 | Multiply `1×1` | 1 |
| 6 | `giai_thua(2)` | 2 | Multiply `2×1` | 2 |
| 7 | `giai_thua(3)` | 3 | Multiply `3×2` | 6 |

**There are four calls**, yet not all four finish at the same time. While `giai_thua(0)` runs, three parent calls wait for results. Immediately afterward, frames are popped one by one as each call returns.

### 2.3. Diagram of Frames at Maximum Depth

```mermaid
flowchart BT
    A["Bottom: giai_thua(3), waiting for 3 × child result"] --> B["giai_thua(2), waiting for 2 × child result"]
    B --> C["giai_thua(1), waiting for 1 × child result"]
    C --> D["Top: giai_thua(0), returns 1"]
```

The boxes represent **active calls**, not four copies of variable `n` in a single scope. Each invocation has its **own local parameter binding**, even though all use the name `n`.

### 2.4. Call Frames vs. Objects on the Heap

In CPython, objects such as lists, dicts, and many values are managed in runtime heap memory; a frame can hold **references** to those objects. If two calls hold references to the same mutable list, mutations made by one call are observable by the other.

Do not oversimplify to "all function data is copied onto the stack." Exact memory layout depends on the runtime, while what matters algorithmically is that **each waiting call retains enough state to continue**.

## 3. Number of Calls vs. Call Depth

Two quantities are often conflated:

- **Total number of calls:** how many times the function is called across the entire run.
- **Maximum concurrent depth:** at the deepest moment, how many calls are **simultaneously active and nested**.

For `giai_thua(n)` (counting the base call `giai_thua(0)`), both total calls and maximum depth equal `n+1`.

However, for a function processing a multi-branch tree, **total calls can be very large while maximum depth stays small**.

For example, in a balanced binary tree with `n` nodes and height `h≈\log_2 n`:

- Recursive traversal makes **`\Theta(n)` calls**.
- Simultaneously active node calls are only about **`O(h)=O(\log n)`**.

Conversely, a tree degenerating into a single path of `n` nodes still has `\Theta(n)` total calls, yet maximum depth **`\Theta(n)`**.

### Visualizing This

```mermaid
flowchart TB
    R["A"] --> L["B"]
    R --> M["C"]
    L --> LL["D"]
    L --> LR["E"]
    M --> ML["F"]
    M --> MR["G"]
```

When traversing this tree depth-first from left to right, the deepest open path might be `A→B→D`. All nodes `A,B,C,D,E,F,G` do not sit on the call stack simultaneously.

**Depth analysis** is especially important because stack limits depend on **concurrent frames**, not merely **total calls over time**.

## 4. Base Cases and Progress Measures

A recursive function can have a base case and still never terminate if calls never reach it.

### 4.1. Base Case Exists Without Progress

```python
# WRONG example — do not run:
def sai(n):
    if n == 0:
        return 0
    return sai(n)  # Argument unchanged.
```

With `n=5`, `n==0` is always false. Every call keeps `n=5`, spawning new frames until the environment aborts or exhausts resources.

### 4.2. Progressing in the Wrong Direction

```python
# WRONG example — do not run for n>0:
def sai_huong(n):
    if n == 0:
        return 0
    return sai_huong(n + 1)
```

On non-negative integers, `n` grows forever instead of moving toward `0`. Choose an update rule **aligned with the base case** and input domain.

### 4.3. Ranking Functions

One way to prove termination is picking a measure `V(state)` taking values in a set **without infinite descending chains**—typically non-negative integers—such that:

1. Whenever another recursive call is needed, `V≥0`.
2. Each subsequent call **strictly decreases** `V`.
3. When it can decrease no further, the algorithm handles a base case.

For factorial, choose `V=n`.

For binary search, choose **candidate interval length** `V=hi-lo`. Every recursive call must shrink this interval; changing only one endpoint without shrinking the length signals a bug.

For finite acyclic tree traversal, use **subtree size** or **remaining height** as the progress measure. For graphs with cycles, however, "moving to another node" does not guarantee progress; you must add a visited set or a rule preventing revisiting prior states.

### 4.4. Design Workflow from Base Case to Recurrence

```mermaid
flowchart TD
    A["Receive problem state"] --> B{"Is it a base case?"}
    B -- "Yes" --> C["Return direct answer"]
    B -- "No" --> D["Select one or more subproblems"]
    D --> E{"Does every subproblem make progress?"}
    E -- "No" --> F["Fix state/recurrence definition"]
    F --> B
    E -- "Yes" --> G["Recurse on subproblem states"]
    G --> H["Combine child results"]
    H --> I["Return result to parent call"]
```

Having "progress" and a "base case" is essential for proving termination, yet you must also prove the **combination formula is correct** for the algorithm to return the right answer.

## 5. Proving Correctness by Induction

For `giai_thua(n)`, we can prove the function returns `n!` for every non-negative integer `n`, **assuming the execution completes** in an environment with sufficient resources.

**Base step:** `n=0`, the function returns `1=0!`.

**Inductive hypothesis:** assume the function correctly returns `(n-1)!` for `n-1≥0`.

**Inductive step:** for `n≥1`, the function computes `n * giai_thua(n-1)`. By hypothesis, the child call returns `(n-1)!`. Thus the result is:

$$
n\cdot(n-1)!=n!.
$$

**Conclusion:** for every `n≥0`, the mathematical recurrence produces the right value, and `n` decreases to 0 so it terminates algorithmically unless blocked by external resource constraints.

### Two Claims to Distinguish

- **Partial correctness:** if the function completes normally, its output satisfies the postcondition.
- **Total correctness:** in addition to producing the right result, the algorithm is guaranteed to terminate on all inputs in the specified domain under the computational model.

A mathematical proof of total correctness **does not automatically guarantee** an implementation runs for huge inputs on a finite machine. When stack memory runs out, the runtime can raise an error before reaching the base case.

## 6. Time and Memory Analysis of Recursion

There are two independent questions:

1. **Total work:** how many operations do all calls combined execute?
2. **Concurrent space:** at most how many call frames and auxiliary objects must stay live simultaneously?

### 6.1. Factorial

In a model treating integer multiplication as constant-cost:

$$
T(n)=T(n-1)+\Theta(1),\qquad T(0)=\Theta(1).
$$

Hence:

$$
T(n)=\Theta(n).
$$

Maximum call depth is `n+1`, so memory **for recursive frames** is `O(n)` if each frame takes constant space in the model.

**Note on big integers:** the number of digits in `n!` grows with `n`, so multiplying huge integers is not truly constant-cost. The `\Theta(n)` bound above counts **multiplications or calls** in a simplified unit-cost model; bit-level complexity is higher.

### 6.2. Table of Common Recursive Patterns

| Algorithm | Model time recurrence | Time | Max call depth |
| --- | --- | --- | --- |
| Factorial `n!` | `T(n)=T(n-1)+O(1)` | `O(n)` | `O(n)` |
| Summing elements by decrementing `n` | `T(n)=T(n-1)+O(1)` | `O(n)` | `O(n)` |
| Binary search on sorted array | `T(n)=T(n/2)+O(1)` | `O(\log(n+1))` | `O(\log(n+1))` |
| Naive recursive Fibonacci | `T(n)=T(n-1)+T(n-2)+O(1)` | Exponential, `\Theta(\varphi^n)` in simple model | `O(n)` |
| Traversing a tree of `N` nodes | Each node processed once | `O(N)` | `O(h)` by height `h` |

For trees, the table assumes an **acyclic** structure and constant auxiliary frame state. For Fibonacci, `\varphi=(1+\sqrt5)/2` is the golden ratio. Actual execution cost also depends on large-value operation costs and implementation choices.

### 6.3. Max Depth vs. Memory Held by Unfinished Branches

A call may hold large local data, such as a size-`n` temporary array or intermediate result sets. In that case, do not conclude **space is `O(h)`** from depth `h` alone. Sum the **memory per frame** and **all concurrently live objects**.

For instance, a string-processing function creating slice copies `s[1:]` at every level can consume far more memory than one incrementing an index, even when both have identical recursion depth.

## 7. Fibonacci: Easy to Understand Recursively, Yet Overlapping Subproblems

The Fibonacci sequence:

$$
F(0)=0,\qquad F(1)=1,\qquad
F(n)=F(n-1)+F(n-2)\quad(n\ge2).
$$

### 7.1. Naive Recursive Version

```python
def fib_thuan(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n <= 1:
        return n
    return fib_thuan(n - 1) + fib_thuan(n - 2)


print(fib_thuan(6))  # 8
```

Subcalls repeat states:

```mermaid
flowchart TD
    A["F(5)"] --> B["F(4)"]
    A --> C["F(3)"]
    B --> D["F(3) recomputed"]
    B --> E["F(2)"]
    C --> F["F(2)"]
    D --> G["F(2) again"]
```

The diagram shows only **part** of the call tree; base branches are omitted. Crucially, even though depth is only `O(n)`, **total call count** grows exponentially because `F(k)` is recomputed over and over.

### 7.2. Memoization

```python
from functools import lru_cache


def fib_co_nho(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    @lru_cache(maxsize=None)
    def f(k: int) -> int:
        if k <= 1:
            return k
        return f(k - 1) + f(k - 2)

    return f(n)


print(fib_co_nho(6))   # 8
print(fib_co_nho(20))  # 6765
```

With caching, each state `k` from 0 to `n` is typically computed once. Under a constant-cost arithmetic model:

- **Time:** `O(n)`, instead of exponential growth.
- **Cache:** `O(n)` stored results.
- **Recursion depth:** can still be **`O(n)`**, since calls descend from `n` toward the base case.

**Memoization reduces redundant recomputation; it does not eliminate call-depth limits.** For very large `n`, the memoized version can still hit `RecursionError` in Python.

### 7.3. Tabulation / Iteration to Eliminate the Recursion Stack

```python
def fib_lap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


print(fib_lap(0))    # 0
print(fib_lap(1))    # 1
print(fib_lap(20))   # 6765
```

The iterative version performs `O(n)` additions and uses **`O(1)` state variables** under a variable-counting model, with no recursion stack growing with `n`. However, large Fibonacci values require increasingly many bits to represent; **bit-level memory is not constant**.

## 8. Tail Recursion and Tail-Call Optimization

A recursive call is in **tail position** when its result is **returned directly**, with no remaining work in the parent frame after the child returns.

Two contrasting examples:

```python
def giai_thua_khong_duoi(n: int) -> int:
    if n == 0:
        return 1
    return n * giai_thua_khong_duoi(n - 1)


def giai_thua_duoi(n: int, tich: int = 1) -> int:
    if n == 0:
        return tich
    return giai_thua_duoi(n - 1, tich * n)
```

**Assumption:** both are called with non-negative integer `n`; these are structural illustrations omitting validation.

In the first function, after `giai_thua_khong_duoi(n-1)` returns, the parent call still must **multiply by `n`**. In the second function, the child's result is **returned immediately**, while the accumulated product is passed downward via `tich`.

### 8.1. Tail-Call Optimization Is Not Guaranteed by Every Runtime

Some languages and compilers optimize tail calls to **reuse the current frame** without growing stack depth. However:

> **Standard Python does not guarantee tail-call optimization; rewriting as tail recursion does not eliminate `RecursionError`.**

Both factorial versions above still create `O(n)` stack frames in Python. To control stack usage, **write an actual loop** or use another representation.

### 8.2. Converting Tail Recursion to a Loop

```python
def giai_thua_lap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    tich = 1
    while n > 0:
        tich *= n
        n -= 1
    return tich


print(giai_thua_lap(6))  # 720
```

Each loop iteration retains two pieces of state: **remaining `n` to process** and **accumulated `tich`**. Instead of pushing new frames, it **updates state** within a single function call.

### 8.3. Transformations Must Preserve the Contract

When replacing recursion with a loop, verify:

- Does the order of operations matter?
- Are there exceptions, resources, or side effects per call level?
- Is there one or **multiple recursive branches**?
- Must results be built while unwinding from child back to parent?

Not every recursive function turns into a simple `while` loop by just changing `return f(...)` into `n = ...`. Sometimes an **explicit stack** is needed to hold pending branches.

## 9. Euclid's Algorithm: Recursion with Well-Bounded Depth

To compute the **greatest common divisor (GCD)** of two non-negative integers not both zero:

$$
\gcd(a,b)=
\begin{cases}
a,&b=0,\\
\gcd(b,\ a\bmod b),&b>0.
\end{cases}
$$

### 9.1. Recursive Version

```python
def ucln_de_quy(a: int, b: int) -> int:
    if type(a) is not int or type(b) is not int:
        raise TypeError("Two integers required")
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Two numbers must be non-negative and not both zero")

    def tinh(x: int, y: int) -> int:
        if y == 0:
            return x
        return tinh(y, x % y)

    return tinh(a, b)


print(ucln_de_quy(48, 18))  # 6
print(ucln_de_quy(7, 0))    # 7
```

### 9.2. Trace

```text
ucln(48,18)
→ ucln(18,12)
→ ucln(12,6)
→ ucln(6,0)
→ returns 6
```

At each step with `y>0`, the remainder satisfies `0≤x mod y<y`. Thus the second argument **strictly decreases** while positive and eventually reaches 0.

The number of modulo steps grows as **`O(\log(\max(a,b)+1))`** in a constant-cost integer division model (for `a,b` not both zero). Call depth has the same logarithmic order in that model. Actual bit-level division cost depends on input bit lengths.

### 9.3. Iterative Version

```python
def ucln_lap(a: int, b: int) -> int:
    if type(a) is not int or type(b) is not int:
        raise TypeError("Two integers required")
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Invalid inputs")

    while b != 0:
        a, b = b, a % b
    return a
```

The iterative version avoids accumulating call frames, suited for services with strict resource controls. The mathematical state `(a,b)` and recurrence relation **remain identical**.

## 10. Recursion on Trees: Depth Depends on Data Shape

A **tree** consists of nodes and parent–child relationships with no cycles. Each node may hold a list of child nodes. Recursion fits naturally because **every subtree is itself a tree**.

### 10.1. Tree Node Definition

```python
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class Node:
    value: str
    children: list[Node] = field(default_factory=list)


root = Node("A", [
    Node("B", [Node("D"), Node("E")]),
    Node("C", [Node("F")]),
])
```

`field(default_factory=list)` creates a separate child list per node. Never write `children=[]` as a shared mutable default.

### 10.2. Preorder Traversal

Preorder visits the **current node first**, then traverses each child subtree in order.

```python
def preorder_recursive(node: Node) -> list[str]:
    result = [node.value]
    for child in node.children:
        result.extend(preorder_recursive(child))
    return result


print(preorder_recursive(root))  # ['A', 'B', 'D', 'E', 'C', 'F']
```

This is readable, yet has a cost nuance: each call **allocates a new result list** and the parent calls `extend`. On a degenerate chain-like tree, copying/extending sublists can push total work to **`O(N²)`**; never assume every recursive tree traversal is `O(N)` merely because each node gets one call.

### 10.3. Collecting Results with One Accumulator List

```python
def preorder_collect(node: Node) -> list[str]:
    result: list[str] = []

    def visit(current: Node) -> None:
        result.append(current.value)
        for child in current.children:
            visit(child)

    visit(node)
    return result


print(preorder_collect(root))  # ['A', 'B', 'D', 'E', 'C', 'F']
```

Under amortized constant-cost `append` and visiting each edge once:

- **Time:** `O(N)` for an `N`-node tree.
- **Output:** `O(N)` memory for `N` values.
- **Call stack:** `O(h)` where `h` is the maximum number of nodes along any root-to-leaf path.

For a balanced tree, `h≈\log N`; for a skewed single-chain tree, `h=N`. **Data depth determines recursion-limit risk**, not total node count alone.

### 10.4. Recognizing Tree Shapes

```mermaid
flowchart LR
    subgraph CanBang["Branching tree"]
        A["A"] --> B["B"]
        A --> C["C"]
        B --> D["D"]
        B --> E["E"]
        C --> F["F"]
        C --> G["G"]
    end
    subgraph Chuoi["Degenerate tree"]
        X["X"] --> Y["Y"]
        Y --> Z["Z"]
        Z --> W["W"]
    end
```

The right-hand tree has fewer nodes, yet a single root-to-leaf path **spans nearly every node**. When data is user-generated or accumulated over time, never blindly assume trees remain balanced.

## 11. Converting Tree Traversal to an Explicit Stack

Both the **runtime call stack** and a **program-managed stack** follow LIFO discipline. We can simulate depth-first traversal using a `list` as a stack:

```python
def preorder_iterative(root: Node) -> list[str]:
    result: list[str] = []
    stack: list[Node] = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)

        # Since stack is LIFO, push children in reverse order
        # so the first child is processed first.
        for child in reversed(node.children):
            stack.append(child)

    return result


print(preorder_iterative(root))  # ['A', 'B', 'D', 'E', 'C', 'F']
```

### 11.1. Why Push Children in Reverse Order?

Suppose node `A` has two children `B` and `C`, and we want `B` before `C`. Because `pop()` retrieves the **last-pushed** element, push `C` first and then `B`. Pushing `B` then `C` would reverse traversal order.

### 11.2. Memory of an Explicit Stack

The iterative version:

- Does not grow the **recursive call-frame chain** with height.
- Still uses a self-managed `stack`; item count can reach **`O(N)`** for wide/branching trees.
- Can traverse very deep trees without hitting Python's **recursion limit**, though it can still exhaust **heap memory** on huge inputs.

**Switching to iterative does not imply `O(1)` memory.** It moves pending state from the runtime-managed stack to a programmer-managed structure, giving greater flexibility over resource limits and error handling.

### 11.3. Generalizing: Simulating "Returning After Children"

Preorder only needs to remember **which node to visit next**. If a problem computes results **after processing all children** (*postorder*), simulating recursion may also need to store:

- The current node.
- The next child index.
- "Unvisited vs. children-processed" phase state.
- Temporary results from completed children.

That is the essence of **simulating call frames**: to replace recursion faithfully, keep whatever state a parent call needs when child calls return.

## 12. Graphs with Cycles: When Recursion Stops Moving Toward a Base Case

A **graph** can contain cycles, such as `A→B→C→A`. Recursing over neighbors without recording visited nodes can loop through `A` forever.

### 12.1. Graph Example

```mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> C["C"]
    C --> A
    C --> D["D"]
```

Code:

```python
# WRONG example — can recurse infinitely on cycles:
def visit_bad(node, graph):
    for neighbor in graph[node]:
        visit_bad(neighbor, graph)
```

This function has no mechanism stopping it from revisiting already-seen states. **Hitting the depth limit is a symptom**; the logical root cause is **missing visited-state tracking**.

### 12.2. Recursive DFS with a Visited Set

```python
def dfs_recursive(
    graph: dict[str, list[str]], start: str
) -> list[str]:
    visited: set[str] = set()
    order: list[str] = []

    def visit(node: str) -> None:
        if node in visited:
            return
        visited.add(node)  # Mark BEFORE recursing into neighbors.
        order.append(node)
        for neighbor in graph.get(node, []):
            visit(neighbor)

    visit(start)
    return order


graph = {
    "A": ["B"],
    "B": ["C"],
    "C": ["A", "D"],
    "D": [],
}
print(dfs_recursive(graph, "A"))  # ['A', 'B', 'C', 'D']
```

The `visited` set stops any node from being recursively explored infinitely. **Marking before visiting neighbors** is vital: marking only after all neighbors finish lets a cycle return to an unmarked node.

### 12.3. Complexity

With `V` reachable vertices and `E` corresponding edges, recursive DFS uses:

- **Time:** `O(V+E)` under average constant-time hash-set lookups.
- **`visited` and `order`:** `O(V)`.
- **Call stack:** `O(V)` along a path traversing many vertices.

Thus, **preventing cycles does not eliminate large-depth risk**. An acyclic path graph with hundreds of thousands of vertices is valid, yet recursive Python DFS cannot handle arbitrary depths safely.

### 12.4. Iterative DFS with a Stack

```python
def dfs_iterative(
    graph: dict[str, list[str]], start: str
) -> list[str]:
    visited: set[str] = set()
    order: list[str] = []
    stack = [start]

    while stack:
        node = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        order.append(node)

        # Push in reverse to match recursive DFS order
        # on ordered adjacency lists.
        for neighbor in reversed(graph.get(node, [])):
            if neighbor not in visited:
                stack.append(neighbor)

    return order


print(dfs_iterative(graph, "A"))  # ['A', 'B', 'C', 'D']
```

This avoids growing runtime call depth along DFS paths. Depending on the graph, **some vertices may appear multiple times in the stack** before being marked when popped; checking `visited` on pop keeps results accurate, though it affects stack size. Another variant marks on **push**, limiting duplicates, though care is needed if you must preserve the **exact traversal order** of recursive DFS.

## 13. Recursion Depth Limits in Python

Python includes a safeguard against overly deep recursion during execution. In CPython, the standard `sys` module provides:

- `sys.getrecursionlimit()`: reads the current limit enforced by the runtime.
- `sys.setrecursionlimit(limit)`: requests changing the limit within what the runtime permits.

### 13.1. Inspecting the Current Limit

```python
import sys

print(sys.getrecursionlimit())
# Exact value depends on version, implementation, and config;
# never hard-code a fixed constant assumption.
```

This limit does not mean "one function can call itself that exact number of times," because **other program frames, debuggers, or test runners** also count toward active stack depth.

### 13.2. Example Hitting the Limit

```python
def dem_nguoc_de_quy(n: int) -> int:
    if n == 0:
        return 0
    return 1 + dem_nguoc_de_quy(n - 1)


try:
    # Illustrates checking in a bounded environment;
    # exact threshold depends on runtime and current stack depth.
    result = dem_nguoc_de_quy(100_000)
except RecursionError:
    print("Exceeded runtime recursion limit")
```

This countdown function has a **valid base case** and decreases `n`, yet can still raise `RecursionError` before reaching 0. Thus:

> **A mathematically terminating algorithm does not guarantee a recursive implementation runs to completion on a finite machine.**

In other runtimes or lower-level scenarios, stack overflow can even **terminate the process**, rather than reliably turning into a catchable Python exception.

### 13.3. Should You Use `sys.setrecursionlimit`?

Raising the limit is not a general fix for recursion errors. For example:

```python
import sys

# API illustration only; avoid doing this automatically in libraries:
# sys.setrecursionlimit(10_000)
```

Points to understand:

1. A higher limit **does not fix** non-progressing calls or cyclic graphs.
2. A higher limit **does not increase** available OS thread stack memory or runtime resilience.
3. Setting it too high can cause **native stack overflow and crash the process**.
4. Setting a limit **lower than active depth** may be rejected.
5. Changing the limit **mutates process-wide runtime configuration**, rather than solving issues per function.

For inputs that can be very deep, prefer **iterative algorithms**, **explicit stacks**, or **input depth limits and validation**. Adjust the limit only with concrete justification, resource evaluation, and controlled environments.

### 13.4. Catching `RecursionError` Does Not Replace Good Design

Catching `RecursionError` at an outer boundary can report to users that input is too deep. However, do not rely on hitting the limit as a **normal stopping mechanism**:

- Allocating many frames before failing can be expensive.
- Data may already be partially mutated before the exception fires.
- Certain resource exhaustion paths may not recover as cleanly as ordinary exceptions.

Instead of "call until it crashes," validate **permitted depth** per contract and design processing independent of the runtime stack.

## 14. The Call Stack and the Operating System: Three Different Limits

A recursive program involves at least three layers of limits:

| Layer | Meaning | Example consequence |
| --- | --- | --- |
| **Algorithmic** | Are there base cases and progress? | No progress → non-termination in model |
| **Runtime/language** | Depth limit, frame allocation, call optimizations | `RecursionError` or runtime-specific error |
| **OS/resources** | Available memory, per-thread stack, process limits | Stack overflow, OOM, process crash |

OS stack limits vary across **platforms, threads, and configurations**. You cannot generalize one "universally safe constant" from a single local experiment.

### 14.1. Multithreaded Programs

Execution threads have their own stack contexts under their runtime/OS model. In multithreaded apps, deep recursion consumes the running thread's stack budget—distinct from process-wide shared heap memory.

### 14.2. Allocated Data Does Not Necessarily Live on the Stack

In Python, creating a list of one million elements does not create one million call frames. Conversely, a deep chain of recursive calls can hit stack limits even when each frame holds only a few reference variables.

**Data element count**, **object sizes**, and **call-frame depth** must be analyzed separately.

### 14.3. Systems with Strict Latency Requirements

An API may accept nested user payloads. If processing time spikes with depth and risks resource errors, consider:

- Limiting **node counts**, **depth**, and **request size**.
- Traversing structures without relying on the runtime stack.
- Canceling work when contract limits are exceeded.
- Setting timeouts and memory limits at appropriate layers.

This directly links **algorithm choice** to **network service stability**.

## 15. Nested Data: Counting Depth with an Explicit Stack

Suppose a JSON-like structure represents lists nested inside lists. We want the **maximum list nesting depth**, not counting non-list values as a list level.

For example:

```python
data = [1, [2, [3]], []]
# List levels:
# outer list: level 1
# list containing 2: level 2
# list containing 3: level 3
# Result: 3
```

### 15.1. Recursive Version

```python
def do_sau_list_de_quy(value: object) -> int:
    if not isinstance(value, list):
        return 0
    if not value:
        return 1
    return 1 + max(do_sau_list_de_quy(x) for x in value)


print(do_sau_list_de_quy([1, [2, [3]], []]))  # 3
print(do_sau_list_de_quy([]))                 # 1
print(do_sau_list_de_quy(42))                 # 0
```

This is valid for finite acyclic list structures under that definition. If a list **contains itself** (constructible in Python though invalid JSON), the function will never reach a natural base case.

### 15.2. Iterative Version with Depth Control

```python
def do_sau_list_lap(value: object, max_depth: int = 1000) -> int:
    if type(max_depth) is not int or max_depth < 0:
        raise ValueError("max_depth must be a non-negative integer")

    if not isinstance(value, list):
        return 0

    max_seen = 0
    active_lists: set[int] = set()

    # Traverses potentially shared list structures; to detect
    # cycles, track node-exit events as well.
    events: list[tuple[object, int, bool]] = [(value, 1, False)]
    while events:
        node, depth, leaving = events.pop()
        if not isinstance(node, list):
            continue

        node_id = id(node)
        if leaving:
            active_lists.remove(node_id)
            continue

        if node_id in active_lists:
            raise ValueError("Cyclic list reference detected")
        if depth > max_depth:
            raise ValueError("Data nested too deeply")

        active_lists.add(node_id)
        max_seen = max(max_seen, depth)
        events.append((node, depth, True))
        for child in reversed(node):
            events.append((child, depth + 1, False))

    return max_seen


print(do_sau_list_lap([1, [2, [3]], []]))  # 3
print(do_sau_list_lap([]))                 # 1
print(do_sau_list_lap(42))                 # 0
```

In the iterative version:

- `events` acts as an **explicit stack** for entering and leaving lists.
- `active_lists` tracks lists on the current path to catch **reference cycles**; a list shared across two non-nested branches is allowed without triggering a false cycle, because its ID is removed when exiting a branch.
- `max_depth` is an **application contract limit**, independent of Python's recursion limit.

**Memory note:** both versions still track traversal state; the iterative version avoids Python call frames yet does not guarantee constant memory. Depending on breadth, `events` can grow large.

### 15.3. Why Check for Cycles?

A Python list can reference itself:

```python
cyclic = []
cyclic.append(cyclic)

# do_sau_list_lap(cyclic) raises ValueError on the cycle.
# do_sau_list_de_quy(cyclic) has no proper stopping mechanism.
```

Plain JSON text cannot directly encode reference cycles, yet in-memory structures or ORM object graphs can contain cycles. Moving from **tree data** to **reference graphs** requires updating assumptions and traversal algorithms.

## 16. Exceptions, `finally`, and Stack Unwinding

Function calls do not exit solely via `return`. If a child call raises an unhandled exception, it can **propagate upward** through parent calls; skipping frames during propagation is called **stack unwinding**.

```python
def inner() -> None:
    raise ValueError("Invalid data")


def outer() -> None:
    try:
        inner()
    finally:
        print("Cleaning up in outer")


try:
    outer()
except ValueError as exc:
    print(type(exc).__name__)
```

Execution flow:

1. `outer` calls `inner`.
2. `inner` raises `ValueError` without catching it.
3. Control passes through `outer`'s `finally` block, executing cleanup.
4. The exception continues propagating and is handled by the outer `except ValueError`.

### 16.1. Resource Cleanup and Recursion

If each recursion level opens a file, acquires a lock, or starts a transaction, relying on normal returns can **leak resources** when exceptions happen. Use explicit resource management like `with` for context managers:

```python
def doc_noi_dung(path: str) -> str:
    with open(path, "r", encoding="utf-8") as stream:
        return stream.read()
```

This illustrates ensuring resource closure even when inner operations raise exceptions via the context-manager protocol. Real systems must also handle I/O errors, permissions, and untrusted paths.

### 16.2. Tracebacks Reveal the Call Chain

When an exception goes uncaught, Python prints a **traceback** listing active frames. Under deep recursion, tracebacks may show repeated frames or be condensed by tools.

Read a traceback with these questions:

- Which function is called repeatedly?
- Are arguments moving toward a base case?
- Did it fail due to buggy logic, a cycle, or valid yet overly deep input?
- Should an API/DB boundary add validation?

Never assume `RecursionError` always means "forgot `if n == 0`." Valid, very deep inputs can trigger it too.

## 17. Modules and Organizing Recursive Programs

A **function** encapsulates one operation. A **Python module** is an importable unit organizing related functions, classes, and constants.

In a learning platform, you might separate:

```text
progress_math.py       Functions computing scores and progress ratios
tree_traversal.py      Functions traversing content trees
repository.py          Database access functions
api.py                 Functions coordinating HTTP and business logic
```

This list is a **structural example**, not a requirement to create those files in this lesson.

### 17.1. Public Entry Functions and Recursive Helpers

A common pattern is providing a **public interface** function that validates input, then calls an **internal** recursive helper:

```python
def tong_so_tu_0_den_n(n: int) -> int:
    """Sum of integers from 0 to n, where n must be non-negative."""
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    def tinh(k: int) -> int:
        if k == 0:
            return 0
        return k + tinh(k - 1)

    return tinh(n)
```

Advantages:

- Callers rely on a **clear contract**.
- Validation need not repeat at every recursive level.
- The internal helper is not called directly from outside via ordinary interfaces.

For huge inputs, checking `n≥0` alone is not enough; consider **resource bounds**, a closed-form formula, or an iterative loop.

### 17.2. Do Not Run Heavy Examples at Module Import Time

In a module file, if you want manual test code:

```python
def main() -> None:
    print(giai_thua_lap(5))


if __name__ == "__main__":
    main()
```

The `if __name__ == "__main__":` guard keeps test runs from executing merely when another file imports the module. This is especially important for expensive jobs, file access, network requests, or deep recursion tests.

### 17.3. Cross-Module Recursion and Circular Imports

Two functions across two modules can call each other, creating **indirect recursion**. However, if two modules **import each other at module top level**, a **circular import** and partially-initialized-module error can occur.

These are **two distinct concepts**:

- **Indirect recursion:** **runtime call** paths.
- **Circular import:** **module loading and initialization** dependencies.

For testability, place shared logic in a lower-dependency module or pass functions/dependencies as parameters, rather than letting high-level modules mutually import each other without clear boundaries.

## 18. Testing Recursion: Correctness, Termination, and Limits

Recursion can fail in three layers: **formula**, **stopping condition**, and **execution resources**. Tests should cover all three.

### 18.1. Test Cases for Factorial

| Input | Expected | Why needed |
| --- | ---: | --- |
| `n=0` | 1 | Base case |
| `n=1` | 1 | Step right after base case |
| `n=5` | 120 | Multiple call and return levels |
| `n=-1` | `ValueError` | Outside non-negative domain |
| `n=2.5` | `ValueError` per example function | Wrong integer type |
| `n=True` | `ValueError` per example function | Python `bool` subclasses `int` yet rejected by contract |
| Very large `n` | May need iterative version/bounds | Depth and big-integer control |

### 18.2. Comparing Two Implementations

```python
def kiem_tra_giai_thua() -> None:
    for n in range(0, 12):
        assert giai_thua(n) == giai_thua_lap(n)

    for n, expected in [(0, 1), (1, 1), (4, 24), (5, 120)]:
        assert giai_thua_lap(n) == expected
```

These checks verify **consistency** and a few known values. They **do not prove** both implementations work for all inputs, and there is no reason to run recursive `giai_thua` on huge arguments just to "poke the limit."

### 18.3. Structure-Based Testing

For tree/graph traversal, check:

- **Single-node tree:** no children.
- **Branching tree:** verify traversal order and per-node handling.
- **Very deep degenerate tree:** verify behavior on realistic deep inputs.
- **Cyclic graph:** must not loop infinitely.
- **Convergent-branch graph (DAG):** one node reachable by multiple paths processed per rule.
- **Bounded inputs:** confirm clear errors when exceeding allowed depth/node count.

### 18.4. Testing Properties Instead of Results Alone

For DFS with `visited`, key properties include:

1. Every returned vertex is **reachable from the start vertex**.
2. Each vertex in `order` appears **at most once**.
3. If the graph is finite and unchanged during traversal, every reachable vertex is listed.

For list-depth counting:

1. Result is non-negative.
2. Empty list has depth 1 per lesson convention.
3. Wrapping a list inside a new list increases depth by 1 when within limits.
4. Cycles or out-of-contract structures are detected/rejected.

Combining **invariants, properties, and edge cases** builds stronger confidence than a handful of happy-path assertions.

## 19. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "Any self-calling function stops" | May lack base case or progress | Requires base case, progress measure, and clear input domain |
| "Having `if n == 0` is enough" | Calls might never reach 0 | Must prove branches move toward the base case |
| "Total calls equal depth" | Branching trees make many calls with few concurrent frames | Track total calls and deepest path separately |
| "All function data copies onto the stack" | Runtimes may hold references to heap objects | Distinguish call frames from heap objects |
| "Memoization eliminates `RecursionError`" | Caching cuts recomputation, not necessarily depth | Consider bottom-up tabulation or iteration |
| "Tail recursion in Python uses constant memory" | Python does not guarantee tail-call optimization | Rewrite as an explicit loop when needed |
| "On `RecursionError`, just raise the limit" | Can cause stack overflow or mask logic bugs | Fix algorithm, validate inputs, bound resources |
| "Large trees always have large depth" | Balanced trees can have `h=O(log N)` | Examine tree shape and longest path |
| "Removing recursion means no stack" | Iterative DFS still uses an explicit stack | Memory moves to an explicit data structure |
| "Cyclic graphs cannot be traversed" | They can be traversed with a `visited` set | Track visited state explicitly |
| "Marking `visited` after visiting children is fine" | Cycles can revisit an unmarked node first | Mark before traversing outgoing edges |
| "Mutual calls across modules aren't recursion" | That is indirect recursion | Follow runtime call paths, not module boundaries |
| "Mathematically right means it runs on real hardware" | Finite machines have stack, memory, and time limits | Separate algorithmic proof from runtime limits |
| "Line count determines complexity" | One line calling a helper can do massive work | Analyze all calls and operations |

## 20. Guided Practice Exercises

### Exercise 1 — Tracing the Factorial Stack

For `giai_thua(4)`, list the **call creation order**, **return order**, and **maximum concurrent depth** counting only `giai_thua` calls.

**Answer:** calls created `giai_thua(4),giai_thua(3),giai_thua(2),giai_thua(1),giai_thua(0)`; max depth **5** factorial frames. Values return from `0!` up to `4!`: **1, 1, 2, 6, 24**.

### Exercise 2 — Spotting Non-Progressing Calls

```python
def count_down(n):
    if n == 0:
        return 0
    return count_down(n) + 1
```

Why does this cause `RecursionError` for `n=5`? Fix it for domain `n≥0`.

**Hint:** the argument does not change; fix to `count_down(n - 1)`. The fixed function returns `n`, though validation for negative or mistyped inputs should be added.

### Exercise 3 — Fibonacci Call Count vs. Depth

For `fib_thuan(5)`, why is `fib_thuan(3)` computed multiple times? Does depth equal total call count?

**Hint:** `F(5)` needs `F(4)` and `F(3)`, and `F(4)` also needs `F(3)`. Calls form a branching tree; maximum depth grows only linearly with `n`.

### Exercise 4 — Proving Termination of Euclid's Algorithm

Why does `ucln_de_quy(a,b)` terminate when `a,b` are non-negative integers not both zero? Pick a decreasing measure.

**Answer:** when `b>0`, the next call's second argument is `a mod b`, satisfying `0≤a mod b<b`. Because non-negative integers have no infinite strictly decreasing sequence, eventually `b=0` and the function returns.

### Exercise 5 — Tail Recursion

Is the recursive call in `giai_thua_duoi(n,tich)` from Section 8 in tail position? In Python, does that guarantee constant stack usage?

**Answer:** yes, because the child's result is returned directly. However, Python does not guarantee tail-call optimization; use an explicit loop to avoid stack growth.

### Exercise 6 — Balanced vs. Degenerate Trees

Two trees each have `N=1023` nodes. Tree A is nearly balanced; tree B is a single path. Compare recursive DFS call depths.

**Answer:** a perfect binary tree of 1023 nodes has **10 node levels**; a single-path tree has **1023 levels**. Both visit 1023 nodes in total, yet call-stack memory differs dramatically.

### Exercise 7 — Iterative Preorder Order Preservation

A node has three children `B,C,D`, and DFS must visit `B`, `C`, `D` in order. With a LIFO stack, in what order should children be pushed?

**Answer:** push `D`, then `C`, then `B`, so `B` pops first.

### Exercise 8 — Graph Cycles

Given `A→B`, `B→C`, `C→A`, what problem hits recursive DFS without `visited`? When using `visited`, when should a node be marked?

**Answer:** it can recurse infinitely around the cycle. Mark **immediately upon starting to process the vertex**, before recursing into neighbors.

### Exercise 9 — Nested Lists

For `data=[[], [1,[2]], 3]`, what is the maximum list depth per Section 15's convention? What is the depth of an empty list?

**Answer:** outer list is level 1, `[1,[2]]` is level 2, `[2]` is level 3, so depth is **3**. An empty list counts as one list level, depth **1**.

### Exercise 10 — Handling Deep Inputs

A service accepts deeply nested structured input from outside. Why should you not simply raise `sys.setrecursionlimit` to handle deeper payloads?

**Hint:** the runtime limit is not physical stack capacity; raising it too high risks resource errors or process crashes. Enforce contract size/depth limits, check for cycles if applicable, and use iterative algorithms with an explicit stack.

### Exercise 11 — Memory Analysis

A recursive tree traversal allocates a new list at each node containing all child results. Why is `O(h)` depth insufficient to conclude total auxiliary space is `O(h)`?

**Hint:** each active frame can retain large intermediate result lists; multiple lists coexist simultaneously and `extend` incurs copy costs. Account for created data, not just frame count.

### Exercise 12 — Module Interfaces

Separate a public input-validating function from a recursive helper working on validated data. Why is this better than making every helper invocation re-run full API checks?

**Hint:** the public interface owns the contract and error messages, while the helper focuses on the recurrence. Still, the helper must uphold internal invariants and never let recursive calls violate assumptions.

## 21. Checklist for Choosing and Implementing Recursion

1. **Problem structure:** are there smaller subproblems of the same form?
2. **Base cases:** are all direct-return cases identified?
3. **Progress:** does a ranking measure strictly decrease along every recursive branch?
4. **Input domain:** are negatives, empty inputs, mistyped values, and very deep inputs handled?
5. **Correctness:** are the base case and inductive step for combining results proven?
6. **Calls:** what parameters and state must each frame retain until children return?
7. **Time:** are total call count and per-call work accurately calculated?
8. **Memory:** are call stack, outputs, data copies, and caches analyzed separately?
9. **Depth:** how long can call chains grow—balanced or degenerate?
10. **Runtime limits:** have `RecursionError`, thread stack, and runtime constraints been considered?
11. **Optimization:** does memoization cut repeated subproblems while still leaving depth large?
12. **Alternatives:** would a loop or explicit stack fit better and preserve processing order?
13. **Cycles:** for graph data, are visited nodes and active paths tracked?
14. **Side effects:** are exceptions, resources, and cleanup during stack unwinding handled cleanly?
15. **Modules:** are public interfaces, helpers, and test runners cleanly separated?
16. **Testing:** have base cases, single steps, deep branches, cycles, and resource limits been tested?

**Remember:** **recursion** solves problems via smaller subproblems of the same kind; **base cases** and **progress** determine termination, while **correct recurrence relations** determine accuracy. The **call stack** holds waiting calls, so distinguish **total call count** from **maximum depth** and **live memory**. In Python, deep recursion can hit `RecursionError` even for sound algorithms; raising the limit is not the default fix. When depth is unbounded, consider **loops, explicit stacks, cycle detection, and input limits**, while keeping function/module interfaces clean so programs remain testable and reliable.
