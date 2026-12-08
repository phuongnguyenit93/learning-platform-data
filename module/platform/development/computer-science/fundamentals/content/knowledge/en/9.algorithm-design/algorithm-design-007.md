# Backtracking, State Restoration, and Pruning Infeasible Branches

A learning platform needs to select a set of exercises whose total duration equals exactly 60 minutes. We could try items one by one, yet if we have already selected 65 minutes, there is no reason to try adding more positive-duration items; and if all remaining items combined cannot reach 60 minutes, the current branch cannot succeed either. The challenge is not just **generating candidates**, but knowing **when to stop a branch** and **how to try the next option without carrying over state from the previous attempt**.

That is the spirit of **backtracking**: build a partial solution choice by choice, check constraints, go deeper while hope remains, and **undo the choice** to explore another branch. This technique is a structured depth-first search commonly used in combinatorics, puzzles, assignment, scheduling, constraint checking, and solution enumeration.

This lesson belongs to the **Algorithm Design** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. It connects computational thinking, logic, data structures, and complexity analysis to real-world programming, while clarifying the boundary between in-memory search state and persistent state in operating systems, networks, and databases.

## 1. Learning Objectives

After this lesson, you can:

1. Recognize problems suited to backtracking and model them into **state**, **choices**, **constraints**, and **goal condition**.
2. Draw a search tree and explain the relationships among **branches**, **depth**, **partial solutions**, and **complete solutions**.
3. Write the **choose → check/recurse → undo** pattern accurately, ensuring state upon returning from a call matches the state when the call began.
4. Distinguish **pruning due to violated constraints**, **pruning due to unachievable goals**, and **pruning by optimality bounds**.
5. Justify the **safety** of pruning conditions mathematically rather than relying on intuition alone.
6. Implement and test solutions for **subset sum** and **N-Queens** in Python.
7. Analyze explored state counts, runtime, stack memory, and common pitfalls when mutating state in place.

## 2. When Is Backtracking Needed?

Backtracking helps when a problem involves a **sequence of discrete choices** where earlier choices constrain which choices remain valid later.

Examples:

| Problem | Choice at One Step | Constraints to Maintain |
| --- | --- | --- |
| Selecting lessons within a time budget | Include or skip a lesson | Total duration, mandatory lessons |
| N-Queens placement | Place a queen in a column of the current row | No shared row, column, or diagonal |
| Sudoku | Assign a digit to an empty cell | No duplicates in row, column, or box |
| Generating permutations | Pick an unused element | Each element appears exactly once |
| Task assignment | Assign a task to a person | Capabilities, schedules, and load limits |
| Valid configurations | Pick a value for each parameter | Incompatible parameter pairs |

Backtracking is typically needed when no simple **greedy rule** guarantees the right choice upfront. We systematically explore options; **constraints** allow pruning many branches early.

**Not every problem should be solved with backtracking.** When a provably correct linear-time, dynamic programming, or greedy algorithm is faster, prefer it. Backtracking is a search-design strategy, not a polynomial-time guarantee.

## 3. Four Components of a Backtracking Problem

To design the algorithm, first define:

### 3.1. State

The **state** captures what has been decided and the information needed to make future choices. For example, when selecting lessons:

```text
index         = which lesson is currently being decided
chosen        = lessons already selected
current_total = total duration selected so far
```

You do not necessarily need to store all known data. However, the state must hold **enough information** to check constraints without losing decisions that affect outcomes.

### 3.2. Choices

At a given state, there is a set of candidate actions. For a lesson under consideration:

```text
Branch 1: include this lesson
Branch 2: skip this lesson
```

In N-Queens, each step tries columns of the next row, skipping columns already attacked by previously placed queens.

### 3.3. Constraints

Constraints determine whether a partial state can still continue. Some constraints can be checked **immediately**; others are only verifiable once a candidate is complete.

For instance, if all durations are **positive**, a partial state whose total already exceeds the target can never return to the target by adding more items. Thus we can prune that branch.

### 3.4. Goal Condition

A complete solution satisfies **all** requirements. Distinguish:

- **Valid partial state:** violates no checked constraints so far.
- **Complete solution:** all variables are decided and all final conditions hold.
- **Dead-end state:** not yet a solution, with no valid continuation left.

A valid partial state is **not guaranteed** to extend into a complete solution; strong pruning catches dead ends early.

## 4. Search Tree and Backtracking Flow

Each node in the **search tree** is a state; each edge is a choice. The **root** represents no decisions made yet, and **leaves** are completed or pruned states.

Example with three lessons of durations 2, 3, and 5 minutes, targeting sum 5:

```mermaid
flowchart TD
    R["Start: sum 0"] --> A["Take 2: sum 2"]
    R --> B["Skip 2: sum 0"]
    A --> A1["Take 3: sum 5 ✓"]
    A --> A2["Skip 3: sum 2"]
    B --> B1["Take 3: sum 3"]
    B --> B2["Skip 3: sum 0"]
    A2 --> A21["Take 5: sum 7 ✕"]
    B2 --> B21["Take 5: sum 5 ✓"]
```

