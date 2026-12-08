# Algorithm Design Paradigms and How to Recognize Them

> **Knowledge Branch:** Algorithms Map — Computer Science Algorithms.  
> **Goal:** When encountering a new problem, recognize its structure, propose several suitable design paradigms, understand the conditions required for each technique to be correct, and choose an approach based on proofs and complexity.

## 1. Read the Problem Before Choosing an Algorithm

An **algorithm design paradigm** is a reusable way to structure a solution across many problems: trying all possibilities, splitting the problem, making greedy choices, caching subproblem states, searching with pruning, and so on. Specific algorithm names like merge sort, Dijkstra, or Kruskal are usually just instances belonging to or combining multiple paradigms.

Do not force a problem rigidly into a single label. For example, Dijkstra both solves a graph shortest-path problem and combines greedy selection with a priority queue; a dynamic programming problem can use binary search to speed up state transitions.

Before selecting a paradigm, clarify:

1. **Input:** size `n`, value domain, whether data is ordered, whether there are negative/duplicate elements, negative-weight edges, or whether the input changes over time.
2. **Output:** find *one* solution, *all* solutions, count solutions, optimize a value, or only check feasibility?
3. **Constraints:** time, memory, exact solution required or approximation allowed, preprocessing allowed, repeated queries?
4. **Structure:** are parts independent, do subproblems overlap, can a local choice be proven safe, is a true/false predicate monotonic?
5. **Correctness proof:** loop invariant, induction, exchange argument, recurrence relation, or completeness of enumeration.

**Quick Recognition Map**

| Prominent Clue | Paradigm/Pattern to Consider | Decisive Check Question |
|---|---|---|
| Small solution space; need a reference oracle | Brute force | Does full enumeration fit within the limits? |
| Splits into relatively independent subproblems | Divide and conquer | Can subproblem results be combined quickly and correctly? |
| Each step reduces to one smaller subproblem | Decrease and conquer | Does the remaining part preserve the target property? |
| Want to commit a choice immediately without revisiting | Greedy | Can you prove the local choice leads to a global optimum? |
| Optimization/counting; overlapping subproblem states | Dynamic programming (DP) | Can you define clean states and valid transitions? |
| Need to build a solution under multiple constraints | Backtracking | Can constraint-violating branches be pruned early? |
| Combinatorial optimization with strong bounds | Branch and bound | Does the bound guarantee never pruning a better solution? |
| Sorting/transforming exposes structure | Transform and preprocess | Do downstream queries/processing offset setup cost? |
| Feasibility wrt. answer is monotonic | Binary search on answer | If level `x` is feasible, are all larger/smaller levels feasible too? |
| Data lives on vertices/edges with dependencies | Graph algorithms | Is the problem truly connectivity, ordering, paths, MST, or flow? |
| Need an algorithm fast in expectation | Randomization | Is the guarantee absolute correctness or high probability? |
| Optimization too hard to solve exactly at scale | Approximation/heuristic | Is a formal quality guarantee needed or just a practical solution? |

This table is a **starting point**, not a substitute for proof. A single problem may require a combination: sort → two pointers; binary search on answer → greedy feasibility check; DP → speed up with a data structure.

## 2. Brute Force and Systematic Search

### 2.1. Brute Force

**Idea:** inspect every candidate in a systematic order, keeping valid/best solutions. Its strengths are clear completeness and serving easily as an oracle to verify optimized algorithms.

**Clues:** small `n`; no obvious structure; needed for differential testing. With `n` binary decisions, full search can take `2^n` branches; permuting `n` elements can reach `n!` cases. Do not infer a fixed complexity from the label "brute force": it depends on both candidate count and verification cost per candidate.

**When to avoid:** large `n` without pruning; never assume a machine can finish just because the loop code is short. At `n ≈ 20`, `2^n` is sometimes viable; at `n ≈ 100`, full enumeration is generally impossible.

### 2.2. Backtracking

**Idea:** construct a solution incrementally, try a choice, recurse deeper, then undo it to try another choice. Whenever a partial solution definitely cannot extend to a valid full solution, **prune that branch immediately**. Examples: N-Queens, graph coloring, Sudoku, constrained combination generation.

**How to recognize:** requires enumerating solutions, or finding one valid configuration under interdependent constraints. A key question is whether constraints can be checked incrementally as each element is added.

