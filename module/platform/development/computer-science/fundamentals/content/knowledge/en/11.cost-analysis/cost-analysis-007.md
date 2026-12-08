# Analyzing Recursion with Simple Recurrence Relations

A function calls itself to handle a smaller problem. Looking at the source code, we often recognize the stopping condition and the number of recursive calls, yet cannot immediately conclude "how many steps it runs". For example, **binary search** calls only one half of the array and typically takes logarithmic time; **merge sort** calls two halves of the array and takes `n log n` time; while a direct recursive Fibonacci function calls two subproblems nearly equal to the input size and can take exponential time.

A **recurrence relation** describes the cost of a problem of size `n` in terms of the costs of smaller subproblems. Knowing how to **formulate** and **solve or bound** recurrence relations accurately is a central skill in algorithm analysis.

This lesson belongs to the **Cost Analysis** chapter in **COMPUTER_SCIENCE_FUNDAMENTALS**. The module's goal is to build computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; while connecting concepts to programs running on operating systems, networks, databases, and practical problems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the proper **input size** and cost model before analyzing a recursive function.
2. Separate **subcall costs** from **work outside subcalls**, then formulate the recurrence `T(n)` and base case.
3. Solve simple forms using **expansion**, **arithmetic series**, **geometric series**, and **recursion trees**.
4. Analyze the forms `T(n)=T(n-1)+Θ(1)`, `T(n)=T(n-1)+Θ(n)`, `T(n)=T(n/2)+Θ(1)`, `T(n)=T(n/2)+Θ(n)`, and `T(n)=2T(n/2)+Θ(n)`.
5. Recognize differences between **call count**, **call depth**, **time**, and **auxiliary space**.
6. Know when the **Master theorem** rules apply, and when other reasoning must be used.
7. Detect costs hidden by **slicing, copying, concatenation, large-number operations**, and data assumptions.

## 2. Before Writing a Recurrence: What Do `n` and `T(n)` Mean?

Let `n` be the **problem size**. Depending on the algorithm, n can be:

- Number of elements in an array to search or sort.
- Number of nodes in a tree to traverse.
- Vertices/edges of a graph, if the problem has multiple parameters.
- The integer value n in an integer algorithm; when measuring **input bit length**, a different parameter is needed.

Let `T(n)` be the **execution time in the chosen cost model** on input size n. Many analyses use basic operation counts rather than measuring milliseconds. For example, in the **unit-cost model**, a comparison or addition on bounded-size integers is counted as `Θ(1)`.

For recurrences, clarify whether `T(n)` represents **worst-case**, **best-case**, or **expected** time. If algorithm branches depend on data, a recurrence expression for the worst case may differ from one for a specific input.

### 2.1. Reviewing Big-O, Big-Theta, and Big-Omega

| Notation | Interpretation in asymptotic analysis |
| --- | --- |
| `T(n)=O(f(n))` | `f` is an **asymptotic upper bound** for T. |
| `T(n)=Ω(f(n))` | `f` is an **asymptotic lower bound** for T. |
| `T(n)=Θ(f(n))` | T has the **same growth order** as f, both above and below. |

For example, `3n²+5n+7=Θ(n²)`. Constant coefficients and lower-order terms do not determine the asymptotic order.

**Note:** from `T(n)=T(n-1)+O(n)`, we usually deduce only an upper bound `O(n²)`, lacking sufficient information for `Θ(n²)`. For a tight conclusion, a matching lower bound is needed, such as work at each level being `Θ(n)`.

### 2.2. Do Not Equate Complexity with Wall-Clock Time

Two programs both `Θ(n log n)` can run differently due to constants, caches, memory allocation, comparison methods, compilers, and execution hardware. Recurrence analysis describes **how cost trends upward as n grows**, within a stated model.

Conversely, a single operation on very large Python integers does not always take constant time in **bit count**. Thus, when analyzing factorial or Fibonacci functions, clarify whether you are **counting calls/additions** or accounting fully for arbitrary-precision arithmetic cost.

## 3. General Structure of a Recurrence Equation

A recursive algorithm can be described as:

```text
T(n) = (cost of recursive calls)
     + (work performed outside recursive calls)

T(n) = a*T(n/b) + f(n)       (equal-split form, if applicable)
```

In the latter expression, `a` is the **number of subcalls**, each subproblem has size roughly `n/b`, and `f(n)` is the total processing cost in the current call excluding subcalls.

Not every algorithm can be written in this exact form. Some decrease n by 1, have two branches of sizes `n-1` and `n-2`, have data-dependent uneven splits, or do not spawn all `a` calls in every case.

### 3.1. Four Questions When Reading Code

1. **What is the base case?** At `n=0`, `n=1`, or a small threshold, how much work does the function do?
2. **How many subcalls are made?** Count only calls **actually executed**, not expressions that merely look recursive.
3. **What is the size of each subcall?** `n-1`, `⌊n/2⌋`, `⌈n/2⌉`, or variable?
4. **What else happens outside subcalls?** Loops, comparisons, partitioning, slicing, copying, merging results, creating intermediate data?

### 3.2. Warm-Up Example

```python
def count_steps(n: int) -> int:
    if n <= 0:
        return 0
    return 1 + count_steps(n - 1)
```

If counting calls or `1+...` additions in the unit-cost model:

