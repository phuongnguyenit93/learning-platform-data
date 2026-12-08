# Iterative Algorithms and Recursive Algorithms

> **Chapter:** Algorithm Foundations  
> **Focus:** Two ways of organizing repeated computation — using loops and using recursive function calls — along with reasoning about correctness, termination, time and space costs, and choosing appropriately in real systems.

A library needs to inspect a list of borrowed books to sum total late fees. We can step through each record one by one using a **loop**. Yet to search for a book inside a **classification tree** of nested categories, handling a category and then applying that very same procedure to its subcategories via **recursion** feels quite natural.

Both techniques describe how to solve a larger problem in smaller steps. They differ in **how state is maintained and execution progress is controlled**:

- **Iteration** uses constructs like `for` and `while` to run a processing block repeatedly, usually updating control variables.
- **Recursion** has a function call itself, directly or indirectly, to handle a smaller version of the problem.

There is no rule that "recursion is always better than loops" or vice versa. Which to choose depends on problem structure, correctness requirements, resource limits, readability, and characteristics of the runtime language.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the **initialization – condition – update step** structure of an iterative algorithm.
2. Identify the **base case**, **recursive step**, and **progress measure** of a recursive algorithm.
3. Use **loop invariants** and **mathematical induction** to explain correctness.
4. Analyze step counts, call depth, time, and auxiliary space.
5. Convert between iterative and recursive versions for suitable problems.
6. Recognize overlapping subproblems in recursion and apply memoization or dynamic programming when appropriate.
7. Choose an implementation approach for binary search, tree/graph traversal, and nested data processing.

## 2. Foundation: Algorithms, State, and Termination

An **algorithm** is a definite procedure for transforming inputs into outputs per a specification. Both iteration and recursion must answer three questions:

1. **What is the current state?** Which variables carry information about completed work?
2. **What does the next step do?** How does each step process a part and update state?
3. **Why does the procedure terminate?** When does it stop, and what guarantees progress toward stopping?

Example summing a list of numbers:

```text
Input: [4, 7, 2]
Output: 13
Idea: Add each number one by one to the running total.
```

Variable `total` holds the **accumulated state**. With recursion, state may reside in **function call parameters** and pending return values. Both approaches can compute the exact same operation, yet need not consume the same time and memory.

### 2.1. Specifications Must Include Edge Cases

For a function summing an integer list:

- **Input:** finite list containing integers.
- **Output:** sum of elements.
- **Empty list:** result is 0.
- **Do not mutate list:** if required by the problem.

For the factorial function \(n!\):

- **Valid input:** integer \(n\ge0\).
- **Output:** product \(1\cdot2\cdots n\).
- **Convention:** \(0!=1\).
- **Negative input:** must be rejected or handled under an agreed contract, not fed blindly into the algorithm.

Clear specifications prevent off-by-one loops or recursion lacking a stopping case.

## 3. Iterative Algorithms: Organizing Work into Passes

A `while` loop typically has three parts:

1. **Initialization:** set state before the first pass.
2. **Continuation condition:** determine whether work remains.
3. **Loop body:** perform work and update state to move toward termination.

```text
INITIALIZE state
WHILE continuation_condition holds:
    perform one processing step
    update state
RETURN result
```

### 3.1. Example: Computing Factorial Iteratively

\[
n!=\prod_{i=1}^{n}i,\qquad 0!=1.
\]

```python
def giai_thua_lap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    ket_qua = 1
    i = 1

    while i <= n:
        ket_qua *= i
        i += 1

    return ket_qua


assert giai_thua_lap(0) == 1
assert giai_thua_lap(1) == 1
assert giai_thua_lap(5) == 120
```

Here, `i` indicates the next factor to multiply; `ket_qua` holds the product of processed factors. When `n=0`, `i <= n` is false from the start, and the function returns 1 as required.

### 3.2. Tracing Loop State

For \(n=4\):

| Before/after step | Next `i` | `ket_qua` | Meaning |
| --- | ---: | ---: | --- |
| Init | 1 | 1 | No factors multiplied yet; empty product is 1. |
| After pass 1 | 2 | 1 | Processed \(1\). |
| After pass 2 | 3 | 2 | Processed \(1\cdot2\). |
| After pass 3 | 4 | 6 | Processed \(1\cdot2\cdot3\). |
| After pass 4 | 5 | 24 | Processed \(1\cdot2\cdot3\cdot4\). |

Condition `i <= 4` becomes false at `i=5`; result is 24.

### 3.3. Loop Invariants: Proving Beyond a Few Examples

A **loop invariant** is a property true before each loop-condition check and preserved after every processing step.

For the program above, choose:

\[
\boxed{\texttt{ket\_qua}=(i-1)!}.
\]

We prove three parts:

1. **Initialization:** `i=1`, `ket_qua=1`, so \(\texttt{ket\_qua}=0!=1\). The invariant holds.
2. **Maintenance:** assume at loop start \(\texttt{ket\_qua}=(i-1)!\). The body multiplies by `i`, yielding \(i!\), then increments `i` to \(i+1\). Returning to loop start, the value equals \(((i+1)-1)!\). The invariant still holds.
3. **Termination:** the loop exits only when `i>n`. Since `i` starts at 1 and increments by exactly 1 each pass, upon exit `i=n+1`, hence `ket_qua=n!`.

