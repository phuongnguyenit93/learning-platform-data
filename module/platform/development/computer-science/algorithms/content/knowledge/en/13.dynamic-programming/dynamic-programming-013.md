# Auditing Redundant, Missing States, and Cyclic Dependencies

In **dynamic programming (DP)**, the transition formula is only part of the solution. Before that, you must design a **state** recording just enough information about the subproblem, and afterwards guarantee **states are evaluated under a valid dependency relation**.

Three error classes are especially deceptive:

1. **Redundant states:** storing information that future decisions and optimal values never need. Results may still be correct, yet state count, memory, and transition counts balloon.
2. **Missing states:** merging two distinct histories into the same state even though their valid next choices or optimal values differ. The solution may run fast yet be **conceptually wrong**.
3. **Cyclic dependencies:** states requiring each other's values before an entry point or valid solver exists. For standard single-pass DP on an acyclic dependency graph, the formula or order is broken; recursive programs can fail to terminate.

This lesson belongs to **Dynamic Programming** in Computer Science Algorithms. The goal is learning to **audit state designs**, separate right from wrong via counterexamples, establish provable evaluation orders, detect cycles, and choose proper fixes.

## 1. Viewing DP as a System of Subproblems

A DP solution must specify four parts:

- **State `S`:** identifier of a subproblem, e.g., `dp[i][s]` is whether sum `s` is reachable using the first `i` elements.
- **Value `dp[S]`:** answer for the subproblem—boolean, count, min cost, max value, or another structure.
- **Base states:** subproblems solved directly without unknown dependencies, e.g., `dp[0][0]=true`.
- **Transitions:** formula combining solutions of appropriate subproblems into a larger solution.

For a DP formula to be right, two independent arguments are needed:

1. **Semantic argument:** information in the state suffices to determine valid choices and the subproblem's answer; transitions cover all possibilities without illegal moves.
2. **Dependency argument:** subproblems used in transitions are already computed accurately before use, or solved via a mechanism guaranteed to terminate.

A formula can have a flawless evaluation order yet still fail due to **missing state information**. Conversely, an accurate state model implemented with the wrong loop order can still give wrong answers.

### Dependency Graph Model

View each state `S` as a **vertex**. Whenever computing `dp[S]` needs `dp[T]`, draw a dependency edge:

~~~text
S  --->  T
needs  prerequisite
~~~

To compute every state **once** in DP, all vertices at the other ends of outgoing dependency edges must have results first. If the graph is acyclic (a DAG), a **topological order** exists so prerequisite states are processed first.

If the graph contains a cycle, the rule "finish all predecessors before computing the current state" cannot apply to vertices inside the cycle. That **does not mean every cyclic problem is unsolvable**; it means you must revisit the formula, state semantics, or choose an appropriate equation/graph solver.

## 2. What Does a "Sufficient" State Mean?

A state is sufficient if from it we know **the set of permitted next actions**, how actions change the problem, and the remaining objective to optimize. Two different histories may share a state **only when they are equivalent with respect to the future being computed**.

A sharp audit question:

> Can two different paths reach the exact same state key, yet have different valid remaining actions or optimal remaining values from there?

If **yes**, the state key lacks information—or needs a proof that those differences do not affect the objective. If **no**, merging those histories is justified to avoid re-solving equivalent subproblems.

### Example Without Storing Full History

In standard **0/1 knapsack**, each item can be taken at most once, item `i` has weight `w[i]` and value `v[i]`, and bag capacity is `W`. Processing items in order, a natural state is:

~~~text
dp[i][capacity] = maximum value
                  using only the first i items
                  with total weight <= capacity
~~~

We do not store the entire list of selected items. Because future items are those from `i` onward and the remaining constraint involves only capacity, histories sharing `i` and `capacity` share the same subproblem. Only the best value among them is kept via `max`.

However, if an **adjacency constraint** is added—such as "no two items with consecutive indices may both be picked"—tracking only `i` and remaining capacity in a left-to-right pick model can be **insufficient**: eligibility for item `i` depends on whether `i−1` was picked. We must add a bit like `previousTaken`, **or** switch to a prefix DP with jump steps that encodes the constraint differently.

**Conclusion:** whether a state is sufficient or missing depends on **the problem and recurrence definition**. A variable redundant in an unconstrained problem becomes essential once a condition is added.

## 3. Redundant States: Correct, Yet Bloating the Problem

Suppose we are still solving standard 0/1 knapsack. Someone designs:

~~~text
dp[i][capacity][lastChosen]
~~~

