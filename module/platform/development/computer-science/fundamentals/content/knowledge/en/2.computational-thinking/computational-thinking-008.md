# Recursive Thinking: Subproblems, Base Cases, and Progress

**Recursion** is a method of solving a problem by expressing its solution in terms of solutions to one or more **smaller or simpler subproblems of the same form**. Recursion appears in mathematical computations, divide-and-conquer algorithms, tree traversals, syntax parsing, nested structure processing, and many software engineering tasks.

The heart of recursive thinking is not “a function calling itself.” A meaningful recursive solution must answer three questions:

1. **What is the subproblem?** What easier version have we reduced the problem to?
2. **Where is the base case?** When do we know the answer directly without making another call?
3. **How is progress guaranteed?** Why are we certain to reach a base case in finitely many steps?

These three questions form the foundation for writing recursive programs that are **correct, terminating, and resource-bounded**. They link computational thinking to logic, mathematical proof, data structures, program memory, and real-world systems.

## 1. Recognizing Self-Similar Problem Structure

Imagine summing the scores in a list `[4, 7, 2]`. We could walk left to right, or think:

> The sum of the whole list equals the first element plus the sum of **the rest of the list**.

For `[4, 7, 2]`:

~~~text
sum([4, 7, 2])
    = 4 + sum([7, 2])
    = 4 + 7 + sum([2])
    = 4 + 7 + 2 + sum([])
    = 4 + 7 + 2 + 0
    = 13
~~~

The thinking has two independent parts:

- If **elements remain**, separate the first element and delegate the smaller remainder to the same method.
- If **no elements remain**, the result is 0; this case needs no further calls.

Written as a formula, with `S(i)` as the sum from index `i` to the end of a list `a` of length `n`:

\[
S(i)=
\begin{cases}
0, & i=n,\\
a_i+S(i+1), & 0\le i<n.
\end{cases}
\]

The condition `i=n` is the **base case**. The expression `S(i+1)` is the **subproblem**. Incrementing `i` by one reduces the remaining element count `n-i`, creating **progress**.

### 1.1. Recursion differs from iteration in how reasoning is organized

A loop typically describes “keep updating state until finished.” Recursion typically describes “to solve a larger instance, solve smaller instances of the same structure and combine results.”

Both can perform the exact same computation:

~~~python
def sum_iterative(values):
    total = 0
    for value in values:
        total += value
    return total


def sum_recursive(values):
    def sum_from(i):
        if i == len(values):            # Base case
            return 0
        return values[i] + sum_from(i + 1)  # Smaller subproblem

    return sum_from(0)


assert sum_iterative([4, 7, 2]) == 13
assert sum_recursive([4, 7, 2]) == 13
assert sum_recursive([]) == 0
~~~

In this example, using an **index** avoids copying the tail slice of the list on every call, preventing unnecessary copy overhead. Both functions run in `O(n)` time for `n` elements, though the recursive version uses `O(n)` call-stack memory while the iterative version uses only `O(1)` auxiliary memory for summing. This analysis treats adding a single element as a constant-cost operation.

Recursion shines when data structures or problem splits naturally match “solve smaller pieces and combine”; not every problem is better off recursive than iterative.

## 2. Three Mandatory Components of a Recursive Solution

A general template:

~~~text
solve(problem):
    if problem is a base case:
        return direct answer

    construct one or more smaller subproblems
    solve each subproblem using solve(subproblem)
    combine results and return
~~~

### 2.1. Subproblems: preserve essence, reduce scale

A subproblem must belong to **the same kind** as the original problem so the same rule can reapply. Examples:

| Original Problem | Valid Subproblem | How to Combine |
| --- | --- | --- |
| Sum `n` elements | Sum the remaining `n-1` elements | Add the first element. |
| Compute `n!` for `n>0` | Compute `(n-1)!` | Multiply result by `n`. |
| Search in a sorted sequence | Search in the half that could still hold the answer | Keep the found position unchanged. |
| Count tree nodes | Count nodes in each subtree | Sum subtree counts and add 1 for the current node. |
| Solve a branching maze | Solve from each valid next state | Pick a branch reaching the exit or aggregate branches. |

