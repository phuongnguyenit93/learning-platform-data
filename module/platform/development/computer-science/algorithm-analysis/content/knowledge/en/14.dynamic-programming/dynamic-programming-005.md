# Memoization and ensuring each state is usefully computed once

In a recursive algorithm, multiple calls may request solving the same subproblem. If every call recomputes it from scratch, the program repeats work even though the previous result already exists. **Memoization** solves this problem by storing results keyed by the problem state; when a state appears again, the algorithm looks up and reuses the stored result.

The statement “each state is computed only once” must be understood accurately. Given a properly defined state key, a cache from which results are not evicted, and sequential execution over an acyclic dependency graph, each state is expanded to compute its result at most once. The function can still be called multiple times for the same state, but subsequent calls are cache hits that return the stored result. States unreachable from the initial call do not even need to be computed.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also examining lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement. This lesson belongs to the **Dynamic Programming** chapter and focuses on identifying overlapping states, designing memoization keys, proving results are usefully computed once, and evaluating the number of states that actually need to be processed.

After this lesson, you can:

- Explain what a state is and why multiple calls can represent the same subproblem.
- Design a state key containing enough information to uniquely determine the result.
- Write a memoized recursive algorithm using cache miss and cache hit operations.
- Prove that each state is expanded at most once under appropriate conditions.
- Distinguish the number of states, function entries, cache hits, dependency edges, and operations.
- Analyze running time in terms of the number of states and dependency relations.
- Distinguish top-down memoization from bottom-up tabulation.
- Recognize when cycles, cache eviction, changing data, or parallel execution break the once-computed guarantee.
- Evaluate cases with a large number of states and the cost of storing results.

## 1. States and overlapping subproblems

A dynamic programming algorithm typically solves a large problem by solving subproblems. A **state** is a representation containing the complete information needed to specify a subproblem and its result.

For example, in a grid paths problem, the state can be the cell coordinates \((r,c)\). If the grid is fixed, the number of paths to that cell depends only on the cell position and the obstacle configuration of the grid. Every time the algorithm needs the number of paths to the same cell, it is requesting the same subproblem.

In the knapsack problem, the state usually needs both the item index and the remaining capacity, such as \((i,w)\). Using \(w\) alone is insufficient because two calls with the same capacity may have different sets of items remaining to choose from.

A good state must satisfy two requirements:

1. **Sufficient information:** every factor affecting the subproblem's result must be represented in the state or fixed in the computation context.
2. **Consistent identification:** two calls representing the same subproblem must produce the same key; subproblems with different results must not be merged by mistake.

If a state lacks information, the cache may return the result of a different problem. If a state contains too much unnecessary information, the same subproblem may be stored under multiple different keys and lose reuse opportunities.

### 1.1. Different calls, same state

Consider the recurrence:

\[
F(n)=F(n-1)+F(n-2)
\]

The call to compute \(F(6)\) requests \(F(5)\) and \(F(4)\). The call to compute \(F(5)\) in turn requests \(F(4)\) and \(F(3)\). Thus, \(F(4)\) appears across multiple branches.

Without memoization, the program computes \(F(4)\) multiple times. With a cache, the first time \(F(4)\) is computed, its result is stored; subsequent times look up that result.

Here, the state key only needs to be the integer n because the Fibonacci value is completely determined by n under a fixed definition. For another problem, the key might be a multi-parameter tuple, a bitmask, or a canonicalized structure.

### 1.2. State dependency graph

We can view each state as a vertex in a graph. If computing state s requires the result of state t, we create a dependency edge from s to t.

For example, with Fibonacci:

- Vertex n has edges to n-1 and n-2.
- Vertices 0 and 1 are base states.
- From n, every dependency path decreases the index.

This graph has no cycles because the index strictly decreases. It is a directed acyclic graph (*DAG*). This property allows dependent states to be computed first and their results used to complete the current state.

Memoization is an on-demand approach: it only expands states reachable from the initial state. Bottom-up tabulation is an ordered approach: it computes states in an order consistent with the dependency relations.

## 2. How does memoization work?

A memoized function typically executes the following steps:

1. Build a key from the input state.
2. Check whether the cache already holds a result for that key.
3. If so, immediately return the stored result.
4. If not, solve the subproblem by computing its dependent states.
5. Combine the subproblem results.
6. Store the complete result in the cache.
7. Return the result to the caller.

Two important situations are:

- **Cache hit:** the key already exists, so the state does not need to be expanded again.
- **Cache miss:** the key does not exist yet, so the state must be computed and its result stored.

