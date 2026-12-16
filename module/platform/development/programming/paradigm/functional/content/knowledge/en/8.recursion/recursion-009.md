# Divide and Conquer, Call Trees, and the Cost of Repeated Computation

Suppose you need the 40th Fibonacci number. A recursive function only a few lines long can return the right answer, yet execute hundreds of millions of calls. Meanwhile, for the very same problem, a version that remembers already-computed results needs only a number of states proportional to 40. Conversely, an algorithm like **merge sort** splits the input into two halves and processes them independently without necessarily repeating computations; its complexity is \(O(n\log n)\), not exponential merely because each recursive node makes two calls.

The decisive question is not "how many lines of recursive code are there," but rather:

- Into **which subproblems** is a problem divided?
- Do calls recompute the **same state**?
- How much work does each node of the **call tree** perform outside child calls?
- How deep is the tree, how many total nodes does it have, and can it collapse into a **state graph**?
- When switching to result caching, loops, or balanced divide and conquer, what trade-offs are made among time, memory, stack depth, and constraints?

This lesson belongs to the **Recursion** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects functional programming thinking—pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, and controlling side effects—with algorithm analysis: **divide and conquer**, **recursion trees**, **recurrence relations**, **overlapping subproblems**, and **memoization**. The goal is not to treat all recursion as slow or all memoization as good, but to know how to choose the **right cost model**.

Main examples use **Java 17**, with standalone programs you can save under the specified class names and run with `javac`/`java`. Counts and formulas include their preconditions to avoid depending on machine-specific wall-clock timings. Some code snippets are *anti-patterns* or *pseudocode* for analysis and are clearly marked.

## Learning Objectives

After finishing this lesson, you can:

1. Describe the three phases **divide — conquer — combine** of a divide-and-conquer algorithm.
2. Distinguish **recursion**, **divide and conquer**, **dynamic programming**, **memoization**, and **tabulation**.
3. Draw a **call tree**, identifying nodes, edges, leaves, depth, branching, per-node work, and repeated states.
4. Set up recurrence relations such as \(T(n)=2T(n/2)+\Theta(n)\) and explain the meaning of each term.
5. Analyze total work **level by level across the tree**, rather than counting only depth or call count.
6. Apply **Master theorem** intuition within its valid scope, knowing cases where it does not apply directly.
7. Explain why naive recursive Fibonacci has **exponentially growing calls**, whereas memoized Fibonacci has \(O(n)\) states.
8. Recognize the difference between a **call tree with repeated states** and a **state DAG** when caching results.
9. Analyze merge sort \(O(n\log n)\), binary search \(O(\log n)\), quicksort across cases, and exponentiation by squaring \(O(\log n)\).
10. Distinguish **identical subproblem results** from **independent non-overlapping subproblems**, avoiding pointless caching.
11. Choose **top-down memoization**, **bottom-up tabulation**, **iteration**, or **pure recursion** based on dependency structure.
12. Evaluate costs of **stack**, heap/cache, allocations, hashing, parallelism potential, and locality.
13. Explain why memoization requires **complete keys, stable results, and controlled mutation**.
14. Prove correctness with invariants/induction at an appropriate level rather than relying on a few passing cases.
15. Practice with Java 17, exact arithmetic where overflow matters, call counters, tests, and design exercises.

## 1. Recursion and Divide and Conquer: Related but Not Identical

**Recursion** is a technique where a function defines its solution by calling itself (directly or indirectly) on smaller inputs until reaching one or more **base cases**.

**Divide and conquer** is an algorithmic strategy:

1. **Divide:** split the large problem into smaller subproblems.
2. **Conquer:** solve the subproblems, typically recursively.
3. **Combine:** merge subproblem results into the solution for the original problem.

```text
                   Problem of size n
                           |
                        Divide
                       /       \
                      /         \
               Subproblem A   Subproblem B
                  n/2            n/2
                  |               |
                Solve           Solve
                  |               |
               Result A       Result B
                      \         /
                       \       /
                        Combine
                           |
                        Result
```

Not every recursive algorithm is divide and conquer in the sense of splitting into multiple independent parts. A factorial function:

```java
static long factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("Negative n");
    }
    if (n <= 1) {
        return 1L;
    }
    return Math.multiplyExact(n, factorial(n - 1));
}
```

calls only one subproblem `factorial(n-1)`. It follows a **decrease-by-one** pattern; its cost recurrence is \(T(n)=T(n-1)+\Theta(1)\), taking \(\Theta(n)\) time with constant-time `long` operations and non-overflowing input. A `long` cannot hold \(21!\); `Math.multiplyExact` throws an error instead of returning a wrong value. Call stack depth is \(\Theta(n)\), distinct from time.

### 1.1. A Divide-and-Conquer Algorithm Does Not Require Recursive Syntax

Binary search can be implemented with a loop and still **eliminates half the search space** at every step. The iterative version can use \(O(1)\) auxiliary space whereas the recursive version uses \(O(\log n)\) stack. The divide-and-conquer strategy is defined by **how the problem is shrunk and solved**, not by whether the keyword `return search(...)` appears.

### 1.2. Splitting Evenly Does Not Automatically Guarantee Speed

Consider computing the exact same half **twice**:

```java
// Anti-pattern: re-invoking the same subproblem.
static long wastefulPower(long base, int exponent) {
    if (exponent < 0) {
        throw new IllegalArgumentException("Negative exponent");
    }
    if (exponent == 0) {
        return 1L;
    }

    long left = wastefulPower(base, exponent / 2);
    long right = wastefulPower(base, exponent / 2);
    long square = Math.multiplyExact(left, right);
    return exponent % 2 == 0
        ? square
        : Math.multiplyExact(square, base);
}
```

Both child calls have the **same** `(base, exponent/2)` and therefore duplicate computation. A tiny edit—computing once and reusing a local variable—dramatically changes complexity. Section 10 analyzes this in detail.

### 1.3. Questions to Ask Before Writing Recursion

For a state `s`, ask:

- Is there a measure that **strictly decreases** in every child call? If not, termination may fail.
- Do base cases truly cover the smallest states and empty inputs?
- How many child calls **actually execute**, not just how many branch statements exist in source code?
- Do child calls share the **same state key**?
- Does the "combine" step cost \(\Theta(1)\), \(\Theta(n)\), or more?
- Could outputs depend on mutable state or I/O, invalidating caching?

## 2. Call Trees and Quantities to Count

A **call tree** models each recursive invocation as a **distinct node**, and each child call as an edge.

If a state is called three times, the tree contains **three nodes**, even though all three carry identical argument values. That is where repeated computation cost becomes visible.

### 2.1. Call Tree for a Halving Function

Suppose each problem of size \(n\) spawns **two** subproblems of size \(n/2\) down to size 1:

```text
                         n              Level 0: 1 node
                    /         \
                  n/2         n/2        Level 1: 2 nodes
                 /   \       /   \
               n/4   n/4  n/4   n/4     Level 2: 4 nodes
                ...   ...   ...   ...
                        ...
              1  1  1  1  ...  1        Level log2(n)
```

For \(n=2^k\) with even splits:

- Nodes at level \(i\): \(2^i\).
- Subproblem size per node at level \(i\): \(n/2^i\).
- Number of levels (counting from 0): \(k+1=\log_2 n+1\).
- Number of leaves: \(2^k=n\).
- Total nodes in a **full binary tree**: \(2n-1\).

However, **total time is not just total nodes** if each node spends \(\Theta(n/2^i)\) work. Merge sort is an example: level \(i\) has \(2^i\) nodes and each node merges \(\Theta(n/2^i)\), so **each level does \(\Theta(n)\) total work**.

### 2.2. Counting Work at a Node vs. Counting Descendant Work

The relation:

\[
T(n)=2T(n/2)+cn
\]

means:

- `2T(n/2)`: **the entire cost of the child subtrees**.
- `cn`: **the local cost of the current node**, such as splitting/copying/merging, **without** recounting child costs.

If when summing across levels you also add `T(n/2)` for each node, you **double-count the subtrees below**. Standard tree analysis sums **local work** once per node.

### 2.3. Tree Height and Node Count Can Differ Greatly

A recursion chain with only **one child** per step:

```text
n -> n-1 -> n-2 -> ... -> 1
```

has depth \(\Theta(n)\) and node count \(\Theta(n)\).

A full binary tree has \(\Theta(\log n)\) levels yet \(\Theta(n)\) leaves/nodes when size halves down to 1. Therefore **logarithmic depth does not mean logarithmic time**.

## 3. Recurrence Relations: Describing Cost, Not Results

We typically write \(T(n)\) for **time** to process size \(n\), and \(S(n)\) for **auxiliary space** or stack frame count. Before solving, clarify:

1. What is \(n\): element count, string length, digit count, or search range size?
2. Under what condition does the base case trigger?
3. How many subproblems are called and what size is each?
4. How much work happens outside child calls?
5. Do input values affect tree shape (e.g., quicksort pivots)?

### 3.1. Typical Recurrences

| Algorithm / Pattern | Time Recurrence | Typical Total Time |
| --- | --- | --- |
| Decrease by 1 per step | \(T(n)=T(n-1)+\Theta(1)\) | \(\Theta(n)\) |
| Binary search | \(T(n)=T(n/2)+\Theta(1)\) | \(\Theta(\log n)\) |
| Merge sort | \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) |
| Two halves, constant combine | \(T(n)=2T(n/2)+\Theta(1)\) | \(\Theta(n)\) |
| Two halves, \(n^2\) combine | \(T(n)=2T(n/2)+\Theta(n^2)\) | \(\Theta(n^2)\) |
| Naive Fibonacci | \(T(n)=T(n-1)+T(n-2)+\Theta(1)\) | \(\Theta(\varphi^n)\) |
| Quicksort balanced pivots | \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) |
| Quicksort maximally skewed pivots | \(T(n)=T(n-1)+\Theta(n)\) | \(\Theta(n^2)\) |

Formulas are often stated assuming powers of 2 and base case \(T(1)=\Theta(1)\) for convenience; for arbitrary \(n\), floors/ceilings are needed, though they rarely **alter asymptotic order** in these examples.

### 3.2. Why Complexity Cannot Be Measured Just by Counting `return` Statements

```java
static long fib(int n) {
    if (n < 2) return n;
    return fib(n - 1) + fib(n - 2);
}
```

The source code has just one line `return fib(n-1)+fib(n-2)`, yet makes **two calls**, each spawning further branches. Complexity must be derived from the **dynamic call tree**, not source line count or method declaration count.

### 3.3. Do Not Equate Time and Stack

For naive Fibonacci:

- Total calls **grow exponentially**.
- Depth along a single branch is \(\Theta(n)\), not exponential.
- On the call stack, only frames **currently active along one branch** occupy stack space.

For sequential merge sort:

- Total time is \(\Theta(n\log n)\).
- Stack depth is \(\Theta(\log n)\).
- Auxiliary buffer is typically \(\Theta(n)\).

These are three distinct measurements.

## 4. Level-by-Level Tree Analysis: From Recurrence to Total

Consider:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d.
\]

Assume \(n=2^k\).