**Guarantee:** as long as you prune only branches that **cannot** lead to a valid solution, the algorithm remains complete. Worst-case complexity is still usually exponential. When implementing with shared mutable state (arrays/lists), undo changes precisely after recursive calls; otherwise branches leak state into each other.

### 2.3. Branch and Bound

Also searches a solution tree, but targets **optimization**: maintain the best known solution (*incumbent*) and compute an optimistic bound for each branch. For **minimization**, if a branch's lower bound is already greater than or equal to the incumbent, prune it; for **maximization**, prune when the upper bound is less than or equal to the incumbent.

Bounds must be **valid**; an arbitrary heuristic estimate can mistakenly discard the optimal solution. Typical uses: TSP, assignment, integer knapsack when exact optimal solutions are required. Branch and bound can be fast in practice, but does not turn an exponential problem into polynomial time in the worst case.

**Quick distinction:** backtracking prunes primarily for *infeasibility*; branch and bound also prunes for *inability to beat the current best*.

## 3. Divide and Conquer vs. Decrease and Conquer

### 3.1. Divide and Conquer

Consists of three steps: **divide** input into smaller parts, **solve** parts recursively, **combine** results. Works well when parts are relatively independent and the combine step is efficient.

- **Merge sort:** split in half, sort each half, merge two sorted halves; `O(n log n)` time, `O(n)` auxiliary space in standard array implementations.
- **Quicksort:** partition around a pivot and process subarrays; `O(n log n)` average time with good pivot selection, `O(n²)` worst case.
- **Range problems:** compute statistics per half and merge across the midpoint when a valid merge formula exists.

A common analysis tool is the recurrence `T(n) = aT(n/b) + f(n)`, where `f(n)` is the divide/combine cost. Do not apply it mechanically when branch sizes are unbalanced or subproblems overlap heavily.

### 3.2. Decrease and Conquer

Each step continues with only **one** smaller subproblem, such as binary search on a sorted array. Key difference from merge sort: it does not solve both halves.

**Binary search on ordered data:** after each comparison, safely discard half the search space; `O(log n)` comparisons. The essential requirement is ordering and a matching comparator.

**Binary search on the answer:** does not require a sorted array; requires a **monotonic** feasibility predicate. For instance, if cargo can be shipped with capacity `C`, any larger capacity works too. We find the smallest feasible capacity using a check function.

Whichever form you use, state clearly the invariant on `low/high`, boundary bounds, how "no answer" is handled, and compute `mid = low + (high - low) / 2` to avoid integer overflow.

## 4. Greedy vs. Dynamic Programming: The Most Easily Confused Pair

### 4.1. Greedy

At each step, pick the locally best option according to some criterion, **never reconsidering**. Strengths are simplicity, speed, and low memory. Yet "pick the best right now" is only **intuition**, not a proof of correctness.

**Promising signs:** objects can be ordered by a key such that choosing the first object never precludes an optimal solution. Two common proof patterns:

- **Exchange argument:** starting from an arbitrary optimal solution, replace its first choice with the greedy choice without worsening the outcome; repeat inductively on the remainder.
- **Stays ahead:** after each step, the greedy solution is at least as good as any competing solution under a chosen measure.

**Valid example:** select the maximum number of **non-overlapping** intervals by repeatedly picking the available interval with the earliest finish time. Sorting takes `O(n log n)`, scanning `O(n)`. If each interval carries a **weight/profit** and the goal is maximum total weight, this rule is no longer guaranteed correct: use *weighted interval scheduling DP* instead.

**Counterexample:** minimum coins for amount `6` with denominations `{1, 3, 4}`. Picking the largest coin each step yields `4 + 1 + 1` (3 coins), whereas `3 + 3` takes only 2 coins. Greedy correctness cannot be deduced just because picking the largest coin is allowed.

### 4.2. Dynamic Programming (DP)

DP applies when a solution can be expressed via **subproblems and state transitions**, and is especially useful when subproblems **overlap**. Cache results to avoid recomputation using:

- **Memoization (top-down):** recursion + cache, computing only reachable states.
- **Tabulation (bottom-up):** compute states in dependency order; easy to optimize memory when only recent layers are needed.

DP design workflow:

1. Define `dp[state]` in one exact sentence, including index meanings.
2. Identify **base states**.
3. List **all valid decisions** at a state to form the transition recurrence.
4. Ensure evaluation order never reads uncomputed states; for recursion, ensure termination.
5. Argue that every optimal solution follows a considered transition and optimal subproblem solutions compose properly.
6. Compute state count × transition cost; consider space compression.

Example: minimum coins with unlimited supply, where `dp[x]` is the minimum coins needed to form sum `x`:

`dp[0] = 0`; for `x > 0`, `dp[x] = 1 + min(dp[x - c])` over all denominations `c ≤ x` whose prior state is feasible. Unreachable states are represented as infinity. With `k` denominations and target `W`, time is `O(kW)` and space is `O(W)`. This is **pseudo-polynomial** in the numeric value `W`, not necessarily polynomial in the bit length of `W`.

**Do not label something DP just because it uses recursion.** Tree recursion without memoization recomputes subproblems; a problem with optimal substructure but no overlap may only need divide and conquer. Conversely, DP can run on DAGs, strings, intervals, bitmask subsets, or digits—table shape does not define the paradigm.

### 4.3. Java 17 Example: Greedy Counterexample vs. DP Solution

Save file `CoinChangeFamilies.java`:

```java
import java.util.Arrays;

public class CoinChangeFamilies {
    // Assumption: coins sorted ascending, all positive; e.g., includes coin 1.
    static int greedyCount(int[] coins, int amount) {
        int count = 0;
        for (int i = coins.length - 1; i >= 0; i--) {
            count += amount / coins[i];
            amount %= coins[i];
        }
        return amount == 0 ? count : -1;
    }

    // Each denomination can be used unlimited times.
    static int dpCount(int[] coins, int amount) {
        int inf = amount + 1;
        int[] dp = new int[amount + 1];
        Arrays.fill(dp, inf);
        dp[0] = 0;

        for (int x = 1; x <= amount; x++) {
            for (int coin : coins) {
                if (coin <= x && dp[x - coin] != inf) {
                    dp[x] = Math.min(dp[x], dp[x - coin] + 1);
                }
            }
        }
        return dp[amount] == inf ? -1 : dp[amount];
    }

    public static void main(String[] args) {
        int[] coins = {1, 3, 4};
        int amount = 6;
        System.out.println("Greedy: " + greedyCount(coins, amount));
        System.out.println("DP: " + dpCount(coins, amount));
    }
}
```

Run:

```bash
javac -encoding UTF-8 CoinChangeFamilies.java
java CoinChangeFamilies
```

Standard output:

```text
Greedy: 3
DP: 2
```

With sorted `coins`, the greedy routine takes `O(k)`, yet **fails optimality** for this coin set; DP takes `O(kW)` and returns the minimum coins under the "unlimited supply" model. If the problem limits coin quantities, both state and transitions must change: never reuse this formula without checking the assumptions.

## 5. Transform, Preprocess, and Problem Reduction

**Transform and conquer** finds a representation that makes solving easier, typically via sorting, hashing, coordinate compression, prefix sums, data structures, or reducing to a known problem.

- **Sorting:** reveals order for two pointers, timeline greedy, or event sweeps; adds `O(n log n)` and requires checking whether original indices must be preserved.
- **Hash map / hash set:** near `O(1)` average lookup per operation; suited for frequency counting and complement lookups. Must account for duplicates, key semantics, and memory; average complexity is not a strict worst-case guarantee.
- **Prefix sum:** after `O(n)` preprocessing, range sum `[l, r)` is `prefix[r] - prefix[l]` in `O(1)`; with negative numbers, combine with a hash map to count subarrays of a target sum.
- **Coordinate compression:** replaces large/sparse values with sorted ranks, preserving **comparison order**; does not preserve arithmetic distances, so never subtract ranks in place of actual differences.
- **Reduction to graphs/matching/flow:** useful when relational constraints fit a standard model, provided you prove a two-way correspondence: original solutions ↔ transformed solutions.

A transformation can **alter preconditions for other techniques**: sorting enables two pointers, yet destroys original chronological order; apply it only when reordering does not break requirements.

## 6. Patterns to Recognize Early

The following patterns typically *combine* with the paradigms above rather than forming completely separate paradigms.

