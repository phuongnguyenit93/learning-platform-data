# Decreasing Quantities and How to Reason That a Loop Will Terminate

A loop can produce the right result on every test run yet still **fail to halt** on some valid input. For example, a search algorithm might repeatedly inspect the same interval; a counter might increment and wrap back to an old value; or a program might wait for a network response forever. When studying **program correctness**, we must answer two separate questions:

1. **If the program terminates, is the result right?**
2. **Does the program definitely terminate on every input within its committed scope?**

To answer the second question for loops, a central technique is finding a **decreasing quantity** (*loop variant*, *ranking function*): a value computed from program state, belonging to a set with no infinite descending chains, that **strictly decreases whenever the loop takes another step without exiting**.

This lesson explains how to choose and prove decreasing quantities, why “decreasing” alone is not enough, and how to apply this to binary search, Euclid's algorithm, array traversal, nested loops, graphs, and real systems.

## 1. What Does It Mean for a Loop to Terminate?

Consider the program:

~~~python
def count_down(n: int) -> None:
    while n > 0:
        n -= 1
~~~

For a non-negative integer \(n\), the loop runs exactly \(n\) times. Each time, variable `n` decreases by 1; eventually it reaches 0 and `n > 0` becomes false.

However, the reasoning “`n` decreases, so it halts” must be stated more precisely. If a value decreases yet **lacks a suitable lower bound**, it can decrease forever:

~~~python
while True:
    n -= 1
~~~

In an unbounded integer model, `n` decreases at every step yet the loop has no exit condition. One must prove not only decrease, but also that **infinitely many decreasing steps cannot occur** while the program continues looping.

### 1.1. State and Transitions

The state of a loop consists of values relevant to execution decisions: counters, indices, search intervals, data structures, status flags, and accessed data.

One iteration transforms pre-iteration state \(s\) into post-iteration state \(s'\). To prove termination, we find a function \(V(s)\) such that:

- Before executing another iteration, \(V(s)\) belongs to a set **well-ordered in the decreasing direction**.
- If the loop has not exited and transition \(s\to s'\) occurs, then \(V(s')<V(s)\) under the chosen ordering.

In the most common case, \(V(s)\) is a **non-negative integer**. Since no infinite strictly decreasing sequence of non-negative integers exists, the program cannot run infinitely many iterations while satisfying both conditions.

### 1.2. Heterogeneous Loops and Algorithms

A server designed to run continuously may contain an event loop:

~~~text
while service_is_running:
    event = wait_for_next_event()
    process(event)
~~~

Not every loop in a program **needs** to terminate while the service operates. For a service, the goal may be that *each valid request finishes processing under committed conditions*, while the dispatch loop continues receiving events.

Therefore, before proving termination, one must define the **scope of obligation**: terminating an entire query-solving algorithm, terminating each handling cycle, or terminating upon cancellation signal.

## 2. Partial Correctness and Total Correctness

In formal methods, one must distinguish:

**Partial correctness:** if the program starts with inputs satisfying the precondition **and terminates**, then the final state satisfies the postcondition.

**Total correctness:** for all inputs satisfying the precondition, the program **terminates** and the result satisfies the postcondition.

This can be summarized as:

\[
\text{Total correctness}
=\text{Partial correctness}+\text{Termination}.
\]

This expresses two reasoning obligations, not an arithmetic addition. An algorithm that never returns a wrong answer on runs that halt can still fail total correctness because **an input exists causing it to run forever**.

### 2.1. Invariants and Decreasing Quantities Play Different Roles

| Concept | Question it resolves | Binary search example |
| --- | --- | --- |
| **Loop invariant** | What remains true after each step to protect **result correctness**? | Elements before `lo` are all smaller than target. |
| **Decreasing quantity** (*loop variant*) | Why can it not loop infinitely? | Length of unclassified interval `hi - lo`. |
| **Postcondition** | When halting, what must hold? | Return first position satisfying search. |
| **Precondition** | Which assumptions allow reasoning? | Finite array, sorted in proper order. |

Invariants are typically proven via **initialization – maintenance – termination**. Decreasing quantities require proving **non-negativity / well-ordered domain – strict decrease**. The two proofs complement each other and do not substitute for one another.

Example:

~~~python
while True:
    total = 0
~~~

The proposition “`total == 0` after each iteration” may be a valid invariant. Yet the loop still does not halt. **A valid invariant is not enough to prove termination.**

## 3. Defining a Decreasing Quantity: Three Conditions to Check

Consider:

~~~text
while G(state):
    BODY
~~~

We choose a function \(V\) from program state to **integers**, with three obligations:

**(1) Finite and non-negative while the loop can run.** For every reachable state satisfying loop condition \(G\):

\[
V(s)\in\mathbb Z_{\ge0}.
\]

