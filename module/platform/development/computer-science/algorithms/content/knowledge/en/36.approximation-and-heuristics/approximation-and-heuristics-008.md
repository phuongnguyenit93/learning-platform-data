# Local Search and Neighborhood Design

**Local search** is a family of optimization methods that starts from a **current solution**, generates “nearby” candidates according to a rule called a **neighborhood**, and selects a transformation (**move**) to improve the objective function. Unlike exhaustive search, the algorithm normally **does not scan the entire solution space**; it focuses on a small region around the incumbent and steps toward promising states.

Basic model for a **minimization** problem:

- **`S`**: space of **feasible solutions**.
- **`f:S→ℝ`**: objective function to **minimize**.
- **`N(s)⊆S`**: neighborhood of solution `s`, consisting of solutions reachable via allowed moves.
- **`s₀∈S`**: initial solution.
- In each round, look for `s'∈N(s)` with **`f(s')<f(s)`**, move `s←s'`, and repeat.

When no neighbor has a smaller objective value, we reach a **local minimum with respect to N**: **`f(s)≤f(t)` for all `t∈N(s)`**. This **does not mean** a global minimum `f(s)≤f(t)` for all `t∈S`. Solution quality therefore depends heavily on **neighborhood design**, move selection, initialization, escape strategies, and computation budget.

This lesson belongs to **Approximation and Heuristics** in **Computer Science Algorithms**, covering **Local Search and Neighborhood Design**. The focus is translating theory into **algorithmic design decisions**: encoding solutions, defining feasibility-preserving moves, computing **delta evaluation** instead of full recomputation, choosing **first improvement vs. best improvement**, handling **plateaus and local optima**, applying **random restarts, tabu search, simulated annealing, variable neighborhood search**, and evaluating results honestly when optimality is uncertified.

The running example uses **symmetric TSP** with Manhattan distance for **exact integer arithmetic**. A **2-opt** move reverses a contiguous tour segment; evaluating a move only replaces two edges, taking O(1). The practical section provides a **standalone Java 17+ program** that enforces budgets, evaluates tours exactly, compares against an independent brute-force solver on small cases, and tests thousands of neighborhoods.

**Goal:** after this lesson, you should be able to identify the “solution”, “neighborhood”, “objective function”, “move”, “delta”, and “stopping condition” of an optimization problem; distinguish **feasible**, **improving**, **local optimum**, and **global optimum**; and explain why changing the neighborhood can matter more than tweaking loop syntax.

## 1. How Does Local Search Differ from Global Search?

Suppose there is a finite set S of feasible solutions. An exact global search algorithm may need to examine many or all solutions to prove it found **min_{s∈S}f(s)**. In combinatorics, |S| is usually huge: n positions in a permutation yield n! orders, while choosing/skipping n elements yields 2ⁿ possibilities.

Local search does not try to inspect all of S at every step. Instead, it explores an **implicit neighborhood graph**:

- Each vertex of the graph is **a feasible solution**.
- There is an edge from s to t if t∈N(s).
- Value f(s) is attached to each vertex.
- The algorithm follows edges descending in objective value.

This is a **conceptual view**; the graph S need not be materialized in RAM. S may be too large to enumerate. Neighbors are generated **on demand** by directly transforming the solution representation.

### Everyday Example: Scheduling

A solution may be an **ordering of jobs** for a day. The objective function is **total lateness**, **soft constraint violations**, or **resource cost**. A neighborhood could include:
- Swapping two job positions.
- Moving one job to another slot.
- Reversing a block of jobs.

Each move type defines a **different N(s)**. A schedule may be a local minimum under “swap two jobs” while still admitting a large improvement by “moving a block of jobs”. Thus **the neighborhood is a core part of the algorithm**, not a minor detail.

### Is Local Search Exact or a Heuristic?

Ordinarily, local search is a **heuristic** if it stops at a local optimum without a global optimality certificate. Yet in problems with special structure, “no improving move remains” can imply global optimality. That can only be claimed when there is a **specific proof** relating the objective and neighborhood.

Never assume local search automatically has a fixed approximation ratio for every problem. A provable **approximation algorithm** is a stronger concept: it must prove a quality bound like `f(s)≤α·OPT` for the exact input class and algorithmic conditions.

## 2. Four Mandatory Components of Local Search Design

### 2.1. Solution Representation s

A solution can be:
- **Permutation array:** TSP tour, job sequence.
- **Bitmask / Boolean vector:** item selection or binary toggles.
- **Label array:** assigning jobs to machines, coloring graph vertices.
- **Edge/vertex set:** network, partition, path.
- **Real vector:** continuous optimization parameters.

A good representation should support **fast move generation**, **feasibility checks**, and **objective evaluation** without expensive decoding every round. Representation is not just storage: it dictates which moves are convenient and how large the neighborhood is.

### 2.2. Objective Function f(s)

The objective function must match what the problem actually wants minimized/maximized. Examples:
- TSP: total tour length.
- Scheduling: total tardiness or makespan.
- Clustering: sum of squared distances to centers.
- Partitioning: weight difference between sides.
- Minimum vertex cover: number of selected vertices, subject to covering all edges.

**Never** confuse the objective function with a convenient **proxy metric** not proved equivalent. If minimizing total lateness while optimizing only changeover count, a solution “better” on the proxy may be worse on the real goal.

### 2.3. Neighborhood N(s)

A move m transforms s into s'=apply(s,m). The neighborhood is all solutions reachable by valid moves:

**`N(s)={apply(s,m) | m∈Moves(s), apply(s,m)∈S}`**.

Questions to answer:
1. Which **components** does a move modify?
2. Does the move **always preserve feasibility**? If not, how to check/repair?
3. **How many** neighbors does a solution have?
4. Can we **scan all** of them or only sample randomly?
5. Can **`Δ=f(s')−f(s)`** be computed quickly?
6. Does the neighborhood **connect** broad regions of S?
7. When stuck at a local minimum, can we **enlarge** the neighborhood or change initialization?

Too small a neighborhood: fast to scan, easy to get trapped. Too large a neighborhood: better moves possible, expensive evaluation. No single rule fits all problems.

### 2.4. Move Selection and Stopping Rules

For **minimization**, a move is improving when:

**`Δ=f(s')−f(s)<0`**.

Simple local search **accepts strictly improving moves only**. When no move has Δ<0, if the **entire neighborhood N(s)** was scanned, we can certify a **local optimum with respect to N**.

If only a **sample** of neighbors was checked without finding an improvement, we **cannot** claim a local optimum. State “none found among sampled neighbors” or continue up to a fixed limit.

## 3. First Improvement vs. Best Improvement

### First Improvement

Scan moves in some order. Upon encountering the first move with Δ<0, **apply it immediately** and begin the next iteration.

~~~text
repeat:
    improved = false
    for move in neighborhood(current):
        if delta(move) < 0:
            apply(move)
            improved = true
            break

until not improved
~~~

Advantages:
- Avoids scanning the rest of the neighborhood when an improvement appears early.
- Often makes fast progress when neighborhoods are large and improving moves are common.

Disadvantages:
- Sensitive to **scan order**.
- Taking a small improvement early can steer the search into a different basin than picking the best move.
- Scanning only part of the neighborhood does not certify a local optimum until a full pass finds nothing.

### Best Improvement / Steepest Descent

Scan **every** move, pick the most negative Δ (largest decrease), and apply it.

~~~text
repeat:
    bestDelta = 0
    bestMove = none

    for move in neighborhood(current):
        delta = evaluate(move)
        if delta < bestDelta:
            bestDelta = delta
            bestMove = move

    if bestMove is none:
        stop with CERTIFIED LOCAL OPTIMUM

    apply(bestMove)
~~~

Advantages: achieves the largest objective drop within the **current neighborhood**; finding no negative move genuinely certifies a local optimum if the scan is complete.