where `lastChosen` is the index of the most recently selected item. When the problem has **no constraint** tied to the last chosen item, decisions on remaining items depend solely on:
- Which items remain unexamined: already captured by `i`.
- How much capacity remains: already captured by `capacity`.

The `lastChosen` field **changes neither valid actions nor future profit**, so splitting states by `lastChosen` only duplicates equivalent subproblems.

### Complexity Consequences

With `n` items and integer capacity `W`:
- `dp[i][capacity]`: at most **`O(nW)`** states.
- `dp[i][capacity][lastChosen]`: if `lastChosen` takes `O(n)` values, it can produce **`O(n²W)`** state keys.

Not every 3D tuple is necessarily reachable; this bounds the uncompressed array/domain size. Still, redundant dimensions can drastically inflate cost.

### Procedure to Test Whether a Dimension Is Redundant

1. Hold all other fields in the state fixed.
2. Pick **two different values** of the suspect field.
3. Check whether valid next actions from the two states differ.
4. Check whether the **remaining subproblem** values differ, without mixing in already-accumulated past profit.
5. If there is no difference across **all valid cases**, try merging and rewriting the transition.
6. Prove merging never drops the optimal solution.

**Never drop a dimension just because it "looks unimportant."** If future constraints actually need `lastChosen`, dropping it turns a redundant-state flaw into a missing-state bug.

### Past Information Does Not Always Belong in the Key

In optimization DP, **best achieved value** usually lives in `dp[state]`, without turning accumulated profit into a key dimension when future moves depend only on the current state. Putting the same info in both the key and the value creates duplicate equivalent states.

Exception: when a problem constrains **total value** or multiple resources, that sum may be a necessary state dimension. The rule remains checking impact on **valid continuations** and **objective**, never mechanically deleting every field named `sum`.

## 4. Missing States: Omitting a Crucial Distinction

Consider **0/1 subset sum**: each item/coin has a positive integer value usable **at most once**. Determine whether a subset sums to exact `target`.

Example:

~~~text
Items: [3, 4] (1 copy each)
target = 6

Valid subsets:
[]        -> 0
[3]       -> 3
[4]       -> 4
[3,4]     -> 7

No subset sums to 6 -> answer FALSE.
~~~

Writing a recursion indexed solely by sum:

~~~text
can(s) = can(s - 3) OR can(s - 4)
can(0) = true
~~~

lets `can(6)` check `can(3)=true`, and `can(3)` uses coin `3` again. It returns **TRUE** by reusing **the same coin 3 twice**. That formula solves **unbounded subset sum** (unlimited coins), not 0/1.

**The bug is not evaluation order**: `s` decreases in `can(s-v)` calls, so there is no cycle. The bug is that **state `s` fails to record which items remain usable**, permitting an illegal transition.

### Adding Item Index

A complete, easily proven state is:

~~~text
dp[i][s] = whether sum s is reachable
           using a subset of the first i items
~~~

Initialization:
- `dp[0][0] = true`: zero items make sum 0.
- `dp[0][s] = false` for `s>0`: cannot form a positive sum with no items.
- For `s=0`, `dp[i][0]=true` when values are positive and empty subsets are allowed.

Transition for new item `value = a[i-1]`:

\[
dp[i][s] =
dp[i-1][s]\ \lor\
(s\ge value\ \land\ dp[i-1][s-value]).
\]

The two branches **skip item `i−1`** or **take item `i−1` once**. Both read **row `i−1`**, preventing reuse of the new item in row `i`.

For `[3,4]` and `target=6`, `dp[2][6]` is `false`, whereas `dp[2][7]` is `true` by picking both `3` and `4`.

### Unbounded Requires a Different Formula

When `value` can be used unlimited times, we can use a recurrence over considered denominations:

\[
unbounded[i][s] =
unbounded[i-1][s]\ \lor\
(s\ge value\ \land\ unbounded[i][s-value]).
\]

The difference is that the **take** branch reads **the same row `i`** at a smaller sum, permitting reuse of that denomination. With positive values, `s-value<s`, yielding a valid ascending evaluation order in `s`.

Both formulas can be **acyclic**, yet they model **two different problems**. This is the clearest proof that **a valid evaluation order does not guarantee a valid state**.

## 5. Compressing 2D to 1D: Does Dimension `i` Disappear?

For 0/1 subset sum, we can use `boolean[] can` of size `target+1` updated per item:

~~~text
can[0] = true
can[s > 0] = false

for each value v:
    for s from target down to v:
        can[s] = can[s] OR can[s - v]
~~~

**Why must `s` scan from large to small?** When processing the current item, every `s-v < s`. With **descending** order, `can[s-v]` still holds the **previous row's** state (not yet touched by the current item). Thus the item cannot be used twice.

