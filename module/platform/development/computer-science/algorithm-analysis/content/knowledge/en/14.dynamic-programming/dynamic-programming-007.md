# Top-down memoization versus bottom-up tabulation in dependency order

Once the states and transition formula of a dynamic programming problem have been defined, we still need to choose how to compute the states. Two common approaches are **top-down recursion with memoization** (top-down with memoization) and **bottom-up tabulation** (bottom-up with tabulation). Both can solve the same recurrence relation and yield the same result, but they differ in how they find the states to compute, the order in which dependencies are evaluated, and how memory is used.

Top-down memoization starts from the target state to be answered, recursively calls dependent states, and stores results so they are not recomputed. Tabulation determines an order such that every dependent state is computed first, and then fills in the results sequentially. The decisive point is not the name or the shape of the array, but the dependency relation among states.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze the correctness, time, memory, and scalability of algorithms. This lesson builds both implementations from the same state model, represents dependency relations using an acyclic graph, compares the number of states computed, stack overhead, and memory compression capability, and then provides criteria for choosing the appropriate approach.

## 1. Same subproblems, two evaluation approaches

Suppose the problem has states \(s\in S\). The value at a state is determined from a number of dependent states:

\[
dp[s]=F_s(dp[p_1],dp[p_2],\ldots,dp[p_k]),
\]

where \(p_1,\ldots,p_k\) are the states whose results are needed before computing \(s\).

The two implementations differ in how they traverse the state space:

- **Top-down:** starts from the target state to be answered; when computing a state, recursively calls its dependent states; stores the result after computing it.
- **Bottom-up:** starts from the base states; chooses an evaluation order so that every dependent state already has its result; fills the table up to the state to be answered.

If the same state definition, the same base conditions, and the same transition formula are used, the two methods differ only in the order and scope of states evaluated. When both compute the same states, the total amount of transition work usually has the same asymptotic order.

## 2. Dependency graph of dynamic programming

We can model the states as a directed graph:

- Each vertex is a state.
- There is an edge from state \(s\) to state \(p\) if computing \(dp[s]\) needs the result \(dp[p]\).

To compute DP in a standard order, the dependency graph must have no cycles. In that case, it is a directed acyclic graph (DAG). A valid order is an order in which every dependent state of a vertex is processed before that vertex.

For example, if:

\[
dp[3]=dp[1]+dp[2],\qquad
dp[2]=dp[0]+1,\qquad
dp[1]=dp[0]+1,
\]

then state 3 depends on 1 and 2; both 1 and 2 depend on 0. A valid order is:

~~~text
0, 1, 2, 3
~~~

The order 0, 2, 1, 3 is also valid. Independent states are not required to have a unique order.

The important point is not to compute state 3 before both 1 and 2 have results. For an index-based DP, ascending order is often correct; for DP on subsets, trees, graphs, or intervals, the order can be more complex.

## 3. Top-down recursion with memoization

Top-down directly describes how the problem is broken down into subproblems. When the function is called with a state:

1. Check whether the state is a base state.
2. Check whether the result has already been stored.
3. If not, compute the dependent states.
4. Combine the results, store it, and return.

General pattern:

~~~text
solve(state):
    if state is a base state:
        return baseValue(state)

    if memo contains state:
        return memo[state]

    answer = combine(
        solve(dependency1(state)),
        solve(dependency2(state)),
        ...
    )

    memo[state] = answer
    return answer
~~~

The memoization table usually uses an array if states have small, fixed indices; it uses a hash table if a state is a multi-component tuple or the candidate space is sparse. The cache key must uniquely identify the state: two different states must not accidentally share the same key.

## 4. Why store results?

Without memoization, many calls can recompute the same state. For example, direct recursive Fibonacci:

~~~text
fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

The call fib(n - 2) appears in many branches. The call tree has many overlapping branches, causing the number of calls to grow exponentially.

Adding memoization memory:

~~~text
fib(n):
    if n <= 1:
        return n

    if memo[n] is known:
        return memo[n]

    memo[n] = fib(n - 1) + fib(n - 2)
    return memo[n]
~~~

Each index \(0,\ldots,n\) only needs to be computed once. Subsequent calls only read back the stored result. Time drops to \(O(n)\), and memoization memory is \(O(n)\).