A state is usefully computed only once when, after the first cache miss, its result is stored and remains in the cache for subsequent requests.

### 2.1. General pseudocode

    function solve(state):
        key = make_key(state)

        if cache.contains(key):
            return cache[key]

        value = compute_from_dependencies(state)
        cache[key] = value
        return value

The function **compute_from_dependencies** can call **solve** recursively for smaller states. When a dependent state is requested for the first time, it also goes through the procedure above and stores its own result.

For the pseudocode to be correct, **make_key** must produce stable keys and **cache** must persist for the entire duration that results need to be reused.

### 2.2. Do not use a valid result as an uncomputed sentinel

A common mistake is checking:

    if cache[key] != 0:
        return cache[key]

This approach is wrong if a state's valid result can equal 0. Similarly, false, an empty string, an empty list, or null can be valid results in some problems.

We must distinguish an uncomputed state from every valid result. We can use:

- A dedicated sentinel value such as **UNSEEN**.
- A parallel boolean **computed** table alongside the result table.
- An optional data type that distinguishes an absent value from a result value.
- A **contains(key)** or **has(key)** method on the cache structure.

For example:

    if memo[key] is not UNSEEN:
        return memo[key]

    memo[key] = compute(key)
    return memo[key]

The **UNSEEN** sentinel must differ from any value the problem can return.

## 3. Conditions for a state to be computed only once

Memoization does not automatically guarantee correctness or the number of computations. This guarantee relies on several conditions.

### 3.1. The state key must be complete

Every piece of information affecting the result must be in the key or fixed in the computation environment.

For example, in the knapsack problem, let:

\[
DP(i,w)=\text{maximum value using items from } i \text{ onward with capacity } w
\]

If we only cache by w, two calls with the same capacity but different i could be merged erroneously. The proper key must include both i and w.

If the problem depends on a data version, user, computation mode, or configuration parameter, those factors also need to be included in the key or given separate caches per context.

### 3.2. Results must be stable within the cache scope

For the same state, the computation must return the same result throughout the period the cache is used. This usually holds for a *pure function* whose inputs are deterministic and which does not depend on changing external state.

If the function reads a clock, random numbers, a changing file, global variables, or mutable data, the same key can yield different results at different times. The old cache is then no longer valid.

This can be addressed by:

- Including the affecting parameters in the key.
- Using a fresh cache for each dataset or data version.
- Clearing the cache when data changes.
- Separating pure computation from parts with side effects.

### 3.3. Results need to be retained

If the cache deletes a result before that state is requested again, the state may have to be recomputed. Therefore, the “computed once” guarantee requires the cache to retain results long enough, without being evicted or replaced during the analysis period.

Capacity-bounded caches with eviction policies like LRU can save memory, but do not guarantee each state is computed only once over an entire run. A state that is evicted and later requested again will cause a new cache miss.

### 3.4. The dependency graph must have a valid evaluation order

For standard recursive memoization, calls must progress toward base states along a strictly decreasing measure, or the dependency graph must be acyclic.

For example, Fibonacci uses the index n as a decreasing measure: every edge goes from n to n-1 or n-2. Eventually, every branch reaches 0 or 1.

If a state depends directly or indirectly on itself without a cycle-handling mechanism, recursive calls may loop infinitely before any result can be cached.

### 3.5. Computations must not run concurrently in duplicate

In a sequential program, the first call can finish and store the result before a subsequent call requests the same state.

In a parallel program, two tasks may both check a key, both observe a cache miss, and compute that state simultaneously. To guarantee one computation per key, synchronization mechanisms are required, such as per-key locking, a shared future/promise, or a **compute-if-absent** operation with semantics ensuring only one task performs the computation.

This condition is especially important when applying memoization in parallel algorithms or services handling concurrent requests.

## 4. Main example: counting paths on a grid with obstacles

Given a grid with R rows and C columns. We start at cell \((0,0)\) and need to reach cell \((R-1,C-1)\). At each step, we may only move down or right. Some cells have obstacles and cannot be traversed.

We need to count the number of valid paths. Let:

\[
W(r,c)=\text{number of paths from }(0,0)\text{ to }(r,c)
\]

If a cell is outside the grid or has an obstacle, the number of paths is 0. If the cell is the starting point and is not blocked, there is exactly one empty path to itself. For any remaining cell, the path must ultimately arrive from the cell above or the cell to the left:

\[
W(r,c)=W(r-1,c)+W(r,c-1)
\]