Example with one item `v=3`, `target=6`:

| Step | Descending scan `s=6→3` (0/1) | Ascending scan `s=3→6` (unbounded) |
| --- | --- | --- |
| Initial | `can[0]=true`, others `false` | Same |
| Check `s=6` | `can[3]` still `false` → `can[6]=false` | Haven't reached `s=6` |
| Process `s=3` | `can[0]=true` → `can[3]=true` | `can[3]=true` |
| Check `s=6` after `can[3]` changes | Already passed `s=6` → stays `false` | Reads new `can[3]` → `can[6]=true` |

Scanning **upward** for 0/1 lets `can[6]` see `can[3]` just set by **item 3 itself** in the same pass, silently switching to unbounded behavior.

**Compression does not mean the item index ceases to matter semantically.** Index `i` is encoded in **outer-loop phases** and the rule against overwriting data still needed by transitions. Without those phases, a `sum`-only formula allows illegal reuse.

### When to Keep 2D

Keeping `dp[i][s]` is preferable when:
- Solution traceback needs earlier rows.
- Per-item processing needs clear explanation or verification.
- Additional constraints lose information under 1D compression.
- Memory savings are less important than clarity and extensibility.

Compress only after proving **the dependencies needed by updates are preserved** in the chosen scan order.

## 6. Catching Missing States via "Two Histories, Same Key"

A practical audit technique constructs two different histories yielding **the same candidate state key**, then finds a choice legal under one history yet illegal under the other.

Example: "pick numbers summing to at most `W`, **without picking two adjacent elements**":
- At position `i`, remaining capacity `R`.
- History A just picked element `i−1`.
- History B skipped element `i−1`.
- Both can share `i` and `R` if earlier distinct elements had equal total weight.
- Yet at `i`, History A **cannot pick `i`**, whereas History B **can**.

With key `(i,R)` alone in a left-to-right decision formula, those two histories merge wrongly. Add `previousTaken`, or design an alternative recurrence jumping over adjacent elements.

### Missing "last" Is Not Always Wrong

A prefix DP formulation can use:

\[
best[i]=\max(best[i-1], best[i-2]+value_i)
\]

to pick **non-adjacent** elements maximizing total value, with proper values and base cases. This formula **stores no `previousTaken`**, because the branch taking `i` **jumps straight to `i−2`**, encoding non-adjacency directly in the dependency.

Thus the same constraint admits **multiple valid state representations**. The right question is not "is a `previousTaken` bit always required?", but "where does this specific recurrence encode the constraint?"

### State Sufficiency Checklist

For every transition, ask:
- Which **processed boundary** does the next choice depend on?
- Are there remaining resources such as capacity, time, steps, budget, or usage counts?
- Must we know the **previous element**, set of used elements, or an active toggle?
- Can two distinct histories map to the same key while having **different valid action sets**?
- Can two histories with the same key differ in remaining profit due to unrecorded past data?
- Does the transition cover all valid choices without generating any invalid ones?

If you cannot answer these, hold off on memory compression or implementation.

## 7. Cyclic Dependencies: Why Memoization Can Loop Forever

Consider a hypothetical DP:

~~~text
dp[0] = 1
dp[1] = dp[2] + 1
dp[2] = dp[1] + 1
~~~

Dependency graph:

~~~text
dp[1] ---> dp[2]
  ^            |
  |____________|
~~~

To know `dp[1]`, we need `dp[2]`; to know `dp[2]`, we need `dp[1]`. That is a **dependency cycle**. These two equations also have no finite solution (subtracting gives `0=2`); writing recursive code alone cannot solve them.

### Typical Broken Recursion Cycle

~~~text
solve(1):
    return solve(2) + 1

solve(2):
    return solve(1) + 1
~~~

If `memo[state]` is marked **only after finishing**, neither value gets marked. The calls bounce back and forth until stack overflow.

**Distinguish:** uncomputed, currently computing, and completed are **three distinct memoization states**. A simple `computed=true/false` flag cannot detect states currently active on the call stack. Hence the **3-color technique**:
- `WHITE/0`: unvisited.
- `GRAY/1`: currently on the active DFS path, unfinished.
- `BLACK/2`: finished and safe to read from memo.

If DFS encounters a **`GRAY`** vertex, the dependency graph has a **cycle on the current branch**.

### Self-Dependency Is Also a Cycle

`dp[i] = dp[i] + 1` with no iterative/equation meaning creates edge **`i→i`**, a length-1 cycle. Bugs arise from:
- Transitions that do not shrink the problem, such as a length-**0** step in unlimited counting looping forever.
- Writing index `dp[i]` instead of `dp[i-1]`.
- Calling `solve(state)` with **the exact same arguments** inside a recursive branch.