**Termination** also needs explanation: while `i <= n`, the quantity \(n-i+1\) is a positive integer decreasing by 1 each pass and cannot decrease forever while staying positive. This is a **ranking function** for the loop.

Testing can uncover bugs, whereas invariant and termination arguments explain why the algorithm is right across the entire stated input domain.

### 3.4. Looping with `for` and `while`

In Python, when iterating over a sequence or known range, `for` is usually concise:

```python
def giai_thua_for(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    ket_qua = 1
    for i in range(1, n + 1):
        ket_qua *= i
    return ket_qua
```

`range(1, n + 1)` generates \(1,2,\ldots,n\); for `n=0`, the range is empty. `while` suits cases where termination depends more on dynamic state, such as waiting until a queue empties.

One cannot conclude every `for` loop terminates from syntax alone: iterating over an infinite generator can run forever. Termination depends on value domain and how steps progress.

## 4. Recursion: Expressing a Problem via Smaller Subproblems

A function is **directly recursive** when it calls itself. The core of the design consists of:

1. **Base case:** returns a result immediately with no further recursive calls.
2. **Recursive step:** reduces the current problem to a **smaller** problem of the same form.
3. **Progress condition:** each call must move closer to the base case.

For factorial:

\[
n!=
\begin{cases}
1, & n=0,\\
n\cdot(n-1)!, & n\ge1.
\end{cases}
\]

That formula becomes the program:

```python
def giai_thua_de_quy(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    if n == 0:
        return 1

    return n * giai_thua_de_quy(n - 1)


assert giai_thua_de_quy(0) == 1
assert giai_thua_de_quy(5) == 120
```

Omitting `if n == 0` causes calls to continue with \(n-1,n-2,\ldots\) with no stopping point per specification. Keeping the base case while calling `n + 1` instead of `n - 1` also fails to move toward the stopping point.

### 4.1. Tracing Calls and Return Values

For `giai_thua_de_quy(4)`:

```text
giai_thua_de_quy(4)
  needs 4 * giai_thua_de_quy(3)
             needs 3 * giai_thua_de_quy(2)
                        needs 2 * giai_thua_de_quy(1)
                                   needs 1 * giai_thua_de_quy(0)
                                              returns 1

Returning upward:
  giai_thua_de_quy(1) = 1 * 1  = 1
  giai_thua_de_quy(2) = 2 * 1  = 2
  giai_thua_de_quy(3) = 3 * 2  = 6
  giai_thua_de_quy(4) = 4 * 6  = 24
```

The process has two phases:

- **Going down:** repeatedly calling smaller subproblems down to the base case.
- **Coming back up:** each call receives its child's result to finish computing its own result.

Not every recursive function needs work after its child call returns. Yet the factorial example `return n * ...` has a pending multiplication waiting to finish, so each call must retain enough information to perform that multiplication afterward.

### 4.2. The Call Stack

In standard execution mechanisms, each function call creates a **stack frame** holding information needed to resume, such as parameters, local variables, and return address. Frames are typically managed in **last-in, first-out** (*LIFO*) order.

```mermaid
flowchart TD
    A["giai_thua(4) waiting for result of 3"] --> B["giai_thua(3) waiting for result of 2"]
    B --> C["giai_thua(2) waiting for result of 1"]
    C --> D["giai_thua(1) waiting for result of 0"]
    D --> E["giai_thua(0): returns 1"]
```

Stack depth of recursive factorial grows with \(n\), i.e., **\(O(n)\) frames** assuming each call takes finite frame resources. That is an important difference from the iterative version keeping only a few control variables.

**OS connection:** function calls are managed by the runtime inside process/thread memory; stacks are bounded in real systems. Recursing too deeply can trigger recursion-limit errors or stack overflow, depending on language and environment. The OS scheduler does not by itself alter the correctness of a recursive formula.

### 4.3. Proving Correctness by Induction

Recursion closely mirrors **mathematical induction**. Proving `giai_thua_de_quy(n)` returns \(n!\) for all \(n\ge0\):

1. **Base case:** for \(n=0\), the function returns 1, equal to \(0!\).
2. **Inductive hypothesis:** for some \(n\ge1\), assume the call on \(n-1\) returns \((n-1)!\).
3. **Inductive step:** the call on \(n\) returns \(n\times(n-1)!=n!\).

Termination accompanies it: every call with \(n>0\) moves to \(n-1\); `n` is a strictly decreasing non-negative integer, eventually hitting 0.

To prove **total correctness**, both right output **and** termination are required. Writing a mathematically valid recurrence is insufficient if the implemented code fails to progress toward a base case.

## 5. Iteration and Recursion: Same Result, Different Resource Usage

For factorial, both implementations compute \(n!\) on the valid domain yet have different characteristics:

| Criterion | Iterative Version | Recursive Version |
| --- | --- | --- |
| Organization | `for`/`while` loop with accumulator variable. | Function calling itself with `n-1`. |
| Stopping condition | Loop condition becomes false. | Reaches base case `n=0`. |
| Correctness proof | Loop invariant. | Induction on input size. |
| Core computation steps | \(O(n)\). | \(O(n)\). |
| Auxiliary control space | \(O(1)\) variables. | \(O(n)\) call frames. |
| Common pitfalls | Off-by-one bounds, forgetting variable update. | Missing base case, excessive recursion depth. |
| When natural to express | Linear scanning, accumulation. | Problem naturally defined via subproblems. |

**Limitations of the table:** these complexities count multiplications and control frames in a unit-cost model. Factorial produces huge integers as `n` grows; multi-bit integer multiplication cost and memory to store the result are no longer constant in practice. Thus `O(1)` auxiliary space for iteration does **not** mean total program memory is constant if the resulting integer is counted.

Recursion is not unconditionally slower, nor does it always use \(O(n)\) space across all algorithms: recursion depth can be \(O(\log n)\), \(O(h)\) for tree height, or another bound. One must analyze each problem and execution environment individually.

## 6. Converting Recursion to Iteration and Vice Versa

Conceptually, any recursion can be simulated using a data structure storing **pending work**. Conversely, many loops can be expressed as a recursive function carrying state.

### 6.1. Recursion Carrying an Accumulator

Instead of waiting for `(n-1)!` to multiply afterward, pass the running product down to the next call:

```python
def giai_thua_tich_luy(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    def buoc(k: int, tich: int) -> int:
        if k > n:
            return tich
        return buoc(k + 1, tich * k)

    return buoc(1, 1)


assert giai_thua_tich_luy(5) == 120
```

The call `buoc(...)` is the very last operation of the function in the recursive branch. This is **tail recursion**. In theory, a compiler or interpreter **may** optimize certain tail calls to avoid growing the call stack.

**However, standard Python does not guarantee tail-call optimization**; the code above remains subject to call-depth limits. Therefore, to avoid recursion stack usage in Python, use a loop rather than merely switching to tail recursion.

### 6.2. Rewriting with a Loop

```python
def giai_thua_tich_luy_lap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    k = 1
    tich = 1
    while k <= n:
        tich *= k
        k += 1
    return tich
```

Variables `k`, `tich` in the loop correspond to parameters `k`, `tich` of the recursive call. State-transition conditions match, yet the loop needs no new stack frame per step.

### 6.3. Simulating Recursion with an Explicit Stack

If recursion handles multiple branches or must perform work **after** subproblems complete, a simple pair of variables may not suffice. Then we store pending tasks on a **program-managed stack**.

```text
STACK <- [root_task]
WHILE STACK is not empty:
    task <- pop top item
    IF task is base case:
        handle directly
    ELSE:
        push sub_tasks onto stack
```

Switching to an explicit stack **does not automatically lower memory order**: if the algorithm must hold \(O(n)\) pending tasks, the explicit stack can still occupy \(O(n)\). Benefits can include controlling resources, avoiding call-depth limits, or explicitly controlling processing order.

## 7. Fibonacci: An Example of Overlapping Recursion

The Fibonacci sequence is defined by:

\[
F(0)=0,\quad F(1)=1,\quad F(n)=F(n-1)+F(n-2)\text{ for }n\ge2.
\]

Concise recursive formula:

```python
def fibonacci_de_quy(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n < 2:
        return n
    return fibonacci_de_quy(n - 1) + fibonacci_de_quy(n - 2)
```

For `F(5)`, the call `F(3)` appears in multiple branches:

```text
F(5)
├── F(4)
│   ├── F(3)
│   │   ├── F(2)
│   │   └── F(1)
│   └── F(2)
└── F(3)
    ├── F(2)
    └── F(1)
```

Because identical subproblems are recomputed, call count grows exponentially. One can state naive recursion's time as **\(O(2^n)\)** as a simple upper bound; tighter analysis gives call count \(\Theta(\varphi^n)\), with \(\varphi=(1+\sqrt5)/2\). Maximum call depth remains only \(O(n)\).

**Lesson:** recursion does not automatically imply an efficient algorithm. When the call tree contains many overlapping subproblems, consider **memoization** or **dynamic programming**.

### 7.1. Memoization

```python
from functools import lru_cache


@lru_cache(maxsize=None)
def fibonacci_nho(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n < 2:
        return n
    return fibonacci_nho(n - 1) + fibonacci_nho(n - 2)


assert fibonacci_nho(10) == 55
```

For a single call with an initially empty cache, each value `F(k)` from 0 to `n` is actually computed once; the number of sub-states is \(O(n)\). Under a unit-cost addition model, time is \(O(n)\), cache memory is \(O(n)\), and recursion depth can still reach \(O(n)\).

Memoization reduces duplicate computation **yet does not eliminate recursion-depth limits**. Caching is not suitable for every problem, especially if input data mutates during processing or the function has side effects required on every call.

### 7.2. Iterative Dynamic Programming

Only the two most recent Fibonacci values are needed:

```python
def fibonacci_lap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


assert [fibonacci_lap(i) for i in range(7)] == [0, 1, 1, 2, 3, 5, 8]
```