| Level \(i\) | Node Count | Size per Node | Local Work per Node | Total Local Work |
| --- | ---: | ---: | ---: | ---: |
| 0 | 1 | \(n\) | \(cn\) | \(cn\) |
| 1 | 2 | \(n/2\) | \(cn/2\) | \(cn\) |
| 2 | 4 | \(n/4\) | \(cn/4\) | \(cn\) |
| \(i\) | \(2^i\) | \(n/2^i\) | \(cn/2^i\) | \(cn\) |
| \(k\) (leaves) | \(n\) | 1 | \(d\) | \(dn\) |

There are \(k=\log_2 n\) internal levels costing \(cn\) each, plus leaves costing \(dn\):

\[
T(n)=cn\log_2 n+dn=\Theta(n\log n).
\]

Key insight: **node count doubles, while node size and per-node work halve**. Both effects balance at each level.

### 4.1. When Per-Node Work Is Constant

With:

\[
T(n)=2T(n/2)+c,
\]

level \(i\) local work is \(c2^i\), growing with \(i\). Sum:

\[
c(1+2+\cdots+2^{k-1})+dn
=c(n-1)+dn=\Theta(n).
\]

Tree depth is still \(\log n\), but **node count** is \(\Theta(n)\).

### 4.2. When Per-Node Work Is \(cn^2\)

With:

\[
T(n)=2T(n/2)+cn^2,
\]

level \(i\) local work:

\[
2^i\cdot c(n/2^i)^2
=\frac{cn^2}{2^i}.
\]

Work shrinks geometrically:

\[
cn^2(1+1/2+1/4+\cdots)=\Theta(n^2).
\]

Here the **root level** dominates; deeper levels do not push the total beyond \(\Theta(n^2)\).

### 4.3. Three Work Shapes Worth Remembering

```text
T(n)=2T(n/2)+1
   Deep levels: many nodes -> largest cost near leaves.
   Total Θ(n).

T(n)=2T(n/2)+n
   Every level: total Θ(n).
   Total Θ(n log n).

T(n)=2T(n/2)+n²
   Root level is largest; each next level is half the previous.
   Total Θ(n²).
```

**Level-by-level summation** prevents the false conclusion that "two branches means \(O(2^n)\)." What matters is **size reduction** and **combine cost**, not branch count alone.

## 5. The Master Theorem: One Tool, Not a Formula for Every Recurrence

A familiar form:

\[
T(n)=aT(n/b)+f(n),
\]

with constants \(a\geq1\), \(b>1\), where subproblems share roughly equal size \(n/b\). Consider:

\[
p=\log_b a,\qquad n^p.
\]

Comparing \(f(n)\) (local work) against \(n^p\) (asymptotic leaf count) gives intuition for three cases:

| Relation in Standard Form | Dominant Contribution | Typical Result |
| --- | --- | --- |
| \(f(n)=O(n^{p-\varepsilon})\) for \(\varepsilon>0\) | More work toward leaves | \(T(n)=\Theta(n^p)\) |
| \(f(n)=\Theta(n^p)\) | Equal order per level | \(T(n)=\Theta(n^p\log n)\) |
| \(f(n)=\Omega(n^{p+\varepsilon})\), plus regularity condition | Work near root dominates | \(T(n)=\Theta(f(n))\) |

This is the common **basic Master theorem**; cases like \(f(n)=\Theta(n^p\log^k n)\), non-polynomial gaps, or unequal branch sizes need extensions or custom analysis. The third case needs a regularity condition such as \(af(n/b)\leq cf(n)\) for some \(c<1\) and sufficiently large \(n\) so lower levels cannot break the bound.

### 5.1. Correct Applications

**Binary search:** \(a=1,b=2,f(n)=\Theta(1)\), \(p=\log_2 1=0\). Balanced case \(f(n)=\Theta(n^0)\), giving \(\Theta(\log n)\).

**Merge sort:** \(a=2,b=2,f(n)=\Theta(n)\), \(p=1\). Balanced case, giving \(\Theta(n\log n)\).

**Two halves, constant combine:** \(a=2,b=2,f(n)=\Theta(1)\), \(p=1\). Per-node work is polynomially smaller than \(n^1\), giving \(\Theta(n)\).

**Two halves, quadratic combine:** \(a=2,b=2,f(n)=\Theta(n^2)\), \(p=1\). Root work dominates and regularity holds in the standard model, giving \(\Theta(n^2)\).

### 5.2. Cases You Must Not Force into the Basic Master Theorem

```text
Fibonacci:
T(n) = T(n-1) + T(n-2) + Θ(1)

Quicksort with skewed pivots:
T(n) = T(k) + T(n-k-1) + Θ(n)

Some recurrences with log factors / non-regular f(n):
T(n) = aT(n/b) + f(n) in special boundary cases
```

Fibonacci subtracts 1 and 2, **not** \(aT(n/b)\) with fixed \(b>1\). Quicksort's branch sizes depend on pivots. Use **call trees, substitution, induction, or probabilistic analysis** rather than misapplying the Master theorem.

### 5.3. Check Whether Problem Size Actually Halves

Only calling `solve(n/2)` gives that recurrence. If a function calls `solve(n-1)` or processes a lopsided range, never draw a balanced \(n/2\) tree just because the algorithm's name sounds like "divide."

## 6. Naive Fibonacci: Call Tree Repeats the Same States

Definition:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2)\;\; (n\geq2).
\]

Recursive version:

```java
static long fibonacciNaive(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException(
            "Expected 0 <= n <= 92"
        );
    }
    if (n < 2) return n;
    return Math.addExact(
        fibonacciNaive(n - 1),
        fibonacciNaive(n - 2)
    );
}
```

For \(n\leq92\), Fibonacci values fit in `long` (F(92) = 7,540,113,804,746,346,429, while F(93) exceeds `Long.MAX_VALUE`). Yet **arithmetic correctness does not imply runtime feasibility**: the naive approach becomes practically unusable even for `n` in the several tens.

### 6.1. Drawing the Tree for `fibonacciNaive(5)`

```text
                              fib(5)
                            /        \
                        fib(4)       fib(3)
                       /     \       /    \
                   fib(3)   fib(2) fib(2) fib(1)
                   /  \      / \      / \
               fib(2) fib(1) 1  0    1   0
                / \
                1  0
```

In this diagram, leaves `1` and `0` abbreviate `fib(1)` and `fib(0)`; **each occurrence is a separate call**. Observe:

- `fib(3)` appears **twice**.
- `fib(2)` appears **three times**.
- `fib(1)` appears **five times**.
- `fib(0)` appears **three times**.
- Total nodes/calls: \(1+1+2+3+5+3=15\).

Verify the sum by state: `fib(5)` 1, `fib(4)` 1, `fib(3)` 2, `fib(2)` 3, `fib(1)` 5, `fib(0)` 3; total 15. There are **6 distinct states** from 0 to 5, yet **15 calls**.

**Nodes sharing identical labels** represent repeated computation cost. A second call to `fib(3)` gets no benefit from the first without a cache.

### 6.2. Exact Call-Count Analysis

Let \(C(n)\) be the **total number of function calls**, including the root call:

\[
C(0)=C(1)=1,
\]

\[
C(n)=1+C(n-1)+C(n-2) \quad (n\geq2).
\]

The \(1\) on the right-hand side is **the current call itself**, and the remaining two terms are child subtree call counts.

Let \(D(n)=C(n)+1\). Then:

\[
D(n)=D(n-1)+D(n-2),\qquad
D(0)=D(1)=2.
\]

Hence:

\[
\boxed{C(n)=2F(n+1)-1}.
\]

Since \(F(n)\) grows as \(\Theta(\varphi^n)\) where \(\varphi=(1+\sqrt5)/2\approx1.618\), call count also grows as \(\Theta(\varphi^n)\).

| \(n\) | \(F(n)\) | Call Count \(C(n)\) |
| ---: | ---: | ---: |
| 0 | 0 | 1 |
| 1 | 1 | 1 |
| 2 | 1 | 3 |
| 3 | 2 | 5 |
| 4 | 3 | 9 |
| 5 | 5 | 15 |
| 6 | 8 | 25 |
| 10 | 55 | 177 |
| 20 | 6,765 | 21,891 |
| 30 | 832,040 | 2,692,537 |
| 40 | 102,334,155 | 331,160,281 |

These figures are **algorithmic call counts**, not millisecond runtime estimates on any particular machine.

### 6.3. Time and Space Complexity

With constant per-node work and sequential calls:

- **Time:** \(\Theta(\varphi^n)\); one often writes an upper bound \(O(2^n)\), which is a **looser** bound.
- **Stack depth:** \(\Theta(n)\), since the longest path follows \(n,n-1,\ldots,1\).
- **Auxiliary cache heap:** none; only stack frames are used.

Slowness comes not from "recursion having a stack," but from **re-opening the same subtrees endlessly**.

### 6.4. Do Not Assume Every Two-Child Algorithm Is \(O(2^n)\)

Fibonacci calls `n-1` and `n-2`, giving linear height; a full enough tree creates exponential growth. Merge sort calls `n/2` twice **on two disjoint halves**: height is only \(\log n\), and total time is \(n\log n\). **Subproblem shape and independence** are what decide complexity.

## 7. From Call Tree to State Dependency Graph (DAG)

For a pure function, two calls with the **same input state** produce the **same output**. Rather than drawing them as separate trees, we can **merge nodes by state key**.

```text
Call tree (with repeats):

             F(5)
           /      \
         F(4)     F(3)
        /   \     /   \
      F(3)  F(2) F(2) F(1)
      ...

State dependency graph:

F(5) --> F(4) --> F(3) --> F(2) --> F(1)
  |        |        |        |
  +------> F(3)     +------> F(1)
                    F(2) --> F(0)

Different edges can point to ONE state.
```

This graph is **acyclic** because every edge leads from `n` down to `n-1` or `n-2`, both strictly less than `n` for `n≥2`: it is a **DAG** (*directed acyclic graph*). Once a state completes, parent states can reuse it.

### 7.1. Distinct Node Count and Edge Count

For Fibonacci from `0` to `n`:

- At most \(n+1\) distinct states.
- Each internal state \(k\geq2\) depends on at most two child states.
- Dependency edges in the DAG: \(O(n)\).
- If each state is computed once, total value-computation work is \(O(n)\) using constant-time primitive arithmetic over bounded `n`.

**Small distinct state count** is what enables memoization to turn a massive call tree into a small results table.

### 7.2. Repeated Results vs. Repeated States Are Not Identical

Two distinct subproblems can coincidentally share the **same output value** while representing **different states**. For example, `F(1)=F(2)=1`, yet their recurrences and keys differ. Caching by **result** does not generally identify overlap; you must key by **input state**.

### 7.3. A State DAG Can Arise by Value Identity, Not Just Shared Source Objects

In Fibonacci, two `fib(3)` calls share the same integer argument value, not a single heap input object. They represent the **same mathematical problem** and can be cached. Conversely, two distinct arrays of the same length `n` do not make merge sort on them the same subproblem—**`n` is only a cost size parameter**, not a sufficient state key.

### 7.4. Why Must Cache Keys Be Complete?