The diagram shows **selected illustrative branches**, not the entire tree. States reaching sum 5 can stop immediately **if all remaining durations are positive** and the goal is only index sets with exact sum; the sum-7 node is pruned immediately for exceeding target.

Here there are two solutions by **lesson index**: pick 2 and 3; or pick only 5.

### 4.1. Why Is Backtracking Depth-First Search?

Instead of expanding all nodes at one level simultaneously, backtracking usually:

1. Dives deep along the first choice.
2. On hitting a solution, records it; on hitting a dead end, stops the branch.
3. **Returns up** to the parent state.
4. Tries the next choice from that same parent state.

This is **DFS over a state tree**. Yet plain DFS describes only **traversal order**; backtracking emphasizes **checking constraints and restoring state** while constructing candidates.

## 5. Algorithm Template: Choose, Explore, Undo

General template:

```text
search(state):
    if state violates a checkable constraint:
        return

    if state is a complete solution:
        record solution
        return

    for each candidate choice:
        apply choice to state
        search(updated state)
        undo the exact change applied
```

**Critical invariant:** if a call begins with state S, then after all inner branches finish and the call returns, **the state observed by the caller must be back to S**, aside from outputs intentionally appended to a separate results structure.

The most common bug is trying the first branch properly, then letting the second branch run on data still dirtied by the first branch.

### 5.1. A Tiny Example of Undoing State

Suppose we generate all binary strings of exact length two:

```python
def binary_strings(length: int) -> list[str]:
    if isinstance(length, bool) or not isinstance(length, int) or length < 0:
        raise ValueError("length must be a non-negative integer")

    current: list[str] = []
    results: list[str] = []

    def dfs() -> None:
        if len(current) == length:
            results.append("".join(current))  # Store an independent value.
            return

        for bit in ("0", "1"):
            current.append(bit)  # CHOOSE
            try:
                dfs()           # EXPLORE
            finally:
                current.pop()   # UNDO

    dfs()
    return results


assert binary_strings(2) == ["00", "01", "10", "11"]
assert binary_strings(0) == [""]
```

At the first level, `current` becomes `["0"]`, then explores `"00"` and `"01"`. Upon returning, `pop` removes `"0"` so the next branch starts with `["1"]`, generating `"10"` and `"11"`.

With two bits and no pruning, we are **enumerating the entire choice space**. This is the foundation of backtracking before adding early pruning of impossible branches.

### 5.2. Why Save a Copy of Each Solution?

When `current` is a list **mutated in place**, never write:

```python
# Conceptually wrong:
# results.append(current)
```

Multiple entries in `results` would then alias **the exact same list object**, which gets modified and emptied during later backtracking. Save `current.copy()`, `tuple(current)`, or a joined string depending on the output type.

This differs from **copying the entire state at every branch**: copying **only when recording a solution** is usually much cheaper than copying at every node.

## 6. State Restoration: Exact Down to Every Mutation

State restoration can be handled in three main ways:

| Approach | Idea | Pros | Notes |
| --- | --- | --- | --- |
| **Mutate then undo** (*mutate/undo*) | Add/remove/update in place, revert after recursion | Minimal allocations, suits large states | Bug-prone if a mutation is forgotten or undone out of order |
| **Pass copied state** (*copy-on-branch*) | Create a copy for each child branch | Branches are trivially independent | Can spend extra time/memory copying |
| **Immutable state** | Construct new state versions without mutating old ones | Eliminates side-effect bugs | Requires suitable structures and representations |

Example appending one choice to a list:

```python
chosen.append(candidate)
try:
    explore()
finally:
    chosen.pop()
```

If one step mutates **multiple** structures, undo every single mutation. Using `try/finally` preserves the invariant even if a subcall raises an exception; the exception still propagates unless explicitly caught.

### 6.1. Example Undoing Multiple Structures

In N-Queens, when placing a queen at row `r`, column `c`, we might update:

```text
placement.append(c)
used_columns.add(c)
used_diag_down.add(r - c)
used_diag_up.add(r + c)
```

On backtrack, undo symmetrically:

```text
used_diag_up.remove(r + c)
used_diag_down.remove(r - c)
used_columns.remove(c)
placement.pop()
```

**Never blindly call `remove`** if an insertion might not have happened or if another active caller shares ownership of that entry. Keep a strict contract on who added what and who is responsible for undoing it.

### 6.2. When to Be Careful with Global State

If calls share global variables to track tried choices, an incomplete undo can wrongly block subsequent branches. Prefer scoping search state to a **single solve invocation** via local variables or parameters so earlier calls never pollute later calls.