```text
T(0) = Θ(1)
T(n) = T(n-1) + Θ(1), n >= 1
```

The value returned by the function is n; yet **output value** and **runtime** are two distinct things. Here both happen to grow linearly in n purely as a coincidence of growth shape.

## 4. Form 1 — Decrease by One: `T(n)=T(n-1)+Θ(1)`

This is common in linear recursion: each subcall decreases size by exact 1 and performs constant extra work.

For ease of calculation, suppose `T(n)=T(n-1)+c`, with `c>0`, `T(0)=d`:

```text
T(n) = T(n-1) + c
     = T(n-2) + 2c
     = T(n-3) + 3c
     = ...
     = T(0) + nc
     = d + nc
```

Hence:

**`T(n)=Θ(n)`.**

### 4.1. Illustration with a Summation Function

```python
def sum_to_n(n: int) -> int:
    if n == 0:
        return 0
    return n + sum_to_n(n - 1)


assert sum_to_n(0) == 0
assert sum_to_n(5) == 15
```

With the precondition that `n` is a nonnegative integer, the function generates the call chain `n,n-1,...,0`. Each level performs one addition and a few control operations. In the unit-cost arithmetic model:

```text
T(n) = T(n-1) + Θ(1)
     = Θ(n).
```

If only the **sum value** is wanted without intentionally using recursion, the formula `n(n+1)/2` offers another way using a fixed number of arithmetic operations; though multiplication/division costs on very large integers must be analyzed by bit length.

### 4.2. Stack Memory

While `sum_to_n(n)` awaits the result of `sum_to_n(n-1)`, its call frame cannot yet be released. Roughly `n+1` call frames exist simultaneously along the deepest path.

**Stack memory: `Θ(n)` call frames**, even though work per level is only `Θ(1)`. This is an important example showing time and space **are not the same quantity**.

## 5. Form 2 — Decrease by One, Linear Work per Level

Consider the recurrence:

```text
T(0) = Θ(1)
T(n) = T(n-1) + Θ(n)
```

Expanding:

```text
T(n) = Θ(n) + Θ(n-1) + ... + Θ(1) + Θ(1)
     = Θ(1 + 2 + ... + n)
     = Θ(n(n+1)/2)
     = Θ(n²).
```

**Conclusion: `T(n)=Θ(n²)`.**

### 5.1. Code with One Subcall That Is Still Quadratic

```python
def print_prefixes(items: list[int]) -> None:
    def visit(k: int) -> None:
        if k == 0:
            return
        for i in range(k):
            print(items[i])
        visit(k - 1)

    visit(len(items))
```

At level `k`, the loop prints k times. If we temporarily **count elements processed**, excluding variable I/O cost:

```text
Operations = n + (n-1) + ... + 1
           = n(n+1)/2
           = Θ(n²).
```

In actual runtime, `print` may be bottlenecked by the output device and buffers; that does not change the fact that there are `Θ(n²)` print calls in the code.

### 5.2. Common Generalization

If:

```text
T(n) = T(n-1) + Θ(n^k), with fixed k >= 0
```

then:

```text
T(n) = Θ(1^k + 2^k + ... + n^k)
     = Θ(n^(k+1)).
```

This comes from **sums of powers**, valid for fixed nonnegative k. At the foundational level, the most important cases are k=0 (linear) and k=1 (quadratic).

## 6. Form 3 — Proportional Shrinkage: `T(n)=T(⌊n/2⌋)+Θ(1)`

If each step calls only **one** subproblem of roughly half the size and does constant work, recursion depth is logarithmic.

Temporarily assume `n=2^k` for clean expansion:

```text
T(n) = T(n/2) + c
     = T(n/4) + 2c
     = T(n/8) + 3c
     = ...
     = T(1) + c*log₂(n)
     = Θ(log n).
```

When n is not a power of 2, the number of levels differs only by a constant due to rounding; the **`Θ(log n)` conclusion for n≥2** is unchanged. Often `Θ(log(n+1))` is written so the formula makes sense at n=0 as well.

### 6.1. Index-Based Binary Search

```python
from collections.abc import Sequence


def binary_search(a: Sequence[int], target: int) -> int | None:
    """Precondition: a is sorted in non-decreasing order."""
    def search(lo: int, hi: int) -> int | None:
        if lo >= hi:
            return None

        mid = lo + (hi - lo) // 2
        if a[mid] == target:
            return mid
        if a[mid] < target:
            return search(mid + 1, hi)
        return search(lo, mid)

    return search(0, len(a))


assert binary_search([], 10) is None
assert binary_search([1, 3, 5, 7, 9], 7) == 3
assert binary_search([1, 3, 5, 7, 9], 8) is None
```

At each level, only **one** of the two halves can continue; there is a fixed number of comparisons and index calculations. Hence, worst case:

```text
T(n) ≤ T(⌈n/2⌉) + O(1), for n >= 2
T(0), T(1) = O(1)
```

Upper bound is `O(log(n+1))`. For inputs causing the algorithm to keep missing `target` until the interval becomes empty, level count is also logarithmic, so **worst-case time is `Θ(log(n+1))`**.

**Best-case** time is `Θ(1)` when the middle element matches `target` on the very first comparison. Do not say every run of binary search takes `Θ(log n)`.

### 6.2. Memory of the Recursive Version