A function `compute(n, policy)` cannot be cached solely by `n` if output also depends on `policy`. In FP, passing dependencies as explicit parameters and using immutable values as memo keys makes cache correctness verifiable; if a function reads mutable global state, the same key can yield different outputs over time.

## 8. Top-Down Memoization: Compute Each State Once

**Memoization** maintains a map or table from **input state** to **computed output**. When the function is invoked again with the same key, it returns the stored result instead of expanding the subtree.

### 8.1. Array-Backed Memoized Fibonacci

```java
import java.util.Arrays;

static long fibonacciMemo(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException(
            "Expected 0 <= n <= 92"
        );
    }
    long[] cache = new long[n + 1];
    Arrays.fill(cache, -1L);
    return fibonacciMemoRec(n, cache);
}

private static long fibonacciMemoRec(
    int n,
    long[] cache
) {
    if (cache[n] >= 0L) {
        return cache[n];
    }

    long result = n < 2
        ? n
        : Math.addExact(
            fibonacciMemoRec(n - 1, cache),
            fibonacciMemoRec(n - 2, cache)
        );

    cache[n] = result;
    return result;
}
```

The sentinel `-1L` is safe **within the nonnegative Fibonacci domain** because all \(F(n)\geq0\); do not copy this sentinel blindly to functions with valid negative outputs. If null or negative values are valid results, use a separate visited flag or a `Map<Key,Value>` distinguishing "uncomputed" explicitly.

### 8.2. Proper Time Analysis

For each state from 0 to n:

1. Before computing, check cache in \(O(1)\).
2. If absent, compute using at most two dependency calls.
3. Store the result once and never **recompute** it.

Each state is expanded at most once; there are \(n+1\) states. Thus:

\[
\text{time }O(n),\quad
\text{cache }O(n),\quad
\text{stack }O(n).
\]

Total auxiliary space complexity is \(O(n)\) because both cache and stack are linear; remember, however, they come from **two separate space sources**.

### 8.3. Memoization Does Not Necessarily Reduce Method Calls to Exactly `n+1`

Dependency edges still invoke the method and **hit the cache**. Hence:

- **Newly computed/expanded states** are at most \(n+1\).
- **Cache checks** can exceed \(n+1\), yet stay \(O(n)\) because each fresh state creates at most two dependency edges.

When measuring memoization, distinguish **cache hits**, **cache misses**, **method calls**, and **runtime**; they are not the same quantity.

### 8.4. Cache Scope

In this example, the cache is created **fresh per `fibonacciMemo(n)` call**, suiting a self-contained computation. Using a system-wide `static Map<Integer,Long>` introduces:

- Size/eviction policies.
- Thread safety under concurrent access.
- Retention of no-longer-needed data.
- Versioning if results depend on configuration.

A global cache is not automatically better than a local cache. Scope the cache to the **lifetime of the reusable state**.

## 9. Bottom-Up Tabulation: Avoiding the Recursive Call Stack

**Tabulation** computes states in dependency order, typically from smallest to largest. For Fibonacci, only two prior values are needed:

```java
static long fibonacciIterative(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException(
            "Expected 0 <= n <= 92"
        );
    }
    if (n < 2) return n;

    long previous = 0L; // F(0).
    long current = 1L;  // F(1).

    for (int k = 2; k <= n; k++) {
        long next = Math.addExact(previous, current);
        previous = current;
        current = next;
    }
    return current;
}
```

**Time:** \(\Theta(n)\). **Auxiliary memory:** \(\Theta(1)\) if only the final value is required, holding just two numbers and loop counters.

### 9.1. Comparing Three Fibonacci Approaches

| Approach | Time with `long` Arithmetic | Auxiliary Space | Notable Behavior |
| --- | --- | --- | --- |
| Naive recursion | \(\Theta(\varphi^n)\) | \(\Theta(n)\) stack | Recomputes many states |
| Recursion + memo | \(\Theta(n)\) | \(\Theta(n)\) cache, \(\Theta(n)\) stack | Mirrors recurrence directly |
| Iterative bottom-up | \(\Theta(n)\) | \(\Theta(1)\) | Minimal stack, retains only needed state |

Bounding `n≤92` keeps results inside `long`; `BigInteger` supports larger `n`, though big-integer addition is no longer constant time in bit count.

### 9.2. Why Is Tabulation Not Always Easier?

In many problems, not every state needs evaluation or dependency order is non-linear. A state `(i,j,flags)` might visit only a tiny fraction of the table. Top-down memoization naturally computes only reachable states from the target. Bottom-up makes memory compression and cache locality easier, but demands finding a **valid topological evaluation order**.

### 9.3. Converting Recursion to a Loop Does Not Fix a Wrong Algorithm

If the recurrence has a wrong base case, off-by-one boundary, or insufficient state, the loop remains wrong. Both memoization and tabulation require a **correct dependency relation** and an **invariant** guaranteeing required prior states exist.

## 10. Exponentiation by Squaring: Computing the Same Subproblem Twice Is Waste

For nonnegative integer exponent \(e\):

\[
x^e =
\begin{cases}
1 & e=0,\\
(x^{e/2})^2 & e>0,\;e\text{ even},\\
(x^{\lfloor e/2\rfloor})^2 x & e>0,\;e\text{ odd}.
\end{cases}
\]

This is **exponentiation by squaring**. The crucial insight: \(x^{\lfloor e/2\rfloor}\) only needs to be **computed once** per node.

### 10.1. Anti-Pattern: Branching into Two Identical Calls

```java
// For complexity analysis only; not recommended.
static long badPower(long base, int exponent) {
    if (exponent < 0) {
        throw new IllegalArgumentException("Negative exponent");
    }
    if (exponent == 0) return 1L;

    long a = badPower(base, exponent / 2);
    long b = badPower(base, exponent / 2);

    long square = Math.multiplyExact(a, b);
    return (exponent & 1) == 0
        ? square
        : Math.multiplyExact(square, base);
}
```

Both child calls have the **same key `(base, exponent/2)`**. For \(e>0\):

\[
T(e)=2T(\lfloor e/2\rfloor)+\Theta(1)=\Theta(e)
\]

assuming constant-time non-overflowing `long` multiplications. Despite depth \(\Theta(\log e)\), call-node count is \(\Theta(e)\). The \(e=0\) base case terminates recursion.

### 10.2. Correct Version: Save the Child Result in a Local

```java
static long powerExact(long base, int exponent) {
    if (exponent < 0) {
        throw new IllegalArgumentException("Negative exponent");
    }
    if (exponent == 0) return 1L;

    long half = powerExact(base, exponent / 2);
    long square = Math.multiplyExact(half, half);

    return (exponent & 1) == 0
        ? square
        : Math.multiplyExact(square, base);
}
```

Now each node spawns **one** child call:

\[
T(e)=T(\lfloor e/2\rfloor)+\Theta(1)
=\Theta(\log(e+1)).
\]

No `HashMap` memoization is needed: simply **do not repeat the same call inside a node**. Saving `half` in a local collapses a doubling binary tree into a single chain.

```text
Compute 3^13:

power(3,13)
   |
power(3,6)
   |
power(3,3)
   |
power(3,1)
   |
power(3,0)

Unwind:
3^0 = 1
3^1 = 1^2 * 3 = 3
3^3 = 3^2 * 3 = 27
3^6 = 27^2 = 729
3^13 = 729^2 * 3 = 1,594,323
```

### 10.3. Constraints to State Explicitly

- `exponent < 0` is unsupported; negative exponents require changing result domain (e.g., rationals or floating-point).
- `0^0` evaluates to `1` **by algorithmic convention** in this snippet; some applications require rejecting it.
- `Math.multiplyExact` throws `ArithmeticException` on `long` overflow instead of returning a wrapped value.
- With `BigInteger`, multiplying multi-word numbers is **not constant time**; \(\Theta(\log e)\) counts multiplications/calls, not full bit complexity.
- Each stack frame holds a few locals; stack depth is \(\Theta(\log(e+1))\). An iterative version keeps auxiliary stack space at \(\Theta(1)\).

### 10.4. A Universal Optimization Rule

Before reaching for a global cache, check for **duplicate subcalls within the same expression**:

```java
// Anti-pattern:
// return f(n / 2) * f(n / 2);

// Better if f is pure and deterministic:
// var half = f(n / 2);
// return half * half;
```

Reuse is valid only when **both calls are genuinely equivalent**. If `f` reads randomness, clock state, or mutates state, evaluating once instead of twice **changes semantics**. FP emphasizes purity precisely because it makes such reasoning and reuse safe.

## 11. Binary Search: Each Node Solves Only One Necessary Half

Given a sorted ascending array, find the first index whose value is **not less than** `target` (lower bound).

```java
static int lowerBound(int[] sorted, int target) {
    int low = 0;
    int high = sorted.length;

    while (low < high) {
        int mid = low + (high - low) / 2;

        if (sorted[mid] < target) {
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    return low;
}
```

For `sorted = [1,3,3,7]`:

| Target | Return | Meaning |
| ---: | ---: | --- |
| 0 | 0 | Insert before first element |
| 3 | 1 | Index of first 3 |
| 4 | 3 | Insert before 7 |
| 9 | 4 | Insert after last element |

For empty input, returns `0`. If `target` exists, it returns its **first** occurrence index; otherwise it returns the sorted insertion position.

### 11.1. Call Path Analysis

At each step, **only one** half continues being searched. The other half **is discarded by ordering logic**:

\[
T(n)=T(\lceil n/2\rceil)+\Theta(1)
=\Theta(\log n)
\]

for large \(n\), more precisely \(O(\log(n+1))\) to cover empty input.

```text
16-element array:

16 --> 8 --> 4 --> 2 --> 1 --> done

Two child branches never execute simultaneously.
```

### 11.2. Proving the Lower-Bound Invariant

Inside the loop:

- Every index **below `low`** is known to hold `< target`.
- Every index **from `high` onward** is known to hold `>= target`.
- The lower-bound index must lie in `[low, high]`.

If `sorted[mid] < target`, the lower bound lies strictly after `mid` → `low=mid+1`. Otherwise `mid` itself might be the answer or an earlier index might be → `high=mid`. When `low==high`, the candidate interval shrinks to a single index.

### 11.3. Why `low + (high-low)/2`?

`(low+high)/2` can overflow `int` for large indices (though practical Java arrays have size bounds). `low+(high-low)/2` avoids summing two large indices before dividing, under the invariant \(0\leq low\leq high\leq sorted.length\).

### 11.4. Preconditions and Limits

- **Array must be sorted ascending.** Neither generics nor recursion fixes an unsorted input violating contract.
- Iterative form uses **\(O(1)\) auxiliary stack**, whereas recursive binary search uses \(O(\log n)\) frames.
- `lowerBound` never recurses into both halves, so memoizing discarded halves serves no purpose.
- Binary search over a linked list lacks \(O(1)\) random access; midpoint traversal changes complexity.

## 12. Merge Sort: Two Disjoint Halves, Linear Combine

**Merge sort** splits a sequence into two parts, sorts each separately, and **merges** the two sorted parts into the result.