In parallel search, it is **unsafe** for multiple workers to mutate one shared scratch state without isolation or synchronization. Naturally each branch needs an isolated copy or immutable state version—this is a concurrency design concern, not solved merely by adding `pop()`.

## 7. Pruning: What to Discard, and Based on What Proof?

When the full tree is too huge, we discard **branches guaranteed not to yield valid answers**. A **safe** pruning rule requires the argument:

> Whenever the pruning condition holds at state S, **no completion from S** can produce a required valid solution, or no completion can beat the best solution already known in optimization.

Pruning based on guesses without proof risks silently dropping solutions.

### 7.1. Three Common Pruning Categories

**(1) Irrecoverable constraint violation.** For example, placing two queens in the same column when steps only **add queens** without moving earlier ones. Every descendant is invalid.

**(2) Goal unreachable even without current violation.** For instance, current sum is 3, target is 12, and all remaining positive numbers sum to at most 6. No extension can reach 12.

**(3) Cannot improve the incumbent optimum.** For example, minimizing total cost when current partial cost already equals or exceeds the best complete cost found so far and all future edge costs are **non-negative**.

Category (3) is **bound-based pruning**, the basis of *branch and bound*. Not every backtracking problem maintains an incumbent best solution; many simply find one valid solution or list all valid solutions.

### 7.2. Unsafe Pruning

Example: find elements summing to 5 in `[8, -3]`.

Using the rule:

```text
Current sum 8 > 5, so discard the entire branch.
```

will **miss the solution** `8 + (-3) = 5`. The rule “sum exceeds target so cannot return” is safe only when **all remaining selectable numbers are non-negative**; stopping immediately upon reaching exact target to record one unique branch usually requires **strictly positive** values so solutions including zeros are not missed.

Every pruning condition must **carry its explicit assumptions**, such as “all durations are positive” or “all remaining costs are non-negative.” Assumptions belong to the algorithm specification, not optional remarks.

### 7.3. Check Ordering Matters

In many problems, a sensible order is:

1. Check whether the state has **irrecoverably violated a constraint**.
2. Check whether it can be **pruned by a feasibility bound**.
3. Check whether the state is already a **complete solution**.
4. If viable, generate child branches.

However, order can vary by problem. With **strictly positive** numbers in subset sum, once sum equals target we can record the solution and return before inspecting remaining indices. When zeros are allowed, stopping early would miss distinct index subsets with identical sums.

## 8. Example 1: Choosing Subsets with Exact Target Sum

Problem: given a sequence of **strictly positive** integers `values` and a target `target ≥ 0`. Each element is identified by **index** and can be picked at most once. **List every index subset** whose chosen values sum to exactly target.

Example:

```text
values = [2, 3, 5, 6]
target = 8

Index-set solutions (0-based):
(0, 3)   -> 2 + 6 = 8
(1, 2)   -> 3 + 5 = 8
```

If inputs contain duplicate values, different **index** sets still count as distinct solutions. For `[2,2]` and target 2, index solutions are `(0,)` and `(1,)`. If requirements ask for **unique value combinations**, add deduplication logic; never conflate the two models.

### 8.1. State and Constraints

At step `i`:

- `i`: current index under decision, in `0..n`.
- `chosen`: indices selected from positions **before i**.
- `total`: sum of values at indices in `chosen`.
- `suffix[i]`: sum of **all elements from i to the end**.

Two branches:

1. **Take** element `i`; add `values[i]` to total.
2. **Skip** element `i`; keep total unchanged.

Two pruning conditions:

```text
total > target
    -> already exceeded target; adding positive numbers cannot reduce sum.

total + suffix[i] < target
    -> even taking every remaining element cannot reach target.
```

The second condition relies on **the remaining sum being an upper bound** on how much can still be added. Because all elements are positive, no subset of remaining items can add more than `suffix[i]`.

### 8.2. Condensed Decision Tree

```mermaid
flowchart TD
    R["Start: sum 0"] --> A["Take 2: sum 2"]
    R --> B["Skip 2: sum 0"]
    A --> A1["Take 3: sum 5"]
    A --> A2["Skip 3: sum 2"]
    B --> B1["Take 3: sum 3"]
    B --> B2["Skip 3: sum 0"]
    A2 --> A21["Skip 5, take 6: sum 8 ✓"]
    B1 --> B11["Take 5: sum 8 ✓"]
    A1 --> A11["Take 5: sum 10 ✕"]
    B2 --> B21["Max reachable sum 11, keep exploring"]
```

The diagram shows selected branches. The sum-10 state prunes immediately. At sum 8, since all remaining values are positive, no further elements need testing.

### 8.3. Python Implementation: Choose, Undo, Prune

