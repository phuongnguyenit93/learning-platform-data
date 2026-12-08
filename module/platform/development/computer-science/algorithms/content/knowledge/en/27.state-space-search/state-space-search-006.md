# Heuristics and Bounds for Remaining Cost

In **state-space search**, we often prefer not to explore every reachable state before knowing which ones are worth expanding. At a current state s, we have already spent some cost to reach s, while the **remaining cost** to complete a solution is still unknown. A **heuristic function** estimates that unknown portion. If the function also has the property of **never exceeding the true optimal remaining cost**, it becomes an **admissible lower bound** used to prove optimality and safely prune search branches.

This lesson belongs to **State-Space Search** and focuses on **Heuristics and bounds for remaining cost**. We will distinguish arbitrary heuristics from proven lower bounds and build two applied algorithms: **A\*** for shortest paths on a grid using Manhattan distance, and **branch-and-bound** for minimum-cost assignment via constraint relaxation. The lesson also explains **admissible** and **consistent**, proves why A* stops correctly with a suitable heuristic, presents upper bounds from feasible solutions, distinguishes pruning strictness when seeking one vs. all solutions, handles negative costs in assignment, covers common mistakes, and provides a standalone **Java 17+ program** with verifiable output.

**Learning objectives:** given a state under consideration, separate `g(s)` (spent cost) from `h(s)` (remaining bound/estimate); prove a bound via a relaxed problem; understand that admissible and consistent are not synonymous; use `f=g+h` to prioritize A* or prune optimally; use a feasible solution to form an upper bound; and verify with independent oracles rather than relying merely on runtime speed.

## 1. Spent cost, remaining cost, and optimal cost

Consider a **total-cost minimization** problem on a state space. There is a start state s₀, a set of goal states G, and transitions `s→s'` with cost `c(s,s')`. At a state s along a path being built, define:

- **`g(s)`:** the cost **already paid** to go from s₀ to s along the constructed/best-known path.
- **`h*(s)`:** the **true optimal remaining cost** from s to a goal, if one exists. This is the unknown quantity we aim to estimate; if no path to a goal exists, one may write `h*(s)=+∞`.
- **`h(s)`:** an estimate based on easily computable information at s, which must not be arbitrarily equated with h*.
- **`f(s)=g(s)+h(s)`:** the sum "already paid + remaining estimate," used for ordering or as a **lower bound** when h is proven admissible.

If step costs are non-negative and `h(s)=0` for all s, searching by f is simply **uniform-cost search/Dijkstra** by g. When h captures accurate information, the algorithm can prioritize promising states much more effectively.

### An estimate is not necessarily a safe bound

Suppose someone sets a heuristic "estimated remaining steps around 10" based on intuition. If a path actually finishes in 6 steps, h=10 **overestimates** and must not be used to prune branches when an optimal solution is required. It may still help approximate search, yet carries **no** optimality proof based on that h.

Conversely, if every solution from s is proven to require at least 4 units of cost, then h(s)=4 is a **safe lower bound**, even if the true cost is 4, 7, or 100.

**Distinguish three questions:**

1. "Which state looks promising?" — may use an **unproven heuristic**.
2. "Can I conclude no optimal solution was missed?" — requires a **proven bound** and proper algorithm handling.
3. "How good a complete solution do I already have?" — requires an **upper bound from a feasible solution**, not merely an estimate on an incomplete state.

## 2. Admissible: the core condition of a lower bound

For a **minimization** problem, h is called **admissible** if:

**`h(s)≤h*(s)` for all relevant states s.**

In pathfinding problems with non-negative edge costs, we usually choose **`h(s)≥0`** and **`h(goal)=0`**. The function h=0 is always admissible when remaining costs are non-negative, though it offers virtually no guidance beyond Dijkstra.

For a state s with a path to the goal, say `h*(s)=8`:

| Heuristic | Admissible? | Meaning |
|---|---|---|
| `h(s)=0` | Yes | Very loose, exploits no information |
| `h(s)=5` | Yes | Lower bound, at least 5 remaining |
| `h(s)=8` | Yes | Exact at s |
| `h(s)=10` | No | Exceeds optimum 8, may prune wrongly |

Admissibility is a property **across all states**, not just the start state or familiar examples. A function valid on an empty grid that fails when **cheap teleports** exist can cause A* to lose its optimality guarantee.

### How does a stronger lower bound help?

Suppose two admissible lower bounds `h₁(s)` and `h₂(s)` exist. If `h₂(s)≥h₁(s)` for every state, then `h₂` is said to **dominate** h₁; it gives a bound closer to or equal to the true cost. Given the same search model and evaluation cost for h, a stronger bound generally reduces the states needing expansion.

Yet **the cost of computing h is also algorithm runtime**. A very tight lower bound taking seconds per node can perform worse than a slightly looser bound computed in O(1).

If both h₁ and h₂ are admissible, then **`max(h₁,h₂)` is also admissible**, since neither exceeds h*. By contrast, **`h₁+h₂` is not automatically admissible**: the two bounds might **double-count** mandatory cost.

## 3. Consistent (monotone): transition-compatible bounds

On a path graph with non-negative edge costs, a heuristic is **consistent** if for **every edge s→v**:

**`h(s)≤c(s,v)+h(v)`**, and `h(goal)=0`.

This is the triangle inequality between "estimate at s" and "step once then estimate at v."

If h is consistent:

**`f(v)=g(s)+c(s,v)+h(v)≥g(s)+h(s)=f(s)`**

when v is generated from s along a known path. That means **f is non-decreasing along any search path**. In A* graph search with a consistent h, once a state is popped from the priority queue at its **best g**, it can be **closed** without ever reopening: this enables a simple and efficient implementation.

### Consistent implies admissible

Assume h(goal)=0 and there is a path from s to a goal with edge costs c₁,...,c_k. Applying consistency step by step:

`h(s)≤c₁+h(s₁)≤c₁+c₂+h(s₂)≤...≤Σ_i c_i+h(goal)=Σ_i c_i`.

Taking the minimum over all paths from s to the goal yields **`h(s)≤h*(s)`**. Hence with goals normalized to h=0:

**consistent ⇒ admissible.**

However, the converse **does not hold**: an admissible heuristic can still be inconsistent. This matters when using a **closed set** to avoid re-examining states.

### Counterexample: admissible but not consistent

Directed graph with edges and weights:

~~~text
S -> A  (3)       A -> G  (2)
S -> B  (1)       B -> A  (1)
                   B -> G  (100)
~~~

The optimum is **S→B→A→G**, total **4**. Set:

- `h(G)=0`.
- `h(A)=0`, whereas `h*(A)=2`.
- `h(B)=3`, equal to the true cost from B via A to G.
- `h(S)=0`.