```text
                  [8, 3, 5, 1]
                    /       \
                [8, 3]     [5, 1]
                 /  \       /  \
               [8]  [3]   [5]  [1]
                 \  /       \  /
                [3, 8]     [1, 5]
                    \       /
                  [1, 3, 5, 8]
```

At each node:

1. Split the range into two **non-overlapping** subranges.
2. Recursively sort each subrange.
3. Merge by comparing heads of both sorted halves; each element is handled a constant number of times **at the current merge level**.

### 12.1. Standalone Java 17 Program

Create `MergeSortDivideConquerDemo.java`:

```java
import java.util.Arrays;

public final class MergeSortDivideConquerDemo {
    private MergeSortDivideConquerDemo() {}

    // Leaves input untouched; returns a newly sorted array.
    public static int[] sortedCopy(int[] input) {
        if (input == null) {
            throw new IllegalArgumentException("Null array");
        }
        int[] result = input.clone();
        int[] buffer = new int[result.length];
        mergeSort(result, buffer, 0, result.length);
        return result;
    }

    // Uses half-open interval [low, high).
    private static void mergeSort(
        int[] values,
        int[] buffer,
        int low,
        int high
    ) {
        if (high - low <= 1) {
            return;
        }

        int mid = low + (high - low) / 2;
        mergeSort(values, buffer, low, mid);
        mergeSort(values, buffer, mid, high);

        int left = low;
        int right = mid;
        int output = low;

        while (left < mid && right < high) {
            if (values[left] <= values[right]) {
                buffer[output++] = values[left++];
            } else {
                buffer[output++] = values[right++];
            }
        }

        while (left < mid) {
            buffer[output++] = values[left++];
        }
        while (right < high) {
            buffer[output++] = values[right++];
        }

        System.arraycopy(
            buffer, low, values, low, high - low
        );
    }

    public static void main(String[] args) {
        int[] source = {8, 3, 5, 1, 3, -2};
        int[] result = sortedCopy(source);

        System.out.println(Arrays.toString(result));
        // [-2, 1, 3, 3, 5, 8]

        System.out.println(Arrays.toString(source));
        // [8, 3, 5, 1, 3, -2]

        if (!Arrays.equals(
            result, new int[]{-2, 1, 3, 3, 5, 8}
        )) {
            throw new AssertionError("Incorrect sort");
        }
        if (source[0] != 8 || source[3] != 1) {
            throw new AssertionError("Input was mutated");
        }
        System.out.println("PASS");
    }
}
```

### 12.2. Why Is the Algorithm Correct?

Proof by induction on range length:

**Base case:** ranges of 0 or 1 element are already sorted.

**Inductive step:** assume both shorter halves are sorted properly by recursion. Merging always picks the smaller unconsumed element from the front of the two halves and copies remaining items afterward. Because both halves are sorted, each chosen element is minimal among remaining elements, so the merged sequence is **non-decreasing** and preserves the original multiset.

### 12.3. Cost

For \(n>1\):

\[
T(n)=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)+\Theta(n)
=\Theta(n\log n).
\]

- Each merge level touches \(\Theta(n)\) elements in total.
- There are \(\Theta(\log n)\) split levels.
- Cloned `result` of size \(n\) and `buffer` of size \(n\) → **\(\Theta(n)\) auxiliary space**.
- Call stack is \(\Theta(\log n)\), smaller than the linear buffer.

### 12.4. Equal-Sized Subproblems Do **Not** Mean Overlapping States

Both left and right subranges have size \(n/2\), yet hold **different slice contents**. You cannot cache merge sort results solely by `n/2`. Size suffices for **cost analysis**, not **problem identity**. Distinguish "same size" from "same state and output."

### 12.5. Stability and Order

During merge, `<=` picks from the **left half first** on ties. That rule preserves relative ordering of equal keys (*stable merge*) when applied to items with identity. For `int[]`, two `3`s lack observable identity, yet tie-breaking left-first forms the basis if extended to `(key, originalPosition)` pairs or records.

### 12.6. "Purity" Viewed from the Function Boundary

`sortedCopy` mutates **newly owned arrays**, never altering the caller's input. For stable `int[]` contents during invocation, output holds the same sorted sequence. This is **locally mutable implementation with immutable-input/pure-behavior semantics** at the operator boundary. Note that the returned `int[]` can still be mutated by the caller; if an enduring immutable value is required, protect **output ownership/accessors** too.

## 13. Quicksort: Unbalanced Splits Change Tree Shape

Quicksort chooses a **pivot**, partitions elements around it, and recurses on each side. Partitioning an \(n\)-element slice typically takes \(\Theta(n)\) in the array model.

When pivots split evenly:

\[
T(n)=2T(n/2)+\Theta(n)
=\Theta(n\log n).
\]

When pivots repeatedly pick extremes:

\[
T(n)=T(n-1)+T(0)+\Theta(n)
=\Theta(n^2).
\]

### 13.1. Balanced vs. Skewed Trees

```text
Balanced pivots:

            n
          /   \
        n/2   n/2
       /  \   /  \
     n/4 ... ... n/4
    ...

Depth Θ(log n), total partition work Θ(n log n).

Always worst-case skewed pivots:

           n
            \
            n-1
              \
              n-2
                \
                ...
                  1

Depth Θ(n), total n+(n-1)+...+1 = Θ(n²).
```

### 13.2. "Quicksort Is Always n log n" Is False

Different pivot strategies produce different **branch-size distributions**. With proper randomized pivots, **expected** time is \(O(n\log n)\), yet **worst-case** time remains \(\Theta(n^2)\) for basic quicksort. Never mix average-case, expected-case, and worst-case in one table without stating conditions.

### 13.3. Skew Affects Stack Space Too

Under naive recursion, balanced splits need \(O(\log n)\) stack depth, while skewed worst-case splits need \(O(n)\). Implementations can bound stack by **recursing on the smaller partition first and iterating on the larger one**, though that does not fix worst-case time if pivots remain adversarial.

### 13.4. Do Not Confuse Repeated Work with Repeated *States*

In degraded quicksort, slices of size \(n,n-1,n-2,\ldots\) get partitioned repeatedly at high total cost. That is **excessive work from unbalanced partitioning**, not **re-solving the same subproblem** like Fibonacci. Memoization is not a natural cure for bad pivots; instead improve pivot selection, partitioning, or choose hybrid/other algorithms.

## 14. Two State Dimensions: Counting Grid Paths

Fibonacci has one state dimension `n`. Many real problems have composite keys, such as `(row,column)`, remaining capacity, item index, or automaton state.

Suppose walking from \((0,0)\) to \((r,c)\) moving only **down** or **right**. Path count \(P(r,c)\) obeys:

\[
P(r,c)=
\begin{cases}
1, & r=0\text{ or }c=0,\\
P(r-1,c)+P(r,c-1), & r,c>0.
\end{cases}
\]

### 14.1. Naive Call Tree Repeats States

```text
                     P(2,2)
                    /      \
                P(1,2)     P(2,1)
                /    \     /    \
            P(0,2) P(1,1) P(1,1) P(2,0)
                     / \     / \
                 P(0,1) P(1,0)  ...

P(1,1) is computed multiple times.
```

For nonnegative \(r,c\), the actual count is combinatorial:

\[
P(r,c)=\binom{r+c}{r}.
\]

Naive recursion explores a tree whose leaves match those paths, exploding rapidly as both `r` and `c` grow. Do not blindly say "two branches so tight bound \(\Theta(2^{r+c})\)" without considering edge geometry; \(O(2^{r+c})\) is an easy upper bound, whereas exact growth depends on the `r/c` ratio.

### 14.2. Counting Distinct States

Reachable states:

\[
(0,0),(0,1),\ldots,(r,c)
\]

number at most:

\[
(r+1)(c+1)=O(rc)
\]

for large `r,c`. A memo key must contain **both row and column**. Caching solely by `row` fails because `P(row,0)` and `P(row,5)` differ.

### 14.3. Java 17 2D Top-Down Memoization

```java
static long pathsMemo(int rows, int cols) {
    if (rows < 0 || cols < 0) {
        throw new IllegalArgumentException("Negative coordinate");
    }
    long[][] memo = new long[rows + 1][cols + 1];
    return countPaths(rows, cols, memo);
}

private static long countPaths(
    int r,
    int c,
    long[][] memo
) {
    if (r == 0 || c == 0) return 1L;
    if (memo[r][c] != 0L) return memo[r][c];

    long paths = Math.addExact(
        countPaths(r - 1, c, memo),
        countPaths(r, c - 1, memo)
    );
    memo[r][c] = paths;
    return paths;
}
```

Here:

- Every interior state `(r,c)` is computed at most once.
- `0L` acts as a safe sentinel for **interior cells** since valid path counts are positive; boundary cells return 1 directly.
- Total states \(O((r+1)(c+1))\), matching time assuming constant-time `long` additions.
- 2D cache holds \(O((r+1)(c+1))\) elements; call stack reaches \(O(r+c)\) depth.
- `Math.addExact` throws on `long` overflow.
- Array allocation can fail with `OutOfMemoryError` or size errors on huge inputs **before** computation even begins.

### 14.4. Bottom-Up Using Only One Row

```java
static long pathsIterative(int rows, int cols) {
    if (rows < 0 || cols < 0) {
        throw new IllegalArgumentException("Negative coordinate");
    }

    long[] dp = new long[cols + 1];
    java.util.Arrays.fill(dp, 1L);

    for (int r = 1; r <= rows; r++) {
        for (int c = 1; c <= cols; c++) {
            dp[c] = Math.addExact(dp[c], dp[c - 1]);
        }
    }
    return dp[cols];
}
```

Before updating `dp[c]` on the current row:

- `dp[c]` still holds the path count from the **previous row, same column**.
- `dp[c-1]` has already updated to the path count for the **current row, previous column**.
- Adding them matches the recurrence directly.

Time is \(O((rows+1)(cols+1))\), auxiliary space is \(O(cols+1)\), with zero recursion stack. For `rows=2, cols=2`, it returns `6`; for `rows=0` or `cols=0`, it returns `1` since only one straight boundary path exists.

### 14.5. When Is Top-Down Memo Still Handier Than a Full Table?

If the grid has **blocked cells**, reachable states can shrink drastically; top-down memoization skips unreachable states automatically. Bottom-up suits uniform dense grids needing full evaluation. Neither wins universally; do not blindly rewrite top-down into bottom-up just to "eliminate recursion" without considering state reachability.

## 15. Divide and Conquer vs. Dynamic Programming: Overlapping Subproblems

Both patterns use **recurrences**, but differ fundamentally:

| Criterion | Classic Divide and Conquer | Dynamic Programming |
| --- | --- | --- |
| Subproblems | Typically **disjoint / non-overlapping** parts | **Overlapping states** shared across branches |
| Avoiding repeat work | Partition cleanly, keep local results | Cache/memo table or dependency-ordered fill |
| Examples | Merge sort, binary search | Fibonacci, grid paths, knapsack |
| Combining | Merge/combine along tree | Transition states, reuse computed entries |
| Mental model | **Tree** of subproblems | **DAG** of distinct states |
| Main risks | Imbalance, costly combine | State explosion, wrong key/cache, memory |