Recursion depth is `O(log(n+1))`, so stack space is also `O(log(n+1))` call frames. Converting to a `while` loop updating only `lo,hi` achieves **`O(1)` auxiliary space** in the same model.

## 7. Form 4 — One Half-Size Call, Yet Linear Work per Level

Consider:

```text
T(n) = T(n/2) + Θ(n), n is a power of 2.
```

Expanding:

```text
T(n) = cn + T(n/2)
     = cn + c(n/2) + T(n/4)
     = cn + c(n/2) + c(n/4) + ...
     = cn(1 + 1/2 + 1/4 + ...)
     = Θ(n).
```

The geometric series `1+1/2+1/4+...` is bounded above by 2. The top level already costs `Θ(n)`, while the sum across all levels never exceeds a constant multiple of n. Conclusion: **`T(n)=Θ(n)`**.

### 7.1. Example: Scan Everything, Then Recurse on Half

```python
def scan_then_halve(items: list[int]) -> int:
    if not items:
        return 0

    total = sum(items)              # Θ(n) addition operations.
    return total + scan_then_halve(items[:len(items) // 2])
```

With numbers having constant-cost addition, each level sums the entire current array, creates a new slice, and recurses on one half. Total time is `Θ(n)` because the sequence of sizes n, n/2, n/4, ... sums to `Θ(n)`.

Note that this function does **not** sum the array once: it sums nested prefixes. For example, `[1,2,3,4]` yields `10 + 3 + 1 = 14`. We are illustrating **time recurrence**, not claiming any other return formula.

### 7.2. When Copying Cost Is Hidden

Creating `items[:k]` in Python takes time and memory proportional to the slice's element count; it is not an `O(1)` operation. In this example, per-level copying cost has the same order as array length, so it **does not change the linear conclusion**.

In other algorithms, however, copying can alter the **growth order itself**; see section 14 for an example.

## 8. Form 5 — Splitting into Two Halves with Linear Merge

The classic **merge sort** recurrence:

```text
T(1) = Θ(1)
T(n) = 2T(n/2) + Θ(n)
```

Two subcalls solve the two halves; the **merge** step inspects and copies n elements in total, so work outside recursion is `Θ(n)`.

### 8.1. Recursion Tree Analysis

If `n=2^k`:

| Level | Number of calls | Size per call | Total work outside recursion |
| --- | --- | --- | --- |
| 0 | 1 | n | `Θ(n)` |
| 1 | 2 | n/2 | `2 × Θ(n/2) = Θ(n)` |
| 2 | 4 | n/4 | `4 × Θ(n/4) = Θ(n)` |
| j | `2^j` | `n/2^j` | `Θ(n)` |
| `log₂n` | n | 1 | `Θ(n)` |

There are `Θ(log n)` levels and each level costs `Θ(n)`. Therefore:

**`T(n)=Θ(n log n)`.**

### 8.2. Cost Tree Diagram

```mermaid
flowchart TD
    R["n — work Θ(n)"] --> L["n/2 — Θ(n/2)"]
    R --> P["n/2 — Θ(n/2)"]
    L --> L1["n/4 — Θ(n/4)"]
    L --> L2["n/4 — Θ(n/4)"]
    P --> P1["n/4 — Θ(n/4)"]
    P --> P2["n/4 — Θ(n/4)"]
```

The diagram shows only the first few levels. Total cost of nodes at the same depth remains `Θ(n)`, even as node count doubles and node size halves.

### 8.3. Illustrative Merge Sort Implementation

```python
def merge_sorted(left: list[int], right: list[int]) -> list[int]:
    i = j = 0
    result: list[int] = []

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


def merge_sort(values: list[int]) -> list[int]:
    if len(values) <= 1:
        return values.copy()

    mid = len(values) // 2
    left = merge_sort(values[:mid])
    right = merge_sort(values[mid:])
    return merge_sorted(left, right)


assert merge_sort([]) == []
assert merge_sort([9]) == [9]
assert merge_sort([5, 1, 3, 1, 7]) == [1, 1, 3, 5, 7]
```

In this implementation, creating two slices costs `Θ(n)` total; merging also costs `Θ(n)`, so non-recursive work remains `Θ(n)`. For odd `n`, subproblem sizes are `⌊n/2⌋` and `⌈n/2⌉`:

```text
T(n) = T(⌊n/2⌋) + T(⌈n/2⌉) + Θ(n)
     = Θ(n log n).
```

**Model limitation:** when elements are very long strings or objects with expensive comparisons, each comparison is not necessarily `Θ(1)`. The formula above is in element count assuming constant comparisons.

## 9. Form 6 — Two Halves, Yet Constant Combine Work

Compare with merge sort:

```text
T(n) = 2T(n/2) + Θ(1)
```

This can be a **divide-and-sum** algorithm combining two subresults via one addition, if **indices** are passed instead of copying arrays.

```python
def divide_and_sum(values: list[int]) -> int:
    def solve(lo: int, hi: int) -> int:
        length = hi - lo
        if length == 0:
            return 0
        if length == 1:
            return values[lo]
        mid = lo + length // 2
        return solve(lo, mid) + solve(mid, hi)

    return solve(0, len(values))


assert divide_and_sum([]) == 0
assert divide_and_sum([4, 7, 2, 1]) == 14
```

Each non-base call creates two subproblems; combining work is one constant arithmetic addition in the unit-cost model. At level `j` there are roughly `2^j` nodes, each costing constant work. Node count grows geometrically:

```text
1 + 2 + 4 + ... + n = Θ(n).
```

Hence **`T(n)=Θ(n)`**. Stack depth is only `O(log n)` when splitting nearly evenly, because the two calls execute **sequentially**, not coexisting along a single stack path.

If each node must **copy a slice** of size proportional to the current segment, the recurrence no longer has `Θ(1)` outside recursion; it can become `2T(n/2)+Θ(n)` and cost rises to `Θ(n log n)`.

## 10. Form 7 — Two Calls Both Decreasing by One

Consider moving `n` disks in the **Tower of Hanoi** with 3 pegs and the rule never to place a larger disk on a smaller disk.

To move n disks:

1. Move the top `n-1` disks to the auxiliary peg.
2. Move the largest disk to the target peg: one step.
3. Move the `n-1` disks from the auxiliary peg to the target peg.

Step count `M(n)` satisfies:

```text
M(0) = 0
M(n) = 2M(n-1) + 1, n >= 1.
```

### 10.1. Expanding the Recurrence

```text
M(n) = 2M(n-1) + 1
     = 2(2M(n-2) + 1) + 1
     = 4M(n-2) + 3
     = 8M(n-3) + 7
     = ...
     = 2^n M(0) + (2^n - 1)
     = 2^n - 1.
```

**`M(n)=Θ(2^n)`.**

For an algorithm performing each disk move without super-constant extra work per node, time is also `Θ(2^n)` in the unit-cost model. For example, `n=20` requires `2²⁰-1=1,048,575` moves.

### 10.2. Contrast with Merge Sort

| Algorithm | Subproblems | Size of each subproblem | Recurrence | Time |
| --- | --- | --- | --- | --- |
| Merge sort | 2 | Roughly n/2 | `2T(n/2)+Θ(n)` | `Θ(n log n)` |
| Tower of Hanoi | 2 | n-1 | `2T(n-1)+Θ(1)` | `Θ(2^n)` |

Just differing between **halving size** and **decreasing by one**, the call tree has vastly different node counts. You cannot simply see "two recursive calls" and conclude both are quadratic or both are exponential.

### 10.3. Stack Depth Remains Linear

Each branch of Hanoi reduces `n` down to `n-1` toward 0, so depth is `Θ(n)`, even though total time is `Θ(2^n)`. This is an example of **very many nodes in the call tree** while **only one root-to-leaf path** resides on the stack at any point in a sequential implementation.

## 11. Direct Recursive Fibonacci: Unequal Branch Sizes

The familiar function:

```python
def fib(n: int) -> int:
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)


assert fib(0) == 0
assert fib(7) == 13
```

For nonnegative integer `n` and unit-cost addition, the time recurrence of the uncached version is:

```text
T(0), T(1) = Θ(1)
T(n) = T(n-1) + T(n-2) + Θ(1), n >= 2.
```

Do not write `2T(n/2)` because the two calls have sizes **n-1** and **n-2**, not n/2.

### 11.1. Why Is It Not Linear?

For example, `fib(5)` calls `fib(4)` and `fib(3)`, while `fib(4)` also calls `fib(3)`. The same subproblem `fib(3)` is recomputed. The call tree expands into very many branches.

An obvious upper bound:

```text
T(n) ≤ 2T(n-1) + O(1)  (with an appropriate bound)
⇒ T(n) = O(2^n).
```

Tighter analysis shows the call count is `Θ(φ^n)`, where:

```text
φ = (1 + √5) / 2 ≈ 1.618.
```

Since `φ>1`, this is **exponential** growth, though slower than `2^n`.

### 11.2. Counting Calls to See the Growth Order

Let `C(n)` be the **number of function calls**, including the initial call:

```text
C(0)=C(1)=1
C(n)=1+C(n-1)+C(n-2), n>=2.
```

Set `D(n)=C(n)+1`:

```text
D(n)=D(n-1)+D(n-2)
D(0)=D(1)=2.
```

Since D follows the Fibonacci recurrence scaled by a factor, `D(n)` and `C(n)` have order `Θ(φ^n)`. In a model where each call does only constant additional work, `T(n)=Θ(φ^n)`.

Note: this result counts **operations/calls**; adding large Fibonacci numbers incurs bit cost growing with n. When computing the bit-complexity of a real implementation, that arithmetic cost must be included in the analysis.

### 11.3. Memoization Changes the Recurrence of Actual Work

If `fib(k)` is stored after its first computation, repeated calls can return from the cache. Then **each value k from 0 to n needs full computation only once**. In the unit-cost model:

- Time after optimization: `Θ(n)`.
- Cache: `Θ(n)` elements.
- Recursion depth: `Θ(n)` frames in the top-down version.

**Do not keep using `T(n)=T(n-1)+T(n-2)+Θ(1)` to recalculate time for the memoized algorithm as if both branches were recomputed every time.** Caching alters the actual work graph.

## 12. Three Methods for Solving Simple Recurrences

### 12.1. Iteration / Expansion

Substitute `T(n-1)` or `T(n/2)` into the formula until reaching the base case.

Example:

```text
T(n) = T(n-1) + n
     = T(n-2) + (n-1) + n
     = T(0) + 1 + 2 + ... + n
     = Θ(n²).
```