This is a state with two dependencies. Many call paths can request the same cell, so memoization can avoid recomputation.

### 4.1. Memoized recursive pseudocode

Suppose **blocked[r][c]** indicates whether a cell has an obstacle. The array **memo** is initialized with **UNSEEN** in every cell.

    function ways(r, c):
        if r < 0 or c < 0:
            return 0

        if memo[r][c] is not UNSEEN:
            return memo[r][c]

        if blocked[r][c]:
            memo[r][c] = 0
            return 0

        if r == 0 and c == 0:
            memo[r][c] = 1
            return 1

        memo[r][c] = ways(r - 1, c) + ways(r, c - 1)
        return memo[r][c]

The root call is:

    answer = ways(R - 1, C - 1)

Out-of-bounds conditions return 0. In-grid states are looked up before computing; both blocked cells and the starting cell are stored in memo so they do not have to be processed again.

### 4.2. Tracing a small grid

Consider a 3-row, 3-column grid; the hash symbol denotes a blocked cell:

    S  .  .
    .  #  .
    .  .  T

Where S is the start and T is the destination. The table of path counts to each cell is:

|  | c = 0 | c = 1 | c = 2 |
|---|---:|---:|---:|
| r = 0 | 1 | 1 | 1 |
| r = 1 | 1 | 0 | 1 |
| r = 2 | 1 | 1 | 2 |

From the start, there is only one way to reach each cell in the first row and first column. The middle cell is blocked so its value is 0. The destination cell receives one path from above and one from the left, totaling 2 paths.

### 4.3. Why do cache hits occur?

When computing **ways(2,2)**, the algorithm needs **ways(1,2)** and **ways(2,1)**. These two branches can both need **ways(1,1)** or other shared states depending on the expansion order.

The first time a state such as **ways(1,1)** is requested, the function determines the cell is blocked, stores 0, and returns. When another branch requests the same coordinates, the function finds the value 0 in memo and returns immediately.

Notably, the result 0 must still be treated as a computed result. If 0 were used as the uncomputed sentinel, the algorithm would repeatedly recompute blocked cells and lose the desired guarantee.

### 4.4. Proving each cell is computed at most once

We use two arguments:

1. The state key is the pair \((r,c)\). For a fixed grid, the coordinate pair uniquely identifies the cell and the number of paths to that cell.
2. Before expanding a state, the function checks memo. After finishing the computation, it stores the result in memo. Subsequent requests find the key already present and do not re-expand the state.

Each state in the grid has at most two dependencies. Therefore, the number of state expansions does not exceed the number of cells \(RC\), while the number of calls to look up dependencies is proportional to the number of traversed edges.

## 5. Counting states, calls, and transitions

To analyze accurately, we must separate three quantities:

- **Number of computed states:** number of cache misses leading to expansion and storing a result.
- **Number of function calls:** includes both calls resulting in cache misses and calls resulting in cache hits.
- **Number of transitions:** number of dependency relations examined when a state is expanded.

Let S be the number of distinct states reachable from the initial call, E be the number of dependency edges traversed, and D be the maximum recursion depth.

If each state is expanded once and each edge is traversed once when expanding its source vertex, then:

\[
\text{Number of expansions}=O(S)
\]

and:

\[
\text{Number of transitions}=O(E)
\]

The number of function entries can be larger than S because multiple edges can point to the same state. However, when each edge triggers only one dependency call, the total number of calls is typically bounded by:

\[
O(S+E)
\]

including the root call and calls resulting in cache hits. A cache hit still incurs lookup cost, though it does not recompute the entire subproblem.

### 5.1. General running-time formula

Suppose each cache lookup has expected cost O(1), and \(g(s)\) is the local work aside from solving the dependent states of state s. When each state is expanded once:

\[
T=O\left(
S+E+\sum_{s\in V_{\text{reach}}}g(s)
\right)
\]

Where \(V_{\text{reach}}\) is the set of states reachable from the root state. If cache operations do not have constant cost, the lookup portion must be replaced by the actual cost of the data structure.

For the grid table:

- \(S\leq RC\).
- Each state has at most two dependency edges.
- \(E=O(RC)\).
- Local work per state is constant in the unit-cost addition model.

Therefore:

\[
T(R,C)=O(RC)
\]

Cache memory requires at most \(O(RC)\) entries. Recursion depth can reach \(O(R+C)\), because each call decreases r or c until reaching a boundary.

### 5.2. Number of computations does not mean number of accesses