However, not every `dp[s] = dp[s] + ...` assignment in **iterative DP** is a nonsensical recursive cycle. It can be in-place syntax **updating a state across phases**, such as `can[s] |= can[s-v]`, which must be analyzed by **read/write timing**. Never diagnose a cycle merely because `dp` appears on both sides of an assignment.

## 8. DAGs, Topological Order, and "Progress Functions"

To evaluate **bottom-up DP** once per state, dependencies must be computed first.

Example:

~~~text
f[0] = 1
f[1] = f[0]
f[i] = f[i-1] + f[i-2], for i >= 2
~~~

`f[i]`'s dependencies point only to indices **smaller than `i`**, so `i=0,1,2,...` is a valid order. `i` acts as a **progress measure**: every dependency strictly decreases `i`.

Similarly:
- Prefix DP usually depends on row `i-1`, scanning `i` upward.
- Sum-counting DP with **positive steps** depends on smaller sums, scanning `s` upward.
- 2D `(i,j)` DP can use lexicographic order when every dependency edge leads to an earlier pair.
- DAG DP uses a **topological order** along prerequisite-to-dependent edges.

### A Simple Termination Proof

Define a **rank function** `rank(S)` mapping into nonnegative integers or a well-ordered set. If **every recursive dependency** from `S` to `T` satisfies `rank(T)<rank(S)`, no cycle can exist: traversing a cycle would require rank to decrease strictly and return to its start value, impossible.

Saying "each step decreases one quantity" is insufficient if another branch **keeps it equal** or **increases** another parameter. You must verify **every dependency branch** and the overall order. For 2D states, lexicographic order or a combined sum works only if proven to decrease along every edge.

### Reading Edge Orientation Correctly

In this document, `S → T` means **`S` needs `T`**. For bottom-up evaluation, `T` must finish **before** `S`. Some graph libraries orient edges as **`T → S`** for Kahn's indegree counting; that is merely a representation choice. Mixing up orientations can yield a seemingly valid topological order that evaluates states before their predecessors are ready.

## 9. Auditing a State Graph as a DAG

When the state space is finite and dependencies can be enumerated, audit:

1. **Completeness:** every dependency `T` of state `S` is defined or lies in a valid base domain.
2. **Reachability:** check which states are actually needed for the target answer. Unreachable states can be skipped, provided you prove they are unnecessary for the answer.
3. **Acyclicity:** 3-color DFS or Kahn's algorithm; any strongly connected component (SCC) of size ≥ 2 or a self-loop indicates a cycle.
4. **Evaluation order:** from a valid dependency order, every `T` finishes before `S`.
5. **Semantics:** every edge and combination matches subproblem definitions; a semantically wrong DAG still produces wrong answers.
6. **Overflow:** counting ways can exceed `long`, or `INF` can overflow on addition; never confuse arithmetic bugs with dependency errors.

**Scope note:** a DFS starting only at **the answer state** detects bugs solely in **the subgraph the answer depends on**. Cycles in unreferenced components may stay hidden. If auditing **the entire state table definition**, start DFS from every vertex; if validating only a specific query, the subgraph reachable from that query usually suffices.

### Distinguishing Undefined Dependencies from Cycles

- **Missing definition:** `f[2]` needs `f[8]` yet state `8` is outside the valid domain. This is a **domain / base-case** error.
- **Cycle:** state `1` is defined and needs `2`; state `2` is defined and needs `1`. No state name is missing, yet no single-pass evaluation order exists along those edges.
- **Unreachable value:** in optimization, a valid state may have no solution. Assign a logical marker like `-INF`, `INF`, or `false`, **never concluding the state is undefined**.
- **Value zero:** 0 ways or 0 optimal profit is a valid outcome; never use `0` as "uncomputed" if `0` is a possible answer.

These cases must be handled **differently** in memo design and error reporting.

## 10. Complete Java 17: Checking Dependencies, Cycles, and Phase Bugs

This standalone program has two parts:

**Part A — Dependency graph audit:** each state `u` lists its prerequisite states. To stay self-contained, `u`'s value is defined as:

~~~text
dp[u] = base[u] + SUM(dp[v]) over all v in dependencies[u].
~~~

That is an **illustrative DAG recurrence**, not a universal DP formula. When `dependencies[u]` is empty, `dp[u]=base[u]`. DFS uses `0/1/2` colors, catching **out-of-domain dependencies** and **cycle-forming back edges**, while memoizing results.