### 15.1. Overlap Does Not Mean "Two Branches Share Memory"

In Java, two calls to `fib(3)` use separate primitive `int` frames yet represent the same **mathematical problem**. Conversely, two merge sort ranges may share one temporary buffer at different times without sharing input state. **Overlap means needing the same subproblem result by key**, not sharing a mutable object.

### 15.2. Optimal Substructure Alone Does Not Imply Memoization Helps

A problem can compose optimal subproblem solutions whose subproblems **never repeat**. Caching then adds overhead with zero savings. For DP, verify all three:

- **Proper dependency structure** (*optimal substructure* or recurrence).
- **Repeated subproblems** or multi-parent reuse.
- **State space** small enough for caching to pay off.

### 15.3. Changing State Granularity Changes Total Complexity

Fibonacci keyed by `n` has \(O(n)\) states. Grid paths keyed by `(r,c)` have \(O(rc)\) states. Subset problems keyed by **bitmask** can have \(2^n\) states: memoization **does not turn exponential state spaces polynomial**. It ensures each reachable state expands once per cache policy, while total time still depends on state and transition counts.

### 15.4. Counting Edges in the DAG Gives Tighter Bounds

With \(V\) distinct states and \(E\) dependency edges, top-down memoization evaluating each state once typically takes:

\[
O(V+E)
\]

**assuming** key checks, transitions, and per-edge combination take \(O(1)\) amortized time without hidden copying. If each state scans \(n\) candidates or copies long lists, add that cost; never sweep everything into \(O(V)\) solely because there are \(V\) states.

## 16. Proving Correctness of Recursive Algorithms

Concise recursion does not replace **arguing termination and correctness**. A template:

1. **Specify input state** and expected output.
2. Pick a **finite strictly decreasing measure** at each recursive call.
3. Verify **base cases** directly.
4. Assume smaller recursive calls return right answers (inductive hypothesis).
5. Show the **combine** step yields the right result for the current state.
6. Check boundary cases, nulls, overflow, and resource invariants.

### 16.1. Fibonacci Example

Base:

\[
F(0)=0,\quad F(1)=1.
\]

For \(n\geq2\), assume `fib(n-1)` and `fib(n-2)` return `F(n-1)` and `F(n-2)`. By definition, their sum is `F(n)`. The measure `n` decreases strictly and stops at base cases without dropping below 0.

Memoization **does not alter the recurrence**; it only changes how known states are retrieved. When keys capture full state and cached values stay intact, the inductive proof carries over.

### 16.2. Merge Sort Example

Base cases are ranges of 0 or 1 element. Both subranges are strictly smaller whenever \(n\geq2\). Assuming each half sorts accurately, merging always picks the smaller head, preserving ascending order and the original multiset.

### 16.3. Binary Search Example

Termination happens when the candidate interval narrows per invariant. Each iteration discards a half guaranteed by sortedness not to contain the lower bound. Interval length decreases strictly, halting at the exact index.

### 16.4. Cost Analysis Does Not Prove Correctness

A broken merge sort dropping items can still satisfy `T(n)=2T(n/2)+n`. Conversely, a valid algorithm can be unacceptably slow due to repeated subproblems. **Correctness** and **complexity** must be established independently.

## 17. Stack, Heap, Cache, and Practical Costs

### 17.1. Call Stack Is Not Proportional to Total Tree Nodes

In sequential depth-first execution, a finished child pops its frame before siblings run. Stack memory depends on **maximum active branch depth**, not total tree calls.

| Pattern | Stack Depth | Typical Auxiliary Heap |
| --- | --- | --- |
| Naive Fibonacci | \(O(n)\) | \(O(1)\) beyond stack |
| Memoized Fibonacci | \(O(n)\) | \(O(n)\) cache |
| Iterative Fibonacci | \(O(1)\) | \(O(1)\) |
| Recursive binary search | \(O(\log n)\) | \(O(1)\) beyond stack |
| Iterative binary search | \(O(1)\) | \(O(1)\) |
| Balanced merge sort | \(O(\log n)\) | \(O(n)\) buffer |
| Balanced quicksort (standard) | \(O(\log n)\) | In-place partitioning, stack dominates |
| Skewed quicksort (standard) | \(O(n)\) | In-place partitioning, stack dominates |
| Memoized grid paths | \(O(r+c)\) | \(O(rc)\) cache |

These model **auxiliary space** beyond inputs; concrete implementations may add objects, closures, buffers, or big values.

### 17.2. Java Does Not Guarantee Tail-Call Optimization

A **tail-recursive** function places its recursive call last:

```java
static long sumTail(long[] input, int index, long acc) {
    if (index == input.length) return acc;
    return sumTail(
        input,
        index + 1,
        Math.addExact(acc, input[index])
    );
}
```

Structurally, the old frame needs no further computation after returning. Yet **Java/JVM does not guarantee tail-call elimination**, so huge arrays still risk `StackOverflowError`.

Iterative version:

```java
static long sumIterative(long[] input) {
    long acc = 0L;
    for (long value : input) {
        acc = Math.addExact(acc, value);
    }
    return acc;
}
```

avoids call-stack depth and keeps auxiliary memory constant. Clear loops are generally preferred for large linear traversals on the JVM.

### 17.3. Memoization Requires Heap and Retention Policies

Caching can collapse exponential time to polynomial time at the expense of memory. Huge state spaces increase GC load or cause `OutOfMemoryError`. With tabulation, rolling one or two rows instead of the whole matrix saves memory whenever transitions only reference recent layers—as in `pathsIterative` in section 14.

### 17.4. Big-Integer Arithmetic Cost Differs from Call Cost

`BigInteger` Fibonacci handles very large `n`, yet later additions operate on **integers whose bit length grows with `n`**. Counting \(O(n)\) additions is right at the state-transition level, while full **bit complexity** is higher than \(O(n)\). Never claim total runtime is linear in `n` merely from counting additions.

### 17.5. Cache Keys and Object Equality Affect Cost

In `HashMap<Key,Value>`, average \(O(1)\) lookup assumes well-behaved hashing, equality, and key distribution. Keys wrapping large lists or mutable fields pay expensive `hashCode` costs or lose lookup matches. For dense integer states `0..n`, arrays are simpler and more predictable.

## 18. Concurrency: Independent Branches Do Not Automatically Benefit from Parallelism

Divide and conquer naturally suggests **parallelism**: independent subproblems can run on separate workers. Yet gains are not automatic.

### 18.1. Work, Span, and Theoretical Parallelism

Separate two measures:

- **Work \(W(n)\):** total work executed by a single worker.
- **Span \(D(n)\):** length of the longest dependency chain given unbounded workers, ignoring scheduling overhead.

For a halving recursion with two independent branches followed by a sequential \(\Theta(n)\) merge:

\[
W(n)=2W(n/2)+\Theta(n)=\Theta(n\log n),
\]

\[
D(n)=D(n/2)+\Theta(n)=\Theta(n)
\]

when parallelizing **branches** while keeping merges sequential. Even though child branches run concurrently, the root merge creates a \(\Theta(n)\) critical path; never say "logarithmic levels imply logarithmic parallel time."

### 18.2. Task Creation Overhead

For small `n`, spawning tasks **costs more than computing directly**. Fork/Join implementations use a **cutoff threshold**: fall back to sequential execution below the cutoff, forking only when subproblems justify scheduling overhead.

```java
// Pseudocode: illustrates cutoff, not a full ForkJoinTask.
//
// compute(range):
//     if range.size <= THRESHOLD:
//         return sequential(range)
//     (left, right) = split(range)
//     leftTask = fork(compute(left))
//     rightResult = compute(right)
//     leftResult = join(leftTask)
//     return combine(leftResult, rightResult)
```

For correctness:

- Two tasks must never **write concurrently to the same mutable region** without proper synchronization.
- Combined results must obey required **ordering and associativity** rules.
- Errors, cancellation, and resource cleanup must be handled cleanly.

### 18.3. Parallelizing Naive Fibonacci Usually Makes Things Worse

`fib(n-1)` and `fib(n-2)` already recompute huge subtrees. Spawning tasks for every branch **without** memoization spreads **exponential redundant work** across threads while adding task overhead. Parallelism does not fix algorithmic duplication.

### 18.4. Shared Caches Across Threads Need Synchronization

Memoizing with an unsynchronized mutable `HashMap` is **unsafe** across concurrent readers/writers. `ConcurrentHashMap` supports certain patterns, yet:

- It only guarantees operations specified by its collection contract.
- Two threads might **start computing** the same key if coordination is weak.
- Recursive dependencies inside locks or futures risk **waiting cycles/deadlocks**.
- Side-effecting loaders can run more than once, so never place required once-only side effects inside a cache loader lacking that guarantee.

Disjoint divide and conquer and shared-state caching have **different data ownership models**; never swap between them merely by calling `.parallel()`.

### 18.5. Immutable Data Simplifies Safe Branching

Passing immutable value objects or disjoint input slices to independent workers is easy to reason about. A shared mutable array can remain safe if workers mutate **disjoint index ranges** with synchronized publication on combine, though partitioning and publication must still be verified. Having "two branches" never proves **absence of data races**.

## 19. Memoization Is Valid When Calls Can Be Replaced by Stored Results

The core requirement for a valid cache hit:

\[
f(k)\text{ later}\equiv f(k)\text{ earlier}
\]

under the **observable contract** being preserved. This is a practical form of **referential transparency**.

### 19.1. Pure Functions and Complete Keys

```java
record PriceRule(long version, int discountBps) {}

static long priceCents(
    long original,
    PriceRule rule
) {
    long product = Math.multiplyExact(
        original, (long) rule.discountBps()
    );
    return Math.subtractExact(
        original, product / 10_000L
    );
}
```

To memoize safely, keys must contain **both `original` and `rule`** (or a version fully identifying the rule). Keying solely on `original` returns stale prices after discounts change.

### 19.2. Mutable Keys Lose Entries

```java
// Anti-pattern:
//
// Map<List<String>, Integer> cache = new HashMap<>();
// List<String> key = new ArrayList<>(List.of("A"));
// cache.put(key, 1);
// key.add("B"); // Mutates key's hashCode and equality.
// Integer found = cache.get(key); // Cannot rely on result.
```

Because `List.hashCode` depends on its elements, mutating a key after insertion breaks bucket lookups. Use **immutable keys** or snapshots without nested mutable fields affecting `equals`/`hashCode`.

### 19.3. Caching Mutable Outputs Causes Aliasing

If a cache returns the same mutable `ArrayList`, a caller mutating it corrupts future cache hits. Prefer **immutable outputs**, defensive copies, or clear ownership contracts. Memoization is not just map lookup—it is **keeping stored values stable**.

### 19.4. Never Cache on Overly Weak Keys

An algorithm tied to an array slice must encode source/range/version accurately. Keying solely on `length` fails whenever two equal-length slices differ in content. For `countPaths(row,col)` on an obstacle grid, keys may also need **grid identity/version** alongside coordinates depending on cache scope.

