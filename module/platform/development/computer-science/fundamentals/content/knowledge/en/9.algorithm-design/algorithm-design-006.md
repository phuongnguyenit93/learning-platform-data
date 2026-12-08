# Memoization and Tabulation in Dependency Order

Suppose you want to count paths from the top-left corner to the bottom-right corner of a grid, moving only **right** or **down**. You could enumerate every path and count them, yet many branches reach the exact same cell and recompute the number of paths from that cell onward. Instead of recomputing repeatedly, you can **store each subproblem's result** and reuse it wherever needed.

This is the core idea of **dynamic programming** (DP). Two major implementation styles are **memoization** (often called *top-down*) and **tabulation** (often called *bottom-up*). Both exploit the dependency structure among subproblems, differing in **when states are computed**, **traversal order**, and **which states are stored**.

In computer science fundamentals, this topic connects directly to recursion, mathematical induction, directed acyclic graphs, data structures, complexity, memory management, and practical problems such as scheduling, routing, cost optimization, and sequence analysis.

## Learning Objectives

After this lesson, you can:

1. Spot repeated subproblems and explain how caching results reduces computation.
2. Design **states**, **recurrence relations**, **base cases**, and **dependency orders** for a DP problem.
3. Translate a recurrence into two implementations: top-down memoization and bottom-up tabulation.
4. Build trace tables, draw dependency graphs, and prove an evaluation order valid.
5. Analyze state counts, transitions, and memory; apply space optimization without breaking dependencies.
6. Distinguish dynamic programming from plain recursion, greedy strategies, system caches, and full combinatorial search.

## 1. Foundational Idea: One Subproblem Result Reused Many Times

Consider the Fibonacci sequence defined by:

$$
F(0)=0,\qquad F(1)=1,\qquad
F(n)=F(n-1)+F(n-2)\quad(n\ge 2).
$$

To compute `F(5)` directly, we need `F(4)` and `F(3)`. Yet `F(4)` also needs `F(3)` and `F(2)`. If every call performs fresh computation, `F(3)` is computed repeatedly:

```mermaid
flowchart TD
    F5["F(5)"] --> F4["F(4)"]
    F5 --> F3a["F(3)"]
    F4 --> F3b["F(3) recomputed"]
    F4 --> F2["F(2)"]
    F3a --> F2a["F(2)"]
    F3b --> F2b["F(2) recomputed"]
```

The diagram shows only part of the call tree; further base branches are omitted for clarity. Notice that **the same state `F(k)` appears across multiple branches**.

Instead of treating each **function call** as a brand-new problem, treat each `k` as **one unique subproblem**. Once `F(k)` is computed, store it so future requests simply look it up.

### Two Properties That Often Signal Dynamic Programming

- **Overlapping subproblems:** multiple branches need the answer to the same state. Storing results avoids recomputation.
- **Suitable substructure (*optimal substructure* for optimization):** an optimal answer for a larger state can be built from optimal answers for smaller states via a sound recurrence. For counting or value evaluation, the broader concept is **computability from well-defined subproblem results**.

Both properties are helpful indicators, not a license to apply DP mechanically. First verify that **states capture sufficient information** and the **recurrence is genuinely valid**. If two distinct situations get mapped to the same key despite having different answers, caching spreads errors everywhere.

### Recursion, Memoization, and Tabulation

| Approach | Mechanism | What Can Happen |
| --- | --- | --- |
| Plain recursion | Calls subfunctions whenever needed | Same state gets recomputed many times |
| Recursion + memoization | Checks whether state is already cached before computing | Each needed state is typically solved once |
| Tabulation | Chooses an order where sub-results are ready first, then fills a table | Avoids recursive call frames; may compute unused states |

**Common thread:** both DP approaches must obey **the exact same valid dependency model**. Adding memoization cannot fix a broken recurrence.

## 2. Dynamic Programming Design Recipe

A DP design workflow can follow six questions.

### Step 1 — What Does a State Represent?

A **state** is the minimal information sufficient to determine a subproblem's answer.

For example, `dp[i]` might mean:

- Number of ways to reach sum `i`.
- Minimum cost to reach sum `i`.
- Fibonacci value at index `i`.

These three meanings are **not interchangeable**, even though all use the name `dp[i]`. Write the verbal definition before writing formulas.

For multi-factor problems, states have multiple dimensions: `dp[r][c]` as path count to row `r`, column `c`; `dp[i][w]` as optimal value using a prefix of items within capacity `w`.

### Step 2 — What Does a State Depend On?

Write the recurrence relation:

$$
dp[s] = \operatorname{Combine}\bigl(dp[p_1],dp[p_2],\ldots,\text{data at }s\bigr).
$$

States `p_1,p_2,\ldots` are called **dependencies** of `s`. Every dependency must represent a smaller subproblem or a state resolved earlier in a valid order.