Memoization only eliminates recomputing the same state. If a state has thousands of different transitions, the cost of examining those transitions still has to be paid.

## 5. Bottom-up tabulation

Bottom-up does not wait for a call to request a state. We determine a valid order beforehand and compute them sequentially:

~~~text
initialize all base states

for state in dependency order:
    dp[state] = combine(
        dp[dependency1(state)],
        dp[dependency2(state)],
        ...
    )

return dp[target]
~~~

For Fibonacci, the natural order is ascending by index:

~~~text
fib(n):
    if n <= 1:
        return n

    dp[0] = 0
    dp[1] = 1

    for i = 2 to n:
        dp[i] = dp[i - 1] + dp[i - 2]

    return dp[n]
~~~

When computing state \(i\), the two states \(i-1\) and \(i-2\) already have results. There is no need for recursion or checking a cache on every call.

## 6. Computation order must come from dependency relations

A smaller index is not always a dependent state. We need to deduce the order from the transition formula.

Some examples:

| State form | Common dependency | Suggested bottom-up order |
|---|---|---|
| Prefix | \(dp[i]\) depends on \(dp[j]\) with \(j<i\) | Increasing \(i\) |
| Suffix | \(dp[i]\) depends on \(dp[j]\) with \(j>i\) | Decreasing \(i\) |
| Interval | \(dp[l][r]\) depends on shorter sub-intervals | Increasing interval length |
| Subset | \(dp[mask]\) depends on masks with fewer elements | Increasing number of set bits |
| DAG | Dependent state comes earlier along edges | Topological order |

For example, with interval DP:

\[
dp[l][r]\text{ depends on }dp[l][k]\text{ and }dp[k+1][r].
\]

Both sub-intervals have smaller lengths than the interval \([l,r]\). Therefore, we can iterate over interval lengths starting from 1 upwards, and then iterate over starting points \(l\).

If the wrong order is chosen, the algorithm may read an uncomputed cell, or use a default value without noticing the bug.

## 7. Shared example: Fibonacci with both methods

State definition:

\[
dp[i]=F(i).
\]

Base conditions:

\[
dp[0]=0,\qquad dp[1]=1.
\]

Transition:

\[
dp[i]=dp[i-1]+dp[i-2],\qquad i\ge2.
\]

### 7.1. Top-down

~~~text
fib(i):
    if i <= 1:
        return i
    if memo[i] is known:
        return memo[i]
    memo[i] = fib(i - 1) + fib(i - 2)
    return memo[i]
~~~

If the initial call is fib(n), the algorithm goes from \(n\) down to its dependent states. Each state is computed once and reused afterward.

### 7.2. Bottom-up

~~~text
fib(n):
    dp[0] = 0
    dp[1] = 1
    for i = 2 to n:
        dp[i] = dp[i - 1] + dp[i - 2]
    return dp[n]
~~~

The algorithm goes from the base states to the target state.

### 7.3. Comparison

| Property | Top-down with memoization | Bottom-up |
|---|---|---|
| Starting point | Target state to be answered | Base states |
| How dependencies are found | Recursive calls | Iteration in a chosen order |
| Avoiding recomputation | Cache by state | Each cell filled in order |
| States computed | States reachable from the initial call | Usually the entire iterated table domain |
| Auxiliary memory | Cache and call stack | DP table and loop variables |
| Common risks | Deep recursion, wrong cache key | Invalid iteration order |

For Fibonacci, every state from 0 to \(n\) is needed, so both have \(O(n)\) time. Bottom-up can use two variables instead of a table to reduce memory to \(O(1)\).

## 8. When top-down computes only part of the state space

Suppose a problem has very many candidate states, but the answer depends only on a small region. Top-down with memoization only follows dependencies that actually arise from the target state.

For example, in a grid path problem with many blocked cells, we only need to know paths from the start cell to the target cell. If some regions cannot participate in any valid path to the target, top-down may never call the states in those regions.

Bottom-up using two loops over the entire grid may still process unnecessary cells, unless we actively determine the valid region or use a sparse structure.

Let:

- \(V\) be the total number of candidate states.
- \(V_r\) be the number of states actually reached from the starting state.
- \(E_r\) be the total number of transitions examined across the reached states.

Top-down usually has cost proportional to \(V_r+E_r\), plus local processing overhead. Full-table bottom-up usually has cost proportional to \(V+E\). When \(V_r\ll V\), top-down can save significantly.