All h values are **admissible**, yet on edge B→A of weight 1:

**`h(B)=3 > 1+h(A)=1`**, violating consistency.

A* initially discovers A with g=3,f=3 and B with g=1,f=4; it can **close A before** finding the better path through B. If when processing B the algorithm discovers g(A)=2 yet **skips it because A is already closed**, it keeps path S→A→G totaling **5** and can return the wrong answer.

**Fix:** with an **admissible yet inconsistent** heuristic, implement A* graph search to allow **reopening** a closed state when a **strictly smaller** new g is found. Or use a consistent heuristic to close permanently and safely. Merely having "h not exceed h*" **is insufficient** for closed-only A*.

## 4. A*: prioritizing f=g+h and stopping at the goal

A* maintains a **priority queue** of discovered states ordered by key:

**`f(s)=g(s)+h(s)`**.

With non-negative edges, an admissible h, and proper handling of duplicates/closing/reopening, A* finds an optimal solution. The code in this lesson uses **consistent Manhattan h** on a 4-directional grid, so each cell is closed at most once.

### Basic A* loop

~~~text
g[start] = 0
push(start, priority = g[start] + h(start))

while priority queue not empty:
    take state x with smallest f
    if x is a stale queue entry:
        continue
    if x is already safely CLOSED (consistent h):
        continue

    mark x CLOSED
    if x is goal:
        reconstruct path and return g[x]

    for each valid successor y of x with cost c(x,y):
        candidate = g[x] + c(x,y)
        if y not closed and candidate < g[y]:
            g[y] = candidate
            parent[y] = x
            push(y, priority = candidate + h(y))

return NO_PATH
~~~

**Important:** the line "skip y if already closed" is safe only with a **consistent** h and matching assumptions. If h is merely admissible, you must allow updating a better g[y] and **reopening y**; unconditionally skipping closed nodes fails on the counterexample in Section 3.

### Why not stop immediately when seeing the goal as a neighbor?

The goal is not merely **finding** a path, but finding an **optimal path**. The first path to the goal discovered in the open list may be expensive; the priority queue must decide when it becomes the smallest candidate worth expanding. Under standard assumptions, A* terminates when **the goal is popped/expanded from the queue** with optimal g, not when it is first pushed onto the queue.

### Why can the same state be pushed onto the queue multiple times?

Java `PriorityQueue` does not directly support decrease-key on an existing entry. When a smaller `g[y]` is found, we can **push a new entry** instead of modifying the old element. On pop, discard **stale** entries whose g does not equal the current bestG[y]. This works when update checks are complete and h is consistent for closed-only; the queue may temporarily hold outdated entries.

### The heuristic is not a traveled edge weight

A common mistake is updating:

`g[y]=g[x]+h(y)`

instead of using the **actual edge cost** `c(x,y)`. Then g is no longer the cost of any valid path; every A* proof fails. **The heuristic is added only to f for prioritization**, never substituted for state transition costs.

## 5. Manhattan distance: lower bound for 4-directional grids

On a square grid, valid steps move **up, down, left, right** by one cell at cost **1** and may be blocked by walls `#`. Given current cell v=(r,c) and goal=(r_g,c_g):

**`h_M(v)=|r−r_g|+|c−c_g|`.**

This is Manhattan distance.

### Proof of admissibility

Each 4-directional step changes **at most one unit** of one coordinate. To get from (r,c) to (r_g,c_g), even with no obstacles, one must change coordinates by at least:

`|r−r_g|+|c−c_g|`

units in total. Walls can only **lengthen or block** paths; they cannot create a path with fewer steps than Manhattan. Therefore:

**`h_M(v)≤h*(v)`.**

If no path remains due to walls, `h*(v)=+∞`, and any finite Manhattan value remains a valid lower bound.

### Proof of consistency

Between two adjacent cells u→v, one step changes Manhattan distance by **exactly ±1** (or 0 in other variants), so always:

`h_M(u)≤1+h_M(v)`.

Since edge cost is 1, h_M is consistent. Walls only remove valid edges, so they cannot violate the inequality on the remaining edges.

### Example where obstacles prevent a straight path

~~~text
S..#G
...#.
.....
~~~

S is at (0,0), goal at (0,4). The heuristic at S is **4**, since the column difference is 4. Yet the wall at column 3 in rows 0 and 1 forces a detour down to row 2 and back up, making the true optimal cost **8**. This illustrates **admissible yet inexact**:

**`h_M(S)=4≤h*(S)=8`.**

An optimal path:

~~~text
(0,0) -> (0,1) -> (0,2) -> (1,2)
      -> (2,2) -> (2,3) -> (2,4)
      -> (1,4) -> (0,4)
~~~

It has exactly 8 edges. A* must examine some states not on the solution path, yet still yields the exact answer.

### When is Manhattan no longer safe?

- **Diagonal movement** costing 1 per step: from (0,0) to (1,1) takes only **1 step**, yet Manhattan=2 ⇒ **overestimates**.
- **Teleports/portals** jumping far for cost 1 or 0: Manhattan can exceed true cost.
- Some grid steps costing **less than 1**: step-based Manhattan is no longer a lower bound for **monetary cost**.
- Arbitrary state transitions not constrained to coordinate changes of 1: the bound proof must be redone.

A good heuristic depends on the **actual transition rules of the problem**, not merely the shape of the data.

## 6. Ways to construct proven lower bounds

A systematic way to create an admissible h is to solve a **relaxed problem** from state s. We allow extra choices or drop constraints, making the problem **easier** to optimize. Consequently, the optimum of the relaxed problem **cannot exceed** the optimum of the original problem under minimization.

If `F_original(s)` is the set of valid complete solutions from s, and `F_relaxed(s)⊇F_original(s)`, then:

**`min_{x∈F_relaxed(s)}cost(x)≤min_{x∈F_original(s)}cost(x)=h*(s)`.**

Hence the optimal solution of the relaxed problem is an **admissible lower bound**.

### Familiar relaxation examples

1. **Grid with walls:** drop all walls, leaving Manhattan distance under 4-directional unit-cost moves.
2. **8-puzzle:** sum of Manhattan distances of **non-blank tiles** to their target positions, when each move swaps the blank with one tile at cost 1. Each move shifts one tile by one cell, reducing the Manhattan sum by at most 1 per step. This is a lower bound on remaining steps.
3. **One-to-one assignment:** for the remaining tasks, temporarily drop the constraint "each column/job can be chosen at most once" so each row independently picks its cheapest available column. The sum of row minima does not exceed the cost of any real assignment.
4. **Graph paths:** drop certain obstacles or edge restrictions to get a cheaper path cost; verify that "dropping restrictions" truly enlarges the solution set rather than turning it into a different optimization problem.
5. **Scheduling:** drop some resource conflicts to solve a smaller problem; the relaxed optimal cost is a lower bound if costs and objectives stay consistent.
6. **Costed matching:** dropping some matching constraints enlarges feasible solutions to give a lower bound, yet distinguish "minimum cost when all tasks are assigned" from "choosing 0 pairs is allowed": relaxing the obligation to perform tasks can yield a valid yet nearly useless bound.