At the start of each iteration, `a=F(k)` and `b=F(k+1)` after `k` updates. Simultaneous assignment advances the pair to `(F(k+1), F(k+2))`. This invariant proves the result when the loop finishes at `k=n`.

Under a unit-cost addition model, the iterative version uses \(O(n)\) time and \(O(1)\) control space, with no recursion stack or cache table of size \(n\). However, for large Fibonacci numbers, the bit-length of values grows as \(n\); addition and storage of the numbers themselves are not constant cost in bit-length.

| Fibonacci Approach | Time (unit operations) | Auxiliary Space | Characteristics |
| --- | --- | --- | --- |
| Naive recursion | \(O(2^n)\) upper bound; actually exponential | \(O(n)\) stack | Clear definition yet recomputes subproblems. |
| Recursion + memoization | \(O(n)\) | \(O(n)\) cache and stack | Eliminates recomputation, still has call depth. |
| Two-variable iteration | \(O(n)\) | \(O(1)\) control variables | Minimal auxiliary space, suited for sequential computation. |

## 8. Binary Search: Same Idea in Two Forms

Given an **array sorted non-decreasingly** with \(O(1)\) indexed access, binary search repeatedly discards roughly half the search space.

### 8.1. Iterative Version

```python
def tim_nhi_phan_lap(a: list[int], x: int) -> int | None:
    """a must be sorted non-decreasingly; return a matching index or None."""
    left, right = 0, len(a)  # Half-open interval [left, right)

    while left < right:
        mid = left + (right - left) // 2
        if a[mid] == x:
            return mid
        if a[mid] < x:
            left = mid + 1
        else:
            right = mid
    return None
```

### 8.2. Recursive Version

```python
def tim_nhi_phan_de_quy(a: list[int], x: int) -> int | None:
    """a must be sorted non-decreasingly; return a matching index or None."""
    def tim(left: int, right: int) -> int | None:
        if left >= right:
            return None

        mid = left + (right - left) // 2
        if a[mid] == x:
            return mid
        if a[mid] < x:
            return tim(mid + 1, right)
        return tim(left, mid)

    return tim(0, len(a))


du_lieu = [2, 5, 8, 12, 16, 20]
assert tim_nhi_phan_lap(du_lieu, 12) == 3
assert tim_nhi_phan_de_quy(du_lieu, 12) == 3
assert tim_nhi_phan_lap(du_lieu, 11) is None
assert tim_nhi_phan_de_quy(du_lieu, 11) is None
```

In both versions:

- **State** is the candidate index interval `[left, right)`.
- **Invariant:** if `x` exists, at least one position containing `x` lies inside the candidate interval.
- **Progress:** each branch discards at least the middle element; interval length strictly decreases.
- **Stopping condition:** `x` is found or the interval becomes empty.

In terms of middle-element inspections, both take \(O(\log n)\) worst-case time. The iterative version uses \(O(1)\) control space; the recursive version uses \(O(\log n)\) call frames in the worst case.

**Never omit the sorted-array precondition.** For instance, on an unsorted array, deciding "if `x` is larger than middle, discard the left half" can discard the very position holding the answer. An algorithm completely correct under one precondition can fail if used outside it.

### 8.3. Do Not Slice Lists on Each Recursive Step When Copying Must Be Avoided

Writing `tim(a[:mid], x)` or `tim(a[mid+1:], x)` may look clear, yet in Python, **list slicing creates a new list** and copies the referenced elements in the slice. Each step then no longer costs \(O(1)\) to narrow the search region; total time can become \(O(n)\) from copying and extra memory usage.

Passing **left/right indices** as in the example above preserves the problem-reduction idea without copying the input array.

## 9. Recursion on Trees and Graphs

A tree is a structure with nodes and parent–child relationships. A child node can itself be the root of **a subtree**; thus tree traversal fits recursion very naturally.

### 9.1. Depth-First Tree Traversal

Suppose we have a directory or book category tree:

```text
Computer Science
├── Algorithms
│   ├── Searching
│   └── Sorting
└── Systems
    ├── Operating Systems
    └── Computer Networks
```

We can traverse **node first, then children** (*preorder*):

```python
def duyet_cay(nut: dict) -> list[str]:
    ket_qua: list[str] = []

    def tham(hien_tai: dict) -> None:
        ket_qua.append(hien_tai["ten"])
        for nut_con in hien_tai.get("con", []):
            tham(nut_con)

    tham(nut)
    return ket_qua


goc = {
    "ten": "Computer Science",
    "con": [
        {"ten": "Algorithms", "con": [{"ten": "Searching"}, {"ten": "Sorting"}]},
        {"ten": "Systems", "con": [{"ten": "Operating Systems"}, {"ten": "Computer Networks"}]},
    ],
}

assert duyet_cay(goc) == [
    "Computer Science", "Algorithms", "Searching",
    "Sorting", "Systems", "Operating Systems", "Computer Networks",
]
```

The example assumes the input is **a finite tree with no reference cycles**. If a node can point back to an ancestor via references, this algorithm can revisit old nodes forever and is no longer suitable.

### 9.2. Tree Traversal Complexity

Suppose the tree has \(N\) nodes, each visited once; creating/concatenating lists in the example above can be counted by elements appended.