Even when each state is expanded exactly once, a state can be requested from multiple parent states. Each request triggers a cache lookup.

Hence, the phrase “each state is computed only once” does not mean “each state is accessed only once” or “the function is called only once per state.” The accurate statement is: each state key has at most one cache miss that expands into a full computation during a run without cache loss.

## 6. Designing state keys

The quality of memoization depends heavily on how keys are defined.

### 6.1. Include sufficient parameters in the key

Consider the 0/1 knapsack problem with n items. Let \(V(i,w)\) be the maximum value achievable when considering only items from i onward and remaining capacity is w.

The state needs both i and w:

\[
(i,w)
\]

If only w is used, two subproblems with the same capacity but starting from different items can yield different results. The key needs both i and w.

### 6.2. Do not include irrelevant parameters in the key

If a parameter does not affect the result of the subproblem, including it in the key can create multiple copies of the same subproblem.

For example, if the result depends only on coordinates \((r,c)\) on a fixed grid, there is no need to put the path taken to reach that cell into the key. Two different paths reaching the same cell can share the result for subsequent path counts, because the future portion depends only on the current position and the grid configuration.

This is the principle of state minimization: retain enough information to identify the subproblem, while avoiding unnecessary history.

### 6.3. Key canonicalization

States can be represented in multiple ways while carrying the same meaning. Without canonicalization, the cache may store duplicate copies.

For example, a set of elements may be inserted in different orders. If order does not affect the problem, the key should represent the set in a canonical order or via a bitmask.

Canonicalization must preserve semantics. One must not sort or drop information if order or multiplicity affects the result.

### 6.4. Cost of building and comparing keys

Keys are not always simple integers. They can be strings, tuples, lists, or large structures.

If building a key takes O(k) and comparing keys also takes O(k), cache cost may no longer be constant. Analysis must account for:

- Key construction cost.
- Hashing or comparison cost.
- Key storage cost.
- Result storage cost.

A hash structure usually has expected O(1) lookup time when the hash function distributes well; worst-case time can be larger. A balanced search tree typically gives O(log S) time per operation.

## 7. Memoization and bottom-up tabulation

Two techniques commonly used in dynamic programming are memoization and tabulation.

**Memoization** starts from the call to be solved and recurses to dependent states. Results are saved upon completion. It is a *top-down* approach.

**Tabulation** determines an evaluation order for states so that all dependent states already have results before the current state is processed. It is a *bottom-up* approach.

### 7.1. Comparison table

| Criterion | Memoization | Tabulation |
|---|---|---|
| Starting point | From the root state to be answered | From the base states |
| Evaluation order | On demand via calls | According to a designed order |
| Unneeded states | Typically not computed | May still be computed if iterating the whole table |
| Reuse mechanism | Keyed cache | Result table |
| Recursion stack | May be required | Usually not required |
| Dependency ordering | Enforced via calls | Must be explicitly ordered |
| Stack overflow risk | Yes if depth is large | No from recursion |

Both can guarantee each state in the domain is computed once if designed and ordered properly.

### 7.2. Iterative version for the grid problem

For the same path-counting problem, we can fill the table row by row from top to bottom and column by column from left to right:

    for r = 0 to R - 1:
        for c = 0 to C - 1:
            if blocked[r][c]:
                dp[r][c] = 0
            else if r == 0 and c == 0:
                dp[r][c] = 1
            else:
                from_top = dp[r - 1][c] if r > 0 else 0
                from_left = dp[r][c - 1] if c > 0 else 0
                dp[r][c] = from_top + from_left

When computing cell \((r,c)\), the cell above and the cell to the left have already been processed. Thus, the traversal order obeys the dependency graph.

This tabulation fills the entire table, including cells that might not be needed from the target state. Top-down memoization expands only states actually requested. If nearly all cells are needed, both approaches have the same \(O(RC)\) time order. If only a small fraction of states are reachable, memoization can avoid computing the rest.

### 7.3. Memory compression when only a few layers are needed

A dynamic programming table does not always need to retain all old states. If the current state depends only on the previous row and the left cell in the current row, two rows or a single row updated in place can be used.

For the grid problem, a one-dimensional array **dp[c]** can hold the path counts of the row currently being processed. Before updating c, **dp[c]** is the value from above; **dp[c-1]** is the already updated left value in the current row.

Then:

- Time remains \(O(RC)\).
- Auxiliary memory can be reduced from \(O(RC)\) to \(O(C)\) integers.