### 19.5. Memoization Pays Off Only When Savings Exceed Overhead

If each state only performs one cheap addition with little repetition, hashing, allocation, and memory retention cost more than direct recomputation. If each state parses or transforms heavily and repeats thousands of times, caching brings massive gains.

Base your decision on:

- **Distinct state count**.
- **Reuse frequency per state**.
- **Per-state computation cost**.
- **Key cost and stability**.
- **Cache retention lifetime**.
- **Concurrency and consistency requirements**.

## 20. Java 17 Program: Measuring the Fibonacci Call Tree Instead of Guessing

Create `RecursionCallCounterDemo.java`. It uses **per-computation counters** (no shared mutable global state), comparing naive call counts against memoized counts and cross-checking values with an iterative reference.

```java
import java.util.Arrays;

public final class RecursionCallCounterDemo {
    private RecursionCallCounterDemo() {}

    static final class Metrics {
        long calls;
        long computedStates;
        long cacheHits;
    }

    static long naive(int n, Metrics metrics) {
        metrics.calls++;
        if (n < 2) return n;

        long left = naive(n - 1, metrics);
        long right = naive(n - 2, metrics);
        return Math.addExact(left, right);
    }

    static long memoized(
        int n,
        long[] cache,
        Metrics metrics
    ) {
        metrics.calls++;

        if (cache[n] >= 0L) {
            metrics.cacheHits++;
            return cache[n];
        }

        metrics.computedStates++;
        long result;
        if (n < 2) {
            result = n;
        } else {
            result = Math.addExact(
                memoized(n - 1, cache, metrics),
                memoized(n - 2, cache, metrics)
            );
        }

        cache[n] = result;
        return result;
    }

    static long iterative(int n) {
        if (n < 2) return n;
        long previous = 0L;
        long current = 1L;

        for (int i = 2; i <= n; i++) {
            long next = Math.addExact(previous, current);
            previous = current;
            current = next;
        }
        return current;
    }

    static void compare(int n) {
        // Bound demo so naive version avoids billions of calls;
        // results for n<=30 fit easily in long.
        if (n < 0 || n > 30) {
            throw new IllegalArgumentException("Expected 0..30");
        }

        Metrics naiveMetrics = new Metrics();
        long naiveValue = naive(n, naiveMetrics);

        Metrics memoMetrics = new Metrics();
        long[] cache = new long[n + 1];
        Arrays.fill(cache, -1L);
        long memoValue = memoized(n, cache, memoMetrics);

        long iterValue = iterative(n);
        if (naiveValue != memoValue ||
            memoValue != iterValue) {
            throw new AssertionError("Fibonacci mismatch");
        }

        System.out.printf(
            "n=%d F=%d naiveCalls=%d memoCalls=%d " +
            "computedStates=%d cacheHits=%d%n",
            n,
            naiveValue,
            naiveMetrics.calls,
            memoMetrics.calls,
            memoMetrics.computedStates,
            memoMetrics.cacheHits
        );
    }

    public static void main(String[] args) {
        compare(5);
        compare(10);
        System.out.println("PASS");
    }
}
```

### 20.1. Running the Program

```bash
javac RecursionCallCounterDemo.java
java RecursionCallCounterDemo
```

Expected output:

```text
n=5 F=5 naiveCalls=15 memoCalls=9 computedStates=6 cacheHits=3
n=10 F=55 naiveCalls=177 memoCalls=19 computedStates=11 cacheHits=8
PASS
```

### 20.2. Understanding Each Column

**`naiveCalls`:** every node in the naive tree, including repeated subcalls to the same `fib(k)`.

**`memoCalls`:** every entry into `memoized`, including cache hits.

**`computedStates`:** states absent from cache and computed for the first time. For `n=10`, states `0..10` yield 11 states.

**`cacheHits`:** times `memoized` returned a cached value without expanding subtrees.

In this implementation, `memoCalls = computedStates + cacheHits` because every method entry classifies cleanly as **hit** or **miss**. Notice base cases 0 and 1 are also stored on first visit.

### 20.3. Why Limit the Demo to `n<=30`?

This is a **teaching program for counting calls**, avoiding `n=40` where naive recursion executes over 331 million calls. Demonstrating asymptotic growth needs no huge machine cost; counters on small `n` reveal the pattern cleanly. The demo bound differs from Fibonacci's `long` limit `n<=92`.

### 20.4. Call Counts Are Architectural Metrics, Not Runtime Benchmarks

Two programs with the **same call count** can vary greatly in runtime due to allocations, data layout, JIT optimization, branch prediction, and memory access. Conversely, fewer calls can cost more if hash/copy overhead dominates. True performance measurement requires proper workloads, warm-up, controlled environments, and benchmarking tools; this lesson **makes no millisecond claims**.

### 20.5. Metric Isolation Between Runs

Each invocation creates a fresh `Metrics` instance; there is no shared `static long calls` leaking counts across runs or racing under concurrency. Placing counters inside a pure function introduces side effects; here the counter is a pedagogical instrument kept **scoped away** from the mathematical return value.

## 21. A Flowchart for Diagnosing Repeated Computation

```text
    Has recursion?
        |
        v
    Identify exact state key
        |
        v
    Draw top call-tree levels
        |
        +---- Repeated node keys?
        |        |
        |       Yes --> Identical results on repeat?
        |                  |
        |                  +-- Yes --> Memo / tabulation / local reuse
        |                  |
        |                  +-- No  --> Side-effect dependent;
        |                               fix contract/key first
        |
        +---- No  --> Inspect branch sizes & combine work
                         |
                         +-- Balanced? --> Level-by-level tree analysis
                         |
                         +-- Skewed?   --> Recurrence using actual sizes
        |
        v
    Evaluate stack, cache, overflow, mutation,
    parallelism, and tests
```

### 21.1. Identify the State Key First

Examples:

- Fibonacci: key is `n`.
- Grid paths: key is `(r,c)` plus **grid version** if obstacles can vary.
- Exponentiation: key is `(base,exponent)`, though squaring reuses a **local half** inside one node.
- Merge sort: key cannot be `size` alone because slice contents/ranges differ.
- Quicksort: key is slice content and partition choice; repeated states are not the root problem in skewed-pivot worst cases.

### 21.2. Distinguish Types of Cost Bottlenecks

| Cost Type | Symptom | Appropriate Intervention |
| --- | --- | --- |
| **Repeated states** | Recomputing identical `fib(k)` | Memoization, tabulation |
| **Skewed splits** | Quicksort `n → n−1 → ...` | Pivot/partition/hybrid strategy |
| **Heavy combine** | Each node spends `n²` work | Improve combine operation |
| **Deep stack** | Tail recursion on huge list | Loop or trampoline if appropriate |
| **Oversized cache** | Many states rarely reused | Bound keys/states, rolling tabulation, eviction |
| **Task overhead** | Forking tiny tasks | Cutoff threshold / grain size tuning |

An algorithm can suffer from **multiple bottlenecks simultaneously**. Optimize only after identifying which cost dominates, instead of blindly throwing a `HashMap` at the code.

## 22. Common Misconceptions When Analyzing Recursion

| Misconception | Why It Fails | Better Reasoning |
| --- | --- | --- |
| "Recursion is always slow." | Recursive binary search is \(O(\log n)\). | Analyze recurrence and local work. |
| "Halving means \(O(\log n)\)." | Two `n/2` calls yield \(\Theta(n)\) nodes; merge sort takes \(n\log n\). | Count **executed branches**, not depth alone. |
| "Two child calls means \(O(2^n)\)." | If size halves per call, total nodes can be \(O(n)\). | Combine branching factor and size reduction. |
| "Two branches mean overlapping subproblems." | Merge sort's halves cover disjoint data. | Compare state keys, not sizes. |
| "Same `n` means cacheable." | Two arrays of equal length hold different elements. | Keys must identify the actual problem. |
| "Memoization makes everything polynomial." | State spaces can still be \(2^n\). | Count distinct states and transitions. |
| "Memoization ensures each method runs once." | Cache hits still enter the method to look up. | Separate misses, hits, and call counts. |
| "Memoization is always faster." | Hash/lookup/allocation carry overhead. | Weigh overlap against computation cost. |
| "Caching by result equals caching by state." | Distinct states can return identical outputs. | Key strictly by input state. |
| "`fib(1)` and `fib(2)` share the same value so they match." | They are distinct recurrence states. | Distinguish output equality from state identity. |
| "Naive Fibonacci uses exponential stack." | Only one active DFS path sits on stack: \(O(n)\) depth. | Separate total work from live frames. |
| "Memoized Fibonacci uses \(O(1)\) stack." | Top-down still recurses down the longest branch. | Use iteration to eliminate stack depth. |
| "JVM optimizes tail calls automatically." | Java gives no TCO guarantee. | Use loops for huge depths. |
| "`long` prevents overflow." | `F(93)` overflows `long`; products overflow silently. | Check bounds and use `Math.*Exact` or `BigInteger`. |
| "\(O(n)\) BigInteger additions means \(O(n)\) total time." | Multi-word addition grows with bit length. | Specify the bit-cost model. |
| "Master theorem applies to Fibonacci." | Subproblems shrink by `n−1` and `n−2`, not `n/b`. | Use custom recurrence methods. |
| "Master theorem needs no checks." | Case 3 needs regularity; form must match. | Verify `a, b, f`, and assumptions. |
| "Quicksort is always `n log n`." | Skewed pivots give \(\Theta(n^2)\) worst case. | Distinguish expected, best, and worst cases. |
| "Slow quicksort repeats the same state." | Cost comes from lopsided linear partitions. | Fix pivot/algorithm selection. |
| "Merge sort has `log` depth so `log` time." | Every level does \(n\) total work. | Sum work across \(\log n\) levels. |
| "Merge sort needs \(O(n\log n)\) buffer space." | A reusable buffer takes \(O(n)\) heap plus \(\log n\) stack. | Separate heap footprint from total work. |
| "Bottom-up always computes fewer states." | It can fill unreachable entries in sparse grids. | Prefer top-down for sparse reachability. |
| "Array caches are always safe." | Sentinels collide with valid results; huge indices OOM. | Use visited flags or bounded keys. |
| "Valid recurrence implies termination." | Missing decreasing measure or base case loops forever. | Prove termination separately. |
| "Right cost recurrence proves right answers." | A buggy merge can still run in `n log n`. | Prove correctness and complexity separately. |
| "Forking all branches speeds up execution." | Task overhead and repeated states hurt runtime. | Analyze cutoff, work/span, independence. |
| "`ConcurrentHashMap` stops all duplicate work." | Needs atomic protocols; risks contention/cycles. | Design in-flight coordination carefully. |
| "Memoizing effectful functions preserves behavior." | Cache hits skip side effects. | Cache only per appropriate behavioral contract. |
| "`final` makes cache key objects immutable." | Final references can point to mutable internals. | Enforce deep immutability/ownership. |
| "Call count is a runtime benchmark." | Calls differ in work and allocations. | Measure real workloads alongside theory. |
| "Recursion trees are just sketches." | Level-by-level summation is a powerful tool. | Multiply nodes × local work per level. |
| "A DAG with \(V\) nodes always runs in \(O(V)\)." | Each state can explore many edges. | Count edges \(E\) and per-node work too. |
| "Snapshot caches solve transactions." | Keys, versions, and commits still need consistency. | Enforce versions/atomicity at boundaries. |
| "Caching fixes a buggy algorithm." | Cache simply stores wrong results faster. | Establish recurrence, base cases, and invariants first. |
| "Same function name means same inputs." | Code might read globals, clock, or RNG. | Include all dependencies in keys or isolate pure core. |