- If processing each node takes \(O(1)\), as in the version sharing one result list and appending one name per node above, tree traversal takes \(O(N)\) time.
- Call stack depth is \(O(h)\), where \(h\) is tree height.
- If **storing the entire result** in a list, an extra \(O(N)\) memory is used for that list.

A balanced tree can have \(h=O(\log N)\), yet a completely skewed tree can have \(h=O(N)\). One must not assume recursion on every tree has logarithmic depth.

If the version above were replaced by **returning a separate list from each subtree and concatenating** into the parent list, copying/merging cost could exceed \(O(N)\): the same name might be copied across multiple levels. Thus one must count the cost of **building and combining results**, not merely visited nodes.

### 9.3. When Structures Have Cycles: Graph Traversal

A graph can have paths returning to an already-visited vertex. We need a `da_tham` (*visited*) set to avoid infinite revisiting:

```python
def dfs_de_quy(do_thi: dict[str, list[str]], bat_dau: str) -> list[str]:
    da_tham: set[str] = set()
    thu_tu: list[str] = []

    def tham(dinh: str) -> None:
        if dinh in da_tham:
            return
        da_tham.add(dinh)
        thu_tu.append(dinh)
        for ke in do_thi.get(dinh, []):
            tham(ke)

    tham(bat_dau)
    return thu_tu


do_thi = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["A"],  # Back to A forming a cycle.
    "D": [],
}
assert dfs_de_quy(do_thi, "A") == ["A", "B", "D", "C"]
```

When storing the graph as an adjacency list, each vertex is processed once and each edge in adjacency lists is inspected finitely many times. With \(V\) vertices and \(E\) edges, DFS takes \(O(V+E)\) time on the visited portion of the graph; the visited set and stack use \(O(V)\) space in the worst case.

For large graphs or very deep paths, the recursive version can exceed stack limits. It can be replaced by **DFS with an explicit stack**:

```python
def dfs_lap(do_thi: dict[str, list[str]], bat_dau: str) -> list[str]:
    da_tham: set[str] = set()
    thu_tu: list[str] = []
    ngan_xep = [bat_dau]

    while ngan_xep:
        dinh = ngan_xep.pop()
        if dinh in da_tham:
            continue

        da_tham.add(dinh)
        thu_tu.append(dinh)

        # Push in reverse so visit order matches recursive DFS in example.
        for ke in reversed(do_thi.get(dinh, [])):
            if ke not in da_tham:
                ngan_xep.append(ke)

    return thu_tu


assert dfs_lap(do_thi, "A") == ["A", "B", "D", "C"]
```

On an arbitrary graph, unmarked vertices can be pushed onto the stack **multiple times** before being visited. To strictly cap stack size at \(O(V)\), one can mark **upon pushing onto the stack**; yet doing so can alter DFS visit order in some cases. The illustrative version above runs in \(O(V+E)\) time and can hold \(O(E)\) pending entries on the stack in some graphs if duplicate pushes are permitted. What matters is specifying **when marking happens** and **how traversal order is maintained**.

In real systems, traversing a directory structure may encounter **symbolic links**, access permissions, files mutated mid-traversal, or reference cycles. Algorithms need extra stopping rules, error handling, and resource safeguards; the idealized tree version does not cover all such situations.

## 10. Divide and Conquer: When Recursion Spawns Multiple Subproblems

Not every recursive function calls itself **only once**. A **divide-and-conquer** algorithm typically:

1. Divides a large problem into multiple smaller subproblems.
2. Solves the subproblems (usually recursively).
3. Combines the results into the solution for the original problem.

For example, **merge sort** splits a sequence into two halves, sorts each half, and then merges the two sorted halves.

```text
MERGE_SORT(a):
    if a has at most 1 element:
        return a
    split a into left and right
    sorted_left  = MERGE_SORT(left)
    sorted_right = MERGE_SORT(right)
    return MERGE_TWO_SORTED(sorted_left, sorted_right)
```

If split fairly evenly, with merging two sequences totaling \(n\) elements costing \(\Theta(n)\), runtime satisfies a recurrence of the form:

\[
T(n)=2T(n/2)+\Theta(n).
\]

There are roughly \(\log_2 n\) splitting levels; total merge work at each level is \(\Theta(n)\), so:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

**Important comparison:** binary search also splits in half, yet after each step continues processing **only one half**. Merge sort processes **both halves** and adds merge cost. Thus seeing "halving recursion" does not immediately imply \(O(\log n)\).

### 10.1. Analyzing Different Recurrence Relations

| Recursion Pattern | Cost Model | Typical Time Order |
| --- | --- | --- |
| Factorial | \(T(n)=T(n-1)+\Theta(1)\) | \(\Theta(n)\) under unit operations. |
| Binary search | \(T(n)=T(n/2)+\Theta(1)\) | \(\Theta(\log n)\). |
| Merge sort | \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\). |
| Naive Fibonacci | \(T(n)=T(n-1)+T(n-2)+\Theta(1)\) | Exponential growth, \(\Theta(\varphi^n)\). |

Recurrence relations are useful only when **per-step cost, subproblem sizes, base cases, and assumptions** are defined. Do not apply the same formula to different algorithms merely because both contain recursive calls.