### Step 3 — What Are the Base Cases?

**Base cases** are states whose answers are known directly without applying the general formula. They serve as the **starting points for table filling** or **stopping points for recursion**.

For example, `F(0)=0`, `F(1)=1`. Omitting either can cause wrong results or infinite recursion.

### Step 4 — In What Order Should States Be Computed?

To compute `dp[s]`, every value referenced by its formula must **already exist**. In memoized recursion, calls automatically walk down to dependencies before returning to the parent. In tabulation, **the programmer must pick a valid iteration order**.

This is the meaning of **“tabulation in dependency order.”** Simply creating an array and looping from 0 to `n` is not always right: the loop order must follow from the **recurrence dependencies**.

### Step 5 — How Should States Be Stored and Represented?

Depending on the problem, use:

- **Array / list** when states are consecutive integers in a compact range.
- **2D table** when states have two indices.
- **Dictionary / map** when only a sparse subset of states is reachable or states are tuples.
- **A few variables** when each state depends only on a small fixed window of preceding states.

### Step 6 — How Is the Answer Read and Proved?

The final answer may be `dp[n]`, `dp[R-1][C-1]`, `max(dp)`, or a combined expression. Show:

1. What the state means accurately.
2. That the recurrence covers all valid cases without double counting or invalid transitions.
3. Base cases are accurate.
4. Evaluation order never reads uninitialized values.
5. The final value matches the problem statement.

## 3. Memoization: Solve On Demand

**Memoization** typically starts at the target state and solves dependent states recursively. Results are stored under a **key uniquely identifying the state**.

### 3.1. From Plain Recursive Fibonacci to Memoized

Plain recursion:

```python
def fib_thuan(n: int) -> int:
    if n <= 1:
        return n
    return fib_thuan(n - 1) + fib_thuan(n - 2)
```

This illustrative function **assumes** `n` is a non-negative integer; calling it on negative inputs violates the contract. Branches `fib_thuan(n-1)` and `fib_thuan(n-2)` repeatedly recompute states, causing call counts to grow exponentially—commonly bounded by `O(2^n)` under constant-cost addition.

Memoized version:

```python
from functools import lru_cache


def fib_ghi_nho(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    @lru_cache(maxsize=None)
    def f(k: int) -> int:
        if k <= 1:
            return k
        return f(k - 1) + f(k - 2)

    return f(n)


print(fib_ghi_nho(6))   # 8
print(fib_ghi_nho(10))  # 55
```

`lru_cache(maxsize=None)` caches results keyed by inner argument `k`. Once `f(3)` finishes, later calls to `f(3)` read straight from cache instead of expanding its subtree again.

With each `k` from 0 to `n` computed at most once, runtime is **`O(n)`** and cache holds **`O(n)`** entries assuming constant-time integer addition. Recursion also uses **`O(n)`** stack depth along this chain, so large `n` can hit Python's recursion limit. Accounting accurately for big integers, addition is no longer unit-cost since `F(n)` grows in bit length with `n`.

### 3.2. Manual Memoization with a Dictionary

A decorator is not mandatory. You can write caching explicitly:

```python
def fib_voi_dict(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    cache: dict[int, int] = {0: 0, 1: 1}

    def tinh(k: int) -> int:
        if k in cache:
            return cache[k]

        ket_qua = tinh(k - 1) + tinh(k - 2)
        cache[k] = ket_qua
        return ket_qua

    return tinh(n)
```

Here, `cache` is **scoped to a single call** of `fib_voi_dict`, preventing stale cross-dataset reuse when context changes. For multi-parameter problems, the **cache key must include every factor determining the result**. For example, `f(i, so_du)` must key on `(i, so_du)` if both affect the answer; keying on `i` alone causes wrong reuse.

### 3.3. Flow of a Memoized Call

```mermaid
flowchart TD
    S["Request to compute state s"] --> C{"Is s already in memo?"}
    C -- "Yes" --> R["Return stored value"]
    C -- "No" --> B{"Is s a base state?"}
    B -- "Yes" --> V["Compute base value"]
    B -- "No" --> D["Compute dependencies via same memoized function"]
    D --> V2["Combine sub-results"]
    V --> M["Store memo[s]"]
    V2 --> M
    M --> O["Return memo[s]"]
```

The diagram assumes dependencies do not form an infinite recursive cycle and every state resolves from simpler ones. If dependency cycles exist, detect and handle them with a suitable model or solver; **adding a cache alone cannot break a cycle**.

## 4. Tabulation: Computing from Dependencies to Target

**Tabulation** orders states explicitly in a valid sequence, initializes base cases, and fills the table. For Fibonacci, since `F(i)` depends only on `F(i-1)` and `F(i-2)`, the order `0,1,2,\ldots,n` is valid.