**Part B — 0/1 subset sum:** scans `s` **downward** so each input value is used at most once. A second method scans `s` **upward** to demonstrate the distinct unbounded problem; both are compared on `[3,4]` with target `6`.

~~~java
import java.util.Arrays;

public class DpStateAuditDemo {
    static class GraphDp {
        private final int[][] dependencies;
        private final long[] base;
        private final long[] memo;
        // 0=unvisited, 1=visiting, 2=done.
        private final byte[] color;

        GraphDp(int[][] dependencies, long[] base) {
            if (dependencies == null || base == null
                    || dependencies.length != base.length) {
                throw new IllegalArgumentException(
                        "Invalid state definitions");
            }
            this.dependencies = dependencies;
            this.base = base;
            this.memo = new long[base.length];
            this.color = new byte[base.length];
        }

        long value(int state) {
            if (state < 0 || state >= base.length) {
                throw new IllegalArgumentException(
                        "undefined state " + state);
            }
            if (color[state] == 1) {
                throw new IllegalStateException(
                        "cycle at state " + state);
            }
            if (color[state] == 2) {
                return memo[state];
            }
            if (dependencies[state] == null) {
                throw new IllegalArgumentException(
                        "undefined recurrence for " + state);
            }

            color[state] = 1;
            long result = base[state];
            for (int dep : dependencies[state]) {
                result = Math.addExact(result, value(dep));
            }
            memo[state] = result;
            color[state] = 2;
            return result;
        }
    }

    // Each element may be used at most once.
    static boolean subset01(int[] items, int target) {
        if (items == null || target < 0) {
            throw new IllegalArgumentException("Invalid input");
        }
        boolean[] can = new boolean[target + 1];
        can[0] = true;

        for (int value : items) {
            if (value <= 0) {
                throw new IllegalArgumentException(
                        "Item must be positive");
            }
            if (value > target) {
                continue;
            }
            for (int sum = target; sum >= value; sum--) {
                can[sum] = can[sum] || can[sum - value];
            }
        }
        return can[target];
    }

    // Each denomination may be used unlimited times.
    static boolean subsetUnbounded(int[] items, int target) {
        if (items == null || target < 0) {
            throw new IllegalArgumentException("Invalid input");
        }
        boolean[] can = new boolean[target + 1];
        can[0] = true;

        for (int value : items) {
            if (value <= 0) {
                throw new IllegalArgumentException(
                        "Item must be positive");
            }
            if (value > target) {
                continue;
            }
            for (int sum = value; sum <= target; sum++) {
                can[sum] = can[sum] || can[sum - value];
            }
        }
        return can[target];
    }

    // Brute-force oracle: for small n only.
    static boolean brute01(int[] items, int target) {
        int n = items.length;
        if (n > 20) {
            throw new IllegalArgumentException("Too many items");
        }
        for (int mask = 0; mask < (1 << n); mask++) {
            long sum = 0;
            for (int i = 0; i < n; i++) {
                if ((mask & (1 << i)) != 0) {
                    sum += items[i];
                }
            }
            if (sum == target) {
                return true;
            }
        }
        return false;
    }

    static int verifySmall01() {
        int checked = 0;

        // Generate all arrays of length 0..5 over values {1,2,3}.
        for (int n = 0; n <= 5; n++) {
            int patterns = 1;
            for (int i = 0; i < n; i++) {
                patterns *= 3;
            }

            for (int code = 0; code < patterns; code++) {
                int remaining = code;
                int[] items = new int[n];
                for (int i = 0; i < n; i++) {
                    items[i] = 1 + remaining % 3;
                    remaining /= 3;
                }

                for (int target = 0; target <= 12; target++) {
                    boolean actual = subset01(items, target);
                    boolean expected = brute01(items, target);
                    if (actual != expected) {
                        throw new AssertionError(
                            "items=" + Arrays.toString(items)
                            + " target=" + target);
                    }
                    checked++;
                }
            }
        }
        return checked;
    }