## 23. Practice Exercises with Solutions

These exercises focus on **node count, depth, local work, state overlap, correctness preconditions, cache design, and testing**. Some snippets describe recurrences for analysis rather than executing exponential runs on large `n`.

### Exercise 1 — Single Recursive Branch

```java
static int countDown(int n) {
    if (n <= 0) return 0;
    return 1 + countDown(n - 1);
}
```

**Question:** For `n≥0`, how do call count and stack depth grow?

**Answer:** There are \(n+1\) calls including `countDown(0)`. Time is \(\Theta(n+1)\) and stack is \(\Theta(n+1)\). Each step makes one branch with constant per-node work, with no repeated states during a single descending run.

### Exercise 2 — Depth Is Not Total Nodes

A full binary tree halves size at every branch down to `n=1`, starting at `n=16`. **Question:** How many levels, leaves, and nodes does it have?

**Answer:** 5 levels numbered 0–4, 16 leaves, and \(2\cdot16-1=31\) total nodes. Edge depth from root to leaf is 4. If each node performs \(O(1)\) work, total work is \(\Theta(16)\), not \(\Theta(\log 16)\).

### Exercise 3 — Merge Sort Recurrence

**Question:** Why is merge sort not \(2T(n/2)+O(1)\)?

**Answer:** Because merging processes all elements from both halves, requiring \(\Theta(n)\) local work for an \(n\)-element range. The true recurrence is \(2T(n/2)+\Theta(n)\), solving to \(\Theta(n\log n)\) for balanced splits.

### Exercise 4 — Total Work per Level

For \(T(n)=2T(n/2)+n\) with \(n=2^k\), how much total local work happens at each internal level?

**Answer:** Level \(i\) has \(2^i\) nodes doing \(n/2^i\) work each, totaling \(n\). Across \(k\) internal levels plus \(\Theta(n)\) leaves, total work is \(\Theta(n\log n)\).

### Exercise 5 — Two Branches Without `n log n`

For \(T(n)=2T(n/2)+1\), what is the asymptotic solution?

**Answer:** \(\Theta(n)\), since a full binary tree down to unit leaves has \(2n-1\) nodes and each node spends only constant work with no linear merge.

### Exercise 6 — Root Work Dominates

For \(T(n)=2T(n/2)+n^2\), what is the total time complexity?

**Answer:** \(\Theta(n^2)\). Level \(i\) work is \(n^2/2^i\), whose geometric sum is bounded by a constant multiple of \(n^2\).

### Exercise 7 — Binary Search Recurrence

**Question:** Ascending binary search explores only one half per step; what is its recurrence and how much stack does iterative binary search use?

**Answer:** \(T(n)=T(n/2)+\Theta(1)\), running in \(O(\log(n+1))\) time; iterative binary search uses \(O(1)\) auxiliary space. No memoization is needed because discarded halves are never revisited.

### Exercise 8 — Lower Bound with Duplicates

```text
sorted = [1, 3, 3, 7]
target = 3
```

**Question:** What does `lowerBound` from this lesson return?

**Answer:** It returns `1`, the first index holding `≥ 3`. A generic binary search returning an arbitrary match might return `2`; proper invariants are required when the first index is contracted.

### Exercise 9 — Does the Master Theorem Apply to Fibonacci?

**Answer:** Not in the standard form \(aT(n/b)+f(n)\), because Fibonacci uses `T(n-1)` and `T(n-2)`. Specialized analysis on linear recurrences yields \(\Theta(\varphi^n)\) under constant per-node cost.

### Exercise 10 — How Many Calls for `fib(5)`?

**Answer:** 15 calls, from \(C(0)=C(1)=1\), \(C(n)=1+C(n-1)+C(n-2)\). Only 6 distinct states (`0..5`) exist, proving states are recomputed repeatedly.

### Exercise 11 — Proving the Call-Count Formula

Given \(C(n)=1+C(n-1)+C(n-2)\) with \(C(0)=C(1)=1\), **question:** relate it to `F(n)`.

**Answer:** Let \(D(n)=C(n)+1\); then \(D(n)=D(n-1)+D(n-2)\) with \(D(0)=D(1)=2\). Hence \(D(n)=2F(n+1)\), so \(C(n)=2F(n+1)-1\). For example, `n=10` gives \(2F(11)-1=2\cdot89-1=177\).

### Exercise 12 — State Count in Memoized Fibonacci

**Question:** Computing `F(20)` from an initially empty cache requires evaluating at most how many distinct states?

**Answer:** 21 states (`0..20`). Each state is **expanded/computed once**, taking \(O(n)\) time with constant-time `long` arithmetic. **Method calls** can exceed 21 due to cache hits.

### Exercise 13 — Memoization and Call Stack

**Question:** Does memoized Fibonacci have \(O(1)\) auxiliary space because results are cached?

**Answer:** No. Under top-down recursion, the cache uses \(O(n)\) space and the call stack reaches \(O(n)\). If only `F(n)` is needed, iteration uses two variables and \(O(1)\) auxiliary space within the numeric domain.

### Exercise 14 — Choosing a Valid Sentinel

```java
long[] cache = new long[n + 1];
java.util.Arrays.fill(cache, -1L);
```

**Question:** Why is `-1L` valid for nonnegative Fibonacci, yet unsafe for functions that can return negative values?

**Answer:** Fibonacci outputs are always `≥ 0`, so `-1` never occurs validly. For functions capable of returning `-1`, the cache cannot distinguish "uncomputed" from "computed `-1`," causing recomputation or errors. Use a separate `boolean[]` or a Map checking key presence.

### Exercise 15 — Repeated `pow` Call

```java
long a = power(x, n / 2);
long b = power(x, n / 2);
return a * b;
```

**Question:** Should these two calls use a global cache?

**Answer:** First compute **once locally** into `long half = power(x,n/2)` and return `half*half`. When `n` halves, the single-branch version makes \(O(\log(n+1))\) calls, whereas two branches make \(\Theta(n)\) calls. Global caching adds unnecessary complexity.

### Exercise 16 — Power with Odd Exponent

**Question:** From `powerExact(3,13)`, which exponents are visited and what is the result?

**Answer:** `13 -> 6 -> 3 -> 1 -> 0`. Unwinding yields `3^1=3`, `3^3=27`, `3^6=729`, `3^13=1,594,323`. Only \(O(\log 13)\) calls execute since each step halves the exponent.

### Exercise 17 — `0^0` Convention

**Question:** What does `powerExact(0,0)` return, and is that universally expected in mathematics/applications?

**Answer:** It returns `1L` via the `exponent == 0` base case. That is an **implementation convention**, not universally mandated across every domain. Rejecting `0^0` requires explicit validation and tests beforehand.

### Exercise 18 — Merge Sort Cost

**Question:** For an array of length 64, how many halving levels exist (including leaves), and why isn't total work \(O(64^2)\)?

**Answer:** 7 levels (0 through 6, leaves of size 1). Each merge level processes roughly 64 elements across 6 internal levels, giving \(\Theta(64\log_2 64)\) total work rather than quadratic. In general, that is \(n\log n\).

### Exercise 19 — Does `sortedCopy` Mutate Its Input?

```java
int[] source = {3, 1, 2};
int[] result =
    MergeSortDivideConquerDemo.sortedCopy(source);
```

**Answer:** No; `sortedCopy` clones `source` and mutates only the clone and buffer. Afterward `source` remains `[3,1,2]` and `result` is `[1,2,3]`. Note `result` is still a caller-owned **mutable array** rather than an immutable collection.

### Exercise 20 — Quicksort Adversarial Pivot

**Question:** If every partition produces segments `0` and `n−1` with `cn` work per call, what is the total cost?

**Answer:** \(T(n)=T(n-1)+\Theta(n)\), summing \(n+(n-1)+\cdots+1=\Theta(n^2)\). This comes from skewed recursion/bad pivots, not necessarily repeated subproblems.

### Exercise 21 — Quicksort Worst-Case and Stack

**Question:** Why can quicksort throw `StackOverflowError` on huge arrays if pivots stay skewed?

**Answer:** Branch depth reaches \(\Theta(n)\); naive recursion keeps \(\Theta(n)\) stack frames. Choosing better pivots/partitions or recursing on the smaller half and looping on the larger reduces stack depth, though worst-case time still requires analysis.

### Exercise 22 — How Many States in Grid Paths?

**Question:** In `countPaths(3,4)` keyed by `(row,col)`, at most how many states lie within the bounding rectangle?

**Answer:** \((3+1)(4+1)=20\) possible states including borders. An implementation memoizing only interior cells can **store fewer entries**; 20 is the domain upper bound. Keying by `row` alone fails because distinct columns yield distinct counts.

### Exercise 23 — Path Count on a Small Grid

**Question:** How many paths exist from `(0,0)` to `(2,2)` moving only right or down?

**Answer:** \(\binom42=6\) paths. Both `pathsMemo(2,2)` and `pathsIterative(2,2)` return `6`. `(0,3)` has only one boundary path, returning `1`.

### Exercise 24 — Why Does Bottom-Up Grid Use One Row?

**Question:** Inside `dp[c] += dp[c-1]`, what do those two values represent right when read?

**Answer:** `dp[c]` still holds the path count of the **previous row, same column**; `dp[c-1]` already holds the **current row, previous column**. Sweeping left to right preserves the recurrence in place; reversing sweep direction without updating invariants breaks the result.

### Exercise 25 — Is Caching by Size Enough?

Two slices both have length 4:

```text
left  = [5, 1, 4, 3]
right = [9, 0, 8, 2]
```

**Question:** Can `mergeSort(segment)` be cached by key `segment.length`?

**Answer:** No. Equal-length slices hold **different contents**, yielding different outputs. `n` only parameterizes time analysis; memo keys must capture state/data affecting results, plus version if mutable.

### Exercise 26 — Work and Span

An algorithm splits into two independent halves and then merges **sequentially** in \(\Theta(n)\). **Question:** Even if both halves fork, is ideal parallel critical-path time necessarily \(O(\log n)\)?

**Answer:** No. From \(D(n)=D(n/2)+\Theta(n)\), span is \(\Theta(n)\) due to sequential merges along the dependency chain. Work stays \(\Theta(n\log n)\). Forking child tasks does not erase the sequential merge cost.

### Exercise 27 — Memoizing Impure Callbacks

```java
// Hypothetical function:
// int f(int n) { return n + currentBonus.get(); }
```

**Question:** Is caching by `n` valid if `currentBonus` changes?

**Answer:** No, because the same `n` can produce different outputs. Include a bonus snapshot/version in the key or compute purely with `(n,bonus)`, caching locally within a snapshot if appropriate. `AtomicInteger` provides concurrency semantics, not purity.