### 4.1. Bottom-Up Implementation

```python
def fib_lap_bang(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n <= 1:
        return n

    dp = [0] * (n + 1)
    dp[0] = 0
    dp[1] = 1

    for i in range(2, n + 1):
        dp[i] = dp[i - 1] + dp[i - 2]

    return dp[n]


print(fib_lap_bang(6))  # 8
```

At every step `i`, both indices read are **strictly smaller than `i`** and already filled. That is why iterating upward is correct.

### 4.2. Trace Table for `n = 6`

| `i` | `dp[i-2]` | `dp[i-1]` | `dp[i]` | Explanation |
| ---: | ---: | ---: | ---: | --- |
| 0 | — | — | 0 | Base `F(0)` |
| 1 | — | — | 1 | Base `F(1)` |
| 2 | 0 | 1 | 1 | `0+1` |
| 3 | 1 | 1 | 2 | `1+1` |
| 4 | 1 | 2 | 3 | `1+2` |
| 5 | 2 | 3 | 5 | `2+3` |
| 6 | 3 | 5 | 8 | `3+5` |

The table does not rely on call frames in runtime memory; it executes an **explicit evaluation schedule** honoring every dependency edge.

### 4.3. Keeping Only Still-Needed Values: `O(1)` State Slots

With Fibonacci, computing `F(i)` needs only the two immediately preceding values. You do not need the full array if the output is solely `F(n)`:

```python
def fib_hai_bien(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    truoc_hai, truoc_mot = 0, 1
    for _ in range(n):
        truoc_hai, truoc_mot = truoc_mot, truoc_hai + truoc_mot
    return truoc_hai


print(fib_hai_bien(0))  # 0
print(fib_hai_bien(1))  # 1
print(fib_hai_bien(6))  # 8
```

This uses **`O(1)` state variables** and `O(n)` updates. That is `O(1)` **slots/variables** in the fixed-word machine model; it does not mean bit-level memory stays constant as Fibonacci values grow huge.

If the problem requires **printing all values `F(0),\ldots,F(n)`**, you cannot keep only two variables and pretend the entire table exists for random access. Space optimizations must match the **actual output requirements**.

## 5. Dependency Graph: The Essence of Table-Filling Order

Each DP state acts as **a vertex** in a graph. If computing state `v` needs the result of `u`, draw edge **`u → v`**, meaning **`u` must finish before `v`**.

For Fibonacci:

```mermaid
flowchart LR
    F0["F(0)"] --> F2["F(2)"]
    F1["F(1)"] --> F2
    F1 --> F3["F(3)"]
    F2 --> F3
    F2 --> F4["F(4)"]
    F3 --> F4
    F3 --> F5["F(5)"]
    F4 --> F5
```

The diagram shows dependency edges across 0–5; base cases `F(0)` and `F(1)` are known upfront. Since every edge goes from a smaller index to a larger index, ascending index order is valid.

### 5.1. Topological Order, Not Necessarily Numeric Order

In a **directed acyclic graph (DAG)**, there exists a **topological order**: for every edge `u → v`, vertex `u` appears before `v`.

Suppose we have tasks:

```mermaid
flowchart LR
    A["A: 2 hrs"] --> C["C: 4 hrs"]
    B["B: 3 hrs"] --> C
    C --> D["D: 1 hr"]
```

`A` and `B` can finish independently; `C` can start only after both; `D` depends on `C`. Both `A,B,C,D` and `B,A,C,D` are valid topological orders.

With unlimited resources where each task begins as soon as prerequisites finish, **earliest completion time** `t(v)` satisfies:

$$
t(v)=d(v)+\max_{u\in pred(v)}t(u),
$$

with convention `max∅ = 0` for tasks without prerequisites; `d(v)` is duration and `pred(v)` are tasks required before `v`.

| Task | Prerequisites | Duration | Earliest Completion |
| --- | --- | ---: | ---: |
| `A` | None | 2 hrs | 2 hrs |
| `B` | None | 3 hrs | 3 hrs |
| `C` | `A, B` | 4 hrs | `4 + max(2,3) = 7` hrs |
| `D` | `C` | 1 hr | `1 + 7 = 8` hrs |

This is DP on a DAG. Attempting to compute `C` before knowing `t(A)` and `t(B)` lacks required inputs. **Topological order** solves precisely that requirement.

If a prerequisite cycle like `A → B → A` exists, no topological order exists. Under the rule “every prerequisite must finish before its dependent starts,” such a cycle yields no valid schedule. For **other problems with cyclic state graphs**, use dedicated models or algorithms rather than assuming DAG tabulation applies.

### 5.2. Not Every Table Is Filled Left to Right

Valid dependency orders can proceed by:

- Increasing **index**: `dp[i]` depends on `dp[i-1]`.
- Increasing **row/column**: `dp[r][c]` depends on top and left neighbors.
- Increasing **interval length**: `dp[l][r]` depends on shorter intervals.
- **Topological graph order**: each vertex depends on its predecessors.
- **Remaining time/capacity**: check recurrence direction before picking loop direction.

Core rule: **every state referenced by a transition formula must already be ready when the state is computed**.

## 6. 2D Example: Counting Paths on a Grid with Blocked Cells

Given a grid of `R` rows and `C` columns. Cell `0` is passable, `1` is blocked. Starting at `(0,0)`, count valid paths to `(R-1,C-1)` moving only **right** or **down**.

Example:

```text
S   .   .   .
.   #   .   .
.   .   .   T
```

Here `S` is start, `T` is target, and `#` is blocked. Since you cannot move up or left, every path entering `(r,c)` must come from the **cell above** `(r-1,c)` or the **cell to the left** `(r,c-1)`.

### 6.1. State and Formula Design

Define:

> `dp[r][c]` is the **number of valid paths from start to cell `(r,c)`**.

Recurrence relation:

$$
dp[r][c]=
\begin{cases}
0,&\text{if cell }(r,c)\text{ is blocked},\\
1,&\text{if }(r,c)=(0,0)\text{ and start cell is passable},\\
dp[r-1][c]+dp[r][c-1],&\text{remaining passable cells}.
\end{cases}
$$

Out-of-bounds coordinates **contribute 0 by convention**. If either the start or target cell is blocked, the answer is 0. We count paths as integers without storing geometric coordinates for each path.

### 6.2. Filling Order

Each cell depends on **above** and **left**, so we can loop **rows top-to-bottom**, and within each row **columns left-to-right**.

| Row/Col | Col 0 | Col 1 | Col 2 | Col 3 |
| --- | ---: | ---: | ---: | ---: |
| Row 0 | 1 | 1 | 1 | 1 |
| Row 1 | 1 | **0 (blocked)** | 1 | 2 |
| Row 2 | 1 | 1 | 2 | **4 (target)** |

For example: `dp[1][3] = dp[0][3] + dp[1][2] = 1 + 1 = 2` and `dp[2][3] = dp[1][3] + dp[2][2] = 2 + 2 = 4`.

Thus there are **4** valid paths from `S` to `T`.

### 6.3. Python 2D Tabulation

```python
def dem_duong_di(grid: list[list[int]]) -> int:
    if not grid or not grid[0]:
        return 0

    rows, cols = len(grid), len(grid[0])
    if any(len(row) != cols for row in grid):
        raise ValueError("Grid must be rectangular")
    if any(type(cell) is not int or cell not in (0, 1)
           for row in grid for cell in row):
        raise ValueError("Each cell must be integer 0 or 1")

    dp = [[0] * cols for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == 1:
                dp[r][c] = 0
            elif r == 0 and c == 0:
                dp[r][c] = 1
            else:
                tren = dp[r - 1][c] if r > 0 else 0
                trai = dp[r][c - 1] if c > 0 else 0
                dp[r][c] = tren + trai

    return dp[rows - 1][cols - 1]


grid = [
    [0, 0, 0, 0],
    [0, 1, 0, 0],
    [0, 0, 0, 0],
]
print(dem_duong_di(grid))  # 4
```

**Complexity:** there are `R×C` states; each takes constant work, giving `O(RC)` time. The `dp` table holds `RC` entries, so auxiliary space is `O(RC)`.

### 6.4. Optimizing Down to One Row

Because `dp[r][c]` needs only **the same column from the row above** and **the previous column in the current row**, we can keep one 1D array `ways[c]`. Before updating `(r,c)`, `ways[c]` holds the **previous row's** value, while `ways[c-1]` already holds the **current row's** value.

```python
def dem_duong_di_mot_hang(grid: list[list[int]]) -> int:
    if not grid or not grid[0]:
        return 0

    cols = len(grid[0])
    if any(len(row) != cols for row in grid):
        raise ValueError("Grid must be rectangular")
    if any(type(cell) is not int or cell not in (0, 1)
           for row in grid for cell in row):
        raise ValueError("Each cell must be 0 or 1")

    ways = [0] * cols
    for r, row in enumerate(grid):
        for c, cell in enumerate(row):
            if cell == 1:
                ways[c] = 0
            elif r == 0 and c == 0:
                ways[c] = 1
            elif c > 0:
                ways[c] += ways[c - 1]
            # For c == 0, keep the value from the row above.

    return ways[-1]


print(dem_duong_di_mot_hang(grid))  # 4
```