```python
from collections.abc import Sequence


def subset_sum_indices(
    values: Sequence[int], target: int
) -> list[tuple[int, ...]]:
    """List all index tuples whose values sum to target.

    Precondition: target >= 0; all elements in values are
    strictly positive integers. Equal values at distinct
    indices are distinct choices.
    """
    if isinstance(target, bool) or not isinstance(target, int) or target < 0:
        raise ValueError("target must be a non-negative integer")
    if any(
        isinstance(x, bool) or not isinstance(x, int) or x <= 0
        for x in values
    ):
        raise ValueError("All values must be positive integers")

    n = len(values)
    suffix = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        suffix[i] = suffix[i + 1] + values[i]

    chosen: list[int] = []
    solutions: list[tuple[int, ...]] = []

    def dfs(i: int, total: int) -> None:
        # Prune branches that already exceeded target or lack enough remaining sum.
        if total > target or total + suffix[i] < target:
            return

        # Because values are strictly positive, reaching target needs no more items.
        if total == target:
            solutions.append(tuple(chosen))
            return

        # Reached end without hitting target.
        if i == n:
            return

        # Branch 1: include element i.
        chosen.append(i)
        try:
            dfs(i + 1, total + values[i])
        finally:
            chosen.pop()

        # Branch 2: skip element i.
        dfs(i + 1, total)

    dfs(0, 0)
    return solutions


assert subset_sum_indices([2, 3, 5, 6], 8) == [
    (0, 3), (1, 2)
]
assert subset_sum_indices([2, 2], 2) == [(0,), (1,)]
assert subset_sum_indices([4, 6], 3) == []
assert subset_sum_indices([], 0) == [()]
assert subset_sum_indices([], 1) == []
```

This illustrates a **single sequential execution**. `values` is never mutated, while `chosen` mutates in place. Each solution is captured as an independent `tuple` before backtracking.

### 8.4. Tracing One Branch

Tracing the branch finding `2 + 6 = 8`:

| Step | Decision | `chosen` | `total` |
| --- | --- | --- | --- |
| Initial | Nothing picked | `[]` | 0 |
| `i=0` | Take 2 | `[0]` | 2 |
| `i=1` | Skip 3 | `[0]` | 2 |
| `i=2` | Skip 5 | `[0]` | 2 |
| `i=3` | Take 6 | `[0,3]` | 8 |
| Record | Save `(0,3)` | `[0,3]` | 8 |
| Backtrack | Undo 6 | `[0]` | 2 |

After undoing, the search explores subsequent branches without leaving index 3 behind. Forgetting `chosen.pop()` contaminates later solutions with **leftover indices from earlier branches**.

### 8.5. Proof of Safe Pruning

Assume `values[j] > 0` for all positions.

**Pruning on `total > target`:** every element that could be added is positive. Thus every completion has sum at least total, strictly exceeding target. No valid solution is missed.

**Pruning on `total + suffix[i] < target`:** every completion adds only a subset of remaining elements. Total added value **never exceeds** `suffix[i]`. Thus every completion has sum strictly less than target.

**Stopping at `total == target`:** adding any positive element pushes the sum past target. The current selection is a solution, and no **proper extension** from this branch can be valid.

The “take” and “skip” branches partition all decisions at position `i`. By induction on remaining indices, every valid index subset has a unique decision path and is never pruned away. Hence all valid index subsets are listed without duplicates.

### 8.6. Complexity Analysis

Without pruning, `n` binary choices yield at most `2^n` subsets and a recursion tree of `O(2^n)` nodes. Computing `suffix` takes `O(n)` time and memory.

With pruning, visited nodes can drop dramatically, yet the **worst case** remains exponential. If there are `K` solutions each up to length `n`, storing all results alone takes up to `O(Kn)` memory. Working memory (excluding the output list) is `O(n)` for call stack, `chosen`, and `suffix`.

If only **existence** is required, return a boolean at the first solution. When **enumerating all solutions**, output size itself can be exponential—never promise fast runtime when output count explodes.

## 9. Example 2: N-Queens on a Chessboard

**N-Queens problem:** place `N` queens on an `N × N` chessboard so that **no two queens attack each other**. A queen attacks along the same row, column, or diagonal.

### 9.1. Shrinking Search Space Through State Design

Instead of testing arbitrary squares, commit to **placing exactly one queen per row**. When handling row `r`, try only columns `c` in `0..N−1`.

Because each row receives one queen, **same-row** conflicts cannot happen. We only check:

- **Used columns:** no two queens share a column.
- **Main diagonals:** squares sharing `r − c` lie on the same downward diagonal.
- **Anti-diagonals:** squares sharing `r + c` lie on the same upward diagonal.

If a column or diagonal is already occupied, **skip that choice immediately**. This is direct constraint pruning, not guessing which branch looks promising.

### 9.2. State Representation

Maintain:

```text
row               current row index
placement         placement[r] = c for placed rows
used_columns      set of occupied columns
used_diag_down    set of occupied (r - c) values
used_diag_up      set of occupied (r + c) values
```