Memory compression does not change the mathematical number of states; it only changes how necessary results are stored.

## 8. When does memoization fail to resolve cycles?

Standard recursive memoization stores the result after finishing the state computation. If a state depends back on itself before its result is stored, the program can loop infinitely.

For example:

    function solve(x):
        if cache contains x:
            return cache[x]
        return solve(x)

There is no base case and no result is saved before calling x again. Every entry into the function sees a cache miss.

### 8.1. Marking states in progress

Three statuses can be used for each key:

- **UNSEEN:** computation has not started.
- **IN_PROGRESS:** currently being computed, no complete result yet.
- **DONE:** result is already available.

Pseudocode:

    function solve(state):
        if status[state] == DONE:
            return memo[state]

        if status[state] == IN_PROGRESS:
            report_cycle_or_handle_cycle(state)

        status[state] = IN_PROGRESS
        value = compute_from_dependencies(state)
        memo[state] = value
        status[state] = DONE
        return value

If **IN_PROGRESS** is encountered, we have detected a cycle on the current dependency path. Detecting a cycle does not by itself solve the problem; the algorithm needs an appropriate handling strategy matching the problem's semantics.

### 8.2. Not every problem with cycles is unsolvable

Some problems on graphs with cycles are still solvable, though they require suitable methods:

- Shortest paths with non-negative edges can use Dijkstra's algorithm.
- General shortest paths may require Bellman–Ford and negative-cycle handling.
- Some systems of state equations require iterative fixed-point algorithms.
- Graph problems may require SCCs or processing order by strongly connected components.

Simple recursive memoization cannot be applied as if the graph were a DAG when states can return to themselves. One must prove a strictly decreasing measure or use a cycle-handling algorithm.

## 9. The number of states can be large even when each state is computed once

Memoization eliminates duplicate computation, but does not guarantee the number of states is small.

If a problem has \(2^n\) distinct states and all are reachable, computing each state once still requires time at least proportional to the number of states:

\[
T(n)=\Omega(2^n)
\]

For instance, dynamic programming using bitmasks over all subsets can have \(2^n\) states. Memoization avoids recomputing the same subset, yet the number of distinct subsets still grows exponentially.

Therefore, two separate questions must be analyzed:

1. How many distinct states exist?
2. How many times would each state be recomputed without memoization?

Memoization addresses the second question. To improve the first question, one may need to find ways to reduce states, eliminate unreachable states, use bounds to prune branches, or change the algorithm.

### 9.1. Reachable states and full-domain states

Let \(S_{\text{all}}\) be the total number of representable states by definition, and \(S_{\text{reach}}\) be the number of states actually reachable from the initial call.

Top-down memoization typically computes only:

\[
S_{\text{reach}}\leq S_{\text{all}}
\]

Tabulation may compute all of \(S_{\text{all}}\) if it iterates over the entire table.

When only a small fraction of the state domain is reachable, this difference can be substantial. However, if the root state leads to almost the entire domain, the state-count advantage disappears.

### 9.2. State optimization

Several ways to reduce the number of states:

- Remove parameters that do not affect the result.
- Canonicalize equivalent states.
- Generate only valid states.
- Use dominance relations to prune states that cannot outperform another state.
- Restrict the domain using problem bounds.
- Use specialized data structures to merge equivalent states.

Every merging operation must have a proof that the merged states truly share the same result or satisfy a relation strong enough to preserve the optimal answer.

## 10. Complexity analysis by state

Suppose:

- S is the number of distinct states computed.
- E is the total number of dependency edges traversed.
- \(g(s)\) is the local work at state s.
- \(h\) is the cost of a single cache lookup or write.

If each state is expanded once, the time can be described by:

\[
T=O\left(
\sum_{s}g(s)+E\cdot h
\right)
\]

If the cache uses a hash table with expected O(1) cost, we have:

\[
T=O\left(\sum_s g(s)+E\right)
\]

If each state has at most k dependencies and k is constant, then \(E=O(S)\). When local work is also constant:

\[
T=O(S)
\]

This is why many dynamic programming problems are described as having running time linear in the number of states.

### 10.1. If the number of dependencies is not fixed

At a state, the algorithm may have to consider many choices. For example, the coin change problem with m denominations and target amount A may have roughly \(A+1\) states by remaining amount, yet each state tries up to m coin types.

Then:

\[
S=O(A),\qquad E=O(Am)
\]

and the time is typically:

\[
T=O(Am)
\]

in the unit-cost operation model.

One must not merely count the number of states and ignore the number of choices examined at each state.