    public static void main(String[] args) {
        // dp[0]=1, dp[1]=dp[0],
        // dp[i]=dp[i-1]+dp[i-2] for i>=2.
        int[][] dagDependencies = {
            {}, {0}, {0, 1}, {1, 2}, {2, 3}, {3, 4}
        };
        long[] dagBase = {1, 0, 0, 0, 0, 0};
        System.out.println("dagState5="
                + new GraphDp(dagDependencies, dagBase).value(5));

        // State 1 needs state 3, but only 0 and 1 exist.
        try {
            new GraphDp(new int[][]{{}, {0, 3}},
                    new long[]{1, 0}).value(1);
        } catch (IllegalArgumentException e) {
            System.out.println("missing=" + e.getMessage());
        }

        // Two states mutually depend on each other.
        try {
            new GraphDp(new int[][]{{1}, {0}},
                    new long[]{0, 0}).value(0);
        } catch (IllegalStateException e) {
            System.out.println("cycle=" + e.getMessage());
        }

        int[] items = {3, 4};
        System.out.println("subset01(6)=" + subset01(items, 6));
        System.out.println("subsetUnbounded(6)="
                + subsetUnbounded(items, 6));
        System.out.println("subset01(7)=" + subset01(items, 7));
        System.out.println("subsetTests=" + verifySmall01());
    }
}
~~~

Save as **`DpStateAuditDemo.java`** and run with **JDK 17 or newer**:

~~~bash
javac DpStateAuditDemo.java
java DpStateAuditDemo
~~~

Exact result:

~~~text
dagState5=8
missing=undefined state 3
cycle=cycle at state 0
subset01(6)=false
subsetUnbounded(6)=true
subset01(7)=true
subsetTests=4732
~~~

### Output Explanation

**`dagState5=8`:** base and dependencies yield `dp[0..5]=[1,1,2,3,5,8]`. Every state reads only smaller-index dependencies, forming a DAG evaluable from base cases.

**`missing=undefined state 3`:** state 1 tries to read state 3, yet the domain contains only `{0,1}`. This is an **undefined reference**, not a cycle.

**`cycle=cycle at state 0`:** when DFS from `0` calls `1` and returns to `0`, `color[0]==1` (currently visiting), detecting a cycle. This differs from a valid DP numeric value of `0`.

**`subset01(6)=false`:** items `3` and `4` used at most once cannot sum to `6`. **`subsetUnbounded(6)=true`** because `3` can be used twice. The two outputs differ **because their specifications and state layers differ**, not because one function has a loop bug.

**`subset01(7)=true`:** picking `3` and `4` once sums to `7`.

**`subsetTests=4732`:** generates every array of length `n` from `0` to `5` over `{1,2,3}`. Total arrays equal `1+3+9+27+81+243=364`; each is tested across 13 targets `0..12`, totaling **`364 × 13 = 4,732`** comparisons. Each 0/1 DP output matches the subset-enumeration oracle.

### Boundaries of the Example

- `GraphDp` models only **additive dependency states**. Real DPs may use `min`, `max`, `OR`, partitioning, or complex transitions; the dependency-audit technique remains useful with matching rules.
- `dependencies` stores **edges `S→T`** meaning `S` needs `T`. DFS evaluates `T` before completing `S`. Never read a `GRAY` vertex as a computed value.
- If `GraphDp` throws due to a missing state or cycle, the instance still holds `GRAY` marks along the aborted DFS path; **do not reuse it as a verified state**. Fix the definition and construct a new graph.
- `Math.addExact` throws `ArithmeticException` on `long` overflow. For large way-counting DPs, use `BigInteger` or modular arithmetic **when permitted by the problem**; overflow is not a cycle.
- Both subset-sum functions assume **positive values** and nonnegative `target` small enough to allocate `target+1`. Supporting negative numbers or huge domains requires redesigning sum bounds, ordering, and storage.
- Passing `4,732` tests verifies only those small generated inputs; general correctness still requires the invariant and proof that descending updates never reuse an item.

## 11. What to Do When the Dependency Graph Has a Cycle

Finding a cycle does not always mean "no solution." Three distinct situations occur:

### Case A — Cycle Caused by a Wrong Formula

For example, `dp[i]` calls `dp[i]` without shrinking the problem, or a prefix DP accidentally references `i+1` instead of `i-1`. The fix is **correcting the state, base cases, or dependency indices** so calls move toward smaller subproblems.

Never slap on a recursion-depth cap returning `0` on overflow: that turns a non-termination bug into **silent wrong answers**.

### Case B — The Problem Truly Lives on a Cyclic Graph

For example, shortest paths on a cyclic graph. A vertex-based formula `dist[v]` can depend through cycle edges, so `dist[v]` cannot always be computed once per vertex by memoized DFS as on a DAG.

Use an algorithm suited to the weight conditions, such as:
- **BFS** for shortest paths on unweighted graphs.
- **Dijkstra** when edge weights are nonnegative.
- **Bellman–Ford** when negative edges exist and reachable negative cycles must be detected.
- **Floyd–Warshall** for all pairs, where phases permitting intermediate vertices establish a provable update order.

These algorithms handle cycles via **relaxation** or **structured phase order**, instead of requiring a DAG on the raw vertices.