**(2) Strictly decreases after a complete iteration without exiting.** For each complete loop-body transition from \(s\) to \(s'\), if the condition must be checked again to continue, we have:

\[
V(s')<V(s).
\]

**(3) Each step of the loop body itself completes.** If the body calls a function that could run forever, waits indefinitely on I/O, or runs a non-terminating inner loop, reasoning about \(V\) between **two complete iterations** is not enough. One must prove intermediate operations halt, or state corresponding progress assumptions explicitly.

Assuming basic operations complete in finite time, (1) and (2) form the core of the proof: supposing infinitely many completed iterations exist, we would obtain a sequence:

\[
V(s_0)>V(s_1)>V(s_2)>\cdots\ge0
\]

of infinitely many strictly decreasing non-negative integers. Such a sequence **cannot exist**. Hence the loop cannot continue infinitely under the assumptions.

### 3.1. Why “Non-Increasing” Is Not Enough

If we only prove \(V(s')\le V(s)\), the quantity could stay constant forever:

~~~python
n = 5
while n > 0:
    n = n      # V = n does not increase yet also does not decrease
~~~

A **non-increasing** quantity can help prove another property, yet **does not** establish a halting guarantee without an additional argument that strict progress definitely occurs.

### 3.2. Why Decreasing Positive Reals Are Not Enough

Consider operations over **exact mathematical real numbers**:

~~~text
x = 1
while x > 0:
    x = x / 2
~~~

The sequence \(1,\frac12,\frac14,\frac18,\ldots\) strictly decreases and stays positive, yet never hits 0 in finitely many steps. The set of **non-negative real numbers** lacks the “no infinite descending chains” property of **non-negative integers**.

In a program using finite floating-point numbers, repeated division may reach 0 due to rounding or underflow. Yet that is **machine representation behavior**, not proof that a loop in the exact real model halts. One must choose the right **value domain and arithmetic model**.

### 3.3. Well-Ordered Sets and Ranking Functions

A decreasing quantity need not be **a single integer**. It can be a pair of numbers, a multi-component tuple, or an element of a set with a relation having **no infinite descending chains** (*well-founded relation*).

We call a function mapping states into such a set a **ranking function**. Non-negative integers are the easiest choice; **lexicographic order on finite tuples of non-negative integers** is also very useful for nested loops.

## 4. A Short, Rigorous Termination Proof Template

When analyzing a loop, one can structure the proof as:

~~~text
Precondition:
  Constraints on data and arithmetic.

Loop condition:
  G(state).

Choose decreasing quantity:
  V(state) = ...

Non-negativity:
  When G holds, prove V >= 0 and V is an integer.

Strict decrease:
  Examine ALL branches that can jump back to loop top.
  After each complete iteration: V_new < V_old.

Finite loop body:
  Operations/calls/inner loops must also halt,
  or have explicitly stated progress assumptions.

Conclusion:
  No infinite strictly decreasing sequence of non-negative
  integers exists, so the loop must halt.
~~~

For a loop with `break`, the `break` branch **terminates immediately**, so there is no need to prove the quantity decreases after exit. However, **every branch that can jump back to the loop top**, including `continue` branches, must be handled.

A good proof states clearly **when the quantity is evaluated** (typically right before each condition check) to avoid mixing pre-update and post-update values.

## 5. Example 1 — Countdown Loop and Step Bounds

~~~python
def steps_to_zero(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    steps = 0
    while n > 0:
        n -= 1
        steps += 1
    return steps


assert steps_to_zero(0) == 0
assert steps_to_zero(1) == 1
assert steps_to_zero(5) == 5
~~~

**Precondition:** \(n\) is a non-negative integer after input validation. **Decreasing quantity:** \(V=n\).

- When `n > 0` holds, \(V\ge1\), an integer.
- After each iteration, `n -= 1` makes \(V_{\text{new}}=V_{\text{old}}-1\).
- Basic subtraction, addition, and assignment complete under the applicable integer model.

The loop halts. Moreover, if initially \(n=n_0\), the iteration count is **exactly** \(n_0\). This is a stronger result than merely knowing “it will halt”.

### 5.1. When a Decreasing Quantity Yields an Upper Bound

If \(V\) is a non-negative integer and **decreases by at least 1 per completed iteration**, starting from initial value \(V_0\), the number of completed iterations does not exceed a linear bound in \(V_0\) (for countdown, \(V_0\) iterations).

However, a bound in terms of the **numeric value of \(V_0\)** is not automatically a good bound in terms of **bits used to represent the input**. For example, counting down from \(n\) to 0 by ones takes \(O(n)\) time, yet if \(n\) is binary-encoded, representation length is roughly \(\log_2 n\) bits. This is an important distinction between **termination** and **complexity analysis in input size**.

### 5.2. Counterexample: Forgetting to Increment/Decrement on One Branch

~~~python
def broken_count(n):
    while n > 0:
        if n % 2 == 0:
            n -= 1
        else:
            pass
~~~

For \(n=3\), the loop does not change `n`. Even though one branch makes progress, one cannot prove \(V=n\) decreases **on every continuing branch**. Testing \(n=4\) will also reach \(n=3\) and get stuck.

## 6. Example 2 — Binary Search: The Unprocessed Interval Must Shrink

Given a finite integer array `a`, sorted **non-decreasingly**, and a `target`. We want the **first position** of an element greater than or equal to `target`; if absent, return array length.

~~~python
def lower_bound(a: list[int], target: int) -> int:
    lo, hi = 0, len(a)       # Half-open interval [lo, hi)

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if a[mid] < target:
            lo = mid + 1
        else:
            hi = mid

    return lo


assert lower_bound([], 7) == 0
assert lower_bound([1, 3, 3, 8], 3) == 1
assert lower_bound([1, 3, 3, 8], 5) == 3
assert lower_bound([1, 3, 3, 8], 9) == 4
~~~

### 6.1. Choosing the Natural Decreasing Quantity

Let:

\[
V=hi-lo.
\]

When loop condition `lo < hi` holds, we have \(V\ge1\). From the index invariant, \(0\le lo\le hi\le n\), so \(V\) is a non-negative integer.

Inside the loop, since \(lo<hi\), index:

\[
mid=lo+\left\lfloor\frac{hi-lo}{2}\right\rfloor
\]

satisfies:

\[
lo\le mid<hi.
\]

**Branch 1:** if `a[mid] < target`, we assign `lo = mid + 1`. Because \(mid+1>lo\), the left bound increases and \(V\) **decreases**.

**Branch 2:** if `a[mid] >= target`, we assign `hi = mid`. Because \(mid<hi\), the right bound decreases and \(V\) **decreases**.

Both branches cover all integer comparison outcomes. Because interval length is a non-negative integer that strictly decreases each iteration, the loop must halt.

### 6.2. Execution Trace of the Decreasing Quantity

With `a = [1, 3, 3, 8, 10]` and `target = 3`:

| Step | `lo` | `hi` | `mid` | Value at `mid` | \(V\) before step | Update |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 5 | 2 | 3 | 5 | `hi = 2` |
| 2 | 0 | 2 | 1 | 3 | 2 | `hi = 1` |
| 3 | 0 | 1 | 0 | 1 | 1 | `lo = 1` |
| End | 1 | 1 | — | — | 0 | Return 1 |

The decreasing sequence is \(5,2,1,0\). The array contains duplicates, yet does not trap the loop because in the equality branch, `hi` still updates to `mid` and shrinks the interval.

### 6.3. A Very Common Bug

Consider a buggy update in a half-open interval:

~~~python
# WRONG under this interval convention
if a[mid] < target:
    lo = mid       # Must be mid + 1
else:
    hi = mid
~~~

If \(lo=0, hi=1\), we get `mid=0`. When `a[0] < target`, assigning `lo=mid` leaves `lo` at 0 and `hi` at 1. Quantity \(V=1\) **does not decrease** and the loop can run forever.

Thus checking the decreasing quantity is not merely a theoretical exercise; it helps **catch off-by-one bugs** in algorithms.

### 6.4. Halting Does Not Always Prove Right Results

A search variant can shrink the interval steadily yet still **return the wrong position** if it uses the wrong comparison condition. Proving termination via \(V=hi-lo\) must be paired with an invariant about discarded elements and the postcondition.

Here, a useful invariant is: all elements before `lo` are smaller than `target`; all elements from `hi` onward are greater than or equal to `target`. When `lo==hi`, the result is the sought boundary.

## 7. Example 3 — Euclid's Algorithm: Remainder as Decreasing Quantity

Euclid's algorithm computes the **greatest common divisor** (gcd) of two non-negative integers, not both zero.

~~~python
def gcd_euclid(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Require a,b >= 0 and not both 0")

    while b > 0:
        a, b = b, a % b

    return a


assert gcd_euclid(48, 18) == 6
assert gcd_euclid(18, 48) == 6
assert gcd_euclid(0, 7) == 7
~~~

### 7.1. Decreasing Quantity

Choose \(V=b\). When `b > 0` holds and \(a,b\) are non-negative integers, modulo division satisfies:

\[
0\le a\bmod b<b.
\]

In simultaneous assignment `a, b = b, a % b`, the new value of `b` is the old remainder. Thus:

\[
0\le V_{\text{new}}<V_{\text{old}}.
\]

The quantity strictly decreases within non-negative integers, so the loop halts. Notably, one need not prove that **both variables** `a` and `b` decrease: `a` can increase in some steps. Only **a suitable quantity of the state** needs to always decrease.

### 7.2. Invariant Ensuring Right Output

The arithmetic property:

\[
\gcd(a,b)=\gcd(b,a\bmod b)\quad\text{when }b>0
\]

shows the greatest common divisor **does not change** across iterations. When the loop finishes, `b=0` and \(\gcd(a,0)=a\) for \(a>0\). Hence the function returns the original gcd.

We have two independent proofs, combining into **total correctness**:

- The gcd invariant proves the **answer is right upon halting**.
- Quantity \(V=b\) proves it **definitely halts**.

### 7.3. Execution Trace

~~~text
Initial:     (a,b) = (48,18), V=18
Iteration 1: (a,b) = (18,12), V=12
Iteration 2: (a,b) = (12, 6), V= 6
Iteration 3: (a,b) = ( 6, 0), V= 0

b = 0 -> terminate, return 6.
~~~

Note: one must not immediately claim that because \(b\) decreases, the iteration count **equals the initial \(b\)**. Remainders can drop by more than one unit; the coarse bound via \(b\) establishes only finiteness. Tighter analysis of Euclid's algorithm yields step counts growing **logarithmically** in input magnitude under suitable division models.

## 8. Example 4 — Two Pointers: Total Remaining Data

Suppose we need to merge two sorted integer arrays into one result array. Using two pointers:

~~~python
def merge_sorted(left: list[int], right: list[int]) -> list[int]:
    i = j = 0
    result = []

    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1

    result.extend(left[i:])
    result.extend(right[j:])
    return result


assert merge_sorted([1, 4, 8], [2, 3, 9]) == [1, 2, 3, 4, 8, 9]
assert merge_sorted([], [2]) == [2]
~~~

Here, `i` does not increment in every iteration, because some iterations increment only `j`. Likewise, `j` does not increment every iteration. Trying to pick `len(left)-i` or `len(right)-j` alone as a strictly decreasing quantity will fail.

Choose the **total number of unprocessed elements**:

\[
V=(|left|-i)+(|right|-j).
\]

Before each iteration, both pointers are within valid bounds, so \(V\) is a non-negative integer.

- The branch taking from `left` increments `i` by 1 while keeping `j` unchanged, so \(V\) decreases by 1.
- The branch taking from `right` increments `j` by 1 while keeping `i` unchanged, so \(V\) decreases by 1.

When one array runs out, the loop condition becomes false. Remaining elements are appended to the result via finite operations on finite sequences.

**Lesson:** sometimes no single variable progresses on every iteration, yet the **total remaining work** decreases steadily. A decreasing quantity can be an **expression over multiple variables**.

## 9. Example 5 — Nested Loops and Lexicographic Order

Consider two index-driven loops:

~~~python
def coordinate_pairs(n: int, m: int):
    if n < 0 or m < 0:
        raise ValueError("Dimensions must be non-negative")

    result = []
    i = 0
    j = 0

    while i < n:
        if j < m:
            result.append((i, j))
            j += 1
        else:
            i += 1
            j = 0

    return result


assert coordinate_pairs(2, 3) == [
    (0, 0), (0, 1), (0, 2),
    (1, 0), (1, 1), (1, 2),
]
assert coordinate_pairs(3, 0) == []
~~~

If we choose \(V=m-j\), when moving to the next row `j` resets to 0, causing \(m-j\) to **increase**. If we choose \(V=n-i\), it **does not decrease** on iterations processing individual columns. Neither single variant proves termination across **all iterations**.

### 9.1. Tuple-Shaped Decreasing Quantity

We use a pair of non-negative integers:

\[
V=(n-i,\ m-j)
\]

with **lexicographic order**. A pair \((a',b')\) is smaller than \((a,b)\) when:

1. \(a'<a\); **or**
2. \(a'=a\) and \(b'<b\).

The loop body has two branches:

- When `j < m`, `j` increments by 1: the first component \(n-i\) stays unchanged, the second component \(m-j\) decreases by 1. The pair decreases lexicographically.
- When `j == m`, `i` increments by 1 and `j` resets to 0: the first component \(n-i\) decreases by 1; the second component may rise from 0 to \(m\), yet **the pair still decreases lexicographically** because the first component takes precedence.

As long as the loop runs, \(0\le i<n\) and \(0\le j\le m\). Hence both components belong to \(\mathbb N\). Lexicographic order on \(\mathbb N^2\) is **well-founded in the decreasing direction**, so no infinite descending chain exists; the loop halts.

### 9.2. A Single Integer Quantity Can Also Be Used

For fixed non-negative \(n,m\), one can “flatten” the pair into:

\[
W=(n-i)(m+1)+(m-j).
\]

When `j < m`, \(W\) decreases by 1. When `j == m`, after `i` increments and `j` resets to 0:

\[
W_{\text{before}}=(n-i)(m+1),
\]

\[
W_{\text{after}}=(n-i-1)(m+1)+m
=W_{\text{before}}-1.
\]

Thus \(W\) is a non-negative integer and decreases by **exactly 1** after every completed iteration. This approach also gives a clear step bound, totaling \(n(m+1)\) iterations in the program structure above.

One should not infer that every lexicographic order has a simple single-integer encoding in every problem, especially when component bounds are not fixed. Here, we could build \(W\) because \(m\) is constant during the loop and `j`'s domain is bounded.

### 9.3. Relation to Nested `for` Loops

Two ordinary `for` loops:

~~~python
for i in range(n):
    for j in range(m):
        process(i, j)
~~~

already have finite-domain counters when \(n,m\ge0\). A termination argument can use two levels: the inner loop halts after at most \(m\) iterations; then the outer loop advances to the next index and halts after \(n\) iterations. This **hierarchical proof** is conceptually equivalent to the tuple variant.

## 10. When One Variable Increases Yet Overall Quantity Decreases

A common confusion is requiring **every variable** in a loop to decrease simultaneously. Actually, the condition applies only to the **chosen quantity**.

Consider a two-stage job workflow: `pending` uninspected jobs and `ready` prepared yet unfinished jobs.

~~~text
while pending > 0 or ready > 0:
    if ready > 0:
        finish one prepared job
        ready -= 1
    else:
        move one job from pending to ready
        pending -= 1
        ready += 1
~~~

If we use \(V=pending+ready\), in the move-job branch the sum **stays unchanged**. Not enough.

Instead choose:

\[
V=2\cdot pending+ready.
\]

- Finish-job branch: `ready` decreases by 1, so \(V\) decreases by 1.
- Prepare-job branch: `pending` decreases by 1 and `ready` increases by 1, so \(V\) changes by \(-2+1=-1\).

Given non-negative integers `pending`, `ready` and each branch acting as described, \(V\) strictly decreases to 0. The loop halts.

**Takeaway:** a decreasing quantity can be a **weighted sum**, reflecting remaining work at each stage. An “unprepared” job requires two steps while a “ready” job needs only one, making coefficients 2 and 1 meaningful.

### 10.1. Crucial Conditions of This Example

The argument holds only if:

- No external source continually **adds new jobs** while the loop executes.
- Each prepare/finish operation actually finishes.
- Counts are updated consistently without race conditions or overflow.

If another process pushes new jobs into `pending` after each handling cycle, \(V\) can increase; we are then analyzing an **open system**, no longer a fixed finite problem.

## 11. Graph-Traversal Loops: Progress Is Not Necessarily Queue Size

In breadth-first search (BFS), the queue can **grow** when discovering multiple adjacent vertices. Picking queue length as a decreasing quantity proves nothing useful.

For a finite graph with vertex set \(V\), an implementation marking vertices **right upon enqueuing**:

~~~python
from collections import deque


def reachable_nodes(graph, start):
    """graph: mapping from vertex to list of adjacent vertices.

    Precondition: graph is finite, start is a valid vertex;
    all adjacent vertices belong to the described vertex set.
    """
    seen = {start}
    queue = deque([start])
    order = []

    while queue:
        vertex = queue.popleft()
        order.append(vertex)

        for neighbor in graph[vertex]:
            if neighbor not in seen:
                seen.add(neighbor)
                queue.append(neighbor)

    return order


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}
assert reachable_nodes(graph, "A") == ["A", "B", "C", "D"]
~~~

### 11.1. Proving by Counting Unprocessed Vertices

Let \(N=|V|\), the finite number of vertices in the graph. Because each vertex is enqueued **only once** (marked immediately when added), every time the `while queue` body starts, the dequeued vertex **has never been processed before**.

Let \(p\) be the number of vertices dequeued and finished in prior iterations. Choose:

\[
V_{\text{loop}}=N-p.
\]

We have \(0\le p\le N\), so \(V_{\text{loop}}\) is a non-negative integer. After each completed iteration, \(p\) increases by exactly 1; hence \(V_{\text{loop}}\) decreases by 1. Adjacency-list scanning is also finite because the graph is finite and data is assumed unmodified.

Thus BFS halts after **at most \(N\) vertex-processing iterations**, even though queue size fluctuates arbitrarily.

### 11.2. What Without `seen`?

With a cyclic graph \(A\to B\to A\), enqueuing every encountered neighbor without remembering visited ones can process \(A,B,A,B,\ldots\) forever. The graph's vertex count remains finite, yet the **number of processing steps** can be infinite.

This must be checked: a finite set of objects **does not automatically ensure** a loop halts if the algorithm is allowed to process the same object **infinitely many times**.

### 11.3. Complexity from Progress Reasoning

With suitable adjacency lists, each vertex is processed once and each adjacent edge is traversed a number of times depending on graph representation. On a directed graph, each edge in adjacency lists is checked once; on an undirected graph stored symmetrically, each physical edge is typically checked twice. Thus BFS time is:

\[
O(|V|+|E|).
\]

The termination proof and time analysis share the fact of **not reprocessing infinitely**; yet per-iteration work counts must be added to obtain full complexity.

## 12. `break`, `continue`, and Exception Branches

Real loops have multiple paths. Proofs must examine **every branch capable of continuing**.

### 12.1. `break` Terminates Immediately

~~~python
def find_first_positive(values):
    i = 0
    while i < len(values):
        if values[i] > 0:
            break
        i += 1
    return i if i < len(values) else -1
~~~

Choose \(V=len(values)-i\). In the `break` branch, the loop ends immediately. In the non-`break` branch, `i` increments by 1 so \(V\) decreases. Neither possibility creates an infinite loop.

### 12.2. `continue` Can Break Termination

~~~python
def broken_skip(values):
    i = 0
    while i < len(values):
        if values[i] == 0:
            continue          # Bug: i unchanged
        i += 1
~~~

With `values[0]==0`, `continue` jumps back to the condition check **before** incrementing `i`, so \(V=len(values)-i\) fails to decrease. The loop makes no progress.

The fix is incrementing the index **before** `continue` or structuring updates at a single point traversed by all branches.

### 12.3. Exceptions and Incomplete Operations

If a loop raises an exception and exits, in program semantics it may **terminate with error**, which does not equate to satisfying a postcondition of “returning a successful result”. Distinguish:

- **Normal termination** returning a value.
- **Abnormal termination** due to error/cancellation.
- **Non-termination** by continuing to run or waiting forever.

If the loop body contains an operation that may **never respond**, such as waiting indefinitely on a lock or network without guaranteed progress, proving a counter decreases after each successful wait is not enough for total termination.

## 13. Mathematical Traps: Decreasing Without Well-Ordering

### 13.1. Decreasing in Integers Without a Lower Bound

~~~text
x = 0
while True:
    x = x - 1
~~~

The sequence \(0,-1,-2,\ldots\) strictly decreases yet has no stopping point. We **cannot** use \(V=x\) as a ranking function into non-negative integers because \(x\) soon becomes negative.

### 13.2. Decreasing in Positive Rationals

~~~text
x = 1
while x > 0:
    x = x / 2
~~~

In exact rationals, \(x>0\) stays true forever and strictly decreases. Positive rationals do not prevent infinite descending chains. One must find a **different** quantity, or accept that the loop under this specification does not halt.

### 13.3. Using Integer Division to Create Progress

~~~python
def number_of_halvings(n: int) -> int:
    if n <= 0:
        raise ValueError("n must be a positive integer")

    steps = 0
    while n > 0:
        n //= 2
        steps += 1
    return steps


assert number_of_halvings(1) == 1
assert number_of_halvings(8) == 4
~~~

For positive integer \(n\), we have:

\[
0\le\lfloor n/2\rfloor<n.
\]

Thus \(V=n\) is a valid decreasing quantity and the loop halts. Specifically, for \(n\ge1\), iteration count equals \(\lfloor\log_2 n\rfloor+1\), giving \(O(\log n)\) time under constant-cost integer division and assignment.

Contrasting these two cases highlights the difference between **working with exact reals** and **working with integers under floor division**.

### 13.4. Overflow and Wraparound Counters

In a system with an **8-bit** unsigned integer type, a counter can hold values in \(0,\ldots,255\). Adding 1 to 255 under **modulo-256 wraparound** semantics wraps the value back to 0.

A loop like:

~~~text
uint8 i = 0
while i <= 255:
    i = i + 1
~~~

can run forever under wraparound semantics: condition `i <= 255` stays true forever. Reasoning “`i` increments each iteration so it will exceed 255” fails because it assumed **mathematical integers** instead of **finite wraparound machine types**.

This is a hypothetical example of unsigned integer semantics. Different programming languages have different overflow rules and numeric types; proofs must adhere closely to actual language semantics.

### 13.5. Floating-Point Values Can Stagnate Due to Rounding

With finite floating-point numbers, there exist sufficiently large \(x\) and small increment \(\delta\) such that the stored value of `x + delta` **equals `x` exactly** due to rounding. A loop relying on such small progress can get stuck.

One must not use monotonicity of operations **over ideal reals** to conclude that a machine floating-point update **always moves the value in the expected direction**. If an algorithm depends on precision thresholds, inspect data types, comparisons, and rounding cases.

## 14. Multi-Step Decrease: Distinguishing from Per-Iteration Decrease

Sometimes no single integer quantity decreases at **every tiny step** of a program, yet one can prove:

- A **multi-component quantity** decreases lexicographically.
- A **weighted sum** decreases even though some variables increase.
- A finite sequence of internal steps definitely leads to a **strict decrease**.

For instance, a task processor has phases `FETCH`, `VALIDATE`, `COMMIT`. On individual transitions, remaining tasks might not decrease yet, but each task can be given a phase-dependent **work weight**:

| Phase | Remaining weight of one task |
| --- | ---: |
| Not yet fetched | 3 |
| Fetched, awaiting validation | 2 |
| Validated, awaiting commit | 1 |
| Completed | 0 |

If every valid phase transition reduces weight by 1, the total weight of a finite task set is a ranking function. Yet if rules allow `COMMIT` to transition back to `FETCH` forever, weight can increase, and the old proof fails.

### 14.1. Never Use “Eventually Decreases” as an Empty Promise

Saying “after some iterations, `n` will decrease eventually” is insufficient without knowing:

- **Why** must the decrease definitely happen?
- Is there a bound on waiting steps?
- Could a sub-loop or execution schedule prevent the decrease from occurring?
- Are **fairness** assumptions for the scheduler or event source stated explicitly?

If decreasing depends on another process “surely” running, one must model **liveness** and coordination assumptions. One cannot turn an operational hope into a mathematical proof merely by calling it progress.

## 15. Randomness, Networks, and Different Termination Guarantees

Not every algorithm guarantees halting within a fixed iteration count. There are different levels of conclusions:

| Conclusion level | Meaning |
| --- | --- |
| **Definitely halts for all inputs and valid choices** | No infinite execution path exists within assumptions. |
| **Terminates with probability 1** (*almost-sure termination*) | Probability of non-termination is 0, though individual infinite choice sequences may exist. |
| **Finite expected halting time** | Expected step count is finite under stated distribution; a stronger quantitative result than mere “probability-1 halting” in suitable models. |
| **Halts if environment responds** | Conditional conclusion depending on network, OS, resources, or execution schedule. |

### 15.1. Example: Flipping a Coin Until Heads Appears

~~~text
repeat:
    toss = flip an independent fair coin
until toss == HEADS
~~~

The number of flips can be 1, 2, 3, ... with **no fixed upper bound** covering all outcome sequences. An infinite sequence of all tails is a **non-terminating** execution path, even though its probability is 0 assuming independent fair tosses.

With heads probability \(p=\frac12\) on each independent flip:

\[
\Pr(N>k)=(1-p)^k=2^{-k}.
\]

Since this limit goes to 0, halting probability is 1; expected number of flips:

\[
\mathbb E[N]=\frac1p=2.
\]

One cannot apply a non-negative integer quantity **guaranteed to decrease after every flip** under this model, because getting tails repeatedly returns control state to itself. **Probabilistic analysis** is needed instead of pretending to have a deterministic termination proof.

### 15.2. Network Retry Loops

~~~text
while no successful response yet:
    send request
    wait for response
~~~

If the network or server **can always fail**, the loop has no halting guarantee. Design choices such as maximum retry count, per-wait timeout, and deadline cancellation can create a **finite bound** for retries — assuming timeout operations themselves terminate per contract.

Example:

~~~text
for attempt in 1..MAX_ATTEMPTS:
    result = request_with_finite_timeout()
    if result == SUCCESS:
        return SUCCESS
return FAILURE
~~~

A decreasing quantity can be \(V=MAX\_ATTEMPTS-attempt+1\) over remaining attempts. Yet proving termination of the whole operation must also check whether `request_with_finite_timeout()` truly has a time bound and can be interrupted as designed.

### 15.3. Termination Does Not Equal Availability

An operation can terminate with `FAILURE` after three attempts, having a halting guarantee yet **no success guarantee**. Conversely, a continuously running service lacks an overall termination condition, yet can still guarantee each individual request finishes within finite time under appropriate conditions.

In real systems, **termination**, **liveness**, **safety**, **availability**, and **latency** are related requirements that must be kept distinct.

## 16. How to Find a Decreasing Quantity When Reading a New Loop

An analysis workflow applicable across many algorithms:

**Step 1 — State preconditions clearly.** Are variable domains non-negative integers, finite arrays, finite graphs, or an infinite event stream? Can data change concurrently?

**Step 2 — List all paths through the loop body.** Do not omit `else`, `continue`, error handling, or sub-calls.

**Step 3 — Find a notion of “remaining work”.** E.g., unvisited elements, search interval length, unprocessed vertices, subproblem depth, unfinished tasks.

**Step 4 — Turn intuition into an expression.** For instance:

\[
V=n-i,\qquad V=hi-lo,\qquad
V=2\,pending+ready.
\]

If one quantity does not decrease on all branches, try a **weighted sum**, a **lexicographic tuple**, or a phase-based state measure.

**Step 5 — Prove lower bound and discreteness.** Whenever the loop condition holds, \(V\) must belong to \(\mathbb Z_{\ge0}\) or a set with an order having no infinite descending chains. Do not overlook data types, rounding, or overflow.

**Step 6 — Prove strict decrease.** Write out each continuing branch separately:

\[
V_{\text{after}}<V_{\text{before}}.
\]

If any branch leaves it unchanged or increases it, fix the algorithm or pick another quantity; never ignore that branch.

**Step 7 — Check whether the loop body definitely completes.** Sub-loops, recursion, I/O operations, locks, event waits, and asynchronous handling all need progress guarantees/assumptions.

**Step 8 — Conclude and separate correctness of output.** Once infinite looping is ruled out, use invariants and postconditions to establish whether the return value is right.

**Step 9 — If needed, derive a step-count bound.** A quantity decreasing by 1 per iteration can give a linear bound in the initial value; one decreasing by a fixed ratio can give a logarithmic bound. Remember to account for per-iteration cost.

### 16.1. Frequently Useful Variant Candidates

| Algorithm pattern | Suggested quantity | What to check |
| --- | --- | --- |
| Left-to-right array traversal | \(n-i\) | `i` increases on every continuing branch. |
| Two-ended inward traversal | \(right-left+1\) | Each iteration moves at least one endpoint inward. |
| Binary search | \(hi-lo\) | Half-open or closed interval updates consistently. |
| Euclid's algorithm | \(b\) in `while b>0` | Remainder is smaller than positive divisor. |
| Merging two lists | \((n-i)+(m-j)\) | Each iteration consumes at least one element. |
| Nested loops | \((n-i,m-j)\) lexicographically | Right priority order and component bounds. |
| Multi-stage workflow | Weighted total work | Every state transition decreases total. |
| Finite graph traversal | Unprocessed unique vertices | Vertices are not re-enqueued infinitely many times. |
| Recursion on trees | Node count / subtree height | Each recursive call is a strictly smaller finite structure. |

Formulas are **hints**, not automatic proofs. A valid quantity depends on **how the code actually mutates state**.

## 17. When Termination Is Hard or Unprovable with a Simple Quantity

Some terminating programs lack an obvious single-integer ranking function. For example:

- Loops moving across multiple phases where some phases only reshape data structures.
- Mutual recursion among multiple functions.
- Programs with nondeterministic branches or scheduler dependencies.
- Algorithms using dynamic memory, distributed state, or graph mutations.

In such cases one may need:

1. **Strengthened invariants** to constrain state domains.
2. **Lexicographic, multi-component quantities, or structural orderings**.
3. **Splitting the program into phases**, proving each phase finite.
4. **State-transition graph reasoning**, ruling out reachable perpetual cycles in finite domains.
5. **Static analysis or formal verification tools** to synthesize and check ranking functions when appropriate.

Failing to find a proof **does not automatically prove the loop does not halt**. The algorithm might still halt while our proof is simply not strong enough. Conversely, finding no bugs in test runs does not establish termination for all inputs.

### 17.1. When State Is Truly Finite

Suppose a loop is **deterministic**, has **finitely many reachable states**, and has no infinite waiting operations. If during a run it repeats the **exact same state** while the loop condition remains true, from that point on it will repeat the same cycle and fail to halt.

For finite-state systems, one can look for **repeating cycles** to refute termination, or prove the transition graph of looping states has **no reachable cycles** to guarantee halting. Yet with expandable inputs and memory, state counts are no longer finitely fixed, so arguments must be generalized.

### 17.2. No Single General Check Decides All Termination

In general computation models, the **Halting Problem** states that no general algorithm always correctly decides whether an arbitrary program on an arbitrary input halts.

This does not stop us from proving termination for **many concrete classes of programs** using variants, induction, state analysis, or specialized tools. It simply reminds us not to expect one universal tool to resolve termination perfectly for every program.

## 18. Testing Supports Rather Than Replaces Proofs

Testing can quickly uncover non-progressing loops:

- Empty, one-element, two-element inputs.
- Search interval narrowed to a single position.
- Duplicate values and equality comparison branches.
- Negative inputs, 0, large values near type limits.
- Two branches updating variables differently.
- Graphs with cycles or parallel edges.
- Network errors, timeouts, retries, and cancellations.

### 18.1. Tracing Decreasing Quantities at Runtime

For binary search, one can add **assert** to check a proof obligation during test runs:

~~~python
def lower_bound_with_progress_check(a, target):
    lo, hi = 0, len(a)

    while lo < hi:
        before = hi - lo
        mid = lo + (hi - lo) // 2

        if a[mid] < target:
            lo = mid + 1
        else:
            hi = mid

        after = hi - lo
        assert 0 <= after < before

    return lo
~~~

If a programmer accidentally drops `+1` in one branch, the `assert` can catch non-progress right when hit, instead of letting the program loop forever. However:

- Assertions can be **disabled in some runtime modes**; do not substitute them for critical business rules.
- They check only executions that occurred, **not replacing proofs for all valid states**.
- They do not prove that all I/O calls, sub-loops, or the whole system definitely complete.

### 18.2. Timeouts Are Not Mathematical Proofs Either

Execution time limits prevent system hangs, yet a program stopped by a timeout **does not mean the algorithm properly halted on its own**. When deadlines are exceeded, distinguish “timed out”, “canceled”, and “succeeded” so output contracts are not violated.

### 18.3. Should Performance Also Be Measured?

Yes. Progress arguments sometimes bound iteration counts, yet per-iteration cost can still be large:

~~~text
V decreases by 1 after each iteration.
Each iteration rescans an n-element array.
Initial V equals n.
=> Total cost can be O(n^2), not O(n).
~~~

For practical evaluation, measure memory, time, I/O, and worst cases under appropriate assumptions. **Termination** is necessary for a query-solving algorithm, yet not sufficient to achieve performance goals.

## 19. Exercises with Guided Solutions

### Exercise 1 — Simple Decreasing Quantity

**Prompt:** For non-negative integer \(n\), consider:

~~~python
i = 0
while i < n:
    i += 2
~~~

Choose a decreasing quantity and prove termination.

**Solution hint:** choose \(V=\max(0,n-i)\) at the start of each iteration. When `i<n`, \(n-i\) is a positive integer; `i` increments by 2 so `max(0,n-i)` strictly decreases (possibly to 0). The loop halts. One can also use \(V=\lceil(n-i)/2\rceil\) while the condition holds to obtain a sharper step bound.

### Exercise 2 — Finding a `mid` Bug

**Prompt:** With half-open interval \([lo,hi)\), one branch assigns `lo=mid` instead of `lo=mid+1`. Give an example where the loop makes no progress.

**Solution hint:** pick \(lo=0,hi=1\), `mid=0`. If this branch executes, `lo` stays unchanged and `hi` stays unchanged, so \(hi-lo=1\) remains constant. If the comparison condition stays the same, the loop can repeat infinitely.

### Exercise 3 — Choosing a Quantity for Two Pointers

**Prompt:** Two indices \(i,j\) start at 0; each iteration increments **exactly one of the two**, never exceeding \(n\) and \(m\). Loop condition is \(i<n\lor j<m\). Find a decreasing quantity.

**Solution hint:** \(V=(n-i)+(m-j)\). Both components are non-negative and the sum is an integer; each iteration consumes one unit of work so \(V\) decreases by 1. If a branch could increment an index already at its limit or change nothing, check the update rules again.

### Exercise 4 — Lexicographic Pair

**Prompt:** In `coordinate_pairs(n,m)`, why is `m-j` not a valid decreasing quantity for the entire loop `while i<n`? Which pair is suitable?

**Solution hint:** when finishing a row, `j` resets to 0, so `m-j` increases. The pair \((n-i,m-j)\) decreases under **lexicographic order**: advancing within a row decreases the second component; switching rows decreases the first component. For finite non-negative \(n,m\), the loop halts.

### Exercise 5 — Decreasing on Real Numbers

**Prompt:** Someone proves `while x>0: x=x/2` halts because \(x\) is positive and decreases. Where is the mistake?

**Solution hint:** positive reals/rationals **permit infinite descending chains**. With \(x=1\) and exact arithmetic, \(1,1/2,1/4,\ldots\) are all positive. One cannot deduce termination from strict decrease in a set lacking well-ordering in the decreasing direction.

### Exercise 6 — Euclid

**Prompt:** With non-negative integers `a,b` not both 0, Euclid's algorithm uses `while b>0: a,b=b,a%b`. Which quantity decreases? Does `a` need to decrease?

**Solution hint:** choose \(V=b\). When \(b>0\), \(0\le a\bmod b<b\); thus new `b` is smaller than old `b`. `a` need not decrease. Result correctness still relies on the invariant \(\gcd(a,b)=\gcd(b,a\bmod b)\).

### Exercise 7 — BFS Queue

**Prompt:** Why is queue length unsuitable as a decreasing quantity in BFS? Give another progress argument.

**Solution hint:** one vertex can generate multiple neighbors, so the queue can grow. If a graph has \(N\) vertices and each vertex is **marked right when enqueued**, each vertex is dequeued for processing at most once. Choose \(V=N-p\), where \(p\) is the count of processed vertices; \(V\) decreases by 1 each iteration, proving halting.

### Exercise 8 — Two Work Phases

**Prompt:** There are `pending` unprepared jobs and `ready` prepared jobs; each step either turns one `pending` into one `ready`, or finishes one `ready`. No new jobs are added externally. Find a ranking function.

**Solution hint:** \(V=2\,pending+ready\) decreases by 1 in both branches. Sum `pending+ready` is insufficient because it stays unchanged when transitioning job state.

### Exercise 9 — Conditional Termination

**Prompt:** Does a loop retrying a network request until success definitely halt if the server might never respond?

**Solution hint:** no. To guarantee halting in the model, add a max retry limit, finite per-wait timeout, cancellation mechanism, or an explicit environmental assumption that a response eventually arrives. Guaranteeing **halting via failure** differs from guaranteeing **success**.

### Exercise 10 — Termination and Right Output

**Prompt:** A search program strictly shrinks interval \([lo,hi)\) after every iteration yet always returns 0 at the end. Can we conclude it is totally correct?

**Solution hint:** no. Quantity \(hi-lo\) proves **termination**, yet returning 0 fails the postcondition across all inputs. To get **total correctness**, one must add invariant proofs connecting the halting state to the returned value.

## 20. End-of-Lesson Review Framework

~~~text
[ ] I know exactly which loop must terminate, on which domain.
[ ] I have stated preconditions and data-type semantics.
[ ] I identify state before/after a single iteration.
[ ] I have a quantity V(s) representing remaining work.
[ ] While looping, V stays in a set with no infinite descending chains.
[ ] I proved V_new < V_old on EVERY continuing branch.
[ ] I examined break, continue, errors, and sub-loops.
[ ] I do not assume network/lock waits always complete.
[ ] If variables can reset, I use a suitable composite quantity.
[ ] I accounted for overflow, underflow, and numeric precision.
[ ] I separated termination proofs from result-correctness proofs.
[ ] Where needed, I derived iteration bounds and per-iteration cost.
~~~

**Core takeaway:** To argue a loop will halt, saying “some variable decreases” is not enough. One must exhibit **a meaningful quantity, bounded within a domain free of infinite descending chains, that strictly decreases on every continuing branch**, while ensuring operations inside an iteration also complete under stated assumptions.

This technique connects **logic and induction** to **invariants, searching, data traversal, and complexity analysis**. In real programs, one must also place the reasoning inside **numeric type semantics, memory limits, OS scheduling, networks, and data transactions**. When both **termination** and **result correctness** are proven, we have solid ground to state an algorithm achieves **total correctness** within its specification.