### Combining bounds

If h₁, h₂ are both proven admissible, one can use:

**`h(s)=max(h₁(s),h₂(s))`**.

Since each h_i≤h*, the max never exceeds h*. However, do not directly add h₁+h₂ if the two bounds **double-count costs**. Addition is safe only with **cost partitioning** or an explicit argument that the mandatory cost components are disjoint.

### Bound strength vs. computation cost

Heuristic h=0 is usually O(1) yet offers little help. Constraint relaxation can cost O(n²), O(n³), or more per state. Practical benefit depends on:

- Reduction in expanded states.
- Cost of evaluating h at each state.
- Cost of storing tables/memoization.
- Tightness of h relative to h*.
- Frequency of duplicate states and closed/dominance management.

A good search algorithm does not necessarily pick the **tightest possible lower bound**, but rather a bound strong enough at a **reasonable computation cost**.

## 7. Branch-and-bound: using bounds to prune branches

**Branch-and-bound** solves optimization problems by maintaining the **best known feasible solution**, called the **incumbent**, and using bounds for unexplored branches.

For **minimization**:

- **`UB` (upper bound)** = cost of a **complete feasible solution** currently held. Because the optimum C* cannot exceed any feasible solution's cost, `C*≤UB`.
- **`LB(node)` (lower bound)** = lowest cost **possibly** achievable from a state/node according to a proven bound, `LB(node)≤optimum cost in node's subtree`.
- If **`LB(node)≥UB`**, no descendant branch can produce a solution **strictly better** than the incumbent, so we can **prune** when only **one optimal solution** is needed.

Typically:

**`LB(node)=g(node)+h_LB(node)`**,

where g is the cost fixed by decisions in the prefix, and h_LB is a lower bound on the remaining cost.

### Why must the upper bound be feasible?

If UB=20 comes from a real solution and LB(node)=25, the node definitely holds no solution cheaper than 20. Yet if "UB=20" were merely a **speculative guess with no solution**, pruning would be **unjustified**.

One can initialize UB=+∞ and update upon finding the first feasible solution. To prune earlier, build a **complete greedy solution** and keep its cost as UB. Even if greedy is suboptimal, its value is still a **valid upper bound** as long as the greedy solution satisfies all constraints.

### Strict > or ≥ when pruning?

- **Need only one optimal solution:** if `LB≥UB`, it cannot **strictly improve** UB ⇒ safe to prune.
- **Want to list or count all solutions tied at the optimal cost:** cannot prune branches with `LB=UB` just because one solution was found; that branch may hold **another optimal solution**. In that case prune when `LB>UB`, while managing counting/traversal properly.

This is why the Java assignment solver below returns only **one** optimal assignment and may prune on equality.

### Maximization reverses the direction

If the objective is **maximization** (e.g., maximizing reward), a branch needs an **upper bound on maximum achievable value**; the incumbent keeps a **lower bound** from a feasible solution. Pruning happens when the branch's upper bound ≤ best feasible value. Do not copy minimization's `LB≥UB` condition blindly to maximization.

## 8. Lower bound for the n×n assignment problem

There are n people and n jobs. Each person r is assigned **exactly one** job c; each job is also used **exactly once**. Assignment cost is `cost[r][c]`, which may be negative (for instance, treating negative cost as benefit). Objective:

**`min Σ_{r=0}^{n−1}cost[r][assign[r]]`**

where `assign` is a **permutation** of `0..n−1`.

### Search state

We assign people in row order:

- `row` is the index of the next person to assign.
- `used[c]` tracks whether job c has been used in the prefix.
- `g` is the sum of costs for people `0..row−1` already assigned.
- `current[r]` records the chosen column for each assigned r.
- `best` is the cost of a **complete feasible** permutation found so far.

Branching picks an unused column c for person `row`:

**`g' = g + cost[row][c]`**, sets used[c]=true, and recurses on row+1.

Using pure DFS, there are **n!** complete assignments in the worst case. Branch-and-bound seeks to prove that certain prefixes cannot beat `best` so their descendants need not be explored.

### Lower bound by dropping column-uniqueness among remaining rows

For the set of unused columns `U={c:used[c]=false}`, define:

**`h_LB(row,used)=Σ_{r=row}^{n−1} min_{c∈U} cost[r][c]`.**

Key point: **each future row independently takes its minimum from the same U**, so the relaxation **allows multiple rows to pick the same column**. That is **not** a valid solution, yet it forms a **lower bound**.

Proof: in any real completion from the current state, each row r≥row must choose a column `a_r∈U` with all a_r pairwise distinct. For each r:

**`min_{c∈U}cost[r][c]≤cost[r][a_r]`**.

Summing over all remaining rows:

**`h_LB≤Σ_{r≥row}cost[r][a_r]`**.

Adding the prefix cost g:

**`LB=g+h_LB≤total cost of every completion in the branch`.**

This is a **direct admissibility proof**, not based on empirical testing. The proof still holds when some `cost[r][c]` are **negative**; do not clamp negative entries to 0, as doing so can push the bound above the true cost.

### Assignment matrix example

~~~text
          Job0 Job1 Job2 Job3
Person0      9    2    7    8
Person1      6    4    3    7
Person2      5    8    1    8
Person3      7    6    9    4
~~~

**Root lower bound:** row minima are 2, 3, 1, 4, so:

**`LB(root)=2+3+1+4=10`.**

Yet these minima pick Job2 for both Person1 and Person2, so **10 is not necessarily feasible**.

A row-wise greedy assignment:

- Person0→Job1, cost 2.
- Person1→Job2, cost 3.
- Person2→Job0, cost 5.
- Person3→Job3, cost 4.

Total **14** is a **feasible upper bound**.

Optimal search improves the incumbent to:

**`assign=[1,0,2,3]`**,

cost **`2+6+1+4=13`**. Since all options better than 13 are eliminated by bounds or explored, the optimal cost is **13**.

### Illustrating a prunable branch

Suppose we already have incumbent UB=13, and the prefix assigns:

- Person0→Job1, cost 2.
- Person1→Job0, cost 6.
- Prefix g=8, remaining columns U={Job2,Job3}.

The remaining two rows have minima:

- Person2: min(1,8)=1.
- Person3: min(9,4)=4.