This does not guarantee top-down is always faster: recursion, hash table lookups, and per-entry allocations can have larger constant factors than a linear loop over a contiguous array.

## 9. When bottom-up has the advantage

Bottom-up is usually suitable when:

- Most states in the domain need to be computed.
- There is a simple, clear order.
- Recursion depth can be very large.
- Exact control over memory access order is desired.
- The table can be compressed down to one or a few state layers.
- Function call and cache lookup overhead at each state need to be avoided.

For example, Fibonacci does not need a recursion stack. An ascending loop both computes in the correct dependency order and uses constant memory.

In grid DP, iterating row by row and column by column usually creates sequential memory access, which is cache-friendly. In interval DP, iterating by interval length ensures every sub-interval already has its result before a larger interval is processed.

## 10. Do top-down and bottom-up have the same complexity?

If both methods compute the same set of \(V\) states and examine the same \(E\) transitions, with each state and transition having constant cost, then both usually have:

\[
T=O(V+E).
\]

For a DP where each state examines at most \(K\) choices:

\[
T=O(VK).
\]

However, the two methods may differ in the number of states computed:

- Top-down only computes states reachable from the initial query.
- Full-table bottom-up usually computes every state in the iterated domain.

Therefore, one should not say one method always has lower complexity than the other. One must count the actual number of states and transitions of each implementation.

Besides operation counts, execution constant factors also differ. Top-down has function call, cache check, and stack management overhead. Bottom-up has table initialization overhead and may compute unnecessary cells.

## 11. Memory of top-down

Top-down typically uses two memory regions:

1. Memoization memory storing the results of already computed states.
2. Call stack storing states waiting for their dependent states to finish computing.

If \(V_r\) states are memoized and the maximum recursion depth is \(D\), memory typically has the form:

\[
S=O(V_r+D).
\]

In the worst case, \(D\) can be proportional to \(V_r\). For example, a recurrence decreasing by 1 from \(n\) down to 0 has depth \(O(n)\).

A DP whose number of states is not overly large can still cause stack overflow if the dependency chain is too deep. Stack limits depend on the language, runtime, and execution environment; one should not assume arbitrarily deep recursion is always safe.

## 12. Memory of bottom-up and table compression

Bottom-up usually stores a result table for computed states. If there are \(V\) states, table memory is \(O(V)\). However, if one layer depends only on a few preceding layers, we can keep only the needed layers instead of the entire table.

Fibonacci example:

~~~text
fib(n):
    if n == 0:
        return 0
    previous2 = 0
    previous1 = 1
    for i = 2 to n:
        current = previous1 + previous2
        previous2 = previous1
        previous1 = current
    return previous1
~~~

We only need the two most recent values, so auxiliary memory is \(O(1)\).

For grid DP, if each cell only depends on the cell above and to the left, we can store one row or a one-dimensional array. When compressing, we must clearly determine whether each position represents the current row or the previous row; updating in the wrong order can overwrite a value that is still needed.

Table compression does not always preserve traceback capability. If we need to reconstruct the entire path or set of choices, we may have to store additional decisions or recompute part of the results.

## 13. Example: paths in a DAG

Given a directed acyclic graph, a source vertex \(s\), and a target vertex \(t\). We need to count the number of paths from \(s\) to each vertex.

Define:

\[
dp[v]=\text{number of paths from }s\text{ to }v.
\]

Base condition:

\[
dp[s]=1.
\]

For each vertex \(v\ne s\):

\[
dp[v]=\sum_{(u,v)\in E}dp[u].
\]

### 13.1. Bottom-up in topological order

We sort the vertices in topological order. When processing \(u\), add the number of paths to \(u\) into every adjacent vertex \(v\):

~~~text
for each vertex v:
    dp[v] = 0
dp[s] = 1

for u in topological order:
    for each edge u -> v:
        dp[v] += dp[u]
~~~

Every edge goes from a vertex appearing earlier to a vertex appearing later in topological order, so when updating \(v\), contributions from predecessors are processed before \(v\) is used as a source for further updates.

### 13.2. Top-down from the target vertex

We can define a recursive function counting the number of paths from \(v\) to \(t\):

\[
ways(t)=1,\qquad
ways(v)=\sum_{v\to u}ways(u).
\]