“Smaller” does not have to mean decrementing an integer. It can mean reducing sequence length, tree height, unvisited vertices, interval width, or any well-defined measure.

If a subproblem merely changes names without genuinely reducing difficulty or size, recurring calls easily become infinite recursion.

### 2.2. Base case: answer ready directly

A base case is a stopping point where the answer is known **without making further recursive calls**. Examples:

- An empty list has sum 0.
- `0!=1`.
- A leaf node of a tree can be counted directly.
- A length-0 search interval contains no elements.

A problem can have **multiple base cases**, such as Fibonacci defined with `F(0)=0`, `F(1)=1`. A base case need not be 0; it depends on the problem specification.

Also specify the **valid input domain**. For example, factorial via `n!=n(n-1)!` with base `0!=1` is defined here for integers `n\ge 0`. If passed `-2` while checking only `n==0`, each call keeps decreasing `n` and never reaches 0.

~~~python
def factorial(n):
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n == 0:
        return 1
    return n * factorial(n - 1)


assert factorial(0) == 1
assert factorial(4) == 24
~~~

Input validation is part of the **function contract**: what the function accepts and what it promises to return. This implementation works for small `n`; for large `n`, Python's recursion depth limit must be considered.

### 2.3. Progress: there must be a path to termination

A stopping condition alone **does not guarantee** termination. Look at this bug:

~~~python
def broken_countdown(n):
    if n == 0:
        return "done"
    return broken_countdown(n + 1)  # Wrong: moves away from base case when n > 0
~~~

The function has a base case, yet for `n=3` it generates `4,5,6,\ldots`. The right way, if inputs are non-negative integers, is calling `countdown(n - 1)`.

To reason rigorously, choose a **progress measure** (*variant* or *ranking function*) `\mu(x)` with two properties:

1. `\mu(x)` takes values in a well-founded ordered set that cannot decrease forever, such as non-negative integers.
2. Every valid recursive call makes `\mu` **strictly decrease**.

For the list sum above, set `\mu(i)=n-i`. When `i<n`, calling from `i` to `i+1` decreases `\mu` from `n-i` to `n-i-1`. Because `\mu` cannot decrease forever among non-negative integers, execution eventually reaches `i=n`.

For tree recursion, the measure can be **the number of nodes in the subtree**, assuming the tree is finite and acyclic: every direct child subtree strictly has fewer nodes than its parent tree.

Note: with multiple recursive branches, each branch must make proper progress. One branch shrinking does not save another branch that recurses forever.

## 3. How Does a Recursive Call Execute on a Machine?

Computers execute nested function calls using the **call stack**. Each active call stores what it needs to resume: parameters, local variables, return address, and other runtime bookkeeping.

For `sum_recursive([4,7,2])`, execution unfolds as:

~~~text
Going down: calling subproblems

sum_from(0)  needs: 4 + sum_from(1)
  sum_from(1)  needs: 7 + sum_from(2)
    sum_from(2)  needs: 2 + sum_from(3)
      sum_from(3)  returns 0       <- base case

Coming back up: combining results

    sum_from(2) returns 2 + 0  = 2
  sum_from(1)   returns 7 + 2  = 9
sum_from(0)     returns 4 + 9  = 13
~~~

Another way to read this trace: an outer call **pauses** at the expression needing the inner call's result, then resumes when the inner call returns. The stack follows **last-in, first-out** (*LIFO*).

With three elements, the path has four calls including the base call. In general, if maximum call depth scales as `n`, call-frame memory is typically `O(n)`. Per-frame cost depends on the runtime and implementation.

### 3.1. Why do recursion-limit errors occur?

There is no infinite stack. Deep recursion can raise `RecursionError` in Python or overflow stack space in other environments. Allowed depth depends on runtime limits, frame size, and execution environment; never assume a universal magic number.

In standard Python, do not rely on the runtime automatically optimizing **tail recursion** to eliminate stack frames. When processing very long linear sequences, a loop is usually safer; when traversing very deep trees or graphs, an **explicit stack** on the heap can replace the call stack.

### 3.2. Stack order and combining order