## 11. Recursion, Memory, and Execution-Language Limits

### 11.1. Depth Limits

In Python, recursing too deeply typically raises `RecursionError`. In other languages and environments, the thread stack may overflow or the process may terminate when limits are exceeded.

```python
def dem_lui_de_quy(n: int) -> int:
    if n == 0:
        return 0
    return 1 + dem_lui_de_quy(n - 1)
```

The function above may return accurately for small `n`, yet for sufficiently large `n`, call frames accumulate and risk exceeding limits. It is also **not designed for \(n<0\)**: then `n` decreases forever without ever reaching the base case `n==0`.

One should not arbitrarily raise the recursion limit to "fix" a buggy algorithm or handle extraordinarily deep structures. Verify progress, choose an iterative implementation or chunked processing, and set sensible data limits.

### 11.2. Tail Recursion Does Not Automatically Mean Stack Optimization

A function has a **tail call** when the recursive call is the very last operation of a branch, requiring no further work once the result returns. Some compilers/languages can apply **tail-call optimization** to reuse the execution frame.

However:

- Not every language guarantees this optimization.
- Not every recursive call sits in tail position.
- Stack guarantees depend on the specific language, compiler, and runtime environment.

Do not judge an algorithm's space usage purely from "tail recursion" if the environment does not guarantee optimization.

### 11.3. When Input Is Untrusted

In web servers, nested JSON parsers, user-entered expressions, or tree data from external services, structure depth may be controlled by the sender.

An unbounded-depth recursive program can:

- Consume abnormal stack, CPU, and memory.
- Fail on deeply nested documents.
- Be exploited to exhaust resources if proper limits are absent.

Therefore, input specifications should state **maximum depth, maximum size, cycle handling, timeouts, and error policies**. Switching to a loop does not automatically solve everything: if a tree has billions of nodes, the total work can still be too large.

## 12. From Algorithms to Operating Systems, Networks, and Databases

Iterative and recursive thinking appear across many system layers:

| Domain | Problem Type | Choices and Constraints |
| --- | --- | --- |
| **Operating systems** | Scheduler looping over task queues, directory tree traversal. | Loops fit continuous processing; recursive directory walks need depth limits and symlink-cycle avoidance. |
| **Networking** | Reading messages one by one, parsing packet structures or protocol trees. | Loops receive/handle requests; recursing on nested data requires input bounds. |
| **Databases** | Scanning records, traversing index trees, handling hierarchical relations. | Loops fit scans; recursive queries or tree structures aid parent–child data. |
| **Applications** | Summing transactions, traversing grouped shopping carts, walking UI trees. | Choose by data structure, readability, and memory cost. |

### 12.1. A Request-Handling Loop Does Not Mean "Non-Terminating Algorithm"

A server typically runs a loop actively awaiting and accepting multiple requests:

```text
WHILE service_is_running:
    receive_request()
    handle_request()
```

This can be **intended behavior** of the service, not an infinite-loop bug. Specifications should verify whether **each individual request** is processed and finishes within desired bounds; the overall service lifecycle can persist until receiving a shutdown command.

In practice, servers also employ asynchronous models, event queues, threads, and processes. One loop at the conceptual model level does not mean all requests run sequentially on a single thread.

### 12.2. Recursive Queries in Databases

A **parent–child** relationship such as book categories can be stored in a table:

```text
categories(id, parent_id, name)
```

Many database management systems support **recursive CTEs** (*recursive common table expressions*) to traverse hierarchies. Idea:

1. Find the root node (**base case**).
2. Fetch child nodes whose `parent_id` equals the `id` of already-found nodes (**recursive step**).
3. Continue until no new nodes remain (**termination condition**).

```sql
WITH RECURSIVE subtree AS (
    SELECT id, parent_id, name
    FROM categories
    WHERE id = 10

    UNION ALL

    SELECT c.id, c.parent_id, c.name
    FROM categories AS c
    JOIN subtree AS s ON c.parent_id = s.id
)
SELECT id, parent_id, name
FROM subtree;
```

This is an **illustrative SQL-style syntax example supporting `WITH RECURSIVE`**, not a guarantee that every DBMS shares identical syntax and execution limits. The query assumes a valid acyclic hierarchy; if data forms a cycle, `UNION ALL` can regenerate records repeatedly. Cycle-prevention rules, depth limits, or visited-node tracking are needed depending on the DBMS and business rules.

### 12.3. Logical Recursion Need Not Be Stack-Based Function Calls

A recursive CTE, query structure, or distributed job processor can use **a recursive definition at the logical level** while executing via loops, intermediate result tables, or queues. Never assume every recursive concept creates a function call and stack frame like Python code.

It is important to separate:

- **Problem specification:** a rule may refer to smaller instances of itself.
- **Execution mechanism:** a runtime may implement it using a call stack, memo table, queue, or another engine.

## 13. When to Choose Iteration, When to Choose Recursion?

A sound design decision weighs both problem structure and runtime environment:

| Situation | Approach Worth Considering | Reason |
| --- | --- | --- |
| Summing, counting, finding extrema in long sequences | **Iteration** | Small accumulator state, easily avoids deep stack. |
| Traversing shallow trees, clear nested structures | **Recursion** | Code mirrors data structure directly. |
| Traversing deep or user-supplied trees/graphs | **Iteration + explicit stack** | Better control over depth and resources. |
| Binary search on an array | **Either** | Both \(O(\log n)\) time; iteration saves stack frames. |
| Fibonacci from mathematical definition | **Recursion for learning structure** | Intuitive yet can recompute heavily. |
| Fibonacci needing efficiency | **Iteration or memoization** | Avoids recomputing subproblems. |
| Multi-branch divide-and-conquer algorithms | **Recursion often convenient** | Splitting, solving, and merging subproblems is natural. |
| Long-lived event-stream services | **Loops / event-driven architecture** | Continuous lifecycle without growing call depth. |

Selection criteria go beyond line count. Check:

1. **Correctness and verifiability:** can an invariant or induction proof be stated clearly?
2. **Termination:** does state progress toward a stopping condition on all valid inputs?
3. **Resources:** what are step count, depth, memory, allocation, and copying costs?
4. **Language characteristics:** are there recursion limits, tail-call optimization, or big-integer arithmetic?
5. **Data scale:** can inputs be very deep, cyclic, or untrusted?
6. **Maintainability:** can others easily read, test, and handle errors?

Do not force every problem into recursion because it looks "elegant," nor banish recursion when it makes algorithm structure clear and resources are well controlled.

## 14. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix Direction |
| --- | --- | --- |
| `while i <= n` without updating `i`. | Can loop infinitely. | Identify the quantity that must change and prove progress. |
| Forgetting base case. | Recursion lacks a stopping point. | Write base case first; test smallest input. |
| Recursive call fails to shrink problem. | Can recurse forever with the same state. | Use a strictly decreasing ranking function, e.g. `n` or interval width. |
| Handling only `n==1`, forgetting `n==0`. | Wrong on boundary input, or fails to terminate. | Follow input domain and mathematical conventions. |
| Naive Fibonacci for large `n`. | Repeats many subproblems, exponential time. | Memoization or iterative dynamic programming. |
| Slicing array at each binary search step. | Copies data, unexpectedly inflating cost. | Pass boundary indices instead of creating new arrays. |
| Traversing a graph like a tree without marking. | Cycles can cause infinite processing. | Visited set, duplicate handling, and stopping criteria. |
| Recursing on user-supplied data without depth limit. | Risk of resource exhaustion or stack error. | Cap input, validate safely, switch to iteration when appropriate. |
| Counting only calls, ignoring per-call work. | Inaccurate complexity analysis. | Write recurrence accounting for work and data copying. |
| Assuming tail recursion always uses \(O(1)\) stack. | False in many environments like Python. | Verify language/compiler guarantees. |
| Testing a few small inputs and concluding it always halts. | Misses boundary loops or unusually deep paths. | Combine testing with progress proofs. |

## 15. Testing and Proving Correctness

### 15.1. Designing Test Cases from Specification

For factorial:

| Case | Input | Expected Output |
| --- | --- | --- |
| Base | `0` | `1` |
| Single product factor | `1` | `1` |
| Normal | `5` | `120` |
| Moderately large value | `10` | `3628800` |
| Invalid | `-1` | Input error. |
| Wrong type per contract | `2.5` | Input error. |

For binary search: test empty array, single element, value at start/middle/end, absent value, duplicate elements, and violated "sorted" precondition. For graph traversal: test cycles, isolated vertices, empty graph per contract, and very deep vertex chains.

### 15.2. Comparing Two Implementations on the Same Domain

```python
for n in range(0, 20):
    assert giai_thua_lap(n) == giai_thua_de_quy(n)

for n in range(0, 25):
    assert fibonacci_lap(n) == fibonacci_nho(n)

for x in (2, 3, 8, 13, 20, 99):
    assert tim_nhi_phan_lap(du_lieu, x) == tim_nhi_phan_de_quy(du_lieu, x)
```

These are **illustrative test patterns**, assuming the functions and sample data above are defined in the same runtime environment. Matching results **do not by themselves prove both are right** if both share a logic bug; cross-check against specifications, expected-value tests, and independent proofs.

In the binary search comparison loop, if the array has duplicate elements, two algorithms may return two **different yet equally valid indices**. Then the criterion should verify that the index is in bounds and `a[index]==x` (or `None` when absent), rather than forcing both indices to be identical.

### 15.3. Reasoning with Invariants and Induction

Core connection:

- **Iteration:** find an invariant holding before/after each pass, plus a termination condition.
- **Recursion:** prove base case, assume child calls are correct then prove parent call is correct, plus a progress measure.

Both methods are analogous perspectives on **proving by step count or problem size**. For multi-threaded systems, databases, or networks, concurrency, transactions, faults, and execution conditions must also be analyzed; proving one pure function correct does not guarantee the entire system is always right.

## 16. Practice Exercises with Guided Solutions

### Exercise 1 — Summing a Sequence Two Ways

Write iterative and recursive functions computing \(1+2+\cdots+n\) for \(n\ge0\).