This optimization still takes `O(RC)` time, while cutting auxiliary state memory to `O(C)` (excluding the input grid). Wrong traversal order could leave `ways[c-1]` un-updated for the current row or overwrite values still needed; thus **update order determines correctness** under space optimization.

**Model limit:** if moving up and left is allowed, the dependency graph is no longer automatically a DAG, and infinitely many paths may exist if revisiting is permitted. When movement rules change, you cannot keep the old recurrence and assumptions intact.

## 7. Optimization Example: Coin Change with Minimum Coins

Given positive coin denominations with **unlimited supply** of each type. Form exact total `T` with the **fewest coins**, or report impossible.

Example denominations `[1,3,4]`, total `T=6`:

- Greedily taking the largest coin: `4 + 1 + 1` uses **3 coins**.
- Better plan: `3 + 3` uses **2 coins**.

This shows that picking what looks best right now **does not guarantee global optimality** for arbitrary coin sets.

### 7.1. State, Base Case, and Recurrence

Define:

> `dp[s]` is the **minimum number of coins** to form exact sum `s`; treated as infinity if unreachable.

Base case: `dp[0]=0`, requiring 0 coins to make sum 0.

If the last coin has denomination `c`, the remainder `s-c` must have been formed beforehand. Hence:

$$
dp[s]=1+\min_{\substack{c\in Coins\\c\le s}}dp[s-c],
\qquad s>0,
$$

with conventions `1+∞=∞` and `min∅=∞`. This formula allows using the same denomination **multiple times**, because `dp[s-c]` does not forbid reusing coin `c`.

**Dependencies:** every `s-c` is strictly less than `s` since `c>0`, so scanning `s` from `1` up to `T` is valid.

### 7.2. Trace Table for `Coins=[1,3,4]`

| Sum `s` | One Best Plan | `dp[s]` |
| ---: | --- | ---: |
| 0 | No coins | 0 |
| 1 | `1` | 1 |
| 2 | `1+1` | 2 |
| 3 | `3` | 1 |
| 4 | `4` | 1 |
| 5 | `4+1` | 2 |
| 6 | `3+3` | **2** |

At sum `6`, we compare:

```text
Pick coin 1: dp[5] + 1 = 3
Pick coin 3: dp[3] + 1 = 2
Pick coin 4: dp[2] + 1 = 3
Minimum: 2
```

### 7.3. Bottom-Up Python Handling Impossible Cases

```python
def it_nhat_dong(coins: list[int], target: int) -> int | None:
    if type(target) is not int or target < 0:
        raise ValueError("Target sum must be a non-negative integer")
    if any(type(c) is not int or c <= 0 for c in coins):
        raise ValueError("Denominations must be positive integers")

    ds_coin = sorted(set(coins))
    inf = target + 1  # If solvable, requires at most target coins.
    dp = [inf] * (target + 1)
    dp[0] = 0

    for s in range(1, target + 1):
        for c in ds_coin:
            if c > s:
                break
            if dp[s - c] != inf:
                dp[s] = min(dp[s], dp[s - c] + 1)

    return None if dp[target] == inf else dp[target]


print(it_nhat_dong([1, 3, 4], 6))  # 2
print(it_nhat_dong([4, 6], 7))     # None
print(it_nhat_dong([], 0))         # 0
```

`inf = target + 1` is a valid **sentinel** for positive integer coins: each coin contributes at least 1, so any way to make `target` uses at most `target` coins. Without positive denominations, both this bound and dependency order fail.

With `k` distinct denominations and target `T`, there are `T+1` states checking up to `k` options each. Time is **`O(Tk)`** and auxiliary memory is **`O(T)`** (excluding sorting/deduplicating coins). This is **pseudo-polynomial**: `T` is the **numeric value** of the input, whereas representing `T` in binary takes only ~`log₂(T+1)` bits.

### 7.4. What If We Need to Know Which Coins Were Chosen?

The `dp` array stores only the **optimal cost**, not the coin sequence. To return the chosen coins, you can:

- Also store `choice[s]`: a coin denomination that achieved the best `dp[s]`.
- Start at `s=T`, collect `choice[s]`, and step to `s-choice[s]` down to 0.
- If `dp[T]=∞`, no solution exists—never attempt to reconstruct one.

This is **solution reconstruction**. Distinguish **computing the optimal value** from **returning the optimal configuration**; output requirements determine what metadata to store.

## 8. Dependencies Determine Loop Direction: 0/1 Knapsack

In **0/1 knapsack**, each item has weight `w_i` and value `v_i`, can be chosen **0 or 1 time**, and total weight cannot exceed `W`.

Define:

> `dp[i][c]` is the maximum total value using only **the first `i` items** with capacity at most `c`.

Recurrence relation:

$$
dp[i][c]=
\begin{cases}
dp[i-1][c],&w_i>c,\\
\max\bigl(dp[i-1][c],v_i+dp[i-1][c-w_i]\bigr),&w_i\le c.
\end{cases}
$$