**Invariant:** before processing row `r`, exactly `r` non-attacking queens sit in rows `0..r−1`. Every accepted choice adds one compatible queen and preserves this invariant.

### 9.3. Example Solution for N = 4

One column-index solution is `(1,3,0,2)`:

```text
Row 0: . Q . .
Row 1: . . . Q
Row 2: Q . . .
Row 3: . . Q .
```

Reading `placement = (1,3,0,2)` means row 0/col 1, row 1/col 3, row 2/col 0, row 3/col 2. Every column appears once and all diagonal values are distinct.

### 9.4. Python Implementation with Multi-Structure Undo

```python
def solve_n_queens(n: int) -> list[tuple[int, ...]]:
    """List solutions as column index per row, 0-based."""
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError("n must be a positive integer")

    placement: list[int] = []
    used_columns: set[int] = set()
    used_diag_down: set[int] = set()
    used_diag_up: set[int] = set()
    solutions: list[tuple[int, ...]] = []

    def dfs(row: int) -> None:
        if row == n:
            solutions.append(tuple(placement))
            return

        for col in range(n):
            d_down = row - col
            d_up = row + col
            if (
                col in used_columns
                or d_down in used_diag_down
                or d_up in used_diag_up
            ):
                continue  # Never spawn a branch violating constraints.

            placement.append(col)
            used_columns.add(col)
            used_diag_down.add(d_down)
            used_diag_up.add(d_up)

            try:
                dfs(row + 1)
            finally:
                used_diag_up.remove(d_up)
                used_diag_down.remove(d_down)
                used_columns.remove(col)
                placement.pop()

    dfs(0)
    return solutions


assert solve_n_queens(1) == [(0,)]
assert solve_n_queens(2) == []
assert solve_n_queens(3) == []
assert solve_n_queens(4) == [
    (1, 3, 0, 2),
    (2, 0, 3, 1),
]
```

The `remove` calls assume each item was added by **this exact branch** and not removed elsewhere. If concurrent execution mutated these sets mid-search, restoration contracts would break. Hence this code assumes **sequential** execution with state scoped to one solve call.

### 9.5. Why Are No Solutions Missed?

Every valid placement puts one queen per row. The algorithm checks all columns row by row. A square is skipped only when conflicting with an already-placed queen; because deeper steps only **add queens**, nothing deeper can resolve an existing conflict. Every valid solution must be conflict-free on every prefix, so its branch is never pruned.

When `row == n`, there are n queens on n rows with no column or diagonal conflicts—a valid solution. Each solution corresponds to a unique column sequence, preventing duplicates.

### 9.6. Complexity

Without constraint checks, each row has n choices, yielding up to `n^n` column sequences. Enforcing **distinct columns** bounds valid prefixes by permutations; a common upper bound on visited prefixes is `O(n!)` (for `n ≥ 2`), and each prefix tests up to n columns. Hence runtime is bounded by **`O(n · n!)`** for this loop-over-columns search, excluding output storage. Diagonal checks trim many branches in practice without making the problem polynomial.

State structures and recursion depth use `O(n)` working space, excluding the solutions list. Solution counts grow quickly; storing each n-element tuple requires `O(n)` space per solution.

N-Queens can be optimized with bitmasks, symmetry, variable ordering, and more, yet those optimizations belong **after** you understand the invariants and state restoration cleanly.

## 10. Pruning by Constraints, Bounds, and Symmetry

Three pruning techniques serve different goals:

### 10.1. Partial Feasibility Checking

This is the backbone of backtracking: a constraint is already broken and **cannot be repaired by further choices**.

Examples:

- Sudoku: two cells in the same row already hold the same digit.
- N-Queens: two queens already share a diagonal.
- Course scheduling: two lessons overlap while a student must attend both.

Rejected states must truly be unrecoverable; if the problem permits **relocating** placed queens or swapping already-picked items, state definitions and search logic must change.

### 10.2. Feasibility Bound

A bound tells you **even under the most optimistic remaining choices, the goal is unreachable**.

In positive subset sum:

```text
total + sum(remaining_values) < target  -> prune
```

If remaining choices face extra restrictions, summing all remaining values acts as an **optimistic upper bound**: it may overshoot, yet never falls below any valid completion's sum. An overly optimistic bound prunes less yet stays safe; an **underestimating** upper bound falsely drops solutions.

### 10.3. Branch and Bound for Optimization

Suppose we **minimize** total cost with incumbent best cost `best`. At a partial state, compute a **lower bound** `LB(state)` such that every valid completion costs **at least** LB.

```text
If LB(state) >= best:
    this branch cannot yield cost strictly less than best.
    Safe to prune if only one optimal solution is needed.
```

If we must **list all optimal solutions**, pruning on equality (`>= best`) drops alternative solutions tying `best`; adjust the condition to `> best` per output requirements.