Memoize results by vertex to avoid recomputation. This approach only visits vertices that can reach the target from the called states.

The two approaches use two different state definition directions, but both are based on a DAG. Edge direction, base state, and the meaning of path counts must be kept consistent.

## 14. Example: 0/1 knapsack with top-down and bottom-up

There are \(n\) items, weights \(w_i\), values \(v_i\), and capacity \(W\). Define:

\[
dp[i][c]=\text{maximum value when considering the first }i\text{ items and capacity }c.
\]

Top-down can use the function:

~~~text
solve(i, c):
    if i == 0:
        return 0

    if memo[i][c] is known:
        return memo[i][c]

    answer = solve(i - 1, c)
    if weight[i] <= c:
        answer = max(
            answer,
            value[i] + solve(i - 1, c - weight[i])
        )

    memo[i][c] = answer
    return answer
~~~

State \((i,c)\) depends only on states with a smaller item index, so recursion progresses toward the base \(i=0\).

Bottom-up computes in ascending order of \(i\):

~~~text
for c = 0 to W:
    dp[0][c] = 0

for i = 1 to n:
    for c = 0 to W:
        dp[i][c] = dp[i - 1][c]
        if weight[i] <= c:
            dp[i][c] = max(
                dp[i][c],
                value[i] + dp[i - 1][c - weight[i]]
            )
~~~

Both have at most \((n+1)(W+1)\) states and a constant number of choices at each state, so time is \(O(nW)\). Top-down may not visit every pair \((i,c)\); table-based bottom-up usually fills all of them. Bottom-up can be compressed to \(O(W)\) memory if capacity is iterated downward, whereas top-down usually needs to cache visited states.

## 15. Do states have cyclic dependencies?

Both basic methods rely on states depending on states that can be computed beforehand. If the dependency graph has a cycle, no topological order exists, and a recursive call can return to a state currently being computed.

For example, if:

\[
dp[a]\text{ depends on }dp[b],\qquad
dp[b]\text{ depends on }dp[a],
\]

then applying standard memoization alone will not resolve the cycle. A memoization store usually marks a result only after computation finishes; if marked too late, calls can loop infinitely.

Some problems with cycles are solved by:

- Transforming the model to create a decreasing order along some measure.
- Using an appropriate shortest-path algorithm, such as Bellman–Ford, with a bounded number of iterations.
- Using dynamic programming on strongly connected components after condensing the graph.
- Solving a system of equations or a fixed-point problem when the mathematical model permits.

Those are additional techniques. One should not assume every formula labeled DP automatically forms a DAG; dependency relations must be checked first.

## 16. Correctness of top-down

Top-down with memoization can be proven correct by induction on the dependency relation:

1. Base states return correctly according to the subproblem definition.
2. Assume dependent states are solved correctly.
3. The transition formula combines the dependent values to produce the exact value of the current state.
4. Storing the result does not change the meaning of the state; subsequent calls receive the already proven value.

For induction to be well-founded, a decreasing measure or a finite DAG is required. If an infinite cycle can be traversed, the argument "smaller states are already correct" is not guaranteed.

## 17. Correctness of bottom-up

For bottom-up, we prove by computation order:

1. The first state in the order is a base state or has all its dependencies already known.
2. Assume every preceding state has been computed correctly.
3. Because the order is valid, all dependencies of the current state precede it.
4. The transition formula uses those correct results and thus computes the correct value for the current state.
5. Repeat the argument up to the target state.

This is induction by position in topological order, not necessarily induction by arithmetic index. For DP on intervals or subsets, the induction order is interval length or set cardinality.

## 18. Choosing top-down or bottom-up?

| Situation | Usually more convenient | Reason |
|---|---|---|
| Only a small fraction of states is reachable | Top-down | Only computes requested states |
| Natural recurrence, easy to write via calls | Top-down | Close to the subproblem definition |
| Dependency depth can be very large | Bottom-up | Avoids deep recursion stack |
| Most states need to be computed | Bottom-up | Sequential table traversal, less cache overhead |
| Can compress by dependency layers | Bottom-up | Easy to control overwrite timing |
| Complex computation order but easy-to-list dependencies | Top-down | Calls automatically follow dependencies |
| Need to control memory access | Bottom-up | Traversal order can be optimized for cache |