Base case `dp[0][c]=0` for all `c`, assuming positive weights and non-negative values. Both branches reference **row `i-1`**, before item `i` is considered. That prevents reusing an item multiple times.

### 8.1. 1D Array Optimization Must Iterate Capacity Downward

When dropping dimension `i`, ensure `dp[c-w_i]` still holds data from the **previous row**. Processing one item at a time while iterating capacity **from largest down to smallest** guarantees `c-w_i` has not yet been updated for the current item.

```python
def balo_01(weights: list[int], values: list[int], capacity: int) -> int:
    if len(weights) != len(values):
        raise ValueError("Both lists must have equal length")
    if type(capacity) is not int or capacity < 0:
        raise ValueError("Capacity must be a non-negative integer")
    if any(type(w) is not int or w <= 0 for w in weights):
        raise ValueError("Weights must be positive integers")
    if any(type(v) is not int or v < 0 for v in values):
        raise ValueError("Values must be non-negative integers")

    dp = [0] * (capacity + 1)
    for w, v in zip(weights, values):
        for c in range(capacity, w - 1, -1):
            dp[c] = max(dp[c], v + dp[c - w])
    return dp[capacity]


print(balo_01([2], [5], 4))  # 5, only one item exists
```

If you accidentally iterate `c` upward with one item of weight 2, value 5, and capacity 4:

```text
Initial: dp[0..4] = [0,0,0,0,0]

Upward (WRONG for 0/1):
c=2 → dp[2] = 5
c=4 → dp[4] = dp[2]+5 = 10  (uses same item twice)

Downward (CORRECT for 0/1):
c=4 → dp[4] = dp[2]+5 = 5   (dp[2] still holds previous row)
c=2 → dp[2] = 5
```

**Lesson:** space optimization alters the **read/write timing** of array cells, so never pick loop direction out of habit. In unbounded problems where coins or items can be reused **unlimited times** under another recurrence, reading newly updated values can be intentional. Always start from the state definition and dependencies of the **specific problem**.

Complexity of this 1D knapsack version is `O(nW)` time and `O(W)` auxiliary space for `n` items and integer capacity `W`; again pseudo-polynomial in `W`.

## 9. Memoization vs. Tabulation: Which to Choose?

| Criterion | Top-Down with Memoization | Bottom-Up with Tabulation |
| --- | --- | --- |
| Entry point | Call target state directly | Initialize base cases, scan states in order |
| Dependencies | Recursion walks down to needed states | Must explicitly choose filling order |
| Unneeded states | Often skipped if never reached | May be computed when filling the whole table |
| Memory | Cache and possibly recursion stack | Table; typically no recursion stack |
| Order & optimization control | Natural when recursive formula is clear | Convenient for rolling rows or structured transitions |
| Implementation limits | Recursion depth; cache keys | Hard to order if dependencies are intricate |
| Tracing | Follow call tree and cache hits/misses | Build trace tables along loop order |

**There is no rule that “bottom-up is always faster than top-down.”** Both can have identical asymptotic time and memory. Practical differences depend on reachable states, function-call cost, table representation, memory layout, and runtime environment.

Choose **top-down** when the recursive formula is natural, the state space is sparse, or only a subset of states is needed; choose **bottom-up** when dependency order is straightforward, when avoiding deep recursion, or when optimizing memory with rolling rows/windows.

## 10. Proving Correctness via Dependency Order

### 10.1. Proof by Induction Over States

Whenever every dependency of a state precedes it in a valid order, induction applies:

1. **Base case:** values assigned to base states match their definitions.
2. **Inductive hypothesis:** all states needed before `s` have been computed accurately.
3. **Inductive step:** by the proved recurrence, combining valid sub-results produces the exact answer for `s`.
4. **Conclusion:** upon reaching the target state, the result is correct.

In grid paths, show every valid path into a cell arrives from **above** or **left**, the two sets are disjoint, and summing them counts all paths. In coin change, show any non-empty plan has a **last coin** `c` and its remainder must be formed optimally for `s-c`; otherwise a better sub-plan would contradict optimality.

### 10.2. Termination and Avoiding Cycles

Simply writing recursive calls does not guarantee termination. You need a bounded **progress measure**:

- Fibonacci: index decreases toward 0 or 1.
- Coin change: remaining sum decreases since denominations are positive.
- Grid paths: when computing `(r,c)`, predecessors have strictly smaller coordinate sum `r+c`.
- DAG DP: every dependency edge goes from an earlier vertex to a later vertex in topological order.

If an unhandled dependency cycle exists, infinite recursion or reading uninitialized table entries can occur. Some problems with cycles can be solved via other methods (such as shortest-path algorithms under suitable assumptions), yet **you cannot blindly apply DAG bottom-up ordering**.