**`LB=8+1+4=13`.**

If only **one optimal solution** is needed, this branch can be pruned because no option **strictly better than 13** remains; it might contain a solution equal to 13, yet listing all optima is not required.

If the goal were **counting all optimal assignments**, equality would have to be handled differently as noted in Section 7.

## 9. Ways to strengthen bounds for assignment

"Sum of row minima" is easy to compute, though sometimes loose. Some improvements:

1. **Greedy completion UB:** instead of waiting for the first leaf, immediately construct a feasible assignment by picking the cheapest unused job row by row. This is an **upper bound**, not a lower bound.
2. **Reorder branching:** try low-cost columns first to find a good UB sooner; reordering changes actual node counts without changing the LB proof.
3. **Tighter assignment relaxation:** solve the remaining optimal assignment among unassigned rows/columns using an exact assignment algorithm. That value is actually the true remaining optimum in pure assignment—very tight, yet potentially expensive at every node.
4. **Combine two valid bounds:** for example, a row-wise bound and an independent column-wise bound can be combined with **max** when both are proven admissible. Do not add both together because that easily **double-counts** mandatory costs.
5. **Dominance/memoization:** if two decision paths reach the **same future state** (e.g., same row and usedMask), keep the prefix with smaller g; a prefix with larger g cannot do better later because the remaining choices are identical. This is a different pruning mechanism from heuristic LB and requires exact state management.

**Note:** if the problem is purely a square assignment cost matrix with no extra constraints, dedicated assignment algorithms such as the **Hungarian algorithm** are usually much better suited than branch-and-bound for large n. This example is meant to teach **how to prove and exploit lower bounds**, not to suggest factorial search over Hungarian in all practical settings.

## 10. Exact values, negative constraints, and overflow limits

### Negative costs: where A* and branch-and-bound differ

Standard A* on path graphs usually assumes **non-negative edge costs**. With negative edges or negative cycles, "stopping on the first popped goal" and state-closing rules must be revisited. With a negative cycle reaching a goal, a **finite shortest path may not even exist**.

Conversely, the **assignment** problem has n decisions with each column used once, so the decision tree has no infinite cycles. Pair costs can be negative while the minima relaxation still yields a valid lower bound; totals can be negative such as `−13`. Do not apply the "h≥0" rule from non-negative pathfinding to optimization problems with negative costs.

### Overflow

When costs are stored as `long`, `g+cost`, `g+h`, or sums of minima can exceed the 64-bit range. Normal Java long addition performs **wraparound** on overflow, corrupting bound comparisons and potentially pruning optimal solutions.

The demo implementation:

- Uses **long** for costs/answers.
- Uses **Math.addExact** when adding costs or lower bounds to detect overflow and throw `ArithmeticException` instead of silently miscomputing.
- For grids of practical size, step cost is 1, yet still uses long for g/f for clarity.
- If inputs require mathematical sums exceeding long, switch numeric types to **BigInteger** and adjust data accordingly; never drop overflow checks and trust the output.

A branch whose lower bound overflows may be rejected even if the true optimal solution fits in long: that is a **limitation of this API**, not a proof of infeasibility. For large matrices, arithmetic must be designed for the full range of possible costs.

## 11. Standalone Java 17+: grid A* and assignment branch-and-bound

A single program implements **two bound-proven cases**. They have different goals yet share the same mindset of "known spent cost + bound on remaining cost":

- **Grid A\*:** characters `S` (start), `G` (goal), `.` (walkable cell), `#` (wall); 4-directional steps, each costing 1. The **Manhattan** heuristic is both admissible and consistent. Returns **distance**, **coordinate list of an optimal path**, and number of cells actually popped and processed `expanded`.
- **Assignment BnB:** square matrix `long[][] cost`, all person–job pairings allowed, one job per person and one person per job. Initially builds a **feasible greedy** solution for an upper bound. Uses the lower bound **sum of minima of unassigned rows over remaining free columns** to prune branches. Returns **optimal cost**, **selected columns by row**, DFS node count `explored`, and pruned node count `pruned`.

**A\*** uses `closed[][]` safely because Manhattan is consistent for 4-directional unit-cost moves; do not reuse this exact logic for admissible-but-inconsistent heuristics. **BnB** allows negative costs since its decision tree is finite; all additions check for overflow. On invalid input, the program throws `IllegalArgumentException`.