If each call needs to act **after** its child call returns, work happens on the way back up:

~~~python
def print_forward(values, i=0):
    if i == len(values):
        return
    print(values[i])                 # Before child call
    print_forward(values, i + 1)


def print_backward(values, i=0):
    if i == len(values):
        return
    print_backward(values, i + 1)
    print(values[i])                 # After child call
~~~

For `[1,2,3]`, the first prints `1,2,3` and the second prints `3,2,1`. Placement of work relative to the recursive call determines processing order—especially important in tree traversals and ordered output generation.

## 4. Using Logic and Proofs to Trust a Solution

Testing a few examples catches bugs; a proof explains why an algorithm works for **all inputs satisfying preconditions**.

Consider `sum_from(i)` on a fixed list of length `n`, with precondition `0\le i\le n`. The desired postcondition is:

\[
\operatorname{sum\_from}(i)=\sum_{k=i}^{n-1} a_k.
\]

We can prove this by **induction on remaining element count** `r=n-i`:

**Base case:** When `r=0`, `i=n`. The function returns 0, matching the sum of an empty sequence.

**Inductive step:** Assume the function returns the right sum for any tail with fewer than `r` elements. When `r>0` elements remain, it returns `a_i+\operatorname{sum\_from}(i+1)`. The tail from `i+1` has `r-1` elements, so by the inductive hypothesis the child call returns the exact tail sum. Adding `a_i` yields the required sum.

**Termination:** `r` decreases by one per call, stays non-negative, and eventually hits 0.

Result: under the stated preconditions, the algorithm terminates and returns the right sum.

This proof holds only if the list is not unexpectedly modified while the function runs. If another thread mutates the list concurrently, the premise “fixed list” may fail. This is where algorithmic correctness meets concurrency in computer systems.

### 4.1. Separating three verification questions

| Question | What Must Be Proved or Checked |
| --- | --- |
| **Is the base case right?** | The simplest cases are answered directly and accurately. |
| **Is the inductive step right?** | Assuming child calls are right, does combining them yield the right answer for the current problem? |
| **Does it terminate?** | Does every execution path reach a base case in finitely many steps? |

A program can be **correct if it terminates** yet fail to terminate in reality. Hence proving how results combine and proving progress are two distinct obligations.

## 5. Divide-and-Conquer Recursion: Not Always Shrinking by One

A classic example is **binary search** on a non-decreasing sorted list. Instead of dropping one element per step, we discard roughly half the search space.

Requirement: find the first index whose value is **greater than or equal to** `target`; if all elements are smaller than target, return the list length. This result is called *lower bound*.

~~~python
def lower_bound(sorted_values, target):
    def search(lo, hi):  # Inspect half-open interval [lo, hi)
        if lo == hi:     # Empty interval: base case
            return lo

        mid = lo + (hi - lo) // 2
        if sorted_values[mid] < target:
            return search(mid + 1, hi)
        return search(lo, mid)

    return search(0, len(sorted_values))


data = [4, 7, 7, 12, 19]
assert lower_bound(data, 7) == 1
assert lower_bound(data, 8) == 3
assert lower_bound(data, 25) == 5
assert lower_bound([], 7) == 0
~~~

In this example:

- **Subproblem** is finding the position in the index range that can still contain the answer.
- **Base case** is `lo=hi`, when the remaining range is empty and the boundary is determined.
- **Progress** is that width `hi-lo` strictly decreases in both branches whenever `lo<hi`.
- **Precondition** is non-decreasing sorted data and efficient indexed element access.

Each step keeps only one branch, roughly halving size. Call count is `O(\log n)` for `n>0`; an empty list makes only the base call. Alongside comparison and indexing operations, runtime is `O(\log n)` and call-stack depth is also `O(\log n)`.

If data is unsorted, discarding half the interval is no longer justified: the algorithm can return the wrong index. Thus, choosing the right subproblem depends on **data structure and preconditions**.

### 5.1. Comparing two forms of recursion