**Strength:** easy to inspect each term, suited for `T(n-1)+f(n)` or `T(n/2)+f(n)`. **Limitation:** with multiple branches of different sizes, expansion can quickly become hard to track.

### 12.2. Recursion Tree

Draw each call as a node, attaching **non-recursive work** to the node. Total cost of the tree is the sum of node costs.

Steps:

1. Determine node count and size at each level.
2. Compute **total work at one level**.
3. Determine **depth** and leaf count.
4. Sum all levels, including base-case costs at the leaves.

For example, `2T(n/2)+Θ(n)` has `Θ(n)` work per level and `Θ(log n)` levels, giving `Θ(n log n)`.

**Do not omit leaf cost.** For `2T(n/2)+Θ(1)`, root-level work is small, yet there are `Θ(n)` leaves and the bottom of the tree dictates the `Θ(n)` total.

### 12.3. Guess the Bound and Prove by Induction

Also known as the *substitution method*. Guess `T(n)=O(g(n))` or `Θ(g(n))`, then use the recurrence itself to prove the bound.

Example: `T(n)=T(n-1)+cn` with `T(0)=d`. Guess `T(n)=O(n²)`. Choose a sufficiently large constant A so that:

```text
T(n) ≤ A(n-1)² + cn
     = An² + (c-2A)n + A
     ≤ An²
```

when `n` is large enough and `A` is suitable; small base cases are checked separately. The `Ω(n²)` lower bound comes from summing the positive `cn` terms, concluding `Θ(n²)`.

**Note on upper bounds:** knowing only `T(n)=T(n-1)+O(n)` allows proving `O(n²)`, yet lacks a lower bound for `Θ(n²)`.

## 13. Master Theorem: Lookup Table for Proper Scope

A commonly used form is:

```text
T(n) = a T(n/b) + f(n)

a >= 1, b > 1 are constants
f(n) is the work outside subcalls.
```

Let `d=log_b(a)`. Summary of typical cases:

| Comparing `f(n)` with `n^d` | Result when case conditions hold |
| --- | --- |
| `f(n)=O(n^(d-ε))` for `ε>0` | `T(n)=Θ(n^d)` |
| `f(n)=Θ(n^d)` | `T(n)=Θ(n^d log n)` |
| `f(n)=Ω(n^(d+ε))` for `ε>0`, plus regularity condition | `T(n)=Θ(f(n))` |

The regularity condition in the last case usually takes the form `a f(n/b) ≤ c f(n)` for some constant `c<1` and sufficiently large n. This is the **basic three-case version**; extended variants exist for extra log factors, though they are not needed to solve every introductory problem.

### 13.1. Application Examples

| Recurrence | a, b, and f(n) | Comparison | Result |
| --- | --- | --- | --- |
| `T(n)=T(n/2)+Θ(1)` | `a=1,b=2,d=0` | `f(n)=Θ(n^0)` | `Θ(log n)` |
| `T(n)=T(n/2)+Θ(n)` | `a=1,b=2,d=0` | `f(n)=Θ(n)` polynomially larger | `Θ(n)` |
| `T(n)=2T(n/2)+Θ(1)` | `a=2,b=2,d=1` | `f(n)=Θ(1)` polynomially smaller | `Θ(n)` |
| `T(n)=2T(n/2)+Θ(n)` | `a=2,b=2,d=1` | `f(n)=Θ(n)` matches threshold | `Θ(n log n)` |
| `T(n)=4T(n/2)+Θ(n)` | `a=4,b=2,d=2` | `f(n)=Θ(n)` polynomially smaller | `Θ(n²)` |

### 13.2. When **Not** to Apply the Master Theorem Directly

| Recurrence | Issue |
| --- | --- |
| `T(n)=T(n-1)+Θ(1)` | Subproblem size is `n-1`, not `n/b` with fixed b > 1. |
| `T(n)=2T(n-1)+Θ(1)` | Also decreases by 1, not proportional splitting. |
| `T(n)=T(n-1)+T(n-2)+Θ(1)` | Two different subproblem sizes, not basic Master form. |
| `T(n)=T(n/2)+T(n/3)+Θ(n)` | Two different ratios, no single b in the basic formula. |
| `T(n)=T(n/2)+n/log n` | Near a boundary case; the three simple lines above do not apply verbatim. |

In those cases, **expand, use a recursion tree, prove bounds**, or seek a more suitable theorem. Recognizing **applicability conditions** matters more than memorizing results.

## 14. Hidden Costs in Source Code Can Change the Recurrence

One of the most common mistakes is seeing a recursive call on half an array and hastily writing `T(n)=T(n/2)+Θ(1)`. Yet **creating a new half-array** can take linear work.

### 14.1. Comparing Two Ways of Writing Binary Search

**Index-based version**:

```python
def search_by_indices(a: list[int], target: int) -> bool:
    def rec(lo: int, hi: int) -> bool:
        if lo >= hi:
            return False
        mid = (lo + hi) // 2
        if a[mid] == target:
            return True
        if a[mid] < target:
            return rec(mid + 1, hi)
        return rec(lo, mid)

    return rec(0, len(a))
```

In the `O(1)` element-access model:

```text
T(n)=T(n/2)+Θ(1)=Θ(log n), for sufficiently large n.
```

**Slicing version**:

```python
def search_by_slicing(a: list[int], target: int) -> bool:
    if not a:
        return False
    mid = len(a) // 2
    if a[mid] == target:
        return True
    if a[mid] < target:
        return search_by_slicing(a[mid + 1:], target)
    return search_by_slicing(a[:mid], target)
```

In Python, creating `a[:mid]` or `a[mid+1:]` **copies** element references of the slice. When a query forces the algorithm down to the base case, each call costs `Θ(n)` when the branch takes a slice proportional to n.

```text
T(n)=T(n/2)+Θ(n)=Θ(n)
```

Hence, **the same algorithm idea with different data management can shift from `Θ(log n)` to `Θ(n)`** on runs traversing all levels. Search correctness still rests on the precondition **sorted array**.

### 14.2. String and List Concatenation

With immutable strings, concatenation expressions:

```python
def build_text(n: int) -> str:
    if n == 0:
        return ""
    return build_text(n - 1) + "x"
```

The result has length n, yet concatenation may require creating a new string as long as the result at each level. In a model where concatenation copies `Θ(k)` characters when producing length k, total time is:

```text
1 + 2 + ... + n = Θ(n²).
```

Do not infer `Θ(n)` time just because there are exact n calls. A more efficient way to build it is collecting characters into a list and then `"".join(parts)`, if the problem allows.

### 14.3. Cost of Large Integer Addition

In `fib(n)`, Fibonacci values grow exponentially in n, so the bit count of `F(n)` is `Θ(n)`. Adding two n-bit numbers in the bit model costs `Θ(n)`, not `Θ(1)`.

Thus, when someone writes "recursive Fibonacci takes `Θ(φ^n)` time", understand this as **counting calls or unit-cost arithmetic operations**. When including full bit cost, operand lengths at nodes must be summed; do not silently swap the two models.

## 15. Space Analysis for Recursive Algorithms

To analyze **auxiliary space**, examine:

1. Maximum depth of an **active call chain**.
2. Local memory of each call frame.
3. Temporary arrays, strings, and data structures kept alive during calls.
4. Memory storing the entire **output** if the problem requires computing it.

### 15.1. Comparison Table

| Algorithm / model | Time | Stack depth | Notable auxiliary space |
| --- | --- | --- | --- |
| Count down `n→n-1` | `Θ(n)` | `Θ(n)` | `Θ(n)` frames |
| Index-based binary search | `Θ(log n)` worst case | `Θ(log n)` | `Θ(log n)` frames |
| Iterative binary search | `Θ(log n)` worst case | No recursion | `Θ(1)` |
| Nearly balanced merge sort | `Θ(n log n)` | `Θ(log n)` | Temporary arrays, typically `Θ(n)` |
| Index-based divide-and-sum | `Θ(n)` | `Θ(log n)` | `Θ(log n)` frames |
| Tower of Hanoi, no history stored | `Θ(2^n)` steps | `Θ(n)` | `Θ(n)` frames |
| Direct recursive Fibonacci | `Θ(φ^n)` calls | `Θ(n)` | `Θ(n)` frames |

Space bounds in the table assume each call frame holds constant data and omit large-integer representations. For merge sort creating temporary arrays, arrays alive during merging must be counted.

### 15.2. Two Subcalls Do Not Mean Doubling Stack Space

In sequential code:

```python
left = solve(first_half)
right = solve(second_half)
return combine(left, right)
```

The two `solve` calls execute **sequentially**. While processing `first_half`, `second_half` has not been called yet; afterward `second_half` runs. Stack depth depends on the **deepest path**, not total nodes in the tree.

However, **the `left` result can still remain in memory** while computing `right`. Account for such temporary data separately if its size is substantial.

### 15.3. Real Resources and Deep Recursion

In Python, deep recursion can raise `RecursionError` before the machine runs out of RAM. A program with elegant mathematical complexity may still fail deployment requirements if depth n is too large.

Common options: convert to a loop, use an explicit stack, alter how the problem is split, or use a language/runtime better suited for that recursion pattern. Do not raise stack limits blindly.

## 16. Distinguishing Algorithm Correctness from Time Analysis

A recurrence equation describes **step count** or **cost**, without automatically proving the algorithm returns the right answer.

To prove a recursive function correct, we typically need:

- **Precondition:** valid input, data satisfies required properties (e.g., sorted array).
- **Base case:** correct output and no further recursion.
- **Inductive hypothesis:** subcalls on smaller sizes return correct results.
- **Combine step:** uses subresults to produce the parent problem's correct result.
- **Termination:** a nonnegative measure decreases with every call.

For instance, `T(n)=T(n/2)+Θ(1)` does not ensure binary search is correct when the array is unsorted. It only describes the step count of code following a specified branching rule.

An algorithm can be correct yet slow, or fast yet wrong. **Correctness** and **performance** are two distinct verification duties.

## 17. Real-World Scenario: Building Reports in a Learning Platform

Suppose we need to aggregate scores across n lessons. There are three design options:

**Approach A — sequential scan:** read each lesson exact once and sum scores.

```text
T(n)=T(n-1)+Θ(1)=Θ(n)
```

**Approach B — halve via indices:** split the list into two segments, sum each segment, add the two results.

```text
T(n)=2T(n/2)+Θ(1)=Θ(n)
```

**Approach C — halve, yet at each level rescan the whole segment to build a temporary report:** besides two subcalls, process `Θ(n)` elements at each node.

```text
T(n)=2T(n/2)+Θ(n)=Θ(n log n)
```