## 11. Analyzing Complexity from State Count and Transitions

Rather than guessing complexity from visible loops, count:

1. At most **how many distinct states** exist?
2. How many **choices / dependencies** does each state examine?
3. How much **work** does each transition combination take?
4. How much **memory** do the table/cache and trace metadata require?

In a unit-cost basic-operation model where every state is computed once:

$$
T \approx O(\text{number of states} \times
\text{max transitions per state}).
$$

When transition counts vary across states, write the tighter bound using the **sum of transitions examined**, plus initialization and per-state work.

| Problem | States | Transitions/State | Time | Typical Auxiliary Memory |
| --- | --- | --- | --- | --- |
| Fibonacci up to `n` | `O(n)` | At most 2 | `O(n)` | Table `O(n)`; two vars `O(1)` slots |
| `R×C` grid, right/down | `RC` | At most 2 | `O(RC)` | Table `O(RC)`; one row `O(C)` |
| Coin change sum `T`, `k` coins | `T+1` | At most `k` | `O(Tk)` | `O(T)` |
| 0/1 Knapsack, `n` items, cap `W` | `(n+1)(W+1)` | At most 2 | `O(nW)` | Table `O(nW)`; 1D `O(W)` |
| DAG DP, `V` vertices, `E` edges | `V` | In-degree | Typically `O(V+E)` | `O(V+E)` including graph and values |

These bounds assume arithmetic and lookups take unit cost. For huge integers or complex structural comparisons, a single transition may exceed constant cost.

### 11.1. Distinguish Numeric Value from Representation Length

An `O(Tk)` algorithm in **numeric sum `T`** becomes slow when `T` is huge, even though `T`'s binary encoding is short. Thus, for optimization problems parameterized by monetary amounts or capacities, calling `O(Tk)` “polynomial in input size” without stating how size is measured is inaccurate; the accurate term is **pseudo-polynomial**.

### 11.2. Memoization Is Not Always Better

If every state is queried at most once, caching adds overhead without reducing computations. If the reachable state space is too huge, storing all states exceeds memory. DP pays off when **the recurrence is sound**, **states are compact**, and **result reuse** or evaluation order cuts total work.

## 12. Common Design and Implementation Pitfalls

| Mistake | Consequence | How to Check or Fix |
| --- | --- | --- |
| Under-specified state | Different subproblems share one cache key | List every variable affecting future answers |
| Missing base cases | Infinite recursion, uninitialized table cells | Write base cases before general recurrence |
| Reading uncomputed states | Result uses defaults instead of recurrence | Draw dependency edges and pick topological order |
| Using 0 as “uncomputed” when 0 is valid | Redundant recomputation or logic bugs | Use `None`, a boolean flag, or dict membership |
| Ignoring no-solution cases | Returns fake 0 instead of impossible | Use a sentinel or explicit optional return type |
| Wrong loop direction in 1D optimization | Reads current row instead of prior row | Trace per-cell read/write ordering |
| Confusing counts with optimal costs | Adds where `min` or `max` belongs | State exact meaning of `dp[state]` and combine op |
| Caching across mutating data with fixed key | Reuses stale out-of-context answers | Include data version in key or scope cache per run |
| Counting paths on cyclic graphs like grids | Cyclic recursion or infinite/wrong counts | Inspect transitions and detect cycles |
| Testing only solvable examples | Fails on empty, blocked target, unreachable sums | Build edge-case and counterexample suites |
| Excessively deep recursion | Runtime stack overflow | Switch to bottom-up or restructure traversal |

### 12.1. DP Memoization Differs from System Caching

In pure DP, state keys map deterministically to answers: **the same state under the same data and rules always yields the same answer**. HTTP caches, database caches, and distributed caches must also handle **TTLs, upstream mutations, consistency, access control, and cache invalidation**.

For example, a tuition-calculation function can memoize by `ma_khoa_hoc` **only if** date, price-table version, student tier, and discount policies do not alter the price. If they affect the price without appearing in the key/context, the cache returns **stale or wrong** results.

The idea of **reusing computed results** is shared, yet safety conditions for reuse depend on the specific system.

## 13. DP and Neighboring Algorithm Strategies

| Strategy | Characteristic Question or Action | Compared to DP |
| --- | --- | --- |
| **Divide and conquer** | Split into subproblems and combine | Subproblems typically do not overlap heavily; DP focuses on reusing repeated states |
| **Greedy** | Pick what looks best right now | Works when a greedy-choice proof holds; fails on general problems |
| **Backtracking** | Try choices, prune branches violating constraints | Can combine with memoization when branches reach identical states |
| **Plain recursion** | Call subfunction per formula | May recompute states repeatedly |
| **Memoization** | Compute states on demand and cache | Typical top-down DP style |
| **Tabulation** | Fill table in valid dependency order | Typical bottom-up DP style |