| Characteristic | List Sum | Binary Search |
| --- | --- | --- |
| Size after each call | Decreases by 1 element | Halves roughly |
| Child calls per call | 1 | 1 |
| Work outside child call | Constant | Constant |
| Time | `O(n)` | `O(\log n)` |
| Stack depth | `O(n)` | `O(\log n)` |
| Key condition | Finite list, unchanged during computation | Sorted list |

`O(\cdot)` notation describes **growth rate with data size**; it does not tell exact milliseconds directly. A network call, database query, or large copy can make real cost diverge sharply from a simple addition.

## 6. Tree Recursion: When Data Is Naturally Nested

A learning platform may organize content as **chapters → modules → lessons**. This structure resembles a **tree**: each node can have child nodes, and each branch is itself a smaller tree.

Suppose a node is represented as a dictionary with `title` and a `children` list. To count **all nodes** including chapters, modules, and lessons:

~~~python
catalog = {
    "title": "Computer Science",
    "children": [
        {"title": "Logic", "children": []},
        {
            "title": "Algorithms",
            "children": [
                {"title": "Recursion", "children": []},
                {"title": "Searching", "children": []},
            ],
        },
    ],
}


def count_nodes(node):
    children = node["children"]
    if not children:              # Leaf node
        return 1
    return 1 + sum(count_nodes(child) for child in children)


assert count_nodes(catalog) == 5
~~~

We read the solution as:

> The number of nodes in a tree equals 1 root node plus the sum of node counts of its subtrees.

The base case is a **leaf node**, having 0 children, so its count is 1. A finite, acyclic tree lets each call descend into a strictly smaller subtree, eventually reaching leaves.

### 6.1. Correctness by structural induction

For a leaf, the algorithm returns 1 correctly. Assume it counts each direct child subtree accurately. Every node in the original tree belongs to **exactly one** group: the root or one of the subtrees. Hence adding 1 to the sum of child counts counts every node exactly once. This argument relies on the tree property: subtrees do not share nodes.

If there are `V` nodes and each is visited once, total time is `O(V)` (assuming constant-time access and addition). Call depth equals tree height `h` measured in nodes along the longest path, so stack memory is `O(h)`: balanced trees can be shallow, skewed trees can reach `O(V)`.

### 6.2. When it is no longer a tree

A lesson dependency graph need not be a tree. Two different lessons may share the same prerequisite; moreover, misconfiguration can introduce cycles:

~~~text
Lesson A requires B
Lesson B requires C
Lesson C requires A   <- cycle
~~~

If traversed naively by recursion, the algorithm can revisit nodes endlessly. Here, “following an edge” **does not automatically make progress** because we can return to an already-seen state.

A common approach tracks **traversal state**:

- **Unvisited:** node not yet processed.
- **Visiting:** node belongs to the current recursion path.
- **Done:** node and all its dependencies have been processed.

The following example produces a learning order so prerequisites appear before dependent lessons, while detecting cycles:

~~~python
def learning_order(prerequisites):
    # prerequisites[course] = list of lessons required before course
    state = {}          # 1: visiting; 2: done
    order = []

    def visit(course):
        status = state.get(course, 0)
        if status == 1:
            raise ValueError("Prerequisite cycle detected")
        if status == 2:
            return

        state[course] = 1
        for required in prerequisites.get(course, []):
            visit(required)
        state[course] = 2
        order.append(course)

    for course in prerequisites:
        visit(course)

    return order


deps = {
    "Recursion": ["Functions", "Logic"],
    "Functions": ["Variables"],
    "Logic": [],
    "Variables": [],
}

order = learning_order(deps)
assert order.index("Variables") < order.index("Functions") < order.index("Recursion")
assert order.index("Logic") < order.index("Recursion")
~~~

Each vertex is expanded at most once and each dependency edge is inspected at most once, so for `V` vertices and `E` edges, runtime is `O(V+E)` (assuming constant average-time dictionary lookups). State, result, and call stack take `O(V)` memory. If the graph contains a cycle, the exception reports that no linear ordering satisfies all “must precede” relations.

In this setting, **progress** is guaranteed by a finite state set: nodes transition from unvisited to visiting to done; re-encountering a visiting node triggers cycle detection, and done nodes are not traversed again. This extends recursive thinking from trees to graphs.