| Data Structure / Requirement | Common Effective Pattern | Conditions and Pitfalls |
|---|---|---|
| Pair in sorted array meeting a sum | Two pointers from both ends | Relies on monotonicity when moving pointers; handle duplicates |
| Contiguous segment maintaining a monotonic property on expand/shrink | Sliding window | For subarray sums with negative numbers, shrinking when sum is too large usually fails |
| Count/find subarrays with target sum, with negatives | Prefix sum + hash map | Maintain prefix-sum frequencies; include empty prefix |
| Min/max over multiple fixed-size windows | Monotonic deque | Evict expired elements and dominated elements |
| Next greater element, parentheses, histogram | Monotonic stack | Each element typically pushed/popped at most once |
| Events by time/coordinate; intersecting intervals | Sorting + sweep line | Tie-breaking rules at equal coordinates affect the answer |
| Many range-sum queries on static array | Prefix sum | With frequent point updates, consider Fenwick/segment tree |
| Range queries and updates | Fenwick tree / segment tree | Define merge and update operations, typically `O(log n)` |
| Merging connected components as edges are added | Disjoint Set Union (DSU) | Optimize with union-by-size/rank and path compression |
| Optimize integer answer with monotonic feasibility | Binary search on answer | Feasibility check must be exact, bounds valid, avoid overflow |
| Top-`k`, repeatedly extracting highest-priority element | Heap / priority queue | Typically `O(log n)` per insertion/top removal |

**Distinguishing sliding window and prefix sum.** With **non-negative** numbers, expanding the window never decreases the sum; for a goal of sum ≤ `K`, you can shrink the window whenever the sum exceeds the limit. With negative numbers, expanding can decrease the sum, breaking that invariant. Counting subarrays summing to `K` in arrays with negative numbers typically uses prefix sums + a hash map.

### Java 17: Counting Subarrays with a Target Sum Despite Negative Numbers

Save file `SubarrayTechniqueDemo.java`:

```java
import java.util.HashMap;
import java.util.Map;

public class SubarrayTechniqueDemo {
    static long countSubarrays(int[] values, long target) {
        Map<Long, Long> frequency = new HashMap<>();
        frequency.put(0L, 1L); // Empty prefix.
        long prefix = 0L;
        long answer = 0L;

        for (int value : values) {
            prefix += value;
            answer += frequency.getOrDefault(prefix - target, 0L);
            frequency.merge(prefix, 1L, Long::sum);
        }
        return answer;
    }

    public static void main(String[] args) {
        int[] values = {1, -1, 1};
        System.out.println("Subarrays: " + countSubarrays(values, 1));
    }
}
```

```bash
javac -encoding UTF-8 SubarrayTechniqueDemo.java
java SubarrayTechniqueDemo
```

```text
Subarrays: 3
```

The three valid subarrays (0-based, right-exclusive) are `[0,1)`, `[0,3)`, and `[2,3)`. Since the sum of `[l,r)` equals `prefix[r] - prefix[l]`, at each `r` we count prior prefix sums equal to `prefix[r] - target`. **You must add to the answer before inserting the current prefix** so only non-empty subarrays in valid order are counted. Expected time complexity is `O(n)`, space `O(n)`.

## 7. Recognizing Graph Problems

A graph is a **data model**, not a single proof paradigm. Once vertices and edges are modeled, identify the exact goal:

| Underlying Problem | Algorithms to Consider | Core Assumptions/Limits |
|---|---|---|
| Traverse connected components, find any path | DFS or BFS | `O(V + E)` on adjacency list representation |
| Path with **fewest edges** | BFS | Unweighted graph, or all edges have equal cost |
| Execution order of tasks with precedence constraints | Topological sort | Must be a DAG; if a cycle exists, no complete topological order exists |
| Single-source shortest paths, non-negative weights | Dijkstra + priority queue | Negative edges break standard Dijkstra's guarantee |
| Shortest paths with negative edges | Bellman–Ford | Negative cycles *reachable from source* make shortest distances undefined (unbounded below) |
| Paths on a DAG with arbitrary weights | DP in topological order | Valid due to acyclicity, even with negative weights |
| Connect all vertices with minimum total edge cost | Kruskal/Prim (MST) | Undirected spanning tree problem; distinct from shortest paths |
| Maintain connected components as edges are added, offline | DSU | Basic DSU does not directly support general dynamic edge deletion |
| Maximum flow through a capacitated network | Max-flow | Requires valid flow conservation, edge capacities, and source/sink |