### 10.2. Cache cost is not always constant

If the key is a tuple of length k and each comparison takes O(k), lookup cost may depend on k. If a hash table suffers many collisions, worst-case time can also exceed expected time.

When tight bounds or worst-case guarantees are needed, the data structure used for the cache and assumptions about its operations must be stated explicitly.

## 11. Memory analysis

Memoization stores results of computed states. If there are S states and each result occupies a fixed memory cell, the cache table requires:

\[
M_{\text{cache}}=O(S)
\]

If each state has result size \(b_s\) bytes or bits, total result memory must be calculated as:

\[
M_{\text{values}}=\sum_s b_s
\]

Besides the cache, top-down recursion also uses a call stack. If the maximum depth is D and each frame has constant size:

\[
M_{\text{stack}}=O(D)
\]

Total auxiliary memory can be written:

\[
M=O(S+D)
\]

in a model where each state and each frame is one unit. If results or keys have variable size, their representation sizes must be added.

### 11.1. The cache can be larger than the stack

In the grid problem, the number of stored states can be \(O(RC)\), while recursion depth is \(O(R+C)\). The memo table typically accounts for most of the memory.

In another problem, the number of states might be small while the dependency chain is deep, making the stack significant.

Therefore, memoization should not be viewed as a way to reduce memory in all cases. It usually trades repeated computation time for result storage memory.

### 11.2. Store all states or keep only needed states?

If a state has finished being used and cannot be requested again in the processing order, its result can be released. A tabulation algorithm can retain only a few previous state layers.

However, if using top-down memoization and wanting to ensure a state is not recomputed when it appears in another branch, its result must be kept until no calls still need it. Evicting cache entries too early can cause states to be recomputed.

## 12. Correctness of memoization

A correct cache must preserve the results that the unmemoized algorithm would return.

This can be proved by induction along the dependency order if the state graph is a DAG.

Assume that for every dependent state t of s, the cached or computed value is correct. The algorithm combines the dependent values according to the problem's exact state-transition formula. Then the result of s is also correct.

For base states, results are assigned directly from the problem definition. Therefore, by induction in topological order, every computed state has the correct result.

### 12.1. Cache invariant

A useful invariant is:

> For every key in the **DONE** status, the value stored in the cache is the exact result of the subproblem represented by that key.

We maintain this invariant in three steps:

1. Only return a cache hit when the key already has a complete result.
2. Only mark **DONE** after finishing computation and properly combining all dependencies.
3. Do not reuse the cache if data or context parameters alter the meaning of the key.

If a computation fails partway through, a partial result must not be left behind as if it were a complete result.

### 12.2. Error when storing before computation finishes

If a default value is saved in the cache before computing dependencies, a recursive call returning to the same state may receive an incomplete value. This is only valid when the algorithm is specifically designed to allow provisional values.

In standard DAG algorithms, clearly distinguish **IN_PROGRESS** from **DONE**. The in-progress marker is for detecting cycles; it is not a valid result to return.

## 13. Cache, changing data, and result lifetime

Memoization is only valid if results remain valid throughout their period of use.

### 13.1. Immutable input data

If a problem is computed on a fixed grid or array, caching by coordinates or indices can be used safely within one run.

If a cell on the grid changes from empty to an obstacle, the results of dependent cells may change. The stale cache must be cleared or updated according to dependency relations.

### 13.2. Caching by data version

For services computing over updatable data, the data version can be included in the key:

\[
key=(state,\ version)
\]

When data changes, the version increments. Results from old versions are not confused with new results.

This separates results by context, though the cache may still need a reclamation policy to prevent unbounded memory growth.

### 13.3. Caching errors or exceptions

If a computation can fail, one must decide whether errors are cached.

- Transient errors from resources or I/O may need retrying.
- Deterministic errors from invalid inputs may be cached if semantics permit.
- Incomplete results must not be marked as finished.

This decision is part of the cache contract and should not be left to implementation accident.

## 14. Memoization in parallel environments

In sequential execution, the order of checking the cache and writing the result creates a single complete computation per state. In a parallel environment, race conditions must be considered.

Suppose two workers request state s at the same time:

1. Worker A checks the cache and sees it is missing.
2. Worker B also checks the cache before A writes the result and sees it is missing.
3. Both compute s.
4. Both write the result.

The final values may match if the computation is pure, yet work has been duplicated. Thus, a plain cache does not guarantee “each state is computed only once” under concurrent access.

### 14.1. Per-key single-computation mechanism