These are practical guidelines, not absolute rules. A problem can be implemented well in either way. Consider the number of reachable states, depth, dependency structure, memory limits, and language characteristics.

## 19. Additional implementation costs to account for

When comparing the two approaches, besides the number of transitions, we also need to account for:

- **Top-down:** function call overhead, cache checks, key construction, key hashing or comparison, allocating new entries, and stack management.
- **Bottom-up:** table initialization cost, iterating over unnecessary cells, index calculation, and sequential memory access.
- **Both:** size of stored values, number of updates, big-integer arithmetic cost, allocation of traceback data, and input data volume.

If each DP value is an integer whose length grows with \(n\), addition is no longer necessarily \(O(1)\). If the value is a large string or structure, copying and comparing values can also dominate running time.

Therefore, the formula \(O(V+E)\) assumes each state and transition has constant cost. When that assumption does not hold, the actual cost of operations must be multiplied or added.

## 20. Empirical testing of the two implementations

When both top-down and bottom-up are correct, benchmarks can help choose the approach suited to a specific workload. A fair comparison should:

1. Use the same state definition and the same input data.
2. Verify that both approaches return the same result.
3. Measure table or cache initialization time separately if that part is included in the real workload.
4. Test multiple input sizes and multiple densities of reachable states.
5. Record the number of states computed, number of transitions, peak memory, and recursion depth.
6. Use the same runtime conditions, compilation settings, and cache state when comparing.
7. Repeat measurements and report the median or percentiles, not just a single run.

If top-down is faster when only a small region is reached but slower when most states are visited, that matches the difference in state count and management overhead. Benchmarks explain implementation performance; complexity proofs must still be based on the state and transition model.

## 21. Common mistakes

- **Assuming top-down always visits fewer states.** If every state is called, it still has to compute nearly the entire table and also pays recursion overhead.
- **Assuming bottom-up always needs to compute the entire space.** The iteration domain can be restricted or a sparse structure used if the needed states are identified.
- **Choosing an order out of habit instead of by dependencies.** Ascending indices are not right for every DP.
- **Confusing topological order with a unique order.** A DAG can have multiple valid orders.
- **Ignoring stack depth.** A small number of states does not guarantee a shallow recursion chain.
- **Memoizing results too late or with the wrong key.** Can lead to recomputation or non-terminating recursion when cycles exist.
- **Compressing the table without checking update direction.** Overwriting can cause transitions to use results from the current pass instead of the previous pass.
- **Comparing benchmarks under unequal conditions.** Initialization, cache, and allocation costs can skew conclusions.
- **Equating the number of states with the number of operations.** A state may have many transitions or very expensive processing operations.
- **Using DP on a graph with cycles without a cycle-handling method.** Dependency relations must have a valid computation basis.

## 22. Self-check

**Question 1.** What is the core difference between top-down with memoization and bottom-up?

**Answer:** Top-down starts from the state to be answered and recurses along dependencies; bottom-up computes from base states in an order where all dependencies have already been processed.

**Question 2.** Why does Fibonacci with memoization require only \(O(n)\) time?

**Answer:** There are \(O(n)\) indexed states and each state is computed once; each state has a constant number of transitions.

**Question 3.** When can top-down save work compared to bottom-up?

**Answer:** When only a small portion of the candidate space is reachable from the initial state, top-down only computes the states that are called.

**Question 4.** What is the condition for tabulating in topological order?

**Answer:** The dependency graph must be a DAG; topological order guarantees every dependent state precedes the state that needs it.

**Question 5.** Why can a recursive recurrence cause stack overflow even when the number of states is only \(O(n)\)?

**Answer:** The depth of the call chain can be \(O(n)\), causing many stack frames to exist simultaneously.

**Question 6.** When compressing 0/1 knapsack DP to one dimension, why must capacity be iterated in decreasing order?

**Answer:** So that the value at smaller capacities has not yet been updated using the current item; thereby each item is chosen at most once.

---

Top-down with memoization and bottom-up are two ways of evaluating the same state model. Top-down follows dependencies from the state to be answered and can skip much of the unreachable space; bottom-up relies on a valid order to compute sequentially, which is often convenient for avoiding recursion and compressing memory. Start from the dependency graph, count the states and transitions actually processed, and then weigh stack depth, memory, access overhead, and workload before choosing an implementation.