**The cue "go from A to B" is not enough to pick BFS/Dijkstra.** Ask whether you are optimizing **edge count**, **total weight**, **steps in state space**, **minimum cost with extra constraints**, or merely **path existence**. Adding constraints (such as a limited number of discounts) may require expanding the graph state or using DP.

## 8. Binary Search on Answer: Complete Example

Problem: given packages with positive weights in fixed order, ship one contiguous batch per day without exceeding capacity `C`. Find the smallest `C` to ship all packages in **at most** `D` days.

Recognition: as `C` increases, finishing within `D` days only gets easier. Feasibility is monotonic from **false → true**. For a fixed `C`, greedily packing as many packages as possible left-to-right into each day suffices to check the minimum days needed while preserving order.

Save file `ShipCapacitySearch.java`:

```java
public class ShipCapacitySearch {
    static boolean canShip(int[] weights, int days, long capacity) {
        int usedDays = 1;
        long currentLoad = 0;

        for (int weight : weights) {
            if (weight > capacity) return false;
            if (currentLoad + weight > capacity) {
                usedDays++;
                currentLoad = 0;
            }
            currentLoad += weight;
            if (usedDays > days) return false;
        }
        return true;
    }

    static long minCapacity(int[] weights, int days) {
        if (weights.length == 0 || days < 1) {
            throw new IllegalArgumentException("Nonempty weights and days >= 1 required");
        }
        long low = 0, high = 0;
        for (int weight : weights) {
            if (weight <= 0) {
                throw new IllegalArgumentException("Weights must be positive");
            }
            low = Math.max(low, weight);
            high += weight;
        }

        while (low < high) {
            long mid = low + (high - low) / 2;
            if (canShip(weights, days, mid)) {
                high = mid;
            } else {
                low = mid + 1;
            }
        }
        return low;
    }

    public static void main(String[] args) {
        int[] weights = {1, 2, 3, 4, 5};
        System.out.println("Capacity: " + minCapacity(weights, 3));
    }
}
```

```bash
javac -encoding UTF-8 ShipCapacitySearch.java
java ShipCapacitySearch
```

```text
Capacity: 6
```

With capacity `6`, we can split into `[1,2,3] | [4] | [5]` in 3 days; capacity `5` requires 4 days. The lower bound is the heaviest single package, and the upper bound is the sum of all weights. Each check takes `O(n)`, binary search performs `O(log S)` checks where `S` is the search range width, totaling `O(n log S)` time and `O(1)` auxiliary space. Use `long` for sums and capacity to prevent `int` overflow.

This is a **hybrid** example: optimization + monotonicity → binary search; feasibility check → provable greedy strategy. Not every "plausible greedy check" is valid.

## 9. Randomization, Approximation, and Heuristics

**Randomized algorithms** use random choices to improve average behavior or reduce input-specific worst cases. Distinguish:

- **Las Vegas:** always produces the correct result (under algorithm assumptions), while runtime is a random variable; e.g., randomized-pivot quicksort always sorts correctly and has expected time `O(n log n)`.
- **Monte Carlo:** runtime is usually bounded, with some probability of an incorrect answer or suboptimal quality; state error probability and error-reduction methods.

**Approximation algorithms** produce near-optimal solutions with a **quantitative guarantee** (such as an approximation ratio) under stated models/assumptions. A **heuristic** is an empirical rule that may perform well in practice without a corresponding general guarantee. Both are valuable when exact optimization is too costly, but never report a heuristic solution as "optimal" without proof.

**Online/streaming algorithms** process data as it arrives, possibly without retaining the whole input; watch memory limits, pass counts, and the requirement to make decisions before seeing future elements. They can combine with greedy, heaps, randomization, or other data structures.

## 10. Selection and Verification Workflow

When tackling a problem, follow this sequence of questions:

1. **Normalize requirements:** what is the exact output? Distinguish finding one solution, counting, checking existence, and minimizing/maximizing.
2. **Estimate bounds:** if `n` is large, avoid defaulting to `2^n` search; if `n` and `W` appear, check both before adopting `O(nW)`. Also check test count and memory limits.
3. **Find the strongest structure:** is there ordering/monotonicity, contiguous segments, graph structure, independent choices, overlapping states, or prunable constraints?
4. **Propose at least two approaches when unsure:** a simple correct baseline for verification and a faster alternative.
5. **Prove preconditions:** greedy needs an exchange/invariant argument; binary search needs monotonicity; DP needs transitions covering all choices; pruning needs valid bounds.
6. **Count actual costs:** preprocessing + core operations + query count; distinguish worst-case, average/expected, and pseudo-polynomial. For large `n`, `O(n log n)` is often viable, though constants and specific constraints still matter.
7. **Test counterexamples:** empty input (if valid), single element, all equal, negative/`0`, duplicates, large bounds, disconnected graphs, infeasible cases, and assumption-violating inputs.

**Proof Templates by Paradigm**

| Paradigm | Proof to Present |
|---|---|
| Brute force / backtracking | Every valid solution can be generated; pruned branches provably contain no target solution |
| Divide and conquer | Subproblems cover all cases; combine step preserves correctness |
| Greedy | First choice is safe (exchange or stays-ahead invariant), then induct on the rest |
| DP | State definition, base cases, state transitions, and induction in dependency order |
| Branch and bound | Bounds are always valid; pruned branches cannot improve on the incumbent |
| Binary search | Monotonicity condition, boundary invariants, and termination condition |
| Randomized / approximation | Explicitly stated probability model or approximation guarantee |

## 11. Quick Recognition Drills with Answers

1. **Maximize the number of non-overlapping meetings, all equal value.** Sort by end time and pick greedily; prove with an exchange argument.
2. **Maximize total profit of non-overlapping meetings with differing profits.** Sort by end time + DP using the index of the latest compatible prior meeting (binary search can find it).
3. **Find the path with fewest steps in a grid maze, equal step cost.** BFS on the grid graph; with keys/doors, state can be `(position, key bitmask)`.
4. **Find shortest paths in a graph with negative edge weights.** Do not use standard Dijkstra; consider Bellman–Ford or DAG DP if acyclic. Check for negative cycles when finite distances are required.
5. **Split a sequence in order into the fewest days for a given capacity, then find the smallest capacity for a given day limit.** Binary search on answer + feasibility check.
6. **Count subarrays summing to `K` when the array has negative elements.** Prefix sum + frequency map; a simple add/subtract sliding window lacks the required monotonicity.
7. **Place N queens so none attack each other.** Backtracking, pruning immediately on column/diagonal conflicts; worst case can still be large.
8. **Many operations adding edges and querying whether two vertices are connected.** DSU if edges are only added; if edges are deleted, other dynamic/offline techniques are needed.
9. **0/1 knapsack, each item picked at most once, moderate integer capacity `W`.** DP over items and capacity; do not confuse with fractional knapsack, where greedy by value/weight ratio works.
10. **Find a fast solution for an NP-hard optimization problem on huge inputs.** Consider approximation with guarantees or heuristics, and state clearly what solution quality is guaranteed.

## 12. Common Selection Mistakes

- **Using greedy because "it looks reasonable":** always search actively for small counterexamples, especially when local rewards affect future choices.
- **Using DP with an incomplete state definition:** if two histories reach the same state indices yet have different valid continuations, the state is missing information.
- **Using binary search on a non-monotonic predicate:** checking multiple mixed criteria can produce alternating `true`/`false` outcomes.
- **Using sliding window on sums with negatives:** expanding no longer guarantees the sum increases; switch to prefix sum/map or an appropriate structure.
- **Confusing graph problems:** MST does not solve shortest paths; DFS does not guarantee fewest-edge paths; standard Dijkstra fails with negative edges.
- **Ignoring preprocessing costs:** sorting in `O(n log n)` followed by `O(n)` two pointers is still `O(n log n)` overall.
- **Unsafe branch pruning:** an "unpromising estimate" is insufficient to discard a branch in exact optimization.
- **Equating average case with worst case:** hash tables, quicksort, and randomized algorithms have distinct guarantees.
- **Overflow and boundary bugs:** use `long` for large sums; double-check `<`, `≤`, 0/1-based indexing, closed/open intervals, and no-solution cases.

**Key Takeaway:** recognizing a technique means identifying the *structure and correctness conditions* of the problem. A strong solution must simultaneously answer three questions: **why pick this technique, why is it correct, and why is it fast enough within real constraints?**