One approach is storing a promise or future per key as soon as the first worker begins computing. Other workers seeing the key is in progress wait for the same result.

Conceptual pseudocode:

    function get_or_compute(key):
        entry = cache.get_or_create_atomic(key)

        if entry.is_completed:
            return entry.value

        if entry.has_owner:
            return wait_for(entry.promise)

        claim_ownership(entry)
        value = compute(key)
        complete(entry.promise, value)
        return value

Implementation details must ensure only one worker claims computation ownership, other workers wait, and errors are propagated to all waiting parties.

### 14.2. Synchronization has overhead

Locks, promises, and synchronization incur time and memory overhead. If a state is very small, synchronization overhead may exceed the benefit of avoiding duplicate computation.

Therefore, in parallel algorithms, the goal may be balancing:

- Number of duplicate computations.
- Synchronization cost.
- Work divisibility.
- Contention on popular keys.
- Memory for results and waiting objects.

One should not assume that adding a cache to a parallel program automatically reduces total running time.

## 15. Empirical measurement and verifying guarantees

Theoretical analysis provides state counts, edge counts, and operation counts under a model. Empirical measurement helps verify whether an implementation truly utilizes the cache.

A useful measurement approach is counting separately:

- Total number of function entries.
- Number of cache hits.
- Number of cache misses.
- Number of expanded states.
- Number of state transitions.
- Number of bytes or entries currently held by the cache.
- Computation time and lookup time.

For the grid problem, if each cell state in the grid is expanded at most once, the cache miss counter does not exceed \(RC\). The call count can be larger because multiple dependencies request the same state, yet the total number of calls remains bounded by the number of edges examined.

### 15.1. Be careful with measurement results

Running time can be affected by:

- Input size.
- Warm or cold cache.
- Memory allocation.
- Garbage collection.
- Thread contention.
- Compiler optimizations.
- I/O cost if states or results are stored outside memory.

For fair comparison, use the same inputs, configuration, and measurement conventions, and repeat measurements. State counters help explain why time changes, rather than only observing a single timing number.

### 15.2. Out-of-RAM caches

If the number of states exceeds what can fit in RAM, results can be stored in a database or files. In that case, I/O cost can dominate running time.

A model that only counts additions and in-memory lookups will be insufficient. One must count read/write operations, record sizes, index organization, and random access costs.

Memoization still makes logical sense, but time guarantees must consider actual storage costs.

## 16. Common mistakes

**Confusing one computation with one function call.** A cache hit is still a function entry and a lookup; it simply does not re-expand the state.

**Using keys missing parameters.** Two different subproblems are merged into the same result, causing wrong answers.

**Using valid results as uncomputed sentinels.** States with result 0 or false are repeatedly recomputed.

**Forgetting to cache base states.** If a base state is requested many times without being cached, base processing count can increase. This may still lie within O(E), but violates the statement that every state is processed once.

**Saving a result before completion.** Another state may read an incomplete value.

**Failing to detect cycles.** Calls can return to an in-progress state and loop infinitely.

**Assuming memoization always makes an algorithm polynomial.** If there are \(2^n\) distinct states, computing each state once can still take exponential time.

**Ignoring cache overhead.** Building keys, hashing, comparing, allocating, and storing results all have costs.

**Reusing a cache after data changes.** Old results may no longer be valid for new inputs.

**Assuming parallel accesses automatically compute only once.** Two workers can both get cache misses without per-key synchronization.

**Equating cache memory with total memory.** Stack, keys, large results, and auxiliary structures must be added.

## 17. Procedure for designing and proving memoization

When applying memoization, the following procedure can be used:

1. **Define the subproblem.** Clearly state the output to compute for a state.
2. **Choose the state.** List all parameters that affect the result.
3. **Define the key.** Ensure equivalent states have the same key and distinct states are not mistakenly merged.
4. **Write base cases.** Specify return values and decide whether to store them in the cache.
5. **Write dependency relations.** List the states needed to compute the current state.
6. **Prove termination.** Exhibit a decreasing measure or a topological order of the dependency graph.
7. **Distinguish cache hits and misses.** Use an uncomputed sentinel distinct from all valid results.
8. **Store complete results.** Only mark a state done after computation finishes.
9. **Consider cache lifetime.** Decide when the cache is reused, cleared, or replaced.
10. **Analyze state and edge counts.** Count S, E, per-state cost, and lookup cost.
11. **Analyze memory.** Account for cache, stack depth, and result sizes.
12. **Handle parallel execution if applicable.** Use per-key synchronization if needed to guarantee only one worker computes a state.
13. **Verify the implementation.** Use cache hit/miss counters and compare results against an independent solver on small inputs.