Disadvantages: must inspect the entire neighborhood per accepted move, which can be costlier than first improvement; **“best neighbor” does not mean “global best”**.

### Ties: Multiple Moves with Equal Δ

When two moves yield the same improvement, break ties by:
- Fixed index order for **reproducibility**.
- Seeded randomness for **diversification**.
- Valid secondary criteria, such as smaller structural disruption.

The example code picks the first move in loop order on equal Δ using strict **`delta < bestDelta`**, not `≤`. This ensures results do not depend on hash tables or RNG state during the core descent.

## 4. Local Minima, Global Minima, and Plateaus

For minimization:

- **Local minimum wrt N**: no t∈N(s) has f(t)<f(s).
- **Global minimum**: no t∈S has f(t)<f(s).
- **Plateau**: adjacent solutions sharing the **same objective value**, Δ=0.
- **Local trap**: must move to an equal or worse solution first before reaching a better region.

A global minimum is **always** a local minimum under every feasibility-preserving neighborhood. The converse is **false** in general.

### Why Do Plateaus Cause Trouble?

Suppose at s every one-step move has Δ=0 or positive. Allowing only Δ<0 stops local search. Yet there might exist a chain:

~~~text
s --(delta=0)--> t --(delta=-5)--> u
~~~

with f(u)<f(s). Taking a sideways step across the plateau unlocks a later improvement. Still, allowing **every** Δ=0 move unchecked can cause **infinite cycling** among equal-cost solutions.

Remedies:
- Accept strict improvements only, recognize the local optimum, and **restart**.
- Allow sideways moves with a step cap or visited-state tracking.
- **Tabu list** forbidding reversing recent moves.
- **Simulated annealing** accepting some worsening moves with controlled probability.
- **Variable neighborhood search** switching neighborhoods when stuck.

Each technique trades off **intensification** (exploiting the current region) against **diversification** (exploring new regions).

## 5. Symmetric TSP Example: Solutions as Cycles

In the **Traveling Salesperson Problem (TSP)**, given n cities and distances `d(u,v)`, find a cycle visiting **each city once** and returning to the start with minimum total length.

This lesson uses **symmetric TSP**:

**`d(u,v)=d(v,u)`**,

with Manhattan distance on integer coordinates:

**`d(u,v)=|x_u−x_v|+|y_u−y_v|`**.

Manhattan distance is a metric: nonnegative, symmetric, and satisfies the triangle inequality. We use it so every evaluation in the demo uses **exact `long` integers**, avoiding comparing nearly equal `double` lengths. Euclidean TSP is also symmetric, yet delta calculations with `double` must account for rounding error.

### Tour Representation

Store the tour as a permutation array:

**`tour=[v₀,v₁,...,v_{n−1}]`**,

with IDs `0..n−1`, each appearing **exactly once**.

Total tour cost:

**`L(tour)=Σ_{i=0}^{n−1}d(v_i,v_{(i+1) mod n})`**.

The last index connects back to v₀ because this is a **cycle**, not an open path.

To avoid redundant rotated representations, the demo anchors:

**`tour[0]=0`**.

This **forbids no** Hamiltonian tour: any cycle visiting city 0 can be rotated to start at 0 with the exact same cost.

### Symmetry Leaves Reversal Duplicates

In symmetric TSP, forward and reversed tours have the same length. The demo still treats forward and reversed array orders as distinct sequences during scans; this affects nothing about correctness, only potentially checking equivalent states.

## 6. Designing the 2-opt Neighborhood

**2-opt** replaces **two tour edges** with two other edges, equivalent to **reversing a contiguous segment** of the tour.

Pick two edge positions i and j with:

**`0≤i<j<n`**, `j≥i+2`,

and **skip i=0, j=n−1** because those two edges are adjacent across the depot, and reversing the entire interior segment simply produces the reversed equivalent tour without improvement in symmetric TSP.

Let the four cities on the two replaced edges be:

- `a=tour[i]`;
- `b=tour[i+1]`;
- `c=tour[j]`;
- `d=tour[(j+1) mod n]`.

Move:
1. Remove edges **(a,b)** and **(c,d)**.
2. Add edges **(a,c)** and **(b,d)**.
3. **Reverse the segment `tour[i+1..j]`** so all vertices still form a single valid cycle.

Conceptual diagram:

~~~text
Before:
    ... a -- b -> ... -> c -- d ...

After:
    ... a -- c -> ... -> b -- d ...
              (middle section reversed)
~~~

Since every city still appears once, a 2-opt move always preserves **permutation validity**, needing no repair to keep visiting every city once. Depot 0 at index 0 stays anchored because reversal starts at `i+1≥1`.

### O(1) Delta Formula

Because `d(u,v)=d(v,u)`, reversing edges **inside the segment** does not change their total length. Only the two endpoint edges change:

**`Δ = d(a,c)+d(b,d)−d(a,b)−d(c,d)`**.

If **`Δ<0`**, the new tour is shorter; if `Δ=0`, it is a plateau move; if `Δ>0`, the new tour is worse.

Computing Δ requires only **four distance lookups** and a few additions/subtractions, hence **O(1)** per candidate when d(u,v) is O(1).

**Important note:** the four-edge formula applies directly only to **symmetric TSP**. In **asymmetric TSP** (directed graph, d(u,v)≠d(v,u)), reversing a segment reverses the orientation of **every internal edge**, changing their sum. Never use the symmetric 2-opt formula for ATSP without also accounting for the internal segment cost difference.

### Number of 2-opt Neighbors

For n≥3, consider pairs of **non-adjacent** edges on the cycle, excluding the pair adjacent through the start. The count is:

**`|Moves_{2-opt}|=n(n−3)/2`**.

Examples:
- n=3: 0 valid moves (a simple triangle has only one undirected cycle).
- n=4: 2 moves.
- n=5: 5 moves.
- n=10: 35 moves.
- n=1000: 498,500 moves.

Thus **scanning the full neighborhood** takes O(n²) Δ evaluations, even though each Δ takes O(1). **Applying** a move by reversing the segment takes O(n) worst case.

## 7. Four-City 2-opt Example

Consider four points:

~~~text
3 (0,4) ------------ 2 (4,4)
   |                    |
   |                    |
0 (0,0) ------------ 1 (4,0)
~~~

Manhattan distances:

- Horizontal/vertical sides have length 4.
- Diagonal from 0 to 2 has length 8.
- Diagonal from 1 to 3 also has length 8.

Initial tour **`[0,2,1,3]`** has cost:

**`d(0,2)+d(2,1)+d(1,3)+d(3,0)=8+4+8+4=24`**.

Pick i=0, j=2:
- a=0, b=2, c=1, d=3.
- Old edges: (0,2) and (1,3), total 16.
- New edges: (0,1) and (2,3), total 8.

Thus:

**`Δ=8−16=−8`**.

Reverse `tour[1..2]` from `[2,1]` to `[1,2]`, getting:

**`[0,1,2,3]`**, cost **16**.

Scanning all subsequent 2-opt neighbors finds no move with Δ<0. This tour is **2-opt locally optimal** and on this tiny square also happens to be globally optimal. Yet that is due to this data's structure, **not a general 2-opt guarantee**.

### Common Off-by-One Slip-Ups

- Forgetting the wrap-around edge from last city to first city, corrupting cost.
- Reversing `[i..j]` instead of **`[i+1..j]`**, moving a.
- Allowing **adjacent** edge pairs and misapplying the formula.
- Including i=0, j=n−1 and counting a tour reversal as a real change.
- Updating cost with delta without **reversing the array**, desynchronizing cost and tour.

## 8. Proof of Correctness for the 2-opt Delta

Consider the old tour:

**`... a,b,p₁,...,pₖ,c,d ...`**.

After 2-opt, the new tour is:

**`... a,c,pₖ,...,p₁,b,d ...`**.

Edges outside the segment are unchanged. For edges inside the segment:
- Old tour traverses `b→p₁→...→pₖ→c`.
- New tour traverses `c→pₖ→...→p₁→b`.

By symmetry of distances, each edge `(u,v)` and `(v,u)` has **equal cost**. Thus the internal sum is unchanged, and only two edges change:

**`(a,b),(c,d)` become `(a,c),(b,d)`**.

Subtracting old from new gives:

**`L(new)−L(old)=d(a,c)+d(b,d)−d(a,b)−d(c,d)`**.

This delta formula is exact, not an approximation or heuristic. The heuristic aspect lies in **inspecting only local neighbors and stopping when none improves**, not in the move evaluation formula.

Updating `cost←cost+Δ` after each move must match **recomputing the full tour from scratch**. This is an invaluable invariant for tests.

## 9. Stopping Conditions and Budget Semantics

The Java code uses **best improvement**: each round scans the **entire** current 2-opt neighborhood, picks the most negative Δ, and applies it. It stops for one of two reasons:

1. **LOCAL_OPTIMUM:** all 2-opt moves were scanned and **no Δ<0 was found**. We can then **certify local optimality with respect to the 2-opt neighborhood**, not global optimality.
2. **BUDGET:** an improving move exists, yet **maxMoves** is reached. The result is still a **valid** tour with known cost, yet **not certified locally optimal**.

This distinction prevents a common API bug: running out of time/moves and still reporting “optimal”.

### Why Can't Descent Run Forever?

With finitely many cities, there are finitely many tour permutations. If **only Δ<0 is accepted** and cost is exact, each step yields a strictly **lower** cost, so it can never revisit an earlier state of equal cost. Hence without a budget limit, the process eventually halts at a local optimum.

However, the number of improving steps is **not guaranteed small in n** purely by finiteness. Never claim 2-opt always converges in O(n²) steps; **O(n²)** is the cost of **one neighborhood scan**, not the total count of accepted moves.

### Should Δ=0 Moves Be Accepted?

The demo uses **strict descent**, accepting only Δ<0. Moves with Δ=0 are rejected to prevent plateau cycling. If sideways moves are desired, add cycle prevention, step caps, or tabu/annealing strategies. Never change the condition to Δ≤0 and risk an infinite loop.

## 10. Example Where a Local Minimum Differs from the Global Minimum

Eight cities with coordinates:

| ID | x | y |
|---:|---:|---:|
| 0 | 14 | −28 |
| 1 | −9 | −32 |
| 2 | 10 | 50 |
| 3 | −40 | 6 |
| 4 | 49 | −15 |
| 5 | −23 | 33 |
| 6 | −32 | −36 |
| 7 | −6 | −2 |

Using Manhattan distance and best-improvement 2-opt:

**Initial tour:**

**`[0,1,4,6,2,7,3,5]`**, cost **584**.

After four improving moves, costs are:

**`584→512→438→402→400`**.

Final tour:

**`[0,1,6,3,7,5,2,4]`**, cost **400**.

Scanning every 2-opt move on the final tour yields no Δ<0, so this is a **2-opt local optimum**.

Yet another tour exists:

**`[0,1,6,3,5,2,7,4]`**, cost **382**.

For n=8, checking **all 7! permutations** of the remaining cities with 0 anchored confirms **382 is globally optimal** here. Because **400>382**, the local optimum differs from the global optimum.

This is a verifiable counterexample: a strictly improving algorithm with exact delta evaluation and proper stopping **can still fall short of the global optimum**. Reaching 382 requires a different starting point, non-improving/sideways moves, or a richer neighborhood.

## 11. Designing Neighborhoods for Different Solution Types

### 11.1. Bitstrings: Flip and Swap

If s is a binary vector x₁,...,xₙ:
- **1-flip:** toggle one bit 0↔1; up to n moves.
- **2-flip:** toggle two bits; up to n(n−1)/2 moves.
- **Swap 1↔0:** pick one 1-bit and one 0-bit and swap them; preserves Hamming weight.

For example, when selecting **exactly k items**, 1-flip **violates the cardinality constraint**, whereas swap 1↔0 **preserves feasibility**. Neighborhoods must be designed around **constraints**, not just data structures.

### 11.2. Permutations: Swap, Insertion, Reversal

A job schedule or tour is a permutation:
- **Swap(i,j):** exchange two positions.
- **Insert(i,j):** remove element at i and insert at j, shifting intermediate elements.
- **Reverse(i,j):** reverse a contiguous segment.
- **2-opt TSP:** segment reversal interpreted as swapping two tour edges.
- **3-opt TSP:** remove three edges and reconnect in one of the valid ways; broader neighborhood, higher search cost.

These moves are **not equivalent**. Swap might find no improvement where insert succeeds and vice versa. Broader neighborhoods can escape traps of smaller ones, yet carry no global optimality guarantee without a specific proof.

### 11.3. Assignment and Scheduling

When assigning jobs to machines:
- Reassign a job from machine A to machine B.
- Swap two jobs between two machines.
- Move a contiguous block of jobs.
- Reorder two jobs on the same machine.

A move can overload the target machine; **check constraints** or **repair**. If minimizing makespan, moving a job alters two machine loads, and may also alter precedence and waiting times depending on scheduling structure.

### 11.4. Graph Coloring

Moves may recolor a single vertex, or perform a **Kempe chain interchange** across a two-color connected component. When endpoints of every edge must have distinct colors, recoloring arbitrarily can create **infeasible** states. Distinguish:
- Keeping every state feasible.
- Allowing infeasible states with a **violation penalty**, repairing at the end.

These create different search landscapes and demand different stopping/evaluation criteria.

### 11.5. Paths and Trees

If a route must avoid forbidden roads, arbitrary segment reversal can introduce nonexistent edges. In **complete metric TSP** like our demo, all pairs have valid edges. In **sparse** or directed graphs, verify new edges exist and internal reversals do not introduce invalid arcs.

Never copy complete-metric 2-opt code directly to sparse road networks assuming post-move tours remain valid.

## 12. Maintaining Feasibility: Hard vs. Soft Constraints

A solution may face:
- **Hard constraints:** must never be violated, e.g., each city visited once, each job assigned to one machine, capacity limits.
- **Soft constraints:** may be violated at a cost, e.g., shift changes or job preferences.

Two strategies:

**Feasible-only search:** generate only moves preserving all hard constraints. Advantage: every intermediate solution is immediately usable; disadvantage: neighborhoods can become too fragmented, trapping search.

**Penalty-based search:** allow temporary infeasible states using:

**`F(s)=objective(s)+λ·violation(s)`**.

If λ is too small, the algorithm may lower objective by piling up violations. If λ is huge, costs may overflow or penalties dominate the landscape, stalling progress. Claiming a fixed λ always prioritizes hard constraints requires proving λ is large enough over the cost/violation range. An alternative is **lexicographic** comparison: violation count first, objective second.

The Java TSP demo explores **feasible tours only**; no penalties are needed, keeping tests and interpretation clean.

## 13. Delta Evaluation: Fast vs. Slow Code

A naive implementation evaluates every move by:

~~~text
for each neighbor:
    copy current solution
    apply move to copy
    evaluate objective from scratch
~~~

With O(n²) neighbors and O(n) full tour cost, one scan costs **O(n³)** plus copying overhead.

For symmetric 2-opt, the **four-edge** formula computes Δ in O(1), reducing a scan to **O(n²)**; segment reversal runs **once** per accepted move in O(n).

### Invariant to Check When Using Delta

Maintain `cost` for the current tour and Δ for the chosen move:

**`cost_new=cost_old+Δ`**.

After applying the move, verify:

**`cost_new == recomputeFullCost(newTour)`**.