**Hint:**

```python
def tong_lap(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    ket_qua = 0
    for i in range(1, n + 1):
        ket_qua += i
    return ket_qua


def tong_de_quy(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n == 0:
        return 0
    return n + tong_de_quy(n - 1)
```

As `n` grows, both use \(O(n)\) additions in a unit-cost arithmetic model; the recursive version holds \(O(n)\) frames, while the iterative version needs only a few variables. Another approach using \(n(n+1)/2\) computes in a fixed number of unit-cost operations, showing that **algorithm choice** matters more than merely choosing loop vs. recursion.

### Exercise 2 — Greatest Common Divisor via Euclid's Algorithm

For two non-negative integers \(a,b\), not both 0, Euclid's algorithm uses:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\quad b>0,
\]

and \(\gcd(a,0)=a\) for \(a>0\).

**Recursive version:**

```python
def gcd_de_quy(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Need non-negative a, b not both 0")
    if b == 0:
        return a
    return gcd_de_quy(b, a % b)
```

**Iterative version:**

```python
def gcd_lap(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Need non-negative a, b not both 0")
    while b != 0:
        a, b = b, a % b
    return a


assert gcd_lap(48, 18) == 6
assert gcd_de_quy(48, 18) == 6
```

**Question:** why does the algorithm terminate? Because when \(b>0\), the remainder \(a\bmod b\) lies in \([0,b-1]\) for non-negative integers, so the second component strictly decreases to 0 in finitely many steps.

### Exercise 3 — Finding a Bug in a Recursive Function

```python
def tim_sai(n):
    if n == 1:
        return 1
    return n * tim_sai(n - 1)
```

**Question:** what happens for `n=0` or `n=-2`? Answer: the program never reaches `n==1` while decrementing `n`, so it keeps recursing until hitting a runtime limit. Specify domain `n>=0`, reject negative numbers, and use base case `n==0` returning 1.

### Exercise 4 — Counting Recursive Steps

A function processes half the data each time:

```text
T(n) = T(n/2) + O(1), n > 1
T(1) = O(1)
```

**Question:** for \(n=2^{10}\), how many halvings occur before reaching 1 element? **Hint:** 10 halvings; counting the base-case call as well gives a call path of 11 frames in the idealized example. From this, deduce \(O(\log n)\) time and \(O(\log n)\) stack depth.

### Exercise 5 — Hierarchical Structure with Cycles

A category directory has `A → B → C → A`. Explain:

1. Why is the recursive tree traversal in Section 9.1 insufficient?
2. What does the `da_tham` set prevent?
3. If nodes can be added/removed during traversal, what assumptions must go into the specification?

**Hint:** this is a cyclic graph, not a pure tree. We must mark visited nodes and define how concurrent mutation, permissions, access errors, and result ordering are handled.

### Exercise 6 — Choosing an Implementation Based on Requirements

A system must process a JSON tree whose user-submitted depth can reach tens of thousands of levels. Propose a design.

**Hint:** enforce reasonable depth/size limits, validate data, and consider an explicit stack or streaming parser. Do not assume the Python runtime can endure tens of thousands of recursive calls. Also specify controlled error responses when data exceeds limits.

## 17. Self-Check Table Before Choosing Iteration or Recursion

| Question | Sign of Good Design Direction |
| --- | --- |
| Are the input domain and expected output clear? | Specifications cover empty, minimal, and invalid cases. |
| Where is current state held? | Loop variables or recursive parameters/frames are identified. |
| Is there a valid base case or stopping condition? | Does not overrun bounds; does not call forever with same size. |
| Is there a progress measure? | Reduces remaining elements, decrements `n`, or shrinks interval. |
| Can correctness be explained? | Clear loop invariant or inductive argument. |
| How many recursive branches and what per-branch cost? | Recurrence relation written or loop iterations counted. |
| Are there overlapping subproblems? | Memoization or dynamic programming considered. |
| How large can depth get? | Stack limits known and handled. |
| Can data have cycles or come from external sources? | Visited set, quotas, and error handling specified. |
| Are results tested at boundaries and realistic scale? | Tests cover expected values and resource evaluation. |

## 18. Summary

**Iteration** and **recursion** are two ways of organizing the same core idea: solving a problem via stateful steps that must progress toward a termination condition.

- Loops typically rely on **control variables and loop invariants**; recursion typically relies on **base cases, subproblem calls, and inductive proofs**.
- Both can solve the same problem yet differ in **stack depth, auxiliary space, step count, copying cost, and maintainability**.
- Recursion naturally mirrors **trees, graphs, nested data, and divide-and-conquer algorithms**, though overlapping subproblems, cycles, and call limits require care.
- A recursive algorithm can be inefficient like naive Fibonacci; **memoization, dynamic programming, or converting to iteration** avoids redundant work.
- Both require **clear specifications, edge-case testing, and resource analysis**. One cannot judge an algorithm superior merely from line count or call count.

When tackling a new problem, ask: **"What is the smaller part of the problem? What state must be preserved? Which step drives progress toward termination? And do unfinished calls really need to sit on the stack?"** Those questions guide choosing iteration or recursion based on engineering rationale rather than habit.