All three algorithms can compute **the exact same sum**, yet costs differ due to how data is handled. Writing "divide and conquer" does not automatically make a program faster.

### 17.1. When Data Lives on a Network or Database

In a real system:

- Each recursive call might issue a network query; **I/O latency** can dwarf additions or comparisons.
- Splitting into many subcalls can multiply query counts and strain the system; **batching** or pushing aggregation to the database may be needed.
- If data mutates between queries, the two halves may come from **two different points in time**; the summed result, though accurate per array, fails to reflect a consistent snapshot.
- When some queries execute in parallel, **completion time** is no longer simply the sum of subcall times: distinguish **total work** from **critical-path length** (*span*).

Thus recurrence analysis is foundational, while networked/DB systems require additional models for I/O, concurrency, load limits, and consistency.

## 18. Common Misconceptions

| Misconception | Why is it wrong? | Fix |
| --- | --- | --- |
| "One recursive call means `T(n)=O(n)`." | One call on `n/2` can give `O(log n)`; work outside the call also matters. | Determine subproblem size and `f(n)`. |
| "Two calls always mean `O(2^n)`." | Two halves like merge sort give `Θ(n log n)`. | Compare `2T(n/2)` with `2T(n-1)`. |
| "Having n stack frames means `O(n)` time." | One branch of depth n can coexist with many others; total nodes can be exponential. | Analyze time and depth separately. |
| "Every single-line Python operation is `O(1)`." | `slice`, `sum`, `join`, string comparison, and allocation have size-dependent costs. | Count actual work at each level. |
| "`T(n)=T(n-1)+O(n)` implies `Θ(n²)`." | Only an upper bound is known. | For `Θ`, a matching lower bound is required. |
| "`T(n)=2T(n/2)+Θ(1)` is `Θ(log n)`." | There are n leaves with base-case costs. | Sum all levels of the tree. |
| "Recursive BFS or DFS has recurrence `2T(n/2)`." | Subproblem count/size depends on graph and visitation policy; also shared edges and `visited`. | Model properly using visited vertices/edges. |
| "Master theorem solves every recurrence." | Only certain forms satisfy its conditions. | Check `aT(n/b)+f(n)` form and assumptions. |
| "Small-data runtimes confirm tight formulas." | Finite experiments do not prove asymptotics. | Use sums, induction, and bound checks. |
| "Time complexity lets us ignore memory." | Deep recursion overflows stack; temporary arrays consume RAM. | Analyze peak memory separately. |
| "`n` is always the passed integer value." | For large numbers, input size may be bit count. | State size metric clearly. |

## 19. Applied Exercises with Guided Answers

### Exercise 1 — One Call Decreasing by 1

**Prompt:** `T(0)=3` and `T(n)=T(n-1)+4` for `n≥1`. Find the exact expression and asymptotic order.

**Answer:** Expanding gives `T(n)=3+4n`, so `T(n)=Θ(n)`.

### Exercise 2 — Arithmetic Series Sum

**Prompt:** `T(0)=1`, `T(n)=T(n-1)+2n`. Compute `T(n)`.

**Answer:**

```text
T(n)=1+2(1+2+...+n)
    =1+n(n+1)
    =Θ(n²).
```

### Exercise 3 — Halving

**Prompt:** `T(1)=1`, `T(n)=T(n/2)+1` where n is a power of 2. Find T(n).

**Answer:** `T(n)=1+log₂n`, hence `Θ(log n)`.

### Exercise 4 — One Half Yet Rescanning

**Prompt:** `T(1)=1`, `T(n)=T(n/2)+n` where n is a power of 2. Find the exact expression.

**Answer:**

```text
T(n)=n+n/2+n/4+...+2+1
    =2n-1
    =Θ(n).
```

For n=1, the formula yields 1 matching the base condition.

### Exercise 5 — Two Halves and Linear Work

**Prompt:** Given `T(1)=1`, `T(n)=2T(n/2)+n`, n=2^k. Find T(n).

**Answer:** There are `log₂n` internal levels, each costing n; leaves contribute n. Hence `T(n)=n log₂n+n=Θ(n log n)`.

### Exercise 6 — Two Halves and Constant Work

**Prompt:** `T(1)=1`, `T(n)=2T(n/2)+1`, n=2^k. Find T(n).

**Answer:** The tree is a full binary tree with n leaves and n−1 internal nodes; each node costs 1. Total `T(n)=2n−1=Θ(n)`.

### Exercise 7 — Two Calls Decreasing by One

**Prompt:** `T(0)=0`, `T(n)=2T(n-1)+1`. Find T(n).

**Answer:** `T(n)=2^n−1=Θ(2^n)` for `n≥1`. This is the recurrence for Tower of Hanoi steps.

### Exercise 8 — Identifying Slice Cost

**Prompt:** A search function chooses half an array and calls `rec(a[:mid])` in Python. Can creating `a[:mid]` be treated as `Θ(1)`?

**Answer:** No. Slicing creates a new list with elements proportional to the retained half's size, costing `Θ(n)` at the examined level when the half is roughly n/2 long. If all levels continue down one half, time recurrence has the form `T(n)=T(n/2)+Θ(n)=Θ(n)`, unlike the index-based `Θ(log n)` version.

### Exercise 9 — Best Case and Worst Case