Save as **`HeuristicBoundsDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public final class HeuristicBoundsDemo {
    private record Cell(int row, int col, long g, long f) {}

    private record GridResult(
            long distance, List<String> path, int expanded) {}

    private record AssignmentResult(
            long cost, List<Integer> columns,
            long explored, long pruned) {}

    private static long manhattan(
            int row, int col, int goalRow, int goalCol) {
        return Math.abs((long) row - goalRow)
                + Math.abs((long) col - goalCol);
    }

    static GridResult aStar(String[] lines) {
        if (lines == null || lines.length == 0
                || lines[0] == null || lines[0].isEmpty()) {
            throw new IllegalArgumentException("Invalid grid");
        }

        int height = lines.length;
        int width = lines[0].length();
        char[][] grid = new char[height][width];
        int startRow = -1, startCol = -1;
        int goalRow = -1, goalCol = -1;
        int starts = 0, goals = 0;

        for (int r = 0; r < height; r++) {
            if (lines[r] == null || lines[r].length() != width) {
                throw new IllegalArgumentException(
                        "Grid must be rectangular");
            }
            for (int c = 0; c < width; c++) {
                char ch = lines[r].charAt(c);
                if (ch != '.' && ch != '#'
                        && ch != 'S' && ch != 'G') {
                    throw new IllegalArgumentException(
                            "Unknown grid character");
                }
                grid[r][c] = ch;
                if (ch == 'S') {
                    starts++;
                    startRow = r;
                    startCol = c;
                } else if (ch == 'G') {
                    goals++;
                    goalRow = r;
                    goalCol = c;
                }
            }
        }
        if (starts != 1 || goals != 1) {
            throw new IllegalArgumentException(
                    "Require exactly one S and one G");
        }

        long[][] bestG = new long[height][width];
        int[][] parentRow = new int[height][width];
        int[][] parentCol = new int[height][width];
        boolean[][] closed = new boolean[height][width];

        for (int r = 0; r < height; r++) {
            Arrays.fill(bestG[r], Long.MAX_VALUE);
            Arrays.fill(parentRow[r], -1);
            Arrays.fill(parentCol[r], -1);
        }

        Comparator<Cell> order = (a, b) -> {
            int x = Long.compare(a.f(), b.f());
            if (x != 0) return x;
            x = Long.compare(b.g(), a.g()); // Higher g on equal f.
            if (x != 0) return x;
            x = Integer.compare(a.row(), b.row());
            return x != 0 ? x
                    : Integer.compare(a.col(), b.col());
        };
        PriorityQueue<Cell> open = new PriorityQueue<>(order);

        bestG[startRow][startCol] = 0L;
        open.add(new Cell(startRow, startCol, 0L,
                manhattan(startRow, startCol, goalRow, goalCol)));

        int expanded = 0;
        int[][] moves = {
            {-1, 0}, {0, 1}, {1, 0}, {0, -1}
        };

        while (!open.isEmpty()) {
            Cell node = open.remove();
            int r = node.row(), c = node.col();

            // A new better g may have superseded this heap entry.
            if (node.g() != bestG[r][c] || closed[r][c]) {
                continue;
            }
            closed[r][c] = true;
            expanded++;

            if (r == goalRow && c == goalCol) {
                List<String> path = new ArrayList<>();
                int pr = r, pc = c;
                while (true) {
                    path.add("(" + pr + "," + pc + ")");
                    if (pr == startRow && pc == startCol) {
                        break;
                    }
                    int nr = parentRow[pr][pc];
                    int nc = parentCol[pr][pc];
                    if (nr < 0 || nc < 0) {
                        throw new IllegalStateException(
                                "Broken A* parent path");
                    }
                    pr = nr;
                    pc = nc;
                }
                Collections.reverse(path);
                return new GridResult(
                        node.g(), List.copyOf(path), expanded);
            }

            for (int[] move : moves) {
                int nr = r + move[0];
                int nc = c + move[1];
                if (nr < 0 || nr >= height
                        || nc < 0 || nc >= width
                        || grid[nr][nc] == '#'
                        || closed[nr][nc]) {
                    continue;
                }

                long newG = Math.addExact(node.g(), 1L);
                if (newG < bestG[nr][nc]) {
                    bestG[nr][nc] = newG;
                    parentRow[nr][nc] = r;
                    parentCol[nr][nc] = c;
                    long newF = Math.addExact(newG,
                            manhattan(nr, nc, goalRow, goalCol));
                    open.add(new Cell(nr, nc, newG, newF));
                }
            }
        }
        return new GridResult(-1L, List.of(), expanded);
    }

    private static final class AssignmentSolver {
        private final int n;
        private final long[][] cost;
        private final boolean[] used;
        private final int[] current;
        private final int[] bestColumns;
        private long best;
        private long explored;
        private long pruned;

        AssignmentSolver(long[][] input) {
            if (input == null || input.length == 0) {
                throw new IllegalArgumentException(
                        "Assignment matrix must be nonempty");
            }
            n = input.length;
            cost = new long[n][n];
            for (int r = 0; r < n; r++) {
                if (input[r] == null || input[r].length != n) {
                    throw new IllegalArgumentException(
                            "Require a square cost matrix");
                }
                cost[r] = input[r].clone();
            }
            used = new boolean[n];
            current = new int[n];
            bestColumns = new int[n];

            // A complete GREEDY assignment: a valid upper bound.
            boolean[] greedyUsed = new boolean[n];
            long initial = 0L;
            for (int r = 0; r < n; r++) {
                int chosen = -1;
                for (int c = 0; c < n; c++) {
                    if (!greedyUsed[c]
                            && (chosen == -1
                                || cost[r][c] < cost[r][chosen])) {
                        chosen = c;
                    }
                }
                greedyUsed[chosen] = true;
                bestColumns[r] = chosen;
                initial = Math.addExact(initial, cost[r][chosen]);
            }
            best = initial;
        }

        // Lower bound: allow remaining rows to reuse columns.
        // Reusing columns makes the relaxation CHEAPER (or equal).
        private long lowerBound(int row, long spent) {
            long result = spent;
            for (int r = row; r < n; r++) {
                boolean found = false;
                long minCost = 0L;
                for (int c = 0; c < n; c++) {
                    if (!used[c] && (!found
                            || cost[r][c] < minCost)) {
                        minCost = cost[r][c];
                        found = true;
                    }
                }
                if (!found) {
                    throw new IllegalStateException(
                            "No available column");
                }
                result = Math.addExact(result, minCost);
            }
            return result;
        }

        private void dfs(int row, long spent) {
            explored++;
            long bound = lowerBound(row, spent);
            if (bound >= best) {
                pruned++;
                return; // Only ONE optimum is required.
            }
            if (row == n) {
                best = spent;
                System.arraycopy(
                        current, 0, bestColumns, 0, n);
                return;
            }

            for (int c = 0; c < n; c++) {
                if (used[c]) {
                    continue;
                }
                used[c] = true;
                current[row] = c;
                dfs(row + 1,
                        Math.addExact(spent, cost[row][c]));
                used[c] = false;
            }
        }

        AssignmentResult run() {
            dfs(0, 0L);
            List<Integer> columns = new ArrayList<>();
            for (int col : bestColumns) {
                columns.add(col);
            }
            return new AssignmentResult(best,
                    List.copyOf(columns), explored, pruned);
        }
    }

    static AssignmentResult assign(long[][] cost) {
        return new AssignmentSolver(cost).run();
    }

    private static void showGrid(String name, String... grid) {
        GridResult r = aStar(grid);
        System.out.println(name + ": distance=" + r.distance()
                + ", path=" + r.path()
                + ", expanded=" + r.expanded());
    }

    private static void showAssignment(
            String name, long[][] cost) {
        AssignmentResult r = assign(cost);
        System.out.println(name + ": cost=" + r.cost()
                + ", columns=" + r.columns()
                + ", explored=" + r.explored()
                + ", pruned=" + r.pruned());
    }

    public static void main(String[] args) {
        showGrid("Open",
                "S...",
                ".##.",
                "...G");

        showGrid("Detour",
                "S..#G",
                "...#.",
                ".....");

        showGrid("Blocked",
                "S#G",
                "###",
                "...");

        showGrid("Direct", "S.G");

        showGrid("Narrow",
                "S#..G",
                ".#.#.",
                "...#.");

        showAssignment("Classic", new long[][] {
            {9, 2, 7, 8},
            {6, 4, 3, 7},
            {5, 8, 1, 8},
            {7, 6, 9, 4}
        });

        showAssignment("Negative", new long[][] {
            {-5, 4, 3},
            { 2,-6, 1},
            { 4, 3,-2}
        });

        showAssignment("Ties", new long[][] {
            {1, 1},
            {1, 1}
        });

        showAssignment("Single", new long[][] {
            {7}
        });

        showAssignment("Greedy trap", new long[][] {
            {1,   2},
            {2, 100}
        });

        showAssignment("Mixed", new long[][] {
            { 0, 3,-1},
            { 2,-2, 1},
            {-3, 4, 2}
        });
    }
}
~~~

Compile/run with **JDK 17 or newer**:

~~~bash
javac HeuristicBoundsDemo.java
java HeuristicBoundsDemo
~~~

**Exact stdout** with neighbor order up–right–down–left and comparator `(f ascending, g descending, row ascending, col ascending)` in the code:

~~~text
Open: distance=5, path=[(0,0), (0,1), (0,2), (0,3), (1,3), (2,3)], expanded=6
Detour: distance=8, path=[(0,0), (0,1), (0,2), (1,2), (2,2), (2,3), (2,4), (1,4), (0,4)], expanded=11
Blocked: distance=-1, path=[], expanded=1
Direct: distance=2, path=[(0,0), (0,1), (0,2)], expanded=3
Narrow: distance=8, path=[(0,0), (1,0), (2,0), (2,1), (2,2), (1,2), (0,2), (0,3), (0,4)], expanded=9
Classic: cost=13, columns=[1, 0, 2, 3], explored=11, pruned=6
Negative: cost=-13, columns=[0, 1, 2], explored=1, pruned=1
Ties: cost=2, columns=[0, 1], explored=1, pruned=1
Single: cost=7, columns=[0], explored=1, pruned=1
Greedy trap: cost=4, columns=[1, 0], explored=4, pruned=1
Mixed: cost=-6, columns=[2, 1, 0], explored=1, pruned=1
~~~

### How to read the A* output?

- **Open:** Manhattan from S to G is 5; a valid path of length 5 exists so h is exact at the source. A* expands 6 cells, including start and goal.
- **Detour:** h at start is only 4, yet the real path must detour along the bottom row, length 8. Walls loosen the heuristic; they do not make it overestimate.
- **Blocked:** goal is completely isolated; A* expands only S and empties the queue, returning distance=−1, empty path. **−1 denotes no path**, not a negative cost.
- **Direct:** single row with S.G, 2 steps apart, yielding a path of 3 cells.
- **Narrow:** corridor forces going down, across right, and back up; returned path has 8 steps. Saving parent coordinates whenever g improves reconstructs the full path.

The `expanded` count depends on priority-queue tie-breaking, so it is not an invariant property of the problem. Two different optimal paths can share the same distance; the code returns **one** path per its deterministic ordering.

### How to read the branch-and-bound output?

- **Classic:** greedy first finds upper bound 14; DFS uses LB to prove the optimal cost is **13** with assignment [1,0,2,3].
- **Negative:** three diagonal pairs have costs −5, −6, −2, totaling **−13**. Greedy already hits the optimum; root lower bound is also −13 so DFS can prune immediately and still be correct.
- **Ties:** two people and two jobs all cost 1. There are **two optimal assignments** totaling 2, yet the problem asks for only one, so equality is pruned and [0,1] is printed.
- **Single:** one person/one job, unique solution of cost 7. One root node suffices when greedy and LB match.
- **Greedy trap:** matrix [[1,2],[2,100]]; greedy picks 1 first and is forced to take 100 ⇒ **101**, whereas assignment [1,0] totals **2+2=4**. Since root LB < 101, DFS explores and corrects the initial solution.
- **Mixed:** has negative costs; assignment [2,1,0] yields −1+(−2)+(−3)=**−6**.

`explored` counts every entry into dfs, including nodes pruned immediately. `pruned` counts nodes discarded when `LB≥best`; it is **not** the number of complete solutions skipped and does not tell how many optimal solutions exist.

### Why does A* not need reopening in the code?

Consistency of Manhattan on a 4-directional unit-cost grid ensures each cell is popped with optimal g before being closed. If you replace the heuristic with one that is merely admissible yet inconsistent, you must also modify the closed-set check and heap handling; do not swap only the `manhattan` function and leave the rest of the algorithm unchanged.

### Why can the assignment solver rightly prune at the root?

If greedy already found a solution of cost U, and the root lower bound also equals U, then:

**`LB(root)≤C*≤UB=U`**.

Equal bounds ⇒ `C*=U`. No further nodes need to be expanded to prove optimality. This does not mean greedy is **always** optimal: the Greedy trap example shows the initial upper bound can be quite loose.

## 12. Complexity analysis

### A* on a 4-directional R×C grid

Maximum states **`V=R·C`**, each cell has at most 4 edges so **`E=O(V)`**.

In the consistent Manhattan version:

- Each cell is expanded at most once; edge checks are O(E).
- With `PriorityQueue` and duplicate/stale entries, there are O(E) insertions, each O(log E) in the general bound. On grids, E=O(V).
- **Time `O(RC·log(RC))`** in the worst-case bound for this code.
- **Space `O(RC)`** for grid, bestG, parent, closed, and heap entries.

When heuristic h=0 on a unit-cost grid, plain **BFS** in O(RC) time can find shortest distances. Thus A* is not automatically faster than BFS on every grid; its benefit depends on how many cells h helps skip.

On huge implicit state spaces (puzzles, planning), reachable states can grow **exponentially** in solution depth; O(E log E) describes cost in terms of **the number of states/edges actually represented**, not meaning A* is always polynomial in the puzzle description length.

### n×n assignment branch-and-bound

- Without pruning, there are n! complete assignments.
- At depth `row`, `lowerBound` scans unassigned rows and unused columns in at most O(n²) time.
- Worst-case DFS nodes is `1+n+n(n−1)+...+n! = O(n!)` asymptotically.
- Thus a conservative bound is **`O(n²·n!)`** time (besides O(n²) input copy and greedy init).
- Space **`O(n²)`** for the matrix plus O(n) for used, current, bestColumns, and recursion.

Branch-and-bound carries **no** fast runtime guarantee across all cost inputs. A loose lower bound can still force exploring nearly every node. Conversely, an instance where root LB equals the greedy solution is proven immediately, as in Negative/Ties/Single in stdout.

### The cost of computing h must also be counted

If every node generation runs an O(n³) algorithm for a stronger heuristic, total time multiplies by the number of h evaluations; you cannot count pruned nodes alone. When comparing two heuristics, record **expanded nodes, time per bound, total runtime, and peak memory**, and confirm both still return the exact same optimum.

## 13. Dominance, duplicate states, and memoization

### Duplicate states in A*

Two different paths can reach **the same cell** or puzzle configuration. If the same state s is reached with g=10 and g=7, the remaining cost from s **does not depend on the prior path** (the Markov assumption). Hence the g=10 path is **dominated** by the g=7 path: it cannot yield a better solution from s when remaining actions are identical.

A* stores **bestG[state]** to update only when a smaller g is found. With a consistent h, once a state is closed at optimal g, discarding all subsequent arrivals at that state is safe.

If the problem has **history-dependent** constraints — e.g., whether a key was used, remaining fuel, or whether a special vertex was visited — storing only `(r,c)` **is insufficient to describe the state**. Such information must be included in the state key; otherwise deduplication/dominance can prune valid paths.

### Duplicate states in assignment

Two different decision orders can lead to **the same set of used columns** and remaining rows, even with different prefix costs. Defining the state by `(row,usedMask)` allows memoizing the best g reaching that state; a later arrival with larger g is dominated.

In the assignment example with **fixed increasing row order**, every state `(row, usedMask)` can arise from many assignments of prior rows. Memoization can cut redundant work, yet must be keyed correctly by **the set of used columns**, never by `row` alone.

**Do not confuse:** a lower bound LB and dominance rely on different principles. LB compares a branch against the global incumbent; dominance compares two paths reaching **the same future state**.

## 14. Proof of pruning correctness and termination

### Branch-and-bound

Maintain the invariant: `best` is the cost of a **complete feasible assignment**, so always `C*≤best`.

At node N, every solution in its subtree satisfies:

`totalCost≥LB(N)`.

If `LB(N)≥best`, every solution in the subtree has cost≥best and cannot improve the incumbent. Pruning **never drops any solution with cost strictly less than best**.

When not pruned, the algorithm tries every unused column for the current row, skipping no valid choice. Because the decision tree is finite, DFS terminates. Once no unexplored branches remain, all ungenerated solutions have been proven unable to beat the incumbent. Therefore `best=C*`.

**Equality and tied optima:** when **one optimum** suffices, pruning `LB≥best` is valid. When **all optima** are needed, this proof only guarantees not missing **strictly better** solutions, not retaining solutions **tied with** `best`.

### A* with consistent h

Let C* be the optimal cost to the goal. On any optimal path from start to goal, for every node x:

**`g_opt(x)+h(x)≤g_opt(x)+h*(x)≤C*`**,

assuming h is admissible.

A* always pops the node with smallest f in open. With a consistent h, when node x is popped for the first time and closed, g(x) is the optimal cost to reach x; no better path to it can appear later. When the goal is popped, h(goal)=0 so `f(goal)=g(goal)`. If g(goal)>C*, there would still have to be an unexpanded node on an optimal path with f≤C*<g(goal), contradicting that the goal had the smallest f. Thus g(goal)=C*.

This argument relies simultaneously on:

- **Admissible h** so f never exceeds optimal cost along an optimal path.
- **Consistent h** to allow permanent closing without reopening.
- **Non-negative edge costs** and accurate g/queue handling in the standard variant.
- **Complete state modeling** so cost-to-go depends only on the state.

## 15. Situations that easily break a heuristic

### 15.1. Changing movement rules

Manhattan h works for 4-directional unit-cost steps, yet if diagonal steps of cost 1 are allowed, h(0,0→1,1)=2 overestimates the optimum 1. If diagonal steps cost √2 and orthogonal steps cost 1, **octile distance** can be studied as a bound, but must be proven against the valid transitions rather than copying Manhattan.

### 15.2. Vertices that cannot reach the goal

A finite heuristic is still admissible on states with no path to the goal, since h*=+∞. A* must recognize **an empty queue before popping the goal** and report "no path," never using a large h to infer unreachability on its own.

### 15.3. Machine-learned heuristic predictions

A learned heuristic model may be fairly accurate **on average**, yet occasionally overestimate. If optimality is required, it must not be used directly as a **safe bound** without a proof or guaranteed correction mechanism. It can be used for **branch ordering** in branch-and-bound while keeping a separate lower bound to decide pruning.

### 15.4. Confusing "row minima" with a feasible assignment

In assignment, the sum of row minima may pick **the same column multiple times**; it is only a **relaxed lower bound**. Do not treat the row-minima selection as a **feasible incumbent upper bound**, as it violates "each column used once." To get an upper bound, build a **complete permutation**.

### 15.5. Stale bounds when the state changes

If a problem tracks spent resources, remaining costs depend on them. A bound computed before spending resources **does not automatically** stay valid afterward without updating the choice domain. In assignment, minima must be taken over **unused columns** at the current node; using an inappropriate column set can make the bound too high and prune wrongly.

### 15.6. Floating-point comparisons with epsilon

With floating-point costs/h, rounding errors can make LB slightly exceed the true value or flip `LB≥UB`. An exact-optimality program should use proven integer/rational arithmetic, or conservative rounding in the **direction that never increases LB**; arbitrary epsilons also require careful analysis. The Java implementation uses `long` and `Math.addExact` to avoid floating-point error, at the trade-off of range limits.

## 16. Independent testing: BFS and brute-force permutations

A heuristic implementation can be **very fast yet wrong**, especially when a lower bound accidentally overestimates and causes branch-and-bound to prune optimal branches. Hence an **independent oracle** is essential.

### 16.1. Checking A* with unweighted grid BFS

On small grids with S, G, and walls, run a plain **BFS** from S without using h:

- Queue holds unvisited cells by step count.
- Each valid 4-directional step costs 1.
- When BFS reaches the goal, its distance is the minimum step count.
- If the queue empties without finding the goal, return −1.

Compare:

**`AStarDistance == BFSDistance`**.

Beyond step count, verify:

- Path starts at S and ends at G.
- Every consecutive pair of cells is an unblocked 4-directional neighbor.
- **`path.size()−1=distance`** when reachable.
- When unreachable, path is empty.
- bestG/closed never expands the same cell multiple times under consistent h.

One can generate random grids of 1..9 rows and 2..10 columns with ~30% wall probability and distinct S, G. Test forced-detour corridors, open grids, completely blocked goals, and ties across multiple shortest paths.

### 16.2. Checking branch-and-bound by enumerating all permutations

For small matrix sizes n (1..7), generate every permutation `assign` and compute:

**`min_{permutation assign} Σ_r cost[r][assign[r]]`**.

This brute-force oracle uses no LB, heuristic, or greedy init; it guarantees testing all feasible solutions. Verify:

- `BnBCost == BruteMinCost`.
- `columns` has length n and contains each column 0..n−1 exactly once.
- Sum of costs for printed columns equals **BnBCost**.
- Results hold with negative costs, zeros, and multiple tied optima.
- Under greedy traps, the code improves the initial upper bound.
- When LB(root)==initial UB, the code can prune immediately while staying accurate.
- Non-square or null inputs are rejected per contract.

Enumerating permutations for n≤7 has at most **7!=5040** solutions per test, well suited for small randomized automated testing.

### 16.3. Invariants to check when debugging

**A\*:**

- `bestG[start]=0`.
- Every heap entry considered has f=g+h, with h non-negative on standard grids.
- Never update g using h instead of edge cost.
- With consistent h, closed cells never need reopening and no better path appears afterward.
- When the goal is popped, parent pointers form a valid sequence of exact length g.

**BnB:**

- `used[c]` matches prefix `current[0..row−1]`.
- `bestColumns` is always a **complete feasible permutation**.
- `best` equals the cost of `bestColumns`.
- `LB≤cost` of **every completion** in the subtree, checkable via brute force on small nodes.
- Whenever pruning due to `LB≥best`, no completion has cost<best.
- After every backtrack, `used` is restored to its prior state.
- Every long addition checks for overflow.

## 17. Distinguishing common heuristic names

| Name | Main characteristic | When to use |
|---|---|---|
| `h=0` | Weak yet safe bound if remaining costs are non-negative | A*/Dijkstra baseline |
| Manhattan | Sum of row+col differences; admissible and consistent on 4-directional unit-cost grids | Coordinate grids, standard 8-puzzle |
| Euclidean | Straight-line distance; must verify edge cost units | Geometric movement minimizing Euclidean length |
| Octile | Bound for certain 8-directional grids with matching orthogonal/diagonal costs | 8-directional grids once conditions are proven |
| Pattern database | Precomputes optimal costs of an abstracted/relaxed problem | Large puzzles when preprocessing and RAM permit |
| Row minima relaxation | Sum of cheapest costs per remaining row, ignoring column uniqueness | Assignment branch-and-bound |
| Feasible greedy completion | Builds a real complete solution; serves as an **upper bound** in minimization | Initializing incumbent for early pruning |
| Learned heuristic | Data-driven estimate, can err | Practical search; needs proof if used for optimal pruning |

**Do not judge a "good heuristic" merely by producing large numbers.** A lower bound closer to h* is stronger **within the valid region**, yet exceeding h* at even a single state can break the optimality guarantee.

## 18. Common mistakes when learning remaining-cost bounds

1. **Calling every estimate a lower bound:** optimal pruning requires proving `h≤h*`.
2. **Confusing h with g:** h is unpaid remaining cost, g is paid cost.
3. **Adding h into g when updating next g:** true path cost adds only **edge cost**.
4. **Using Manhattan for cost-1 diagonal steps:** the heuristic can overestimate.
5. **Thinking obstacles invalidate h:** obstacles can only lengthen paths; Manhattan remains a lower bound on rule-compliant grids.
6. **Assuming admissible automatically implies consistent:** the B→A counterexample disproves this.
7. **Permanent closing with inconsistent h without reopening:** can return a suboptimal path.
8. **Stopping A* as soon as the goal is discovered:** must follow the safe pop rule.
9. **Not discarding stale heap entries:** can reprocess states at outdated g values.
10. **Using PriorityQueue while assuming automatic decrease-key:** Java does not re-heapify when fields change externally.
11. **Omitting resources/history rules from the state:** causes wrong deduplication of states with identical positions yet different futures.
12. **Adding two admissible heuristics without a disjointness proof:** can double-count costs.
13. **Thinking relaxed minima form a valid assignment:** multiple rows may pick the same column in the relaxation.
14. **Using relaxed minima as an upper bound:** it is not yet a feasible solution.
15. **Using a learned heuristic to prune without guarantees:** can eliminate optimal solutions.
16. **Pruning branch-and-bound when LB≤UB:** the branch can still improve; prune at LB≥UB for one optimum.
17. **Pruning on equality when counting all optima:** drops tied optimal solutions.
18. **Forgetting minimization and maximization reverse bound directions:** prunes wrongly.
19. **Forcing h≥0 in assignments with negative costs:** can inflate the lower bound.
20. **Not restoring `used` on backtrack:** corrupts later branches.
21. **Not initializing the incumbent with a real solution:** prunes without a certificate.
22. **Not checking long overflow:** flips signs of h or g artificially.
23. **Taking g(goal) of an arbitrary path as C* before A* finishes:** lacks optimality proof.
24. **Analyzing node counts while ignoring h evaluation cost:** algorithm can be slow despite fewer nodes.
25. **Applying A* to negative-weight graphs like positive-cost grids:** assumptions no longer hold.
26. **Assuming A* beats everything on all grids:** O(RC) BFS can outperform it when h is unhelpful.
27. **Assuming BnB is always faster than n!:** loose bounds still force near-exhaustive search in the worst case.
28. **Checking an algorithm's output only against itself:** independent BFS and brute-force permutation oracles are needed.
29. **Confusing priority ordering heuristics with pruning bounds:** an unsafe estimate can still order branches without serving as an optimality-pruning bound.
30. **Not verifying that relaxations preserve inequality direction:** dropping constraints in minimization yields lower bounds; in maximization the direction flips.

## 19. Pre-submission checklist

- Have you accurately defined **state**, transition actions, real costs, and goal condition?
- Did you distinguish `g(s)`, `h(s)`, `h*(s)`, and `f(s)=g+h`?
- Is `h≤h*` proven for all states when optimality is required?
- Is the heuristic **consistent** if the code uses closed-only without reopening?
- Did you handle cheaper paths to already seen states and stale heap entries?
- Are A* edge costs non-negative per algorithm assumptions?
- Does search stop when the goal is popped, not merely generated?
- For grids, does Manhattan match 4-directional unit-cost movement rules?
- Does the returned path follow real edges with length equal to distance?
- For assignment, are used prefix columns and remaining rows encoded completely?
- Does the lower bound come from a **real relaxed problem** proven never to exceed the optimal completion?
- Does the upper bound come from a **valid complete assignment**?
- For minimization seeking one solution, do you prune only when `LB≥best`?
- If counting all optima, are `LB=best` branches retained as needed?
- Are negative costs in assignment handled without artificially inflating h?
- Is overflow controlled for total costs and LB?
- Is bound computation cost balanced against saved nodes?
- Have you compared A* against BFS on small grids with walls and dead ends?
- Have you compared BnB against brute-force permutations for small n?
- Have you tested ties, greedy traps, negative solutions, blocked grids, and multiple shortest paths?
- When a problem changes costs, quotas, or movement rules, did you **re-prove** the heuristic instead of reusing it out of habit?

**Conclusion:** heuristics are tools for estimating **remaining cost**, yet to preserve **optimality**, they must become **proven bounds**. For A*, **admissibility** prevents overestimation, while **consistency** enables safe closed-only execution without reopening; Manhattan is a tight example on 4-directional unit-cost grids. For branch-and-bound, a **lower bound from a relaxed problem** plus spent cost prunes branches, whereas the **upper bound must come from an actual feasible solution**. Using the right inequality direction and pruning comparison, combined with independent BFS/brute-force verification, turns "search that looks fast" into "search with provably optimal results."