### Case C — Breaking Cycles by Expanding the State

When counting **simple paths** (no repeated vertices) in a cyclic graph, a state with only the current vertex is **missing the visited-vertex set**. Defining `dp[vertex][visitedMask]` increases the visited count at each step; transitions never return to the same `visitedMask`, creating finite progress.

However, the state space can reach **`O(n2^n)`**, viable only for small vertex counts. Eliminating cycles by adding state dimensions trades for **state-space explosion**, so weigh both correctness and complexity.

Other problems use **fixed-point iteration** or solve strongly connected components (SCCs) specially. Those are no longer simple single-pass DAG DP; analyze **solution existence, convergence, and stopping criteria** rather than plain memoization.

## 12. Distinguishing "Redundant States" from "Unreachable States"

A state within `dp[i][s]`'s index range that cannot occur along any valid input path **is not automatically semantically redundant**.

- **Unreachable:** the key is valid by definition, yet no action sequence from the specific start state can reach it. With all-even item weights, odd sums are unreachable.
- **Redundant:** two distinct keys represent **equivalent subproblems** across all future outcomes, or a key dimension changes neither choices nor remaining values.
- **Unneeded for current query:** a state may be meaningful and reachable yet **not a dependency** of the answer state, so top-down skips computing it.
- **Missing state:** two histories that must remain separate are merged under one key, or a needed subproblem is left undefined.

Different optimization strategies:
- **Sparse memoization:** compute only queried states and needed dependencies.
- **State compression:** merge equivalent states with a proof.
- **Pruning:** discard dominated states, proving doing so cannot lose optimal solutions.
- **Rolling array:** reuse memory from obsolete phases via an order preserving dependencies.

These techniques often save memory, yet misusing them drops valid solutions. Measure **created states, reachable states, transitions, and peak memory**, not just dimension count on paper.

## 13. Common Implementation Bugs and Detection Signals

| Bug | Symptom | How to Check / Fix |
| --- | --- | --- |
| Missing `i` in single-use problems | Same item picked multiple times | Use `dp[i][s]` or 1D descending `s` scan |
| Missing `previousTaken` in forward non-adjacent picks | Two histories with same key have different choices | Add bit or switch DP formulation |
| Useless `lastChosen` dimension | `O(n²W)` instead of `O(nW)` | Prove future does not depend on `last` |
| 1D compression with wrong scan direction | 0/1 turns into unbounded | Separate old-layer vs. new-layer reads |
| Missing base case | DFS reaches undefined state | Enumerate base cases and dependency domain |
| Using `0` as uncomputed flag | Valid `0` answers get recomputed | Use separate `computed` or 3 colors |
| Using `-1` as uncomputed flag | Fails when `-1` is a valid answer | Separate flag from value |
| Cycle in recurrence | Infinite recursion / stack overflow | Detect `GRAY→GRAY`; fix formula or algorithm |
| Bottom-up not in topological order | Reads unready values | Prove order, use topo/DFS if needed |
| Confusing unreachable with uninitialized | Fabricates phantom solutions or drops valid ones | Use `INF`/`−INF`/`false` clearly |
| Overflow when counting ways | Negative or silently wrong counts | `Math.addExact`, `BigInteger`, or problem modulo |
| Treating single-root DFS as full table audit | Misses cycles disconnected from query | Audit from all unvisited vertices when checking full table |
| Testing only one sample | Misses edge cases and modeling bugs | Generate small cases, brute force, and counterexamples |

### Important Note on `INF`

For minimization, `INF` typically marks unreachable states. Writing `dp[next]=min(dp[next],dp[current]+cost)` when `dp[current]==INF` can overflow or produce phantom values. Verify `dp[current]` is reachable before adding, and use a sufficiently wide numeric type. Negative costs or cyclic paths require additional assumptions or algorithms.

Likewise, in counting, `0` means **zero ways**, which is still a fully computed value. Memoization must separate **computation status** from **problem value**.

## 14. Self-Audit Process Before Submitting a DP Solution

Use this process for most DP problems:

1. **Write the spec:** inputs, feasible solutions, objective or quantity to compute.
2. **Define a state in one complete sentence:** e.g., "`dp[i][s]` is whether sum `s` can be formed using the first `i` items."
3. **Check state sufficiency:** do two histories with the same key share all valid future choices? Is any secondary rule unencoded?
4. **Check redundant states:** does any field leave future choices and remaining optimal value unchanged? Can it be removed or compressed with proof?
5. **List domain and base cases:** valid ranges, empty/unreachable handling, any out-of-bounds references?
6. **Write and explain each transition:** each branch maps to a valid action; do branches cover all possibilities?
7. **Draw dependency directions:** if `S` needs `T`, draw `S→T`. Find a decreasing measure or topological order; check for cycles.
8. **Choose top-down or bottom-up:** top-down needs memo and `GRAY` detection if cycles are possible; bottom-up needs valid dependency order.
9. **When compressing arrays, prove write order:** do reads pull from the previous layer or current layer? Does anything get overwritten before being read?
10. **Test against brute force for small `n`:** test 0 items, 1 item, duplicates, unreachable targets, extreme values, and usage-limited actions.
11. **Analyze complexity:** state keys × transitions per key; RAM for tables, stack, and auxiliary structures.
12. **State solution limits:** preconditions, numeric types, true cyclic cases, and alternative algorithms.

**Key emphasis:** do not just ask "does the formula run?" Ask "does the formula solve **the right subproblem**?", "could an unready state ever be read?", and "which histories were merged without proof?"

## 15. Practice Exercises and Guided Answers

**Exercise 1 — Identifying redundant dimensions.** In 0/1 knapsack with no ordering constraints on chosen items, a student writes `dp[i][capacity][lastChosen]`. Which field should be considered for removal first?

*Answer:* `lastChosen`, because once `i` and `capacity` are known, remaining candidate items and remaining capacity are already determined. Still verify no extra constraint depends on `lastChosen` before merging.

**Exercise 2 — Which dimension is missing?** In 0/1 subset sum (each item at most once), someone writes `can(s)=can(s-3)||can(s-4)`. On `[3,4]` and `target=6`, why is this wrong?

*Answer:* It allows reusing item `3` twice, returning `true` for `6`. Track examined items with `i` or preserve update phases in compressed DP.

**Exercise 3 — Update direction.** With one item of value `3` and `target=6`, should `can[s]` scan `3` to `6` or `6` down to `3` for 0/1?

*Answer:* `6` down to `3`, so `can[s-3]` holds the result before processing the current item. Scanning upward lets item `3` reuse itself.

**Exercise 4 — Cycles.** Consider `f[0]=1`, `f[1]=f[2]+1`, `f[2]=f[1]+1`. Draw dependency edges and explain why ordinary memoization fails to finish.

*Answer:* `1→2` and `2→1` form a cycle. DFS hits a `GRAY` vertex; no single-pass dependency order exists. Fix the model or choose a different solver.

**Exercise 5 — Missing vs. unreachable.** Table `dp[0..4]` is completely defined, yet one state holds `INF` because it cannot be reached. Is it a "missing" state?

*Answer:* No. It is a **valid yet unreachable state**. A missing definition occurs when a formula references a state without a valid definition, or omits needed info from the key.

**Exercise 6 — Single-query DFS.** A graph has a cycle between vertices `7` and `8`, yet `dp[0]` does not depend on them. Must DFS from `0` detect that cycle?

*Answer:* No. DFS from `0` explores only `0`'s dependency subgraph. To audit **all states**, run checks from every unvisited vertex.

**Exercise 7 — When is `visitedMask` needed?** Why can counting simple paths on a cyclic graph usually not use `dp[vertex]` alone?

*Answer:* Walks arriving at the same `vertex` with different sets of visited vertices have different allowed next steps. Something like `visitedMask` is needed to forbid revisiting vertices, or another model; states can grow exponentially.

**Exercise 8 — Testing DP.** Why cannot "all 4,732 test cases passed" serve as a general correctness proof?

*Answer:* It tests only arrays of length `0..5` over `{1,2,3}` with targets `0..12`. Larger inputs, other values, or changed conditions could fail. General correctness requires proving transitions and update order from the state definition.

## Key Takeaways

- **Sufficient state:** all histories merged under one key must agree on valid choices and the future subproblem.
- **No redundant state:** store only info actually affecting subproblems; remove a dimension only with proof, never merely to save memory.
- **Missing states cause semantic bugs** even when the dependency graph is acyclic, such as using `sum` alone for single-use subset sum.
- **DAGs and dependency order:** DP solving each state once requires valid base cases and an order solving dependencies first. Use 3-color DFS or topological sort to detect cycles.
- **Compressed DP relies on phases:** update **descending sum** for 0/1 subset sum, **ascending sum** for unbounded positive-value variants.
- **Cycles do not always mean no solution:** when a problem genuinely contains cycles, you may need revised states, added phases, graph algorithms, or fixed-point solvers—never arbitrarily return `0` on a cycle.
- **DP Content QA** must examine the model, base cases, transitions, evaluation order, overflow, and counterexamples; brute-force testing on small data supports verification, never replaces proofs.