## 7. Multiple Subproblems: From Simple Recursion to Divide-and-Conquer and Memoization

A recursive call can spawn **multiple** subproblems. The crucial question is whether those subproblems **overlap**.

### 7.1. Fibonacci: short solution, repeated work

With `F(0)=0`, `F(1)=1`, and `F(n)=F(n-1)+F(n-2)` for `n\ge 2`, direct recursive code almost copies the formula verbatim:

~~~python
def fib_slow(n):
    if n < 0:
        raise ValueError("n must be non-negative")
    if n < 2:
        return n
    return fib_slow(n - 1) + fib_slow(n - 2)
~~~

Yet to compute `F(5)`, the function computes `F(3)` inside both the `F(4)` branch and the direct `F(3)` branch. As `n` grows, many results get recomputed:

~~~text
F(5)
├── F(4)
│   ├── F(3)
│   │   ├── F(2)
│   │   └── F(1)
│   └── F(2)
└── F(3)        <- F(3) is solved again
    ├── F(2)
    └── F(1)
~~~

The number of calls grows exponentially, upper-bounded by `O(2^n)`; under a unit-cost arithmetic model, the exact growth rate relates to `\varphi^n`, where `\varphi=(1+\sqrt5)/2`. Maximum call depth remains only `O(n)`. Therefore, **stack depth** and **total call count** are two distinct quantities.

### 7.2. Caching subproblem results (memoization)

If multiple calls receive the same arguments, we can compute each once and save it for reuse:

~~~python
from functools import lru_cache


@lru_cache(maxsize=None)
def fib_memo(n):
    if n < 0:
        raise ValueError("n must be non-negative")
    if n < 2:
        return n
    return fib_memo(n - 1) + fib_memo(n - 2)


assert fib_memo(10) == 55
~~~

For non-negative `n`, there are only `n+1` distinct subproblems from `F(0)` to `F(n)`. Treating each addition and cache lookup as constant cost, time is `O(n)`; memory is `O(n)` for the cache plus `O(n)` call depth. For very large `n`, Fibonacci integers have many digits so addition cost also grows, requiring bit-complexity analysis for greater accuracy.

Memoization **cannot cure** recursion missing a base case, missing progress, or containing unhandled dependency cycles. Caching only avoids **re-solving already-completed subproblems**.

### 7.3. When subproblems are independent

**Merge sort** splits a sequence into two halves, recursively sorts each half, and merges the two sorted halves. With a standard implementation:

\[
T(n)=2T(n/2)+\Theta(n),\qquad T(1)=\Theta(1),
\]

giving `T(n)=\Theta(n\log n)`. Unlike naive Fibonacci, the two data halves are not solved repeatedly at identical states; substantial work sits in the **merge** step. Auxiliary memory is typically `O(n)` for merging data, while call stack depth is `O(\log n)` with balanced splits.

This shapes a clear distinction:

- **Divide and conquer:** split a problem into smaller pieces, solve, and combine; pieces are usually independent or barely overlap.
- **Dynamic programming:** when subproblems **overlap** and have an appropriate optimal substructure, store results so they are not solved twice. Memoization is top-down; bottom-up tabulation is the alternative approach.

Recursion is a **method for expressing and structuring solutions**; divide-and-conquer and dynamic programming are algorithm design strategies that can use recursion or be implemented iteratively.

## 8. Analyzing the Cost of Recursive Algorithms

To evaluate a recursive solution, do not just count lines of code. Determine:

1. **How many child calls** are created per step?
2. **How large is each subproblem** compared to the current problem?
3. **How much work happens outside child calls**?
4. **What is the maximum call-path depth**, and are extra data structures allocated?

Those questions yield a **cost recurrence**, distinct from a recurrence defining a function's value. For instance, `S(n)=n+S(n-1)` describes the value of `1+\dots+n`, whereas `T(n)=T(n-1)+\Theta(1)` describes the step count as a function of input size.