For **maximization**, use an **upper bound** `UB(state)`. If `UB(state) ≤ best`, the branch cannot improve on the incumbent. Every bound must be **proved** valid for the domain.

### 10.4. Eliminating Symmetric Solutions

In N-Queens, one solution reflects or rotates into another. If you only want to count **symmetry equivalence classes**, you can skip symmetric branches.

However, if users request **all board placements with exact coordinates**, dropping symmetric answers produces **incomplete results**. Symmetry reduction requires defining **when two solutions are considered equivalent**.

## 11. How Do Backtracking, Brute Force, Greedy, and Dynamic Programming Differ?

| Approach | Core Idea | When Suitable? |
| --- | --- | --- |
| **Brute force** | Generate and check all candidates | Small space, building a baseline |
| **Backtracking** | Build candidates incrementally and prune infeasible branches | Constraint problems; finding one or all solutions |
| **Greedy** | Make the locally best choice, typically without undoing | When proved that local choices reach global optimum |
| **Dynamic programming** | Store and reuse results of overlapping subproblems | Repeated sub-states with a sound recurrence |
| **Branch and bound** | Use bounds to prune branches unable to beat incumbent best | Optimization problems with provable bounds |

Backtracking is not mutually exclusive with other methods. A solver may combine **backtracking DFS + memoization** or **backtracking + optimality bounds**.

However, **overlapping sub-states** cannot be keyed by an arbitrary variable. Two calls sharing the same sum after picking **different elements** may face different remaining options. Memoizing by `total` alone while dropping the current index or used elements can yield wrong results.

### 11.1. Backtracking State Restoration Is Not a Database Rollback

In databases, “rollback” reverts changes inside a DBMS-managed **transaction**. `chosen.pop()` in backtracking reverts only **an in-memory data structure**.

If an algorithm inserts a database row at every branch and only pops a Python list, the DB row **does not vanish**. Keep speculative search state in memory, committing **persistent effects** only after confirming a final plan under proper transactional rules.

## 12. Reordering Choices to Find a Solution Faster

Even when the **solution set stays fixed**, branch ordering strongly affects time to the **first solution**:

- Try high-conflict choices first to detect dead ends sooner.
- In constraint satisfaction, pick the **variable with fewest remaining valid values** (MRV — *minimum remaining values*).
- Once a variable is picked, try values that constrain other variables least (*least constraining value*).

Example—Sudoku: filling a cell with only 2 candidate digits catches contradictions far earlier than a cell with 9 candidates.

These are **search-ordering heuristics**, not justifications to discard unproven branches. As long as all necessary choices are still explored and pruning uses only safe rules, reordering never loses solutions.

### 12.1. Finding One Solution vs. Listing All

If you only need **one solution**, stop immediately upon finding it; runtime often drops sharply.

If you need to **count all solutions**, you cannot stop at the first one. Often you can track only an integer **counter** instead of storing a list of solutions, saving output memory.

If you must **enumerate all solutions**, output itself may be huge; consider yielding solutions lazily (*generator/streaming*) while protecting mutable state so callers never observe structures mutated by subsequent backtracks.

## 13. Common Mistakes in Backtracking Code

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Forgetting undo after recursion | Subsequent solutions contain leftover items or miss options | Pair **choose/undo** right next to each other; use `try/finally` if needed |
| Partially undoing structures | Column removed while diagonal set remains marked | List every structure mutated by one choice |
| Saving reference to `chosen` instead of a copy | Recorded solutions turn empty or end up identical | Save `tuple(chosen)` or `chosen.copy()` |
| Pruning without verifying assumptions | Drops valid solutions when negatives or zeros appear | State and prove pruning preconditions |
| Stopping at first solution in enumeration | Missing solutions | Distinguish “one,” “count,” and “all” contracts |
| Failing to advance index or shrink remaining space | Infinite recursion or repeated states | Define a strictly decreasing progress measure |
| Skipping completeness check at leaves | Records partial answers violating final rules | Separate complete-solution checks from partial-prefix checks |
| Memoizing “visited” with incomplete state key | Wrongly prunes branches with different futures | Memoize only when the key uniquely determines the subproblem |
| Deep-copying huge structures at every node | Excessive memory and runtime | Use mutate/undo wherever restoration is guaranteed |
| Sharing mutable globals across runs | Results depend on prior call history | Keep state scoped to each invocation |
| Assuming backtracking is always fast | Exponential blowup on worst-case inputs | Estimate search space size and pick fitting algorithms |

### 13.1. Subtle Bug: Ending a Branch Without Checking All Conditions

Suppose a solver assigns three employees to three shifts, checking only “nobody works two shifts at once.” Once three shifts are filled, it records the assignment. Yet if the spec also says “every employee must hold the required certification,” that answer is **wrong**.

Therefore, separate cleanly during design:

```text
valid_partial(state): invariants that must hold throughout construction
is_complete(state): all decision variables are assigned
valid_complete(state): all final solution conditions are satisfied
```

Not every constraint can be checked early, yet every constraint must be verified **before accepting a solution**.

## 14. Testing and Evaluating Backtracking

### 14.1. Edge Cases

For positive subset sum:

| Input | Target | Expected Output |
| --- | --- | --- |
| `[]` | 0 | One empty tuple `()` |
| `[]` | 1 | No solution |
| `[2,3,5,6]` | 8 | `(0,3)` and `(1,2)` |
| `[2,2]` | 2 | `(0,)` and `(1,)` by index |
| `[4,6]` | 3 | No solution |
| `[5]` | 5 | One solution `(0,)` |
| `[5]` | 1 | No solution |

For N-Queens:

| N | Solution Count (Coordinate Board Convention) |
| --- | --- |
| 1 | 1 |
| 2 | 0 |
| 3 | 0 |
| 4 | 2 |
| 5 | 10 |

If symmetry optimizations are added, clarify whether counts represent **all coordinate placements** or **symmetry equivalence classes**.

### 14.2. Invariant Testing

Beyond hardcoded answers, verify **properties**:

- Every subset-sum solution contains unique indices in `0..n−1`, sorted ascending, summing to target.
- No two index-set solutions are duplicates.
- Every N-Queens solution has n columns with no column or diagonal collisions.
- After every undo, `chosen` returns to its exact pre-choice length.
- Input data is never unexpectedly mutated.

Property checks alone do not prove **completeness**. A solver returning only half the solutions still passes “every returned solution is valid.”

### 14.3. Differential Testing Against Brute Force on Small Inputs

A strong verification strategy is writing a simple brute-force solver for small inputs—free of complex pruning—and comparing its **solution set** against the backtracking solver.

For small n, enumerate all `2^n` choice masks, sum by index, and compare sets. If backtracking drops or adds any solution, the diff exposes it immediately. Avoid running brute force on production-sized inputs; its role is **verifying rules**, not scaling to large data.

### 14.4. Measuring Performance Properly

Track separately:

- Recursive nodes visited.
- Branches pruned and pruning reasons.
- Solutions discovered.
- Peak recursion depth.
- Runtime and memory across input sizes.

Never judge pruning solely by line count or one favorable test case. A bound check can be mathematically valid yet so expensive to compute that it slows down overall runtime.

## 15. Connections to Real-World Systems

### 15.1. Lesson Scheduling and Dependencies

Assigning lessons into time slots is a constraint problem: no schedule conflicts, prerequisite ordering respected, enrollments within room capacity, shared instructors coordinated. Backtracking tries an assignment, detects conflicts, and undoes when infeasible.

With many variables, consider **constraint satisfaction (CSP)** techniques, constraint propagation, MRV variable ordering, or dedicated solvers. Do not assume naive backtracking scales to every real academic term.

### 15.2. Databases and Side Effects

Suppose you are allocating course seats. Backtracking state should stay an **in-memory draft model**; only once a plan is finalized do you submit database updates.

Under concurrent registrations, validating capacity in memory **does not guarantee** the database stays within capacity at write time. The system requires transactions, write-time checks, and proper concurrency control. Backtracking solves the **search problem**, not **storage consistency**.

### 15.3. Operating Systems, Networks, and Resource Limits

Recursive backtracking consumes **call stack frames**. Very deep trees can hit runtime stack limits. When needed, switch to an explicit stack or redesign the state representation.

When a step calls an external API, sends an email, or creates a payment, `pop()` cannot undo external side effects. Separate **exploratory search** from **executing real effects**, or use explicit compensating/transactional protocols.

Permissions, timeouts, quotas, and “no valid plan exists” are all outcomes that must be specified for safe operation.

## 16. Exercises with Guided Answers

### Exercise 1 — Identify Backtracking Components

**Prompt:** Given `values=[1,4,6]`, target 5. Name the state, the two choices at each index, and the solution.

**Answer:** State can be `(i,total,chosen)`. Two branches are take or skip element i. Index solution is `(0,1)` since `1+4=5`. Restore `chosen` after exploring the take branch.

### Exercise 2 — Prove Pruning

**Prompt:** All remaining elements are positive. Current total is 12, target is 10. Can we prune?

**Answer:** **Yes**, because adding positive numbers only pushes the sum above 12; it can never return to 10. The argument depends on the positivity assumption.

### Exercise 3 — Counterexample for Wrong Pruning

**Prompt:** Sequence `[8,-3]`, target 5. Is pruning on `total > target` still safe?

**Answer:** **No**. Choosing 8 gives total=8 > 5, yet taking -3 reaches 5. Never use this pruning condition when negative values exist without an appropriate bound.

### Exercise 4 — State Restoration

