# Dynamic Programming, State, and Overlapping Subproblems

> **Chapter:** Algorithm Design  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations from computational thinking, information representation, logic, and algorithms to data structures and complexity; connecting to programs operating on operating systems, networks, databases, and real-world problems.

Suppose you need to count the number of ways to climb a 40-step staircase when each step advances 1 or 2 stairs. You could use recursion: the number of ways to reach step 40 equals the ways to reach step 39 plus the ways to reach step 38. Yet implemented naively, the computer recomputes the ways to reach step 38, 37, 36, … many times over. **Dynamic programming** (DP) exploits a key observation: many branches of a solution actually ask **the exact same subproblem**.

Dynamic programming is not simply “using an array” or “replacing recursion with a loop.” It is an **algorithm design method**: choose a state that captures the subproblem accurately, define the transitions between states, solve each needed state once, and reuse the result. Efficiency depends on the **number of distinct states**, the **cost per transition**, and the **order in which dependencies are solved**.

After this lesson, you can:

1. Distinguish **overlapping subproblems** from **optimal substructure**.
2. Design **DP state**, transition recurrence, base cases, computation order, and where the final answer resides.
3. Apply both **memoization** (top-down recursive caching) and **tabulation** (bottom-up table filling).
4. Explain why Fibonacci, minimum coin change, 0/1 knapsack, and longest common subsequence suit DP.
5. Prove correctness via induction or table-filling invariants.
6. Analyze complexity from the state space, transitions per state, and result storage.
7. Recognize common pitfalls: under-specified states, confusing 0/1 with unbounded variants, wrong traversal direction, and double counting.

## 1. From Recursion to Overlapping Subproblems

Consider the Fibonacci sequence:

\[
F(0)=0,\qquad F(1)=1,\qquad
F(n)=F(n-1)+F(n-2)\ \text{for }n\ge2.
\]

The initial terms are **0, 1, 1, 2, 3, 5, 8, 13…**. A direct recursive implementation:

~~~python
def fib_naive(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n < 2:
        return n
    return fib_naive(n - 1) + fib_naive(n - 2)
~~~

To compute `fib_naive(5)`, the main calls form a tree:

~~~text
                          F(5)
                   /                 \
                F(4)                 F(3)
              /      \              /    \
           F(3)      F(2)         F(2)  F(1)
          /    \     /    \       /    \
       F(2)   F(1) F(1) F(0)   F(1)  F(0)
      /    \
   F(1)   F(0)
~~~

Calls to **F(3)**, **F(2)**, and smaller states appear across multiple branches. They are not different problems just because they come from different call sites: for the same argument `n`, the Fibonacci result is identical.

### 1.1. What Are Overlapping Subproblems?

A problem has **overlapping subproblems** when decomposing it asks to solve **the exact same subproblem multiple times**. Each subproblem must be identified by sufficient information to determine its answer, called its **state**.

In Fibonacci:

- State: a single integer `n`.
- Output of state: `F(n)`.
- Dependencies: `n-1` and `n-2`.
- Total distinct states needed to compute `F(N)`: **N+1** states `0..N`.

A call tree may contain vastly many **occurrences**, while the number of **distinct** states is only linear in N. DP exploits exactly that gap.

### 1.2. Not Every Recursion Needs Dynamic Programming

A tree traversal that visits each node once does not necessarily recompute any subproblem. When subproblems are **disjoint**, caching results may bring no benefit worth the memory cost.

For instance, merge sort splits an array into non-overlapping halves at each level; in its standard implementation, each segment is processed once along a fixed divide-and-conquer tree, without repeated calls on the **exact same segment**. Thus, “uses recursion” is not a sufficient criterion for DP.

## 2. Two Properties to Identify: Overlap and Substructure

**Overlapping subproblems** answers: “Are we solving the exact same question repeatedly?”

**Optimal substructure** answers: “When optimizing, can an optimal solution to the larger problem be built from optimal solutions to suitably defined subproblems?”

For example, to find the **fewest coins** summing to `A`, if the last coin has denomination `c`, the remaining amount `A-c` must be formed using the **fewest coins** possible. Otherwise, swapping in a better sub-solution would improve the overall solution, contradicting optimality. This justifies writing the coin-change recurrence.

However, DP is not restricted to **optimization** problems. DP also handles:

- **Counting** ways: ways to climb stairs, number of paths.
- **Existence checks:** can a subset sum to a target?
- **Computing optimal values:** fewest coins, maximum knapsack value.
- **Solution reconstruction:** backtracking choices that led to a concrete plan.
- **Aggregating probabilities or expected values** when states and dependencies fit.

For counting problems, the key is not “optimal substructure” in an extremum sense, but **decomposing the count into disjoint subproblems whose counts can be reused without double counting**.

### 2.1. A State Must Carry Enough Information

You cannot reuse a cached value merely because two calls “look similar.” If the answer depends on **current index**, **remaining capacity**, and **items already used**, yet the cache key holds only capacity, two distinct subproblems get conflated into one.

Good DP design answers:

1. **Which two situations count as the exact same state?**
2. **Given that state, is the answer completely determined?**
3. **From this state, which smaller or already-computed states does it transition from?**
4. **Do the transitions cover all valid possibilities while avoiding double counting?**

## 3. Workflow for Designing a DP Algorithm

Rather than guessing a formula immediately, follow verifiable steps:

| Step | Question | Artifact |
|---|---|---|
| 1. Specification | What are valid inputs and expected outputs? | Pre/postconditions, edge cases |
| 2. State | Which parameters define a subproblem? | E.g., `dp[i]`, `dp[i][w]` |
| 3. Meaning | What does each table cell represent **precisely**? | One unambiguous sentence |
| 4. Choices | What possibilities exist at the last step or current decision? | Take/skip, step 1/2, last coin |
| 5. Transition | How is the current state built from sub-states? | Recurrence relation |
| 6. Base cases | What are the answers for the smallest subproblems? | `dp[0]`, first row/column |
| 7. Ordering | Are dependent states already solved before use? | Memoized recursion or loop order |
| 8. Final answer | Which cell holds the final result? | `dp[n]`, `dp[n][W]`, … |
| 9. Proof | Are all valid plans covered accurately? | Induction / invariant |
| 10. Cost | How many states and transitions per state exist? | Time, memory, feasibility limits |

**The single most important sentence** is Step 3. If you cannot express `dp[i][j]` in one precise sentence with all conditions included, the transition formula risks solving a different problem than requested.

### 3.1. Visualizing as a State Dependency Graph

Each state is a vertex; if computing state A needs state B, draw an arrow from A to B. For Fibonacci:

~~~text
F(5) ──→ F(4) ──→ F(3) ──→ F(2) ──→ F(1)
  │         │         │         └────→ F(0)
  │         │         └────────────────→ F(1), F(2)
  │         └──────────────────────────→ F(2), F(3)
  └────────────────────────────────────→ F(3)
~~~

This is a **dependency graph**, not a call tree: each distinct state appears only once. Arrows point toward smaller states, so we can evaluate them bottom-up or via memoized recursion. In standard DP problems, dependencies must be ordered **without unresolved dependency cycles**, typically forming a directed acyclic graph (DAG).

## 4. Two Ways to Implement DP: Memoization and Tabulation

### 4.1. Top-Down: Recursive Caching (*Memoization*)

~~~python
from functools import lru_cache


def fibonacci_memo(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    @lru_cache(maxsize=None)
    def solve(k: int) -> int:
        if k < 2:
            return k
        return solve(k - 1) + solve(k - 2)

    return solve(n)


assert fibonacci_memo(10) == 55
~~~

Once `solve(8)` is computed, subsequent calls to `solve(8)` read directly from cache. For non-negative N:

- There are **N+1** states that may need computation.
- Each state does constant-cost addition and cache lookup in a simple integer-arithmetic model.
- Time is **O(N)** and cache memory is **O(N)**, excluding Fibonacci value bit lengths.
- Recursion stack depth can reach **O(N)**, so huge N can hit Python's recursion limit even though the math is well-defined.

**Note:** cache keys must fully capture the state; if results depend on mutable external data, reusing stale cached answers is unsafe.

### 4.2. Bottom-Up: Table Filling (*Tabulation*)

~~~python
def fibonacci_table(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n < 2:
        return n

    dp = [0] * (n + 1)
    dp[1] = 1
    for i in range(2, n + 1):
        dp[i] = dp[i - 1] + dp[i - 2]
    return dp[n]


assert fibonacci_table(0) == 0
assert fibonacci_table(1) == 1
assert fibonacci_table(10) == 55
~~~

At iteration `i`, both `dp[i-1]` and `dp[i-2]` are already computed. This follows a **topological order** of dependencies. In basic operations, time is **O(N)** and table memory is **O(N)**.

### 4.3. Space Optimization When Only Two Prior States Are Needed

~~~python
def fibonacci_rolling(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


assert fibonacci_rolling(0) == 0
assert fibonacci_rolling(1) == 1
assert fibonacci_rolling(10) == 55
~~~

Holding only `a=F(k)` and `b=F(k+1)` per step uses **O(1) auxiliary integer variables**. That does not mean **bit** memory stays O(1): for large N, Fibonacci numbers grow rapidly in digit length.

### 4.4. Choosing Top-Down or Bottom-Up?

| Criterion | Top-Down with Memoization | Bottom-Up Tabulation |
|---|---|---|
| Starting point | Start from target state, recurse to subproblems | Start from base cases, fill in order |
| States computed | Typically only **visited** states | Usually fills the whole designed table |
| Code style | Close to the recursive recurrence | Requires specifying dependency order |
| Memory | Cache + call stack | Table; often supports rolling arrays |
| Risks | Recursion depth limit, incomplete cache keys | Wrong loop order, faulty initialization |
| Correctness | Based on the same recurrence | Based on the same recurrence |

There is no universal rule that “top-down is always slower” or “bottom-up is always better.” Evaluate **how many states are actually reached**, call overhead, and dependency structure.

## 5. Stair-Climbing Count Example: State and Final Step

**Problem:** given N stairs; each move climbs **1 or 2 stairs**, without exceeding stair N. How many distinct **step sequences** reach exact stair N? N=0 is allowed, with **one empty sequence** by convention.

### 5.1. Choosing the State

\[
dp[i]=\text{number of valid step sequences to reach exact stair }i.
\]

For \(i\ge2\), the final step reaching stair i must be either:

- Coming from stair \(i-1\) via a **1-step** move.
- Coming from stair \(i-2\) via a **2-step** move.

These two groups are **disjoint** because their last step sizes differ, and together they cover all valid sequences. Hence:

\[
dp[0]=1,\quad dp[1]=1,\quad
dp[i]=dp[i-1]+dp[i-2]\quad(i\ge2).
\]

| Stair i | 0 | 1 | 2 | 3 | 4 | 5 |
|---:|---:|---:|---:|---:|---:|---:|
| Ways `dp[i]` | 1 | 1 | 2 | 3 | 5 | 8 |

For N=3, the three sequences are **[1,1,1]**, **[1,2]**, and **[2,1]**. `[1,2]` and `[2,1]` are **two distinct ways** because step order differs.

### 5.2. Python Code

~~~python
def count_stair_ways(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be non-negative")

    dp = [0] * (n + 1)
    dp[0] = 1
    for i in range(1, n + 1):
        dp[i] += dp[i - 1]
        if i >= 2:
            dp[i] += dp[i - 2]
    return dp[n]


assert count_stair_ways(0) == 1
assert count_stair_ways(1) == 1
assert count_stair_ways(3) == 3
assert count_stair_ways(5) == 8
~~~

Time is **O(N)**, table size **O(N)** integers. If only the final stair count is needed without tracing, keeping two previous variables works just like Fibonacci.

### 5.3. When Must the Formula Change?

If a stair is **blocked**, `dp[i]` must be 0 at that stair; if each move can climb **1, 2, or 3** stairs, add `dp[i-3]` for large enough i. If the question asks for “**fewest steps**” instead of “**how many ways**,” summing counts is wrong: you must use **minimum** instead.

**Choosing the right aggregation operator** is central to constructing DP recurrences.

## 6. Minimum Coin Change: Optimal Substructure and a Greedy Counterexample

**Specification:** given **positive** integer coin denominations `coins` (each usable **unlimited times**) and a non-negative integer `amount`. Find the **minimum number of coins** summing to `amount`, or return `None` if impossible. No per-coin supply limit applies.

### 6.1. Why Can Greedy Fail?

Suppose denominations are **[1, 3, 4]**, target **6**:

- Pick largest first: 4, then 1, then 1 → **3 coins**.
- Pick 3 and 3 → **2 coins**, strictly better.

The rule “always take the largest usable coin” is **not optimal for all coin systems**. This counterexample shows why multiple choices must be evaluated.

### 6.2. Designing State and Recurrence

\[
dp[a]=\text{minimum number of coins to make amount }a.
\]

Set `dp[0]=0`. If amount a is unreachable, represent it as `dp[a]=+\infty`. For \(a\ge1\):

\[
\boxed{
dp[a]=1+\min_{\substack{c\in coins\\c\le a}}dp[a-c].
}
\]

By convention, \(\min\) over an empty feasible set is \(+\infty\), and \(1+\infty=\infty\). Every valid way to form a uses some last coin c, leaving remainder a−c. If the remainder's coin count were suboptimal, replacing it with a better sub-solution would shrink the whole sum, so optimal subproblem solutions apply.

Sample states for `coins=[1,3,4]`:

| Amount a | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| Min coins | 0 | 1 | 2 | 1 | 1 | 2 | 2 |

At a=6, taking c=3 yields `1+dp[3]=2`, beating c=4 yielding `1+dp[2]=3`.

### 6.3. Implementation and Solution Reconstruction

~~~python
def min_coins(coins: list[int], amount: int):
    """Return (min_coin_count, coin_list) or None if impossible."""
    if type(amount) is not int or amount < 0:
        raise ValueError("amount must be a non-negative integer")
    if any(type(c) is not int or c <= 0 for c in coins):
        raise ValueError("coin denominations must be positive integers")

    inf = amount + 1  # Larger than any finite coin count possible.
    dp = [inf] * (amount + 1)
    chosen = [None] * (amount + 1)
    dp[0] = 0

    for a in range(1, amount + 1):
        for c in coins:
            if c <= a and dp[a - c] != inf:
                candidate = dp[a - c] + 1
                if candidate < dp[a]:
                    dp[a] = candidate
                    chosen[a] = c

    if dp[amount] == inf:
        return None

    used = []
    left = amount
    while left > 0:
        c = chosen[left]
        used.append(c)
        left -= c
    return dp[amount], used


assert min_coins([1, 3, 4], 6) == (2, [3, 3])
assert min_coins([4, 6], 7) is None
assert min_coins([], 0) == (0, [])
~~~

**Why is `inf=amount+1` safe here?** Every coin has a positive integer value, so any valid way to make a>0 uses at most a coins; a finite solution never needs `amount+1` coins. This is a sentinel exceeding every valid optimum, not true mathematical infinity.

**Complexity:** if \(A=\text{amount}\) and \(C=|\text{coins}|\), there are **A+1** states checking up to C denominations each, giving \(O(AC)\) time and \(O(A)\) memory for the DP and trace tables. Note that this is **pseudo-polynomial** in the numeric value A: writing A in binary takes only \(O(\log A)\) bits. Do not claim the algorithm runs in polynomial time in input bit length.

### 6.4. Why Require Positive Denominations?

Allowing denomination **0** lets `a -> a-0` depend on the state itself; **negative** denominations create dependencies outside the table bounds. Under this specification, we **reject** non-positive coins. Input preconditions are not minor details—they ensure transitions go strictly to smaller states in a valid order.

## 7. Coin Change Counting: Must Clarify Whether Order Matters

Minimum coin change asks for the **smallest count**. Another variant asks **how many ways** exist to form amount A. That question is still ambiguous because:

- **Ordered sequences**: `[1,2]` and `[2,1]` are **two ways**.
- **Unordered combinations**: both lists represent **one coin combination**.

With coins `[1,2]` and amount 3:

| Convention | Ways | Result |
|---|---|---:|
| Ordered | `[1,1,1]`, `[1,2]`, `[2,1]` | 3 |
| Unordered combinations | three 1s; one 1 and one 2 | 2 |

### 7.1. Counting Ordered Coin Sequences

~~~python
def count_ordered(coins: list[int], amount: int) -> int:
    dp = [0] * (amount + 1)
    dp[0] = 1
    for a in range(1, amount + 1):
        for c in coins:
            if c <= a:
                dp[a] += dp[a - c]
    return dp[amount]


assert count_ordered([1, 2], 3) == 3
~~~

At each a, we partition by the **last coin** c, counting ordered sequences separately. The illustrative function assumes `amount` is a non-negative integer and `coins` holds **distinct positive integers**; validate inputs if not guaranteed.

### 7.2. Counting Unordered Coin Combinations

~~~python
def count_combinations(coins: list[int], amount: int) -> int:
    dp = [0] * (amount + 1)
    dp[0] = 1
    for c in coins:
        for a in range(c, amount + 1):
            dp[a] += dp[a - c]
    return dp[amount]


assert count_combinations([1, 2], 3) == 2
~~~

Here, each coin denomination is processed in a **fixed outer-loop order**. During updates, `dp[a]` represents combinations using only **the coin types processed so far**. Putting coins in the outer loop avoids recounting the same multiset in different permutations.

Both snippets look like a simple swap of `for` loops, yet their **DP state meanings differ completely**. Never flip loop order without re-checking the state definition and problem contract.

## 8. 0/1 Knapsack: States Need an Item-Index Dimension

**Problem:** given N items, item i has positive weight `weights[i]` and non-negative value `values[i]`. A knapsack holds at most W weight units. Each item can be chosen **at most once**. Find the maximum total value achievable.

Example:

| Item | Weight | Value |
|---|---:|---:|
| A | 2 | 4 |
| B | 3 | 5 |
| C | 4 | 7 |

With W=5, choosing **A+B** has weight 5 and value **9**. Choosing C gives 7; taking A twice is forbidden.

### 8.1. Why Is `dp[w]` Alone Insufficient to Describe the Subproblem?

When deciding on an item, we need to know **which items are still allowed**. If we only ask “best value for capacity w” without fixing which items are available, we could accidentally reuse an item multiple times.

A 2D state makes the restriction explicit:

\[
dp[i][w]=\text{maximum value using only the first }i
\text{ items, with max capacity }w.
\]

Cases:

- **Skip item i:** value `dp[i-1][w]`.
- **Take item i**, if \(weight_i\le w\): value \(dp[i-1][w-weight_i]+value_i\).

Hence:

\[
dp[i][w]=
\begin{cases}
dp[i-1][w],&weight_i>w,\\
\max\!\left(dp[i-1][w],\ dp[i-1][w-weight_i]+value_i\right),
&weight_i\le w.
\end{cases}
\]

Base cases: **`dp[0][w]=0`** for all w from 0 to W; **`dp[i][0]=0`** when all item weights are positive. Final answer: **`dp[N][W]`**.

Referencing only row **i−1** in both branches guarantees item i is **never taken twice**.

### 8.2. 2D Table Implementation

~~~python
def knapsack_01(weights: list[int], values: list[int], capacity: int) -> int:
    if len(weights) != len(values):
        raise ValueError("weights and values must have equal lengths")
    if type(capacity) is not int or capacity < 0:
        raise ValueError("capacity must be non-negative")
    if any(type(w) is not int or w <= 0 for w in weights):
        raise ValueError("weights must be positive integers")
    if any(type(v) is not int or v < 0 for v in values):
        raise ValueError("values must be non-negative integers")

    n = len(weights)
    dp = [[0] * (capacity + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        w_i = weights[i - 1]
        v_i = values[i - 1]
        for w in range(capacity + 1):
            dp[i][w] = dp[i - 1][w]
            if w_i <= w:
                dp[i][w] = max(
                    dp[i][w],
                    dp[i - 1][w - w_i] + v_i,
                )
    return dp[n][capacity]


assert knapsack_01([2, 3, 4], [4, 5, 7], 5) == 9
assert knapsack_01([], [], 10) == 0
assert knapsack_01([2], [4], 1) == 0
~~~

With \(N\) items and integer capacity W, there are \((N+1)(W+1)\) states, each checking at most two options, giving **O(NW)** time and **O(NW)** memory. This too is **pseudo-polynomial in W**.

### 8.3. 1D Space Optimization and the Iteration-Order Trap

~~~python
def knapsack_01_compact(weights, values, capacity):
    dp = [0] * (capacity + 1)
    for item_weight, item_value in zip(weights, values):
        for w in range(capacity, item_weight - 1, -1):
            dp[w] = max(
                dp[w],
                dp[w - item_weight] + item_value,
            )
    return dp[capacity]


assert knapsack_01_compact([2, 3, 4], [4, 5, 7], 5) == 9
~~~

This compact helper assumes inputs satisfy the previous contract. **Iterating w downward** ensures `dp[w-item_weight]` still holds the value **before processing the current item**, so each item is used at most once.

Iterating `w` **upward** in the same array lets cells just updated with the current item be reused immediately, turning the algorithm into **unbounded knapsack** for positive weights. A tiny change in loop direction completely alters the state semantics.

## 9. Longest Common Subsequence: DP on Two Prefixes

**Problem:** given two strings X and Y. Find the length of their **longest common subsequence** (LCS). A **subsequence** preserves relative order without **requiring characters to be contiguous**.

Example:

- X = `"ABCDEF"`.
- Y = `"ACE"`.
- LCS = `"ACE"`, length **3**.

Do not confuse **subsequence** with **substring** (contiguous slice): in X, A, C, and E are not adjacent, yet still form a subsequence.

### 9.1. Defining the State

\[
dp[i][j]=\text{length of LCS of }X[:i]\text{ and }Y[:j].
\]

If either prefix is empty, no non-empty common subsequence exists:

\[
dp[0][j]=0,\qquad dp[i][0]=0.
\]

If the last characters of the prefixes match, an LCS can include that shared character; the standard recurrence is:

\[
dp[i][j]=
\begin{cases}
dp[i-1][j-1]+1,&X[i-1]=Y[j-1],\\
\max(dp[i-1][j],dp[i][j-1]),&X[i-1]\ne Y[j-1].
\end{cases}
\]

When the last characters differ, a common subsequence cannot end with **both of those characters paired at the end**. Hence at least one of the two end characters is omitted, leaving two smaller prefix subproblems.

### 9.2. Python Code and Reconstructing One LCS

~~~python
def lcs(x: str, y: str) -> str:
    m, n = len(x), len(y)
    dp = [[0] * (n + 1) for _ in range(m + 1)]

    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if x[i - 1] == y[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
            else:
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])

    result = []
    i, j = m, n
    while i > 0 and j > 0:
        if x[i - 1] == y[j - 1]:
            result.append(x[i - 1])
            i -= 1
            j -= 1
        elif dp[i - 1][j] >= dp[i][j - 1]:
            i -= 1
        else:
            j -= 1

    return "".join(reversed(result))


assert lcs("ABCDEF", "ACE") == "ACE"
assert lcs("", "ABC") == ""
assert len(lcs("ABCD", "ACBD")) == 3
~~~

**Complexity:** the table has \((m+1)(n+1)\) cells, each computed in constant time under unit-cost character comparison, yielding **O(mn)** time and **O(mn)** memory. If only the **length** is needed without reconstructing the string, keeping two rows cuts memory to **O(min(m,n))** with suitable orientation.

**Reconstruction is not always unique.** For X=`"ABCD"`, Y=`"ACBD"`, multiple LCS strings of length 3 exist; do not require every valid implementation to return the exact same string unless the spec only asks for **any** LCS (or fixes a tie-breaker).

## 10. Grid Paths: DP as Counting on a DAG

**Problem:** given a grid of R rows and C columns where some cells may be blocked. Starting from the top-left corner, moving only **right** or **down**, count valid paths to the bottom-right corner without stepping on blocked cells.

Choose the state:

\[
dp[r][c]=\text{number of valid paths from start to cell }(r,c).
\]

A path into cell \((r,c)\) must arrive from the **cell above** or the **cell to the left**, and these two final-step choices are disjoint. If a cell is blocked, `dp[r][c]=0`; if the start cell is unblocked, `dp[0][0]=1`. For remaining cells:

\[
dp[r][c]=dp[r-1][c]+dp[r][c-1],
\]

treating contributions from outside the grid as 0.

~~~python
def count_grid_paths(blocked: list[list[bool]]) -> int:
    if not blocked or not blocked[0]:
        return 0
    rows, cols = len(blocked), len(blocked[0])
    if any(len(row) != cols for row in blocked):
        raise ValueError("grid must be rectangular")

    dp = [[0] * cols for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            if blocked[r][c]:
                continue
            if r == 0 and c == 0:
                dp[r][c] = 1
            else:
                above = dp[r - 1][c] if r > 0 else 0
                left = dp[r][c - 1] if c > 0 else 0
                dp[r][c] = above + left
    return dp[rows - 1][cols - 1]


grid = [
    [False, False, False],
    [False, True,  False],
    [False, False, False],
]
assert count_grid_paths(grid) == 2
assert count_grid_paths([[True]]) == 0
assert count_grid_paths([[False]]) == 1
~~~

For a 3×3 grid with the center blocked, only two perimeter paths remain: all the way right then down, or all the way down then right. States depend only on top and left neighbors, so iterating top-to-bottom, left-to-right is a valid order.

If moves allow **up, down, left, right** and revisiting cells, the state graph contains cycles. That path-counting recurrence no longer applies directly: paths can be infinite if loops are allowed, or states must track the **set of visited cells** if revisits are forbidden. **Changing movement rules changes the problem and required state.**

## 11. Proving DP Correctness: Induction Along Dependency Order

A DP algorithm is not correct merely because the table finishes filling. You must prove that **the recurrence accurately captures the solution** and **evaluation order never reads uncomputed states**.

Example proving `dp[a]` for **minimum coin change**:

**Base case:** for a=0, using 0 coins is valid and optimal, so `dp[0]=0`. No plan uses negative coins.

**Inductive hypothesis:** assume the table has accurately computed the optimal count or marked infeasibility for all amounts **strictly less than a**.

**Inductive step:** any valid plan summing to a>0 has a last coin of denomination c>0. Removing it leaves a valid plan for a−c. By hypothesis, `dp[a-c]` is the minimum coins needed for a−c. Any plan ending with c needs at least `dp[a-c]+1` coins; conversely, if a−c is reachable, appending coin c to an optimal plan for a−c yields a valid plan of `dp[a-c]+1` coins. Taking the minimum over all valid c yields the exact optimum for a. If no branch is reachable, a is impossible.

Because `a-c<a` for positive c, all dependent states are already finalized as a increases. By induction, the table is right for all `0..A`, and `dp[A]` is the required answer.

### 11.1. Correctness Proof Template for DP

1. **Base cases:** smallest states match their definitions.
2. **Coverage:** every valid solution for the current state falls into at least one transition case.
3. **No double counting (when counting):** summed groups must be **pairwise disjoint**.
4. **Local optimality over subproblems:** min/max genuinely selects across the exact subproblem results.
5. **Dependency order:** all referenced states are already finalized before updating the current state.
6. **Final output:** the returned cell matches the specification's question.

On an acyclic dependency graph, induction can follow **topological order** instead of a single numeric index. On 2D tables, induction commonly runs over `i+j`, element counts processed, or row-major/column-major order.

## 12. Complexity Analysis via State Count and Transitions

A useful estimation rule:

\[
\boxed{
\text{DP Runtime}\ \approx\
\sum_{\text{computed state }s}
\text{cost of processing transitions for }s.
}
\]

If there are S states and each evaluates up to K constant-cost transitions, runtime is bounded by **O(SK)**. Memory reflects stored state values and any reconstruction metadata. Adjust this formula if a single transition performs expensive work, such as copying long strings or big-integer arithmetic.

| Problem | State | State Count | Transitions/State | Time | Typical Memory |
|---|---|---:|---:|---|---|
| Fibonacci | `dp[i]` | O(N) | Constant | O(N) | O(N), or O(1) auxiliary vars |
| Stairs 1/2 | `dp[i]` | O(N) | 2 | O(N) | O(N), reducible to O(1) |
| Min coin change | `dp[a]` | O(A) | C coins | O(AC) | O(A) |
| 0/1 Knapsack | `dp[i][w]` | O(NW) | 2 | O(NW) | O(NW), reducible to O(W) |
| LCS | `dp[i][j]` | O(mn) | ≤2 | O(mn) | O(mn) for direct trace |
| Grid paths | `dp[r][c]` | O(RC) | ≤2 | O(RC) | O(RC), or O(C) for count only |

### 12.1. State Count Differs from Bit-Length Input Size

A table with A entries indexed by amount **A** becomes huge when A is in the billions, even though A takes only ~30 bits in binary. Likewise, O(NW) knapsack becomes impractical when W is gigantic.

Never call an \(O(NW)\) algorithm “polynomial in input size” without specifying **how W is encoded**. Under binary encoding of numeric inputs, such algorithms are **pseudo-polynomial**.

### 12.2. Space Optimization Is Not Always Free

Keeping only a few rows reduces memory while computing **optimal lengths or values**, yet if users require **solution reconstruction**, you may have to:

- Store **backtracking decisions** for every state.
- Accept **recomputing** portions of the table.
- Use divide-and-conquer / low-memory reconstruction techniques (like Hirschberg's algorithm) for specific problems.

Hence “O(1) or O(W) memory” holds only when specifying **what is stored** and **what output is required**.

## 13. When Is DP Not the Right Tool?

Before building a DP table, check whether a simpler or faster approach fits:

- **Closed-form / fast exponentiation:** Fibonacci can be computed via matrix exponentiation or fast doubling in \(O(\log N)\) arithmetic operations under standard assumptions; O(N) DP is not the only way.
- **Provably correct greedy:** for certain coin systems or problem structures, local choices reach optimality; DP is unnecessary when a simpler proved method exists.
- **Non-overlapping divide and conquer:** avoid caching subproblems visited only once.
- **State space too huge for tables:** look for other algorithms, state compression, approximations, or structural exploitation.
- **Incomplete state:** caching wrong keys produces wrong results; fix state definitions before memoizing.
- **Cyclic dependencies:** analyze ordering, redefine states, or use graph/cycle-handling algorithms instead of arbitrary table iteration.

DP is a **family of techniques**, not a single data structure or mandatory hammer for every optimization problem.

## 14. Common DP Design and Implementation Mistakes

| Mistake | Consequence | Self-Check |
|---|---|---|
| Missing state parameter | Reuses solutions from different subproblems | Write one exact sentence defining `dp[...]` |
| Ignoring preconditions | Non-shrinking dependencies or invalid table | Validate input domain and units |
| Wrong `dp[0]` | Corrupts every value derived from base case | Test N=0, A=0, empty strings |
| Using min instead of addition | Solves minimization instead of counting ways | Confirm output type: min/max/count/existence |
| Double counting | Two branches count the same solution | Are partitions by last choice disjoint? |
| Confusing ordered vs. unordered | Counts `[1,2]` and `[2,1]` wrong per contract | Clarify whether order matters |
| Wrong inner-loop direction | Reuses same item in 0/1 knapsack | For 1D array, iterate capacity **downward** |
| Reading uncomputed states | Result depends on dummy initial values | Draw dependency arrows, pick topological order |
| Failing to mark impossible states | Treats 0 as a valid optimum | Use clear sentinels like `None` or `inf` |
| Returning the wrong cell | Fills table right, reads wrong state | Record answer cell right during design |
| Memoizing across mutable data | Cache returns stale results | Include data version in key or clear cache |
| Misjudging complexity | Assumes O(1)/cell while copying long strings | Analyze the **true** cost per transition |

### 14.1. Distinguish `0`, `None`, and `inf`

In optimization/counting problems, these three mean different things:

- **0** can be a valid answer: minimum coins for amount 0 is 0; paths to a blocked cell is 0.
- **`None`** can represent “no solution exists” at the function interface.
- **\(+\infty\)** or a large sentinel can mark unreachable states in a minimization DP table.

Never use `0` to mean “unsolved” when **0 can be a valid answer** without an accompanying visited flag; especially in memoization, that causes redundant recomputation or logic bugs.

### 14.2. Store the Question, Not Just the Number

Staring at `dp[3][5]=9` without knowing what the indices mean will not tell you whether it is right or wrong. In knapsack, the full sentence is:

> Using at most **the first 3 items** and max capacity **5**, the maximum total value is **9**.

Whenever doubting a recurrence, translate the **left-hand side** and every term on the **right-hand side** into plain language. If both sides no longer ask the same kind of question, the formula has drifted off the problem.

## 15. Connecting DP to Operating Systems, Networks, and Databases

### 15.1. Data Structures and Caching

Memoization stores **(state_key, result)** pairs in a hash table or array. While it applies **caching to avoid recomputation**, not every application cache is dynamic programming. HTTP or query caches store prior responses without a **recurrence relation for an optimization/counting problem**.

Choosing the cache structure affects lookup cost and memory. Dense small integer states suit arrays; sparse multi-parameter tuple states suit dictionaries.

### 15.2. Operating Systems and Resource Management

A scheduler might use DP for a **specific variant** such as choosing non-overlapping jobs maximizing profit (*weighted interval scheduling*). State tracks best profit over a prefix sorted by finish time; include/exclude transitions yield DP.

Yet **not all OS scheduling uses DP**: real-time, multicore, preemptive priority, and operational constraints demand other models and algorithms. Always define the exact problem and state first.

### 15.3. Computer Networks and Routing

On a **directed acyclic graph**, shortest paths can be computed in topological order by relaxing outgoing edges from earlier vertices. Each vertex is a state; edges form dependencies. That is DP on a DAG.

On general graphs with cycles, topological order does not exist. Routing algorithms like Dijkstra or Bellman–Ford rely on their own assumptions and invariants. For instance, interpreting Bellman–Ford by edge count (“best path using at most k edges”) has a DP structure, yet negative edges, negative cycles, and iteration counts must still be handled accurately.

### 15.4. Databases and Query Optimization

Query optimizers often use DP to select **join orders**. A state represents a subset of joined tables and the lowest estimated cost plan for that subset; splitting the subset forms subproblems.

For N tables there can be up to **\(2^N\)** subsets, so caching avoids duplicate work without **making the problem inherently small**. Production DBMSs apply search bounds, cost models, statistics, and product-specific heuristics. DP's output quality depends on **cost-model accuracy**—it does not guarantee the fastest physical execution on every hardware setup.

## 16. Self-Practice Exercises

**Exercise 1 — Identify overlapping subproblems.** Draw the direct recursive calls for `F(4)`. Which state appears multiple times? How many distinct results are stored if memoization saves states 0 through 4?

**Exercise 2 — Two implementation directions.** Write the Fibonacci recurrence and base cases, and explain why bottom-up needs only two variables instead of a full array.

**Exercise 3 — Stair climbing.** How many step sequences reach exact stair 4 using steps of 1 or 2? List all sequences to verify. Why does the problem define 1 way for N=0?

**Exercise 4 — Minimum coin change.** With denominations `[1,3,4]` and amount 6, compare greedy against DP. What is `dp[6]`, and which last coin yields the optimal answer?

**Exercise 5 — Impossible states.** With denominations `[4,6]`, can amount 7 be formed? Why shouldn't `dp[7]` default to 0?

**Exercise 6 — Ordered vs. combinations.** With `coins=[1,2]` and `amount=4`, compute the number of **ordered sequences** and **unordered combinations**. Explain why the counts differ.

**Exercise 7 — 0/1 Knapsack.** Given items `(weight,value)=(2,4),(3,5),(4,7)` and W=5, what is the optimum? Why can't we pick the weight-2 item twice?

**Exercise 8 — Array traversal bug.** In 1D space-optimized 0/1 knapsack, why does iterating capacity **upward** reuse the current item?

**Exercise 9 — LCS.** Find the LCS length of `"ABCDEF"` and `"ACE"`, and name an LCS. Why is it not necessarily a substring of the first string?

**Exercise 10 — Correctness proof.** State the base case, inductive hypothesis, and inductive step for `dp[a] = 1 + min(dp[a-c])` in minimum coin change.

**Exercise 11 — Pseudo-polynomial complexity.** A 0/1 knapsack instance has N=30 and W=1,000,000. What does the O(NW) state count imply for memory, even though W fits in ~20 binary bits?

**Exercise 12 — Real-world system.** An SQL optimizer picks a join order across tables. Propose a DP state meaning, general transition, and one practical limitation.

**Exercise 13 — Follow the formula, don't guess.** In grid path counting, if the start cell is blocked, how many paths exist? If unlimited backward revisiting is permitted, why does considering only above and left fail?

**Exercise 14 — Spot the state bug.** Someone writes 1D `dp[w]` for 0/1 knapsack, loops w upward, and gets a value higher than optimal. Explain the semantic error and how to fix it.

### Answers and Verification Hints

1. `F(4)` calls `F(3)` and `F(2)`; `F(3)` calls `F(2)`, so `F(2)` appears at least twice. Distinct states from `F(0)` to `F(4)` total **5**.
2. \(F(0)=0,F(1)=1,F(n)=F(n-1)+F(n-2)\). Each new value depends only on the two immediately preceding values, so updating `(a,b)` avoids storing full history.
3. **5** sequences: `[1,1,1,1]`, `[1,1,2]`, `[1,2,1]`, `[2,1,1]`, `[2,2]`. For N=0, **one empty sequence** acts as the counting base case.
4. Greedy picks `4+1+1` (3 coins); DP picks `3+3` (2 coins). Thus `dp[6]=2`, with last coin 3.
5. **7 cannot be formed** using sums of 4 and 6. The state must be marked **impossible**, e.g. `inf`, never 0 since 0 coins is the valid answer for amount 0.
6. Ordered: **5** sequences (`1111`, `112`, `121`, `211`, `22`). Unordered: **3** combinations (four 1s; two 1s and one 2; two 2s).
7. Pick items of weight 2 and 3 for value **4+5=9**. The 0/1 rule allows each item at most once, so picking the same item twice violates the selection constraint.
8. Iterating upward lets `dp[w-weight]` already reflect the current item, counting that item again. Iterating **downward** preserves prior-row values.
9. LCS is **`ACE`**, length **3**. It is a subsequence of `ABCDEF` because A, C, E preserve order without being adjacent.
10. Base `dp[0]=0`; assume all amounts `< a` are solved accurately or marked impossible; any plan for a has a last coin c and uses an optimal plan for a−c. Taking min over valid c gives the optimum, or impossible if none applies.
11. The 2D table holds about **31×1,000,001 ≈ 31 million cells**, demanding heavy memory. That illustrates pseudo-polynomial scaling: runtime and memory depend directly on the **numeric value W**, not just W's bit length.
12. State can be the **set of already-joined tables**, storing best estimated cost and plan; transitions merge disjoint sub-plans. Up to \(2^N\) subsets and many join trees make the space explode quickly; results also rely on statistics and cost-model accuracy.
13. **0 paths** if the start cell is blocked. When revisits are allowed, paths can cycle; cells may depend back on themselves or infinitely many walks may exist, breaking DAG DP.
14. Upward iteration inadvertently solved **unbounded knapsack** instead of **0/1 knapsack**. Fix by iterating `w` **downward from W to item weight** or keeping a 2D `dp[i][w]` table.

## 17. Self-Assessment Checklist

- [ ] I recognize when the **exact same subproblem** is solved repeatedly.
- [ ] I distinguish **overlapping subproblems**, **optimal substructure**, and **ordinary recursion**.
- [ ] I can state the exact meaning of every `dp[...]` state.
- [ ] I have identified all **choices** and written a complete recurrence without missing cases.
- [ ] I know clearly whether aggregation uses **min**, **max**, **addition**, or **existence**.
- [ ] I understand empty/0 base cases and how impossible states are represented.
- [ ] I can pick a valid dependency order or use memoization with complete keys.
- [ ] I understand the difference between **counting ordered sequences** and **counting combinations**.
- [ ] I know why 1D space-optimized 0/1 knapsack iterates capacity downward.
- [ ] I can prove a DP formula by induction and identify which cell holds the answer.
- [ ] I can estimate state counts, transitions, memory, and identify **pseudo-polynomial** bounds.
- [ ] I know when to optimize memory and when to keep the table for reconstruction.
- [ ] I do not confuse DP with generic caching, greedy, or arbitrary divide and conquer.

**Key takeaway:** Dynamic programming turns repetitive subproblem solving into **defining states – writing transitions – computing each needed state once – reusing results**. That design is sound only when **states carry sufficient information**, transitions **capture valid choices accurately**, and base cases and evaluation order are **consistent**. Mastering these elements equips you to solve and analyze counting, optimization, and data-processing problems, from core algorithms to scheduling, routing, and query optimization in production systems.