| Algorithm | Typical Time Recurrence | Time | Stack Memory |
| --- | --- | --- | --- |
| Recursive sum of `n` elements | `T(n)=T(n-1)+\Theta(1)` | `\Theta(n)` | `O(n)` |
| Binary search | `T(n)=T(\lfloor n/2\rfloor)+\Theta(1)` | `\Theta(\log n)` | `O(\log n)` |
| Merge sort | `T(n)=2T(n/2)+\Theta(n)` | `\Theta(n\log n)` | `O(\log n)` |
| Direct Fibonacci | `T(n)=T(n-1)+T(n-2)+\Theta(1)` | Exponential growth | `O(n)` |
| Memoized Fibonacci | Each state solved once | `O(n)` in unit-cost op model | `O(n)`, plus `O(n)` cache |
| Finite tree traversal | Each node visited once | `O(V)` | `O(h)` |
| Stateful graph traversal | Each vertex/edge inspected once | `O(V+E)` | `O(V)` |

Formulas assume constant-time basic operations and matching data preconditions. For instance, if each call `solve(values[1:])` **copies** a Python list slice, summing easily degrades to `\Theta(n^2)` instead of `\Theta(n)`. If a recursive call reads from disk or over a network, I/O and latency costs must also be added.

### 8.1. Recursion, memory, and systems

Each call frame consumes runtime resources running on real CPU and memory managed by the operating system. For systems with deep data such as large directory trees, deeply nested JSON documents, or long dependency chains, depth caps, cycle checks, and iterative traversal with an explicit stack may be needed.

For example, a service traversing prerequisites from a database must avoid issuing one SQL query per **individual** recursive call if that triggers dozens of network round-trips. Consider batch-loading relevant data, using recursive database queries where supported, or restructuring the solution. An algorithm correct in RAM does not automatically make a fast service over a network.

## 9. Common Recursion Bugs and Fixes

| Mistake | Symptom | Cause | Fix |
| --- | --- | --- | --- |
| Missing base case | Function keeps calling until stack overflow | No direct stopping point | Define all simplest cases completely. |
| Base case exists, no progress | Loops forever on same state or moves away from base | Measure does not decrease | Pick a strictly decreasing measure and check all branches. |
| Missing boundary inputs | Fails on 0, empty list, single node | Unclear input domain specification | Write pre/postconditions, test small cases. |
| Wrong combination step | Base cases pass, larger cases fail | Subresults combined incorrectly | Prove inductive step, trace by hand. |
| Recomputing overlapping subproblems | Very slow as `n` grows | Call tree has duplicate branches | Apply memoization or dynamic programming if suitable. |
| Treating cyclic graph as tree | Call loop revisits nodes | Not tracking traversal state | Use unvisited/visiting/done states. |
| Exceeding stack limit | Error on very deep input | Call chain deeper than runtime allows | Loop, explicit stack, depth cap. |
| Copying data per call | Unexpected time and memory blowup | Repeatedly slicing subarrays | Pass indices or views into original data. |
| Ignoring side effects | Data updates/saves run multiple times | Recursive branches re-run stateful operations | Separate pure computation, make actions idempotent. |

Never fix a bug merely by raising the recursion depth limit: if the cause is **lack of progress**, raising the limit only delays the crash.

### 9.1. Concise debugging workflow

For a confusing solution, step through four questions:

**(1) What is the current input?** Write down the exact state needed to solve the problem, e.g., `(lo,hi)` or `(node,state)`.

**(2) What does the next call receive?** Compare size/measure before and after.

**(3) Is the base case reachable?** Trace using a minimal input.

**(4) How are results combined on return?** Check against the specification, not just the final return value.

For example, if binary search calls `search(lo,mid)` when `hi-lo=1` gives `mid=lo` without proper base-case handling, a branch can repeat the exact same interval. Using half-open intervals and checking `lo==hi` as in Section 5 ensures every step genuinely shrinks the interval.

## 10. When to Use and When to Avoid Recursion

Recursion is a natural fit when the problem itself is described by nested structures, such as:

- Traversing directory trees, syntax trees, UI trees, or hierarchical catalogs.
- Divide-and-conquer in searching, sorting, and interval processing.
- Pathfinding, *backtracking*, and exploring clearly bounded state spaces.
- Computing over dependency relations with cycle and duplicate-state tracking.
- Expressing inductive mathematical definitions and structural processors.