**Prompt:** An algorithm uses `used_columns` and `placement`. It adds column c to both structures, then calls only `placement.pop()` on backtrack. What happens?

**Answer:** Column c remains marked **occupied**, blocking later branches from trying c even though the queen was popped from `placement`. Always call both `used_columns.remove(c)` and `placement.pop()`, undoing every mutated auxiliary structure.

### Exercise 5 — N-Queens

**Prompt:** Why do two queens at `(r1,c1)` and `(r2,c2)` share a diagonal if `r1−c1 = r2−c2` or `r1+c1 = r2+c2`?

**Answer:** Cells along a diagonal shift row and column by equal magnitudes in the same or opposite directions. Thus `r−c` stays constant along one diagonal family and `r+c` stays constant along the other. Checking both expressions detects all diagonal conflicts.

### Exercise 6 — One Solution vs. All Solutions

**Prompt:** With `values=[2,3,5,6]` and target 8, if the program stops upon finding the first solution, does it satisfy “list all solutions”?

**Answer:** No. That input has two index solutions `(0,3)` and `(1,2)`. Stopping at the first applies only when the spec asks for **any single solution**.

### Exercise 7 — Optimality Bounds

**Prompt:** Solving a **minimization** problem, the incumbent best solution costs 20. A branch has a proved lower bound of 23. Can we prune? What if the lower bound equals 20?

**Answer:** With lower bound 23, the branch cannot beat cost 20, so **pruning is safe**. If the lower bound equals 20, you may prune when needing **one optimal solution**, yet must not prune if required to **list all optimal solutions**.

### Exercise 8 — Designing State

**Prompt:** We must choose mandatory and optional lessons with total duration ≤ 120 minutes, while selecting at least one lesson from every topic group. Is storing `total` alone enough?

**Answer:** No. Two partial selections with the same `total` but **different covered topic groups** have different completion possibilities. State must also track **current index**, **covered groups**, **selected choices**, and checkable constraints.

### Exercise 9 — Subsets Containing Zero

**Prompt:** If `values=[0,5]` and target 5 are allowed, what happens if we record a solution as soon as `total=target` and return?

**Answer:** There are two index solutions: `(1,)` and `(0,1)`. Stopping early before considering remaining 0s misses a solution. The code in Section 8 deliberately **forbids zero** so early stopping stays safe.

### Exercise 10 — Complexity

**Prompt:** A problem has 20 independent include/skip decisions. At most how many subsets exist before constraints? Why doesn't pruning guarantee polynomial time?

**Answer:** There are `2^20 = 1,048,576` subsets. Pruning reduces nodes on many inputs, yet inputs can exist where nearly all branches remain feasible down to deep levels, keeping explored states exponential.

## 17. Summary Table and Self-Check Workflow

| Concept | Key Takeaway |
| --- | --- |
| Backtracking | Try a choice, explore deeper, undo, try next choice |
| State | Minimal information needed to determine valid next steps |
| Invariant | Property always holding across accepted prefixes |
| Infeasibility pruning | Discard branches proved unable to contain a solution |
| Feasibility upper bound | Prune if maximum reachable value still falls short of target |
| Branch and bound | Discard branches unable to beat incumbent optimal solution |
| Undo | Restore all mutable variables to parent call's exact state |
| Complete solution | Satisfies all rules and assigns all required decisions |
| Soundness | Every returned solution is valid |
| Completeness | No required solution is missed |
| Worst-case | Backtracking can still take exponential or factorial time |

Before writing a backtracking solver, check:

1. Does every choice move **closer to a terminal state** (e.g., index increases or unassigned variables drop)?
2. Do choices from a node cover **all** valid possibilities?
3. Which constraints can be checked **early**, and why can't a violation be repaired deeper in this branch?
4. Are any **feasibility bounds** or **optimality bounds** genuinely safe?
5. Upon backtracking, are **all temporary mutations** undone?
6. When recording a solution, is an **independent copy** saved?
7. Does the problem ask for **one solution**, **solution count**, **all solutions**, or **an optimal solution**?
8. Do bound calculation cost, state count, and recursion depth fit resource budgets?

## 18. Conclusion

**Backtracking** turns a large combinatorial space into a decision tree, diving into each candidate and returning to the parent state to try alternatives. Its three core actions are **choose, explore, undo**; a pruning rule is permitted only with solid proof that the branch cannot yield a required answer or improve the incumbent optimum.

Subset sum demonstrates using an **upper bound on remaining elements**, while N-Queens shows maintaining multiple state structures and **pruning conflicting choices immediately**. Both examples highlight that **state, assumptions, and solution definitions** matter just as much as the recursive call itself.

In practical algorithm design, backtracking is powerful for constraint problems, provided it is paired with **safe pruning proofs, complexity analysis, invariant testing, and disciplined side-effect control**. Mastering these principles lets you apply backtracking reliably to puzzles, selection, scheduling, and combinatorial optimization.