**Dynamic programming does not require a 2D array**, does not require recursion, and does not automatically guarantee optimality. Before picking it, prove that combining sub-states via `min`, `max`, or addition accurately models your problem.

## 14. Guided Self-Practice Exercises

### Exercise 1 — Fibonacci Recurrence and Table

Write out `F(0)` through `F(8)`. State base cases and why iterating `i` upward is valid.

**Reference answer:** `0,1,1,2,3,5,8,13,21`. Dependencies `i-1` and `i-2` are both smaller than `i`, so both are ready before computing `F(i)`.

### Exercise 2 — Counting Blocked Grid Paths

Given the grid:

```text
S . .
. # .
. . T
```

Only right or down moves allowed. Fill `dp[r][c]` and find the number of paths to `T`.

**Answer:** rows are `[1,1,1]`, `[1,0,1]`, `[1,1,2]`. There are **2** valid paths. Blocked cells must be set to 0, without adding paths from above/left into them.

### Exercise 3 — Under-Specified Cache Key

A function `f(i, remaining)` counts ways to use elements from index `i` onward to reach exact sum `remaining`. An engineer caches only by `i`. Show why this fails and propose the right key.

**Hint:** the same `i` with different `remaining` gives different answers. The key must distinguish at least the **pair `(i, remaining)`**, and ensure the element list and rules stay unchanged across lookups.

### Exercise 4 — Coin Change and Greedy

For coins `[1,3,4]`, build `dp[0]` through `dp[7]` for minimum coins. Explain why picking the largest coin first is not always optimal.

**Answer:** `dp = [0,1,2,1,1,2,2,2]`; at sum `6`, greedy picks `4+1+1` (3 coins) while DP picks `3+3` (2 coins).

### Exercise 5 — Knapsack Space Optimization

There is **one** item of weight 2, value 5, capacity 4. Simulate 1D array updates for `c=2→4` and `c=4→2`. Which direction is right for 0/1 knapsack?

**Hint:** iterate **downward** to avoid picking the item twice. Iterating upward lets `dp[2]`, just updated with the item, update `dp[4]` to invalid value 10.

### Exercise 6 — Topological Order

Three tasks `X`, `Y`, `Z` have dependencies `X→Z` and `Y→Z`. Give two valid evaluation orders. What happens if `Z→X` is added?

**Answer:** `X,Y,Z` and `Y,X,Z` are both valid. Adding `Z→X` creates cycle `X→Z→X`; no topological order exists for the full graph.

### Exercise 7 — Tabulation or Memoization?

A problem has up to one million theoretical states, yet only a few thousand states are reachable from a given input. Analyze pros and cons of top-down vs. bottom-up.

**Hint:** top-down can save work by computing only visited states; bottom-up avoids deep recursion and offers sequential cache-friendly loops. Account for cache lookup overhead, input domains, and dependency complexity rather than deciding from two numbers alone.

### Exercise 8 — Proving a Recurrence

For grid path counting, prove `dp[r][c]=dp[r-1][c]+dp[r][c-1]` for any unblocked non-start cell. Why does the formula fail if moving left/up freely is allowed?

**Hint:** every path into the cell makes its final step from **above** or **left**, two disjoint groups. Allowing backward moves permits cycles; top/left alone no longer covers all paths, and path counts can become infinite if revisits are allowed.

## 15. Checklist Before Implementing Dynamic Programming

1. **Problem statement:** are inputs, outputs, impossible cases, and data limits clear?
2. **State:** what exact meaning does `dp[state]` carry; are there enough variables to distinguish all cases?
3. **Recurrence:** is every transition valid, complete, and free of double counting?
4. **Base cases:** are stopping states and initial values properly set?
5. **Dependencies:** are there cycles; does table order guarantee reading already-computed values?
6. **Storage:** array, table, map, or rolling variables; is “uncomputed” distinct from valid answers?
7. **Optimization:** if rolling down to 1D, does read/write order preserve state semantics?
8. **Output:** return only the value or also reconstruct the solution; is reconstruction metadata kept?
9. **Cost:** do state count, transitions, memory, recursion depth, and arithmetic fit resource budgets?
10. **Verification:** do you have trace tables, an inductive proof, and edge tests like 0, empty, unreachable, and blocked inputs?

**Key takeaway:** **memoization** and **tabulation in dependency order** are two implementations of one core idea: identify subproblems, establish a valid recurrence, and **compute each needed state once**. Top-down walks from target to dependencies while caching; bottom-up walks from base cases to target in a valid order. Dynamic programming's power comes from **exact state definitions and dependency structure**, not merely adding a cache or naming an array `dp`.