Loops or explicit stacks deserve consideration when data produces very deep chains, each step advances by a trivial unit, or the environment enforces tight stack limits. For heavy data processing in distributed systems, also account for database/network round-trips, timeouts, retries, and shared state.

What decides is not whether recursion looks “elegant,” but whether the solution is **easy to prove right, certain to terminate, fast enough, and fits within resource budgets** in real usage.

## 11. Self-Practice and Thinking Checks

### Exercise 1 — Identify the three components

Consider the function:

~~~python
def digits(n):
    if n < 10:
        return 1
    return 1 + digits(n // 10)
~~~

Assume `n` is a non-negative integer. Identify the subproblem, base case, progress measure, and the result of `digits(7305)`.

**Reference hint:** the subproblem counts digits of `n//10`; base case `0\le n<10` returns 1; for `n\ge10`, integer quotient `n//10` is strictly smaller than `n` and the remaining digit count drops by one. Result `digits(7305)=4`. Negative integers violate the precondition; the function needs separate handling if requirements expand.

### Exercise 2 — Spot the progress bug

Look at this snippet:

~~~python
def sum_bad(a, i):
    if i == len(a):
        return 0
    return a[i] + sum_bad(a, i)
~~~

**Reference answer:** the subproblem still receives the same index `i`, so the unprocessed region never shrinks. Replace the call with `sum_bad(a, i + 1)` and keep precondition `0\le i\le len(a)`.

### Exercise 3 — Count leaves or count all nodes?

On the tree in Section 6, `count_nodes` returns 5. If the requirement changes to **count only lessons at leaf nodes**, what must change?

**Reference answer:** return 1 at leaves and, for nodes with children, sum only child counts:

~~~python
def count_leaves(node):
    if not node["children"]:
        return 1
    return sum(count_leaves(child) for child in node["children"])


assert count_leaves(catalog) == 3
~~~

The difference lies in the **specification** and **combination step**, not the recursive call pattern itself.

### Exercise 4 — Pick a measure and analyze cost

A function processing interval `[lo,hi)` splits it into two contiguous halves, recursively processes **both halves**, and merges results in `\Theta(n)` time for an interval of length `n`. Assume the smallest piece has one element.

**Reference answer:** the progress measure is `hi-lo`; each half is strictly smaller than the original interval when `n>1`, ensuring progress. If split evenly, runtime follows `T(n)=2T(n/2)+\Theta(n)`, which is `\Theta(n\log n)`; stack depth is `O(\log n)`. Auxiliary memory beyond the stack depends on how merging and intervals are allocated.

### Exercise 5 — Circular dependencies

Course A requires B, B requires C, C requires A. If `visit(course)` simply recurses on every prerequisite, what happens? Which states must be added?

**Reference answer:** it loops `A→B→C→A` endlessly until hitting the stack limit. Track **visiting** to detect edges back into the active call path, **done** to avoid re-solving, and raise an error upon encountering a visiting node.

## 12. Reusable Thinking Framework

Before writing recursion, fill out this short outline:

~~~text
Specification:
  What are valid inputs?
  What properties must the output satisfy?

Decomposition:
  Which part of the original problem does the subproblem retain?
  One subproblem or multiple?

Base case:
  When can we stop recursing?
  How many base cases exist?

Progress:
  Which measure strictly decreases in every branch?
  Can cycles or repeated states occur?

Combination:
  How do we build the parent answer from child answers?

Verification:
  Base case right? Inductive step right? Guaranteed to stop?
  Tested empty input, one element, boundary values?

Cost:
  Total calls? Stack depth?
  Recomputing same states, copying data, or repeating I/O?
~~~

Recursive thinking shows the direct link between **logic and proof** (why the solution is right), **algorithms and data structures** (how subproblems split and run), **programming languages** (functions, arguments, return values), and **computer systems** (call stack, memory resources, data, and networks). Once you control **subproblems, base cases, and progress**, you move from writing recursion by intuition to designing algorithms with clear rationale and solid verification.