A complete proof must state the conditions under which each state is computed at most once. An observation true for a specific implementation should not be turned into an unconditional guarantee for every cache.

## 18. Self-check exercises

### Exercise 1: Identifying states

In the problem of counting paths on a fixed grid, what does state \((r,c)\) represent? Why is it unnecessary to store the entire path used to reach that cell?

**Reference answer:** The state represents the number of paths from the start to cell \((r,c)\), or the subproblem to solve at that cell. With down-and-right movement rules on a fixed grid, future results depend only on the coordinates and the grid, not on the path taken to reach the cell.

### Exercise 2: Incomplete key information

In the knapsack problem, the correct state is \(DP(i,w)\). Why can caching by w alone be wrong?

**Reference answer:** The same capacity w with a different index i means a different set of remaining items under consideration. The optimal result can differ. The key needs both i and w.

### Exercise 3: Result equal to 0

A state has a valid result equal to 0. Why cannot 0 be used as the uncomputed sentinel?

**Reference answer:** Each time the cache is checked, the algorithm will mistake the result 0 for an uncomputed state and recompute it. A distinct sentinel such as UNSEEN or a computed flag is required.

### Exercise 4: Number of states and number of calls

A state s is requested from 5 different parent states. If s was already computed and stored on the first time, what do the subsequent requests do?

**Reference answer:** Each request may still enter the function or perform a lookup operation, but all are cache hits returning the stored result. s undergoes only one expansion into a complete computation during a run without cache loss.

### Exercise 5: Grid analysis

A grid has R rows and C columns; each cell has at most two dependencies. If each cell is expanded at most once, state the time and table memory bounds in the unit-cost operation model.

**Reference answer:** There are at most \(RC\) states and \(2RC\) dependency edges. Time is \(O(RC)\), and table memory is \(O(RC)\) entries. Top-down recursion also has a call stack of maximum depth \(O(R+C)\).

### Exercise 6: Cycles

A state calls itself again before storing a result. Why can standard memoization not stop this loop?

**Reference answer:** The result has not been stored yet, so the returning call still sees a cache miss. One must prove the dependency graph is acyclic, or mark IN_PROGRESS and use a separate algorithm to handle cycles.

### Exercise 7: Exponential number of states

An algorithm has \(2^n\) distinct states and each state is computed exactly once. Can we conclude the algorithm runs in polynomial time?

**Reference answer:** No. The number of states itself is already exponential, so merely processing each state can take \(\Omega(2^n)\) time.

### Exercise 8: Cache eviction

A cache using an LRU policy can delete an already computed state. When that state is requested again, what happens?

**Reference answer:** The state becomes a cache miss and may have to be recomputed. Therefore, an evicting cache does not guarantee each state is computed only once across an entire run.

### Exercise 9: Parallel execution

Two workers concurrently request the same key not yet in the cache. How can both be prevented from computing the state?

**Reference answer:** Use an atomic per-key create-or-claim operation, or store a promise/future so the first worker computes while subsequent workers wait for the same result. Synchronization is needed so two cache misses are not expanded simultaneously.

### Exercise 10: Distinguishing memoization and tabulation

A problem has 100 states, yet only 12 states are reachable from the root state. How can top-down memoization and full-table tabulation differ?

**Reference answer:** Memoization typically computes only the 12 reachable states; tabulation may compute all 100 states if it iterates over the entire table. Tabulation has an explicit order and needs no recursion stack; memoization avoids unneeded states.

## 19. Takeaways

Memoization stores results by state key so subsequent requests can reuse them. In a sequential run, if keys correctly identify subproblems, results are stable, the cache retains results, states are fully computed before being marked done, and the dependency graph is acyclic, each state is expanded at most once.

That does not mean the function is called only once per state. Subsequent calls can still produce cache hits; the number of calls and lookups typically depends on the number of dependency edges E, whereas the number of expansions depends on the number of states S. Running time must be analyzed in terms of S, E, per-state work, and cache structure costs.

Memoization reduces repeated computation but does not shrink the state space by itself, does not handle cycles without an appropriate algorithm, and does not guarantee once-only computation when entries are evicted or multiple workers compute the same key. Design complete keys, use a separate uncomputed marker, prove the dependency order, account separately for time and memory, and verify cache hit and miss counts in implementation.