**Prompt:** Binary search returns immediately when the middle element equals `target`. What are best-case and worst-case times?

**Answer:** Best case `Θ(1)`. Worst case `Θ(log(n+1))` when narrowing repeatedly to an empty interval or the final element checked.

### Exercise 10 — Master Theorem

**Prompt:** Apply the Master theorem to `T(n)=4T(n/2)+n` where n is a power of 2.

**Answer:** `a=4`, `b=2`, `log₂4=2`. Non-recursive work `f(n)=n=O(n^(2-1))` is polynomially smaller than `n²`. First case: `T(n)=Θ(n²)`.

### Exercise 11 — Which Recurrence Does Not Fit Basic Master?

**Prompt:** Between `T(n)=3T(n/3)+n` and `T(n)=T(n-1)+T(n-2)+1`, which applies the basic three-case Master theorem directly?

**Answer:** The first recurrence has `a=3,b=3,f(n)=n`, `log₃3=1`, so `T(n)=Θ(n log n)`. The Fibonacci recurrence has two sizes `n-1,n-2`, not fitting the required form.

### Exercise 12 — Space Analysis

**Prompt:** An algorithm has time recurrence `T(n)=2T(n/2)+Θ(1)`, with the two calls running sequentially, each frame using `Θ(1)` memory and retaining no temporary arrays. What are stack depth and auxiliary space?

**Answer:** Depth `Θ(log n)` for `n≥2`, auxiliary space `Θ(log n)`. Total time `Θ(n)` does not mean the stack must hold n calls simultaneously.

### Exercise 13 — Scenario Problem

**Prompt:** A recursive learning report splits into two groups, calls sum on each group, and then **re-scans all records** of the current group to build an output list. Formulate the recurrence in n, assuming each scan takes `Θ(n)` and the two groups have size roughly n/2.

**Answer:** `T(n)=T(⌊n/2⌋)+T(⌈n/2⌉)+Θ(n)`, hence `Θ(n log n)`. Without re-scanning records and merely adding two subtotals in `Θ(1)`, time can drop to `Θ(n)`.

## 20. Practical Checklist When Reading a Recursive Function

1. **Identify n.** Is it element count, string length, bit count, or another quantity?
2. **State the cost model.** How are comparisons, additions, slicing, allocations, and I/O counted?
3. **Define scope.** Analyzing worst-case, best-case, average-case, or expected?
4. **Record base cases.** What order are `T(0)` or `T(1)`? Are there multiple base cases?
5. **Count subcalls.** How many subcalls can each conditional branch run?
6. **Compute subproblem sizes.** `n-1`, `n/2`, or uneven?
7. **Compute work at the node.** Loops, merging, copying, string building, network queries?
8. **Write the equation.** Do not omit `f(n)` or double-count work.
9. **Pick a solving method.** Expansion, recursion tree, bound induction, or Master if conditions hold.
10. **Check rounding.** Do `⌊n/2⌋` and `⌈n/2⌉` miss any base cases?
11. **Analyze memory separately.** Depth and temporary data alive simultaneously.
12. **Cross-check with actual code.** Do Python slicing, large integers, I/O, and shared state skew the model?

### Quick Formula Table

| Basic recurrence form | Result under ordinary assumptions |
| --- | --- |
| `T(n)=T(n-1)+Θ(1)` | `Θ(n)` |
| `T(n)=T(n-1)+Θ(n)` | `Θ(n²)` |
| `T(n)=T(n/2)+Θ(1)` | `Θ(log n)` |
| `T(n)=T(n/2)+Θ(n)` | `Θ(n)` |
| `T(n)=2T(n/2)+Θ(1)` | `Θ(n)` |
| `T(n)=2T(n/2)+Θ(n)` | `Θ(n log n)` |
| `T(n)=4T(n/2)+Θ(n)` | `Θ(n²)` |
| `T(n)=2T(n-1)+Θ(1)` | `Θ(2^n)` |
| `T(n)=T(n-1)+T(n-2)+Θ(1)` | `Θ(φ^n)` with `φ≈1.618` |

In the table, functions have **constant-cost base cases**, n decreases validly to base cases, `Θ` costs are positive, and `n/2` splits are understood over suitable sizes (or with order-preserving rounding). Conclusions concern **time in the unit-cost model**, not implicitly including bit-complexity or I/O.

## 21. Conclusion

Recurrence equations turn recursive code into a calculable cost model: **total time of the current call equals the cost of subcalls plus work outside recursion**. To formulate a recurrence accurately, you must know subproblem sizes, call counts, work at each level, and base cases.

Expansion shows `T(n-1)+Θ(1)` is typically linear, whereas `T(n-1)+Θ(n)` is quadratic. Recursion trees explain why `2T(n/2)+Θ(n)` gives `Θ(n log n)`, while `2T(n-1)+Θ(1)` grows exponentially. Halving alone does not guarantee logarithmic time: if **linear scanning or copying** occurs at each level, `T(n/2)+Θ(n)` remains `Θ(n)`.

In practical computer science, **time analysis, space analysis, and program correctness must go together without being conflated**. A plausible recurrence can become wrong if slicing costs are ignored, the wrong arithmetic model is used, input size is misidentified, or nonexistent concurrent calls are assumed. Once assumptions are understood, learners can evaluate recursive algorithms independently and make sound engineering choices for data processing, networking, operating systems, and databases.