### Exercise 28 — Mutable Keys

```java
Map<List<String>, Long> cache = new HashMap<>();
List<String> key = new ArrayList<>(List.of("A"));
cache.put(key, 1L);
key.add("B");
```

**Question:** Why can a subsequent `cache.get(key)` fail to retrieve the stored value?

**Answer:** `List.hashCode` changes with elements; `HashMap` placed the entry into a bucket based on the hash at `put` time. Mutating keys breaks hash/equality stability. Always use immutable key snapshots or proper value objects.

### Exercise 29 — Memoization and Edge Count

A DAG has 100 distinct states, each inspecting 1,000 \(O(1)\) transitions. Can we conclude total memoized time is \(O(100)\)?

**Answer:** No. Transitions still execute: roughly \(100\times1000=100,000\) steps beyond lookup overhead. Total cost scales as \(O(V+E)\) with \(V=100\) and \(E\) up to 100,000. Memoizing each state once **does not eliminate per-state transition work**.

### Exercise 30 — Choosing Solutions for Three Workloads

Given three problems:

1. Compute the 90th Fibonacci number as `long`.
2. Sort a huge primitive array with tightly constrained auxiliary memory.
3. Evaluate a recurrence on a grid packed with obstacles where few states are reachable.

**Sample answers:**

1. Use iterative Fibonacci with \(O(n)\) time and \(O(1)\) extra space; `F(90)` fits in `long`. For much larger `n`, use `BigInteger`/alternative algorithms and analyze bit complexity.
2. Check sorting and memory contracts: \(O(n)\)-buffer merge sort may violate memory bounds; consider in-place algorithms or standard library sorts balancing stability, worst-case guarantees, and mutation rules. Never assume quicksort is always safe if worst-case matters.
3. Top-down memoization keyed by position plus obstacle-grid version/identity evaluates only reachable states; watch recursion depth and state count on huge grids.

The common thread is **inspecting problem structure and output requirements first** before choosing recursion, caching, or loops.

## 24. Checklist for Analyzing a Recursive or Divide-and-Conquer Algorithm

### 24.1. Correctness and Termination

1. **Is the problem state completely specified?** Indices, data slices, configuration, version?
2. **Does a measure strictly decrease in every recursive call?** Prevents infinite recursion.
3. **Do base cases cover empty/minimal inputs?** Not just `n=1` when `n=0` can arrive.
4. **Is every child branch strictly smaller than its parent?** Account for odd sizes and floor/ceil.
5. **Does combining preserve the invariant?** Sorted order, sums, path counts, stability.
6. **Is there an inductive correctness argument?** Not merely a handful of tests.
7. **Are domain errors separated from overflow errors?** Avoid silent numeric corruption.
8. **Does input have preconditions?** Sortedness for binary search, valid comparators.
9. **Must inputs remain untouched?** Choose local cloning/mutation or explicit ownership.
10. **Is output mutable or immutable by contract?** Do not infer immutability from `final`.

### 24.2. Recurrences and Recursion Trees

11. **What does \(n\) measure?** Element count, bits, length, state count?
12. **How many child calls actually execute?** Do not count unexecuted syntactic branches.
13. **What is each child's size?** `n-1`, `n/2`, or pivot-dependent?
14. **Does per-node local work exclude child costs?** Avoid double-counting.
15. **Is the tree balanced or skewed?** Depth cannot be guessed solely from branch count.
16. **How many nodes sit at level \(i\)?** Roughly \(2^i\) for binary splits.
17. **What is local work per node at level \(i\)?** E.g., \(n/2^i\) for merge.
18. **Does level work stay constant, grow, or shrink?** Identify the dominant level.
19. **Are leaf costs included?** Especially when leaf work rivals internal work.
20. **Does the Master theorem genuinely fit?** Check `a, b, f`, regularity, and edge cases.
21. **Have you avoided forcing Fibonacci into \(aT(n/b)\)?** Respect theorem hypotheses.
22. **Have you separated tight bounds \(\Theta\) from loose bounds \(O\)?** E.g., Fibonacci \(\Theta(\varphi^n)\) is tighter than \(O(2^n)\).
23. **Are worst-case, expected, and average cases separated?** Crucial for quicksort.

### 24.3. Repeated States and Memoization

24. **Have you drawn top levels and highlighted repeated keys?** E.g., repeated `fib(3)` and `fib(2)`.
25. **Do keys capture all dependencies?** Never key by length if contents differ.
26. **Did you distinguish state equality from output equality?** `F(1)=F(2)` are distinct states.
27. **How many distinct states exist?** \(O(n)\), \(O(rc)\), \(O(2^n)\), or more?
28. **How many transitions per state?** Total time includes edges \(E\) and per-state work.
29. **Are cache hits frequent enough to justify overhead?** Avoid cargo-cult caching.
30. **Can repeated calls within a single expression just use a local variable?** Like squaring half-powers.
31. **Could sentinel values collide with valid outputs?** Use explicit visited flags when needed.
32. **Are cache keys immutable with stable `equals`/`hashCode`?** Avoid mutable keys.
33. **Could callers mutate cached objects via aliasing?** Return immutable snapshots or copy.
34. **Is cache scope appropriate?** Per-call, per-session, per-version, or global.
35. **Are memory bounds and eviction enforced?** Avoid unbounded heap retention.
36. **Is the function pure enough to cache?** Watch for globals, clocks, RNG, and I/O.
37. **Should keys carry versions or policies?** Prevent stale reads.

### 24.4. Memory Costs and Concurrency

38. **Have you separated total calls, stack depth, and heap usage?** Three distinct quantities.
39. **Could JVM tail-call elimination be missing?** Never depend on unguaranteed TCO.
40. **Can tabulation roll one or two rows?** Saves memory when dependencies allow.
41. **Can results overflow `int`/`long`?** Use checked arithmetic or `BigInteger`.
42. **Did you account for `BigInteger` bit complexity?** Addition count is not full bit time.
43. **Are `StackOverflowError` or `OutOfMemoryError` risks checked?** Account for depth and state volume.
44. **Are branches truly independent before parallelizing?** Avoid unsynchronized shared writes.
45. **Is there a task cutoff threshold?** Avoid tiny-task scheduling overhead.
46. **Did you check both work and span?** Sequential merges limit parallel speedup.
47. **Do shared caches coordinate concurrency properly?** `ConcurrentHashMap` alone is not business-level exactly-once.

### 24.5. Testing and Operations

48. **Are base, singleton, and odd-sized cases tested?** Catch off-by-one splits.
49. **Do naive, memoized, and iterative variants agree?** Cross-check recurrences.
50. **Are call/state counts checked on small inputs?** Catch redundant work early.
51. **Are merge sort outputs checked for both order and multiset preservation?** Look beyond tiny smoke cases.
52. **Is `lowerBound` tested with duplicates, missing targets, and boundary positions?** Verify invariants.
53. **Are `0^0`, negative exponents, and overflow cases tested?** Clarify numeric contracts.
54. **Are mutable keys and version changes tested?** Prevent subtle cache bugs.
55. **Are optimizations backed by real workload measurements?** Beyond raw call counts.
56. **Do compared implementations uphold identical semantics/validation?** Never trade correctness for speed.
57. **Are instrumentation counters kept separate from pure cores?** Avoid hidden side effects.
58. **Is the choice between top-down and bottom-up documented?** Explain state reachability, stack, and memory.
59. **Is the exact bottleneck targeted clearly stated?** Repeated states, skewed splits, combine work, or cache overhead.
60. **Are input and resource limits documented?** Expose domains, complexities, and failure modes clearly.

## 25. Summary and Final Mental Model

### 25.1. A Decision Flow

```text
                          Problem
                             |
                      Has recurrence?
                             |
                             v
                    Identify state key
                             |
                             v
                   Prove base / step
                             |
                             v
                  Draw small call tree
                             |
                 +-----------+-----------+
                 |                       |
          Many duplicate keys?     No duplicate keys?
                 |                       |
                Yes                      |
                 v                       v
          Pure + stable key?    Count branch sizes,
                 |              combine work, levels
                 v                       |
       Memoization / tabulation          |
                 |                       |
                 +-----------+-----------+
                             |
                             v
                 Sum time + stack + heap + I/O
                             |
                             v
               Test correctness & failure modes
                             |
                             v
                   Select implementation
```

### 25.2. Five Comparisons Worth Remembering

| Scenario | Correct Reasoning |
| --- | --- |
| Naive Fibonacci | Repeated states → giant call tree → \(\Theta(\varphi^n)\) |
| Memoized Fibonacci | Each `n` computed once → \(O(n)\) states, \(O(n)\) stack |
| Iterative Fibonacci | Same recurrence keeping two values → \(O(n)\) time, \(O(1)\) space |
| Binary search | One half explored per step → \(O(\log n)\) time |
| Merge sort | Two disjoint halves, \(O(n)\) merge per level → \(O(n\log n)\) |
| Skewed-pivot quicksort | `n−1` branch, linear partition → \(O(n^2)\) worst case |
| Power by squaring | One `e/2` call reused twice in expression → \(O(\log e)\) calls |

### 25.3. "Repeated Computation Cost" Must Be Defined by State

Same subproblem means **identical meaningful inputs determining the output**, not:

- Two variables with the same name.
- Two slices of the same length.
- Two calls happening to return the same number by coincidence.
- Two callbacks reading mutable memory at different times.

Conversely, two `fib(3)` calls genuinely represent the same subproblem because Fibonacci is a deterministic mathematical function of `n`. That is where storing results is both safe and effective.

### 25.4. Direct Connection to Functional Thinking

**Pure functions** allow caching states without worrying about clocks or globals; **immutable data** keeps keys and cached values stable; **higher-order functions** supply comparators, reducers, and policies without coupling divide-and-conquer logic to concrete types; **composition** builds pipelines from independent steps; **recursion** expresses structural decomposition; and **lazy evaluation** / runtime optimizations require never relying on exact callback counts for mandatory side effects.

Meanwhile, an observably pure implementation can still use local mutable buffers for efficiency—just as merge sort clones inputs and only mutates internal buffers. What matters is **data ownership and output contract integrity**, not an absolute dogma banning local variables.

### 25.5. Conclusion

The **call tree** reveals **how much work** an algorithm performs, while the **state graph** reveals how many **distinct results** truly need computation. The gap between those two views explains why a tiny recursive definition can crawl, why memoization sometimes transforms performance, and why two-branch divide-and-conquer algorithms like merge sort stay efficient.

To analyze a recursive function, derive the **recurrence from actual work**, sum **local work level by level**, mark **repeated states**, and examine **stack, heap, overflow, concurrency, and side effects**. When subproblems are independent, choose balanced splitting and clean combining. When identical states recur across branches, consider memoization or tabulation. When a single child state is needed twice inside one node, a single local variable suffices.

**Core takeaway:** recursion is neither fast nor slow by nature; performance emerges from **tree shape, per-node cost, and state reuse**. Understanding all three lets you move from "code that works on small `n`" to designs that are **semantically sound, cost-predictable, and scalable within real resource bounds**.