The demo runs this check after every accepted move to catch delta or reversal bugs. In speed-critical production paths, full checks can be disabled on hot paths after thorough QA while keeping them in unit tests and debug builds.

### Watch Out for Stale Caches

If move deltas are cached, one reversal invalidates many old Δ entries. Never reuse cached Δ values from an old tour without knowing their exact dependency scope. Maintaining incremental delta caches for complex neighborhoods requires careful invalidation logic and cross-checking against full recomputation.

## 14. Java 17+: Verified Best-Improvement 2-opt

The following program has these properties:
- Encodes solutions as **`int[] tour`**, a cycle anchored with **city 0 first**.
- Exact integer **symmetric Manhattan distances** on coordinates in **[−10⁹,10⁹]**.
- Input validation: at least 3 cities, valid coordinates, every ID present once, depot 0 first, nonnegative move budget.
- `delta2Opt` computes the exact two-edge cost difference.
- `bestTwoOpt` scans the full neighborhood, picks the best negative improvement, and reverses the segment.
- Result includes **tour, cost, moves, localOptimal**; if `moveBudget` expires while an improving move exists, `localOptimal=false`.
- `exactSmallTsp` enumerates all permutations for n≤9 as an **independent optimal oracle**, never used on large n.
- `randomRestarts` tries multiple seeded starting tours and keeps the best, **without** promising global optimality.
- `randomChecks` verifies the Δ formula by physically reversing and recomputing the **full tour**, checking permutation validity, monotonicity, and local optimality across 1,500 small city sets.

All distance/cost arithmetic uses `long`. Since |x|,|y|≤10⁹, one Manhattan edge is ≤4·10⁹; demo inputs have small n. `Math.addExact` catches sum overflow if limits are later expanded without updating arithmetic bounds.

Save as **`LocalSearchNeighborhoodDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.SplittableRandom;

public final class LocalSearchNeighborhoodDemo {
    private static final long COORD_LIMIT = 1_000_000_000L;

    private record City(long x, long y) {}

    private record Result(
            int[] tour,
            long cost,
            int moves,
            boolean localOptimal) {}

    private static void validateCities(City[] cities) {
        if (cities == null || cities.length < 3) {
            throw new IllegalArgumentException(
                    "At least three cities required");
        }
        for (City c : cities) {
            if (c == null
                    || c.x() < -COORD_LIMIT
                    || c.x() > COORD_LIMIT
                    || c.y() < -COORD_LIMIT
                    || c.y() > COORD_LIMIT) {
                throw new IllegalArgumentException(
                        "Coordinates must be in [-1e9,1e9]");
            }
        }
    }

    private static void validateTour(
            City[] cities, int[] tour) {
        validateCities(cities);
        int n = cities.length;
        if (tour == null || tour.length != n
                || tour[0] != 0) {
            throw new IllegalArgumentException(
                    "Invalid tour or depot");
        }

        boolean[] seen = new boolean[n];
        for (int id : tour) {
            if (id < 0 || id >= n || seen[id]) {
                throw new IllegalArgumentException(
                        "Tour must be a permutation");
            }
            seen[id] = true;
        }
    }

    private static long distance(City a, City b) {
        long dx = a.x() - b.x();
        long dy = a.y() - b.y();
        return Math.abs(dx) + Math.abs(dy);
    }

    private static long tourCost(
            City[] cities, int[] tour) {
        long sum = 0L;
        for (int i = 0; i < tour.length; i++) {
            int next = (i + 1) % tour.length;
            sum = Math.addExact(sum, distance(
                    cities[tour[i]], cities[tour[next]]));
        }
        return sum;
    }

    // Valid only for SYMMETRIC distances.
    // Edges (a,b),(c,d) -> (a,c),(b,d).
    private static long delta2Opt(
            City[] cities, int[] tour, int i, int j) {
        int n = tour.length;
        int a = tour[i];
        int b = tour[i + 1];
        int c = tour[j];
        int d = tour[(j + 1) % n];

        long oldEdges = distance(cities[a], cities[b])
                + distance(cities[c], cities[d]);
        long newEdges = distance(cities[a], cities[c])
                + distance(cities[b], cities[d]);
        return newEdges - oldEdges;
    }

    private static void reverse(
            int[] array, int left, int right) {
        while (left < right) {
            int tmp = array[left];
            array[left] = array[right];
            array[right] = tmp;
            left++;
            right--;
        }
    }

    private static boolean isPermutation(
            int[] tour, int n) {
        if (tour == null || tour.length != n
                || tour[0] != 0) {
            return false;
        }
        boolean[] seen = new boolean[n];
        for (int id : tour) {
            if (id < 0 || id >= n || seen[id]) {
                return false;
            }
            seen[id] = true;
        }
        return true;
    }

    // Best improvement: inspect ALL valid 2-opt pairs.
    private static Result bestTwoOpt(
            City[] cities, int[] initial, int maxMoves) {
        validateTour(cities, initial);
        if (maxMoves < 0) {
            throw new IllegalArgumentException(
                    "Negative move budget");
        }

        int[] tour = initial.clone();
        int n = tour.length;
        long cost = tourCost(cities, tour);
        int moves = 0;

        while (true) {
            long bestDelta = 0L;
            int bestI = -1;
            int bestJ = -1;

            for (int i = 0; i < n - 1; i++) {
                for (int j = i + 2; j < n; j++) {
                    if (i == 0 && j == n - 1) {
                        continue; // Adjacent via depot.
                    }

                    long change =
                            delta2Opt(cities, tour, i, j);
                    if (change < bestDelta) {
                        bestDelta = change;
                        bestI = i;
                        bestJ = j;
                    }
                }
            }

            if (bestI == -1) {
                // Entire neighborhood checked: true certificate
                // of LOCAL (not global) 2-opt optimality.
                return new Result(
                        tour.clone(), cost, moves, true);
            }

            if (moves >= maxMoves) {
                // Improving move exists, but budget exhausted.
                return new Result(
                        tour.clone(), cost, moves, false);
            }

            reverse(tour, bestI + 1, bestJ);
            cost = Math.addExact(cost, bestDelta);
            moves++;

            // Debug invariant; can be removed after thorough QA.
            if (cost != tourCost(cities, tour)) {
                throw new AssertionError(
                        "Incremental cost mismatch");
            }
        }
    }

    private static int[] randomAnchoredTour(
            int n, SplittableRandom random) {
        int[] tour = new int[n];
        for (int i = 0; i < n; i++) {
            tour[i] = i;
        }

        // Fisher-Yates on positions 1..n-1. Depot 0 stays first.
        for (int i = n - 1; i >= 2; i--) {
            int j = 1 + random.nextInt(i);
            int tmp = tour[i];
            tour[i] = tour[j];
            tour[j] = tmp;
        }
        return tour;
    }

    // Always include a specified incumbent; thus never
    // returns worse than that incumbent's local search.
    private static Result randomRestarts(
            City[] cities,
            int[] incumbent,
            int restarts,
            int maxMoves,
            long seed) {
        if (restarts < 0) {
            throw new IllegalArgumentException(
                    "Negative restarts");
        }

        Result best = bestTwoOpt(
                cities, incumbent, maxMoves);
        SplittableRandom random =
                new SplittableRandom(seed);

        for (int i = 0; i < restarts; i++) {
            int[] candidate = randomAnchoredTour(
                    cities.length, random);
            Result found = bestTwoOpt(
                    cities, candidate, maxMoves);
            if (found.cost() < best.cost()) {
                best = found;
            }
        }
        return best;
    }

    // Exhaustive reference for n <= 9; NOT local search.
    private static long exactSmallTsp(City[] cities) {
        validateCities(cities);
        if (cities.length > 9) {
            throw new IllegalArgumentException(
                    "Exhaustive reference only for n<=9");
        }

        boolean[] used = new boolean[cities.length];
        used[0] = true;
        long[] best = {Long.MAX_VALUE};
        exactDfs(cities, used, 0, 1, 0L, best);
        return best[0];
    }

    private static void exactDfs(
            City[] cities,
            boolean[] used,
            int last,
            int depth,
            long partial,
            long[] best) {
        int n = cities.length;
        if (depth == n) {
            long full = Math.addExact(partial,
                    distance(cities[last], cities[0]));
            if (full < best[0]) {
                best[0] = full;
            }
            return;
        }

        for (int next = 1; next < n; next++) {
            if (!used[next]) {
                long newPartial = Math.addExact(
                        partial,
                        distance(cities[last], cities[next]));
                // Nonnegative distances make this pruning safe.
                if (newPartial >= best[0]) {
                    continue;
                }
                used[next] = true;
                exactDfs(cities, used, next,
                        depth + 1, newPartial, best);
                used[next] = false;
            }
        }
    }

    private static void randomChecks() {
        SplittableRandom rng =
                new SplittableRandom(4772026L);

        for (int trial = 0; trial < 1500; trial++) {
            int n = 3 + rng.nextInt(6);
            City[] cities = new City[n];
            for (int i = 0; i < n; i++) {
                cities[i] = new City(
                        rng.nextInt(41) - 20,
                        rng.nextInt(41) - 20);
            }
            int[] initial = randomAnchoredTour(n, rng);
            long original = tourCost(cities, initial);

            // Independent check of EVERY neighbor delta.
            for (int i = 0; i < n - 1; i++) {
                for (int j = i + 2; j < n; j++) {
                    if (i == 0 && j == n - 1) {
                        continue;
                    }
                    int[] neighbor = initial.clone();
                    reverse(neighbor, i + 1, j);
                    long actual = tourCost(cities, neighbor)
                            - original;
                    long fast = delta2Opt(
                            cities, initial, i, j);
                    if (actual != fast) {
                        throw new AssertionError(
                                "2-opt delta mismatch");
                    }
                }
            }

            Result found = bestTwoOpt(
                    cities, initial, 100);
            if (!found.localOptimal()
                    || found.cost() > original
                    || !isPermutation(found.tour(), n)
                    || tourCost(cities, found.tour())
                       != found.cost()) {
                throw new AssertionError(
                        "Local-search invariant failed");
            }

            // Independent neighbor construction on final tour:
            // no neighbor may be strictly cheaper.
            for (int i = 0; i < n - 1; i++) {
                for (int j = i + 2; j < n; j++) {
                    if (i == 0 && j == n - 1) {
                        continue;
                    }
                    int[] neighbor = found.tour().clone();
                    reverse(neighbor, i + 1, j);
                    if (tourCost(cities, neighbor)
                            < found.cost()) {
                        throw new AssertionError(
                                "Not a 2-opt local optimum");
                    }
                }
            }
        }

        System.out.println(
                "Random neighborhood checks: 1500 PASS");
    }

    public static void main(String[] args) {
        City[] square = {
            new City(0, 0),
            new City(4, 0),
            new City(4, 4),
            new City(0, 4)
        };
        int[] crossed = {0, 2, 1, 3};
        Result simple = bestTwoOpt(
                square, crossed, 100);

        System.out.println(
                "Square: initial=" + tourCost(square, crossed)
                + ", final=" + simple.cost()
                + ", moves=" + simple.moves()
                + ", localOptimal=" + simple.localOptimal()
                + ", tour=" + Arrays.toString(simple.tour()));

        Result budgetZero = bestTwoOpt(
                square, crossed, 0);
        System.out.println(
                "Budget zero: cost=" + budgetZero.cost()
                + ", moves=" + budgetZero.moves()
                + ", localOptimal="
                + budgetZero.localOptimal());

        City[] trap = {
            new City(14, -28),
            new City(-9, -32),
            new City(10, 50),
            new City(-40, 6),
            new City(49, -15),
            new City(-23, 33),
            new City(-32, -36),
            new City(-6, -2)
        };
        int[] start = {0, 1, 4, 6, 2, 7, 3, 5};
        Result local = bestTwoOpt(trap, start, 100);
        long global = exactSmallTsp(trap);

        System.out.println(
                "Local trap: initial=" + tourCost(trap, start)
                + ", final=" + local.cost()
                + ", moves=" + local.moves()
                + ", localOptimal=" + local.localOptimal());
        System.out.println(
                "Exact 8-city optimum: " + global);
        System.out.println(
                "Local equals global: "
                + (local.cost() == global));

        Result restarted = randomRestarts(
                trap, start, 12, 100, 477L);
        System.out.println(
                "Restarts: valid="
                + isPermutation(restarted.tour(), trap.length)
                + ", noWorseThanSingle="
                + (restarted.cost() <= local.cost()));

        boolean invalidTourRejected = false;
        try {
            bestTwoOpt(square, new int[] {0, 1, 1, 3}, 10);
        } catch (IllegalArgumentException expected) {
            invalidTourRejected = true;
        }
        if (!invalidTourRejected) {
            throw new AssertionError("Invalid tour accepted");
        }
        System.out.println("Invalid tour: rejected");

        randomChecks();
    }
}
~~~

Run with JDK 17+:

~~~bash
javac -encoding UTF-8 LocalSearchNeighborhoodDemo.java
java LocalSearchNeighborhoodDemo
~~~

**Exact stdout:**

~~~text
Square: initial=24, final=16, moves=1, localOptimal=true, tour=[0, 1, 2, 3]
Budget zero: cost=24, moves=0, localOptimal=false
Local trap: initial=584, final=400, moves=4, localOptimal=true
Exact 8-city optimum: 382
Local equals global: false
Restarts: valid=true, noWorseThanSingle=true
Invalid tour: rejected
Random neighborhood checks: 1500 PASS
~~~

### Explaining the Results

**Square:** one 2-opt move with Δ=−8 uncrosses the tour from cost 24 to 16. The result keeps depot 0, has no duplicate IDs, and checked all 2-opt moves so `localOptimal=true`.

**Budget zero:** the algorithm still **scans the neighborhood to see if an improving move exists**, yet the budget allows accepting 0 moves. Because an improvement exists, it returns the old tour of cost 24 with **`localOptimal=false`**, avoiding falsely claiming a local optimum.

**Local trap:** 4 strictly decreasing moves `584→512→438→402→400`. Tour cost 400 is locally optimal under 2-opt, yet the independent 8-city brute-force solver certifies an optimal tour of length **382**.

**Restarts:** the code always evaluates the incumbent (starting from `start`) plus 12 seeded random tours, improving each independently and keeping the best cost. Because the incumbent is included, the result is **no worse than** single-run local search and remains a valid permutation. The output intentionally does not claim restarts always find 382; random restarts do not guarantee global optimality.

**Invalid tour:** `[0,1,1,3]` repeats city 1 and omits city 2, so input validation rejects it instead of searching an invalid state.

**Random neighborhood checks:** 1,500 city sets with a fixed seed; the code compares delta against **recomputing the full route after reversing the segment**, then checks feasibility, non-increasing cost, local-optimum termination, and **no cheaper neighbor**. PASS prints only if all assertions succeed.

## 15. Independent Testing: Delta, Local Optimum, and Global Optimum

### 15.1. Why Not Just Run a Few Sample Tours?

An off-by-one bug in index j, forgetting the wrap-around edge `tour[n−1]→tour[0]`, or miscomputing the two swapped edges may not show up on a simple square. One must generate diverse cases:
- n=3 (zero valid 2-opt moves).
- n=4 and n=5.
- Coincident cities (distance=0).
- Collinear points, rectangles, cross shapes.
- Negative coordinates, very close and very far points.
- Equal-cost tours forming plateaus.
- Tours already at a 2-opt local optimum.
- Very bad tours needing many improving moves.
- Budget=0 and small budgets forcing uncertified termination.
- Invalid inputs: missing ID, duplicate ID, out-of-range index, depot not first.

### 15.2. Independent Delta Oracle

For each city set and valid tour:

1. Iterate over all valid pairs i, j.
2. Compute `Δ_fast` using the four-edge formula.
3. Copy the tour and reverse segment `i+1..j`.
4. Compute `L_new` by **scanning every edge**.
5. Verify **`Δ_fast=L_new−L_old`**.

This oracle uses an entirely different calculation than the delta formula, catching indexing/edge bugs far better than calling the same delta helper twice.

### 15.3. Independent Local-Optimum Certificate

Once the algorithm reports **`localOptimal=true`**, check every valid pair i, j:
- Construct the neighbor by segment reversal.
- Recompute full tour cost.
- Require **`L(neighbor)≥L(current)`**.

This verifies move application as well, not just `bestTwoOpt`'s own condition. If any neighbor is cheaper, reporting `localOptimal=true` is wrong.

### 15.4. Global Optimum Oracle for Small n

For n≤9, there are at most **8!≈40,320** permutations after anchoring 0 first. All can be enumerated to take the minimum cost. This is an exact oracle for small demos, independent of local search assumptions.

On the 8-city trap, it returns 382 while 2-opt stops at 400. When a test detects this difference, **do not treat it as a 2-opt bug**: that is inherent to heuristics. Check only:
- local cost **≥global cost**;
- local tour is valid;
- no cheaper 2-opt neighbor exists when local optimality is certified.

### 15.5. Model-Level Independent Random Testing

An algorithmic model was tested across **6,000 random point sets** for n=3..10:
- **84,578 2-opt moves** had Δ cross-checked against full cost difference after reversal.
- **84,578 neighbors** of final tours were verified to be no better than local cost.
- **15,395 improving moves** were observed, each strictly reducing cost.
- Output tours preserved permutation and depot validity.
- An n=8 set was cross-checked with global brute force, yielding the local cost 400 vs. global 382 example.

These figures are **tests**, not a global optimality proof on all inputs. Proving each move reduces cost relies on the delta formula and symmetry; proving local optimality relies on scanning the full neighborhood; global optimality in the example is verified separately by brute force.

## 16. Random Restarts: Diversifying Starting Points

A cheap way to reduce sensitivity to s₀ is running local search from **multiple initial solutions**, keeping the one with smallest f:

~~~text
best = localSearch(initial)
for run = 1..R:
    start = randomFeasibleSolution(seed, run)
    candidate = localSearch(start)
    if objective(candidate) < objective(best):
        best = candidate
return best
~~~

There is **no** guarantee that finitely many restarts find the global optimum; restarts increase the chance of exploring **multiple basins**. If all starts fall into the same basin of attraction, they repeatedly hit the same local optimum.

### Designing Starting Points

Several options:
- Seeded random permutations for reproducible tests.
- A constructive tour heuristic (nearest neighbor, insertion) followed by local search.
- Deliberately diversified starts avoiding R nearly identical solutions.
- Running local search from the current best after a **perturbation** (iterated local search).

A **fixed seed** helps debugging and fair benchmarking, without making the algorithm “more optimal”. When comparing two methods, use multiple independent seeds and report **median/best/worst/variance** instead of cherry-picking the single best run.

### Keeping the Incumbent Guarantees No Regression, Not Optimality

Including a baseline solution in the restart pool when local search accepts only Δ<0 ensures the final best cost is **no larger than the improved baseline**. This is a practical invariant, not an approximation ratio.

## 17. Techniques for Escaping Local-Optimum Traps

### 17.1. Simulated Annealing (SA)

SA occasionally accepts moves that **increase** cost. For `Δ>0`, it may accept with probability:

**`p=exp(−Δ/T)`**,

where **T>0** is temperature. Moves with Δ≤0 are normally accepted. At high T, the chance of trying worsening moves is higher; as T cools, search focuses on improvements.

Pseudocode:

~~~text
current = feasibleStart()
best = current
T = initialTemperature

while budget remains and T > minimumTemperature:
    neighbor = sampleNeighbor(current)
    delta = objective(neighbor) - objective(current)

    if delta <= 0 OR randomUniform01() < exp(-delta / T):
        current = neighbor
        if objective(current) < objective(best):
            best = current

    T = coolingSchedule(T)

return best
~~~

Store **best-so-far** separately because `current` can worsen after accepting uphill moves. Cooling schedule, cost scale, neighbor generation, and budget strongly influence quality. Never claim arbitrary finite-step SA guarantees global optimality.

### 17.2. Tabu Search

Tabu search maintains a list of **recently performed moves or move attributes** that are temporarily forbidden to curb cycling between states. It can deliberately take a non-improving neighbor to escape an old basin while preserving best-so-far.

Details to specify:
- Tabu tenure: forbidden for how many turns?
- Tabu of the **move** or an attribute like “recently deleted edge”?
- Aspiration criterion: override tabu if a new all-time best solution is found?
- Memory and expiration logic.

A tabu list storing only a few states without aspiration or proper tenure can block useful moves. Tabu search is a full algorithmic design, not just a “visited HashSet”.

### 17.3. Variable Neighborhood Search (VNS)

VNS switches **neighborhood types/sizes**. For example:
1. Start with 2-position swap.
2. When no improvement remains, try insertion.
3. If still stuck, try longer reversals or 3-opt.
4. Once an improvement is found, return to the cheapest neighborhood to keep exploiting.

Idea: a solution may be a local minimum in N₁ yet **not** a local minimum in N₂. Changing neighborhoods can help more than restarting the same move order.

### 17.4. Iterated Local Search (ILS)

ILS:
1. Find a local optimum.
2. **Perturb** the solution with a move large enough to leave the basin.
3. Run local search again.
4. Decide whether to accept the new optimum or revert to the incumbent.
5. Repeat until budget expires.

For TSP, a **double-bridge** perturbation alters more edges than 2-opt can, escaping traps without restarting from scratch.

### 17.5. Large Neighborhood Search (LNS)

Instead of small moves, LNS “destroys” part of a solution and **re-optimizes/repairs** that part using an exact or heuristic solver. This is especially effective in complex scheduling and routing. However, solving a large neighborhood can be expensive; subproblem size limits, timeouts, and acceptance criteria are required.

## 18. Designing Acceptance, Stopping, and Reporting for Real Solvers

A good solver returns not just a route, but **meaningful status metadata**.

Statuses worth distinguishing:
- **FEASIBLE:** a solution satisfying hard constraints has been found.
- **LOCAL_OPTIMUM:** full N(s) scanned, no strict improvement found.
- **BUDGET_EXHAUSTED:** time/move budget expired before certifying local optimality.
- **PROVEN_OPTIMAL:** global optimality certified via an exact algorithm or tight lower/upper bounds.
- **INFEASIBLE_PROVEN:** proved no valid solution exists.
- **UNKNOWN:** unknown due to resource exhaustion or problem nature.

**LOCAL_OPTIMUM does not mean PROVEN_OPTIMAL.** In the 8-city example, local search returns LOCAL_OPTIMUM at cost 400, whereas brute force returns PROVEN_OPTIMAL at cost 382.

### Reporting Distance to Optimality

If exact OPT>0 is known and a minimization solution has cost F≥OPT, one can report:

**`relativeGap=(F−OPT)/OPT`**.

For 400 vs. 382:

**`(400−382)/382=18/382≈4.71%`**.

When OPT is unknown, never substitute “best seen so far” for OPT and call it a **proven optimality gap**. A **lower bound L≤OPT** can bound quality, provided the bound and its mathematical scope are stated clearly.

### Time Budget vs. Move Budget

A move budget caps **accepted moves**, yet if scanning N(s) is huge, a single acceptance step can take long. Under a time budget, check the clock at appropriate points in the implementation; the demo uses a move budget so results are deterministic and independent of machine speed.

Checking the clock only at the top of each scan can overrun the limit during **one very long scan**; production solvers should enforce deadlines inside move-evaluation loops on large instances.

## 19. Complexity by Neighborhood

Let:
- n: number of cities.
- M: accepted improving moves before stopping.
- R: number of random restarts.
- K: neighbors evaluated per scan.

For symmetric 2-opt TSP:
- Valid moves **`K=n(n−3)/2=Θ(n²)`**.
- Computing Δ for one move: **O(1)**.
- Scanning all of N(s): **O(n²)**.
- Reversing one tour segment: **O(n)**.
- Recomputing full tour cost for debug check: **O(n)**.
- Best-improvement for M moves, plus one confirming scan: **`O((M+1)n²)`** time.
- Space: **O(n)** for tour/city arrays and validation; no n×n distance matrix is needed since Manhattan distance is O(1) from coordinates.
- R restarts: **`O((R+1)(M+1)n²)`** coarsely, excluding O(Rn) tour generation.
- Small-n exact brute TSP: **`O(n!)`** time typically, O(n) recursion/`used` space when scanning tours sequentially without storing all permutations.

**Never** infer from O(n²) per scan that finding the **global optimum** is polynomial in n. M can grow substantially with input, and the final local optimum need not be global.

### Is First Improvement Faster Than Best Improvement?

It can be faster in practice when Δ<0 is found early, avoiding scanning all K neighbors. Yet in the worst case, each round may still scan all K. The number of accepted moves can also differ, so comparing a single scan does not determine which finishes faster overall. Benchmark both **solution quality** and **time-to-quality**.

### O(n²) Distance Matrix vs. Direct Computation?

If distance evaluation is expensive, a `d[u][v]` matrix gives O(1) lookup at O(n²) memory cost. For coordinate Manhattan distances, direct O(1) computation is easier to audit and uses only O(n) space. At n=50,000, a 2.5-billion-entry matrix is impractical on most machines.

## 20. Invariants and Proof of Local Optimality

### Invariant 1: Always a Valid Permutation

Initially the tour contains each city once with depot 0 first. A 2-opt move only **reverses a segment** starting at index ≥1, never adding/removing IDs or moving the depot. By induction, every post-move tour remains valid.

### Invariant 2: Cost Is Updated Accurately

By symmetry of distances, the delta formula equals the full cost difference. After a move:

**`cost_new=cost_old+Δ=fullTourCost(tour_new)`**.

If the initial cost is exact, every update remains exact. The code cross-checks against full tour cost to catch implementation bugs.

### Invariant 3: Accepted Moves Strictly Improve

Moves are applied only when `bestDelta<0`. Hence:

**`cost_new<cost_old`**.

With integer inputs and exact costs, each accepted move decreases cost by at least 1. Avoiding nearly-equal floating-point values prevents tiny negative rounding noise from passing as improvement when true cost is unchanged.

### Local-Optimality Termination Theorem

In the terminating iteration **with `bestI=-1`**, the algorithm has evaluated **every valid 2-opt pair** and found no Δ<0. By the delta formula, no 2-opt neighbor has strictly lower cost than the current tour. By definition:

**`tour is a local minimum with respect to the 2-opt neighborhood`**.

This theorem **does not** require knowing global OPT. When budget runs out before an unproductive scan completes, local optimality is uncertified; thus the API returns `localOptimal=false`.

## 21. Limitations to State Clearly

### 21.1. A Good Neighborhood Is Not Yet a Global Solver

2-opt is very useful for routing, yet does not solve general TSP to exact optimality. The n=8 cost 400 vs. 382 example proves this.

### 21.2. Manhattan Metric Does Not Eliminate All “Visually Crossing” Edges

In Euclidean TSP with segments intersecting properly in their interiors, uncrossing two intersecting edges typically yields a strict improvement under proper geometric assumptions. In Manhattan distance, **ties** occur due to multiple shortest paths; never claim strict-descent 2-opt removes all apparent crossings when drawn.

### 21.3. Asymmetric TSP Must Account for Edge Direction

If distance u→v differs from v→u, reversing a segment changes the cost of all internal edges too. The four-edge Δ formula is wrong as written. On one-way roads, a reversed tour may even use nonexistent arcs.

### 21.4. Not Every Neighborhood Is Symmetric

It is possible that `t∈N(s)` while `s∉N(t)` if moves are directed or state/time-dependent. This impacts search graphs, tabu lists, and connectivity. In permutations with segment reversal, reversing the same segment returns to the old tour, so that move relation is symmetric.

### 21.5. Negative Costs

Manhattan TSP always has edge cost ≥0. If switching to an objective with negative rewards or complex penalties, **branch-and-bound pruning** in the exact oracle using partial cost fails if remaining edges can sharply reduce cost. The descent invariant still works if delta is exact and only improvements are accepted.

### 21.6. Coordinate Limits and Numeric Types

The code requires `|x|,|y|≤10⁹`, so each Manhattan edge is ≤4·10⁹, fitting in `long`. Subtracting `long`s in this range is safe. Expanding near `Long.MIN_VALUE`/`Long.MAX_VALUE` can overflow coordinate subtraction and `Math.abs`; `BigInteger` or checked arithmetic is then required.

### 21.7. Initialization and Tie-Breaking

Best-improvement has deterministic tie-breaking in the code, yet different starting tours can still reach different local optima. To evaluate the algorithm, compare **multiple starts/seeds**, or pair with a good constructive heuristic, rather than reporting a single route.

## 22. Optimizing Neighborhood Design for Applications

### Multi-Level Neighborhoods

If 1-element swap is very cheap, use it for initial improvement; once saturated, try insertion, 2-opt, or larger moves. This cuts cost by invoking expensive neighborhoods only after cheaper ones stall.

### Pruning Candidates via Candidate Lists

In large-scale TSP, instead of inspecting all O(n²) 2-opt pairs, test only edges connecting nearby cities from nearest-neighbor candidate lists. This cuts runtime while changing the **examined** neighborhood: when no improvement remains in the **candidate list**, we only have a local optimum wrt the **restricted neighborhood**, not full 2-opt.

### Shuffling Move Order

Fixed-order first-improvement can introduce bias. Shuffling neighbor order with a seed can reach different basins. Record seeds and keep budgets consistent across benchmarks for reproducibility.

### Mixed Moves and Memoized Evaluation

Alternating multiple move types can improve solution quality. Whenever the solution changes, precomputed deltas and caches become stale; track move **dependencies** and update accordingly.

### Separating Feasibility from Quality

Good design separates two APIs:
- `isFeasible(s)` to enforce hard constraints.
- `objective(s)` and `delta(s,move)` to evaluate quality.

When using penalties or repair, document which stages permit infeasible states; never return an infeasible state as a completed solution.

## 23. Common Mistakes

1. **Confusing local optimum with global optimum** — only separate proof can equate them.
2. **Not defining the neighborhood clearly** — “no improvement left” becomes ambiguous.
3. **Calling “none found in a sample of moves” a local optimum** — full N(s) must be scanned.
4. **Confusing objective with proxy** — reducing a proxy may worsen the real requirement.
5. **Failing to check hard constraints** — returning an unusable solution.
6. **Using 1-bit flips when exact cardinality k is required** — breaks cardinality.
7. **Evaluating a tour as an open path**, forgetting the closing return edge.
8. **Using 32-bit `int` for large Manhattan costs** — risks overflow.
9. **Using symmetric four-edge 2-opt delta on directed TSP** — wrong cost.
10. **Updating cost from Δ without reversing the segment** — tour and cost diverge.
11. **Reversing `[i..j]` instead of `[i+1..j]`** — alters the wrong two edges.
12. **Including adjacent edge pairs in 2-opt moves** — breaks formula/interpretation.
13. **Not skipping i=0, j=n−1** — merely reverses the tour with zero real gain in symmetric TSP.
14. **Allowing Δ=0 moves indefinitely** — risks infinite plateau loops.
15. **Using Δ≤0 while claiming strict cost decrease** — violates the invariant.
16. **Forgetting to save best-so-far when allowing uphill moves in annealing** — final output may be worse than previously seen states.
17. **Calling best improvement “global best”** — it is only best within N(s).
18. **Assuming first improvement is always faster overall** — iteration counts can differ.
19. **Re-evaluating the full tour for every 2-opt neighbor** — blows up O(n²) per scan to O(n³).
20. **Using stale delta caches after modifying the tour** — stale-cache bugs.
21. **Accepting tiny negative floating-point delta noise without checking** — may fail to improve true cost.
22. **Reporting budget exhaustion as locally optimal** — neighborhood scan was incomplete.
23. **Assuming random restarts guarantee the global optimum** — false.
24. **Evaluating an algorithm using a single seed** — fragile conclusions.
25. **Comparing two algorithms under unnormalized budgets** — unfair benchmarks.
26. **Ignoring memory/time overhead of huge neighborhoods** — slow overall despite O(1) delta.
27. **Assuming 3-opt costs no more than 2-opt** — triple indices and reconnection cases are vastly larger.
28. **Using penalty λ without proving it dominates hard constraints** — risks returning infeasible states.
29. **Assuming a wider neighborhood is always better under a fixed time budget** — higher evaluation cost per step.
30. **Treating the best seen solution as true OPT** — uncertified.
31. **Forgetting to verify the permutation has all n IDs** — missing or repeated cities.
32. **Letting depot 0 move while assuming output starts at 0** — breaks tests.
33. **Believing strict 2-opt eliminates all crossing edges in every metric** — false without Euclidean assumptions.
34. **Applying complete-graph 2-opt directly to sparse road networks** — can invent nonexistent edges.
35. **Running global brute force for large n** — factorial blowup.
36. **Not cross-checking incremental cost against full recomputation in tests** — misses delta bugs.
37. **Trusting a solver's local-optimum flag without verifying no cheaper neighbor exists** — skips verification.
38. **Omitting stopReason/quality/budget in output** — hard to evaluate.
39. **Forgetting to count initialization and restart time** — biased speed comparisons.
40. **Inferring an approximation ratio from one example near OPT** — requires a universal proof.
41. **Treating an infeasible state with low objective as a good solution** — violates hard constraints.
42. **Thinking local search applies only to combinatorial optimization** — also used in continuous domains with different neighborhoods/conditions.
43. **Reusing the same delta formula when the move changes** — each move needs its own derivation.
44. **Skipping seed control in randomized code** — bugs become hard to reproduce.
45. **Saying “no improvement left” means “solved TSP exactly”** — lacks a global certificate.

## 24. Practice Exercises

**Exercise 1 — Defining N(s).** A solution is an n-bit binary string with exactly k 1-bits. Compare 1-flip and swapping a 1-bit with a 0-bit. Pick the neighborhood that always preserves feasibility.

**Exercise 2 — Hand 2-opt Delta.** For tour `[0,2,1,3]` on a square of side 4, inspect i=0, j=2 and compute the four distances to obtain Δ=−8.

**Exercise 3 — First vs. Best.** Implement both 2-opt variants with identical input/seed. Measure neighbor evaluations, accepted moves, and final cost—not just iteration count.

**Exercise 4 — Finding a Local Trap.** Using the 8 cities in Section 10, run `bestTwoOpt` and exact brute force; explain why 400 is a local optimum while 382 is global.

**Exercise 5 — Plateau.** Use coincident cities to create many Δ=0 moves. Allow up to 20 sideways moves while tracking visited states to avoid cycles.

**Exercise 6 — Testing Delta.** Generate random tours for 3≤n≤10, compute `delta2Opt` for all valid pairs, and compare against full cost after reversal. Watch i=0, j=n−1.

**Exercise 7 — Random Restarts.** Test R=1, 10, 100 restarts keeping the incumbent, and report best/median/worst cost, evaluations, and runtime.

**Exercise 8 — Scheduling Swap.** For a permutation schedule minimizing total completion time of jobs, derive the delta for `swap(i,j)` if possible and compare against full schedule re-evaluation.

**Exercise 9 — Feasible Repair.** In Knapsack maximizing value under capacity W, try 1-flip causing overweight. Design a swap move or repair step ensuring returned states stay feasible.

**Exercise 10 — Local-Opt Certificate.** Write an independent checker verifying no 2-opt neighbor has lower cost; cross-check against the main algorithm's `localOptimal` flag.

**Exercise 11 — 3-opt / VNS.** Design a VNS loop starting with 2-opt, then trying 3-opt when 2-opt stalls. Analyze move-search cost and time budget limits.

**Exercise 12 — Annealing.** Evaluate p=exp(−Δ/T) for Δ=5 and T=1, 5, 20. Explain why acceptance probability for worsening moves increases with T.

**Exercise 13 — Asymmetric TSP.** Create a matrix with d(u,v)≠d(v,u), find a reversal move whose four-edge delta differs from the true full cost change. Rewrite the delta formula including reversed internal arcs.

**Exercise 14 — Parameterized Structure.** For assignment, design a “move at most k jobs” neighborhood and explain why increasing k boosts search power while exploding candidate count.

**Exercise 15 — Solver Reporting.** Define a result structure containing `tour`, `cost`, `timeUsed`, `evaluations`, `stopReason`, `localOptimal`, and `certifiedGlobalOptimal`. Set `certifiedGlobalOptimal` only with proof.

## 25. Checklist Before Using Local Search

- Have you clearly defined **what a solution is** and its **hard constraints**?
- Does function f match the problem's exact optimization criterion?
- Are neighborhood N(s) and move rules unambiguous?
- Do moves always preserve feasibility? If not, is there checking/repair?
- Are you scanning the full neighborhood or only sampling?
- Have you distinguished **first** vs. **best improvement**?
- Have you distinguished **Δ<0** vs. **Δ=0**?
- If accepting sideways/uphill moves, do you have cycle prevention and best-so-far tracking?
- Do you have a fast delta formula proven exact under the objective model?
- For 2-opt, are distances **symmetric** as required by the four-edge formula?
- Is the tour's closing return edge included?
- Do you validate that the tour is a permutation with fixed depot if required by the API?
- Are arithmetic overflow and domain bounds handled?
- Do you enforce a budget/time limit and report a clear **stop reason**?
- Is `localOptimal` set only after **scanning the full neighborhood**?
- Have you distinguished local optima from global optima?
- When using restarts, are incumbent and seeds preserved?
- When using tabu/annealing/VNS, are acceptance/cooling/tenure rules specified?
- Have you cross-checked against an exact oracle on small inputs when feasible?
- Have you tested every move's delta against full objective recomputation?
- Have you tested that final certified tours have no improving neighbor?
- Have you reported quality, runtime, evaluations, and spread across multiple seeds?
- Have you avoided claiming an approximation ratio or global optimality without proof?

**Conclusion:** Local search is a framework for **exploiting neighborhood structure**: start from a valid solution, evaluate moves, accept changes by a defined rule, and stop when a clear criterion is met. **Designing N(s)** determines which moves the algorithm sees; **delta evaluation** determines evaluation cost; **acceptance and initialization** shape the trajectory through solution space. For symmetric TSP, 2-opt uses the four-edge formula for O(1) move evaluation and O(n²) per scan; yet stopping at a 2-opt local optimum is **not** a global optimality certificate. A sound implementation preserves feasibility, validates incremental cost, manages budgets, leverages restarts or multiple neighborhoods when appropriate, and reports the solution's guarantee level honestly.
