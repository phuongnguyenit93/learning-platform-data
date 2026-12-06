# Identifying overlapping subproblems before summing costs

When analyzing a recursive algorithm, we often draw a call tree and sum node costs to estimate total time. This approach works when child calls solve independent problems. Yet in many algorithms, different branches request solving the exact same subproblem multiple times. If we sum costs of every call as if each were new work, we may predict running time far larger than the actual number of states that need to be solved when results are cached.

**Overlapping subproblems** arise when multiple recursive calls need the result of an identical sub-state. Identifying overlap before summing costs is a crucial step to distinguish divide-and-conquer algorithms from dynamic programming, estimate the benefit of memoization, and accurately determine both time and space.

This lesson belongs to the **Recursion and Recurrences** chapter of the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module studies algorithm correctness, time, and space using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; while also examining lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement. In this lesson, the focus is identifying sub-states, detecting states requested repeatedly, and summing costs only for work that actually needs to be executed.

## Learning objectives

After this lesson, you will be able to:

- Distinguish recursive call count from the number of distinct subproblems.
- Define a sub-state using all information that affects its result.
- Identify overlapping subproblems in a recursion tree.
- Explain why direct recursive Fibonacci has many repeated calls.
- Count unique states and transitions between states.
- Use memoization or tabulation to avoid recomputing the same state.
- Analyze running time, result storage space, and recursion stack.
- Recognize when caching is not beneficial or not safe.

## 1. The call tree is not always a set of distinct problems

A recursive call can create multiple child calls. If each child call solves a separate problem, we can sum the costs of each branch. However, if two branches request the same state, the call tree will contain multiple nodes representing the same logical work.

Distinguish three quantities:

- **Call count:** total number of times the function executes, including invocations with identical arguments or identical state.
- **Distinct state count:** number of subproblems whose contents differ enough to require separate results.
- **Transition count:** number of dependency relations the algorithm must examine between states.

Without saving results, a state may be computed repeatedly. If results are stored by state, each state needs to be solved only once; subsequent requests can retrieve the saved result.

### What makes two subproblems identical?

Two calls are considered the same state only when all information determining their results is identical. Do not conclude two calls are identical merely because they have the same size.

Examples:

- In Fibonacci, state is determined by index \(n\). Two calls to FIB(5) are the same state.
- In grid paths, state can be coordinates \((i,j)\). Two different paths reaching cell \((i,j)\) still request the same state result if the remainder of the problem depends only on the coordinates.
- In the knapsack problem, state may need both the index of the item under consideration and remaining capacity, such as \((i,W)\). Using only \(i\) as a cache key is insufficient because the same item with different capacities can yield different results.

A state must contain enough information so that its result does not depend on the history that led to it. If the result also depends on a context variable, configuration, or set of used choices, that information must be included in the state or handled explicitly.

## 2. Classic example: direct recursive Fibonacci

The Fibonacci sequence is defined by:

\[
F(0)=0,\qquad F(1)=1
\]

and for \(n\geq2\):

\[
F(n)=F(n-1)+F(n-2)
\]

Direct recursive implementation:

~~~text
FIB(n):
    if n <= 1:
        return n
    return FIB(n - 1) + FIB(n - 2)
~~~

Each call FIB(n) outside the base case spawns two child calls. The call tree has the form:

~~~text
                 FIB(5)
                /      \
           FIB(4)       FIB(3)
           /   \        /   \
       FIB(3) FIB(2) FIB(2) FIB(1)
       /  \    / \     / \
    FIB(2) FIB(1) ...  ...
~~~

Branches jointly call FIB(3) and FIB(2). These calls have the same arguments, hence solve the same state, yet the direct implementation recomputes the result anyway.

### Recurrence for call count

Let \(C(n)\) be the total number of function calls to compute FIB(n), including the current call. When \(n\leq1\), there is one call. For \(n\geq2\):

\[
C(n)=C(n-1)+C(n-2)+1
\]

This relation has an exponentially growing solution:

\[
C(n)\in\Theta(\varphi^n)
\]

with \(\varphi=(1+\sqrt5)/2\), the golden ratio. Since each call performs only constant additional work outside the two child calls, the running time of direct recursion is also \(\Theta(\varphi^n)\).

### Yet how many distinct states are there?

To compute FIB(n), the states that can appear are only:

\[
F(0),F(1),F(2),\ldots,F(n)
\]

There are exactly \(n+1\) distinct index states. Call count grows exponentially, yet the number of distinct subproblems grows only linearly.

This is a clear sign of overlapping subproblems: the call tree has very many nodes, yet many nodes represent the same state.

## 3. Counting unique states before summing costs

A useful analysis technique is shifting from the call tree to the state graph:

- Each vertex is a distinct sub-state.
- A directed edge runs from state \(s\) to state \(t\) if solving \(s\) requires the result of \(t\).
- A state can have multiple parent states.

In a call tree without sharing, every occurrence of a state forms a separate node. In a state graph, occurrences with the same state are merged into one vertex, while dependencies are represented by edges.

If each state only needs to be computed once, general running time can be described by:

\[
T=\sum_{s\in S}C(s)+\sum_{e\in E}C_{\mathrm{transition}}(e)
\]

Where:

- \(S\) is the set of unique states needing to be solved.
- \(C(s)\) is the cost of computing state \(s\), excluding transition work separated out.
- \(E\) is the set of transitions examined.
- \(C_{\mathrm{transition}}(e)\) is the cost of processing one transition.

If each state has a constant-bounded number of transitions and cache lookup takes \(O(1)\) expected time, running time is typically \(O(|S|)\). If transition count grows with state, one must add the edge count or total transition cost.

### Why can we not count only the number of states?

Two problems with the same number of states can still have different running times:

- One state has two transitions, while another problem has hundreds of transitions.
- One state can be processed in \(O(1)\), while another must scan a long list.
- Cache keys can be strings or large integers, making hashing and key comparison non-constant.

Counting states is the first step. Next, calculate the cost of processing each state, its transitions, and lookup/store operations.

## 4. Memoization: saving results upon first computation

**Memoization** is the technique of storing the result of a state after computing it. When the state is requested again, the algorithm returns the saved result instead of solving it from scratch.

~~~text
FIB-MEMO(n):
    memo = empty map

    function solve(k):
        if k <= 1:
            return k
        if memo contains k:
            return memo[k]

        value = solve(k - 1) + solve(k - 2)
        memo[k] = value
        return value

    return solve(n)
~~~

With this implementation:

- Each non-base state from 2 to \(n\) needs to be computed only once; calls to the two base states may repeat yet each does only constant work.
- Each non-base state makes two requests to smaller states.
- Each cache lookup and addition is treated as \(O(1)\) in the word-RAM integer model.

Therefore running time is \(O(n)\) in the word model, where adding two integers is treated as constant, and the memo table needs \(O(n)\) entries. Recursive call depth remains \(O(n)\), so the stack also needs \(O(n)\) space. Total auxiliary space is \(O(n)\) machine words.

If bit length of results is considered, the constant-time addition assumption no longer holds. The Fibonacci number \(F(k)\) has \(\Theta(k)\) bits. Using basic big-integer addition, addition at state \(k\) can take \(O(k)\) bit operations. Total cost from \(k=2\) to \(n\) is then:

\[
\sum_{k=2}^{n}O(k)=O(n^2)
\]

The memo table also stores numbers of growing bit length; the total number of bits of Fibonacci values from \(F(0)\) to \(F(n)\) is \(O(n^2)\). Therefore, state clearly whether analyzing in word operations or bit operations.

### Conditions for memoization to be correct

Memoization is safe only if the cache key completely identifies the state and the state's result does not change between requests.

For example, with function solve(i, capacity), if the result depends on both i and capacity, the key must include both values. Keying solely by i can cause a result computed for one capacity to be wrongly reused for another capacity.

In addition:

- Do not cache results depending on mutable global state without including that state in the key.
- If inputs are modified during computation, ensure the cache stays consistent.
- For data that changes over time, an appropriate cache invalidation policy is needed.
- If keys are large objects, hashing and key comparison costs must be accounted for.

## 5. Tabulation: computing each state in dependency order

**Tabulation** is a bottom-up approach: identify needed states, order them so that dependent states already have results before computing the current state, and store results in a table.

Fibonacci can be computed as follows:

~~~text
FIB-TABULATION(n):
    if n <= 1:
        return n

    dp[0] = 0
    dp[1] = 1
    for i = 2 to n:
        dp[i] = dp[i - 1] + dp[i - 2]

    return dp[n]
~~~

Each state i is computed once from two already available states. There are \(O(n)\) states, each doing constant work in the word model, so time is \(O(n)\). The dp table uses \(O(n)\) memory.

If only the two previous values are needed, it can be optimized:

~~~text
FIB-SPACE-OPTIMIZED(n):
    if n <= 1:
        return n

    previous = 0
    current = 1
    for i = 2 to n:
        next = previous + current
        previous = current
        current = next

    return current
~~~

This still takes \(O(n)\) time while using only \(O(1)\) auxiliary variables in the word model.

Memoization and tabulation both exploit computing each state once, yet differ in traversal style:

| Criterion | Memoization | Tabulation |
| --- | --- | --- |
| Computation style | Top-down, on demand | Bottom-up, in a chosen order |
| States computed | Usually computes only states actually requested | Usually computes the entire tabulated state region |
| Recursion stack | May be needed | Usually not needed |
| Order control | Driven by recursive calls | Determined by loops |
| Result storage | Cache/map or table | DP table, dimensions can be compressed |

## 6. Example: paths on a grid

Given a grid with \(r\) rows and \(c\) columns. From cell \((i,j)\), one can move only right or down. Count the number of paths from the top-left corner to cell \((r-1,c-1)\), assuming all cells are passable.

Let \(P(i,j)\) be the number of paths to cell \((i,j)\). Then:

\[
P(0,0)=1
\]

Cells in the first row or first column have only one way to reach. For internal cells:

\[
P(i,j)=P(i-1,j)+P(i,j-1)
\]

### Direct recursion repeats states

If writing a recursive function from the formula above, to compute \(P(i,j)\), we call:

- \(P(i-1,j)\)
- \(P(i,j-1)\)

Both branches can jointly require cells in the upper-left region. For instance, many distinct paths lead to the same intermediate cell \((i-1,j-1)\). Without saving results, that state can be computed many times.

### Counting unique states

There are only \(rc\) cell coordinates in the grid. Each cell is one state. Each state has at most two transitions to the cell above and the cell to the left when computed backwards, or two corresponding dependencies in the formula.

With memoization or tabulation:

- Number of states is \(rc\).
- Each state has at most two dependencies.
- Cost per state is \(O(1)\) in the word-RAM integer model.

Therefore, time is \(O(rc)\). The result table needs \(O(rc)\) memory; if only one previous row of results is needed, memory can be reduced to \(O(c)\).

### When cells are blocked

If some cells cannot be traversed, state remains the coordinates \((i,j)\), yet the formula needs an extra condition: result is 0 if the cell is blocked. Remaining cells sum the valid predecessors. State count still does not exceed \(rc\), though the set of transitions may be smaller.

## 7. Example: edit distance

Given two strings \(X\) and \(Y\) of lengths \(m\) and \(n\) respectively. Levenshtein edit distance is the minimum number of insertions, deletions, or substitutions to transform one string into the other.

Let \(D(i,j)\) be the minimum cost to transform the prefix of \(i\) characters of \(X\) into the prefix of \(j\) characters of \(Y\). The complete state is the pair \((i,j)\), not just a single index.

Base cases:

\[
D(i,0)=i,\qquad D(0,j)=j
\]

For \(i,j>0\), set:

\[
\delta=
\begin{cases}
0 & \text{if }X_i=Y_j\\
1 & \text{if }X_i\ne Y_j
\end{cases}
\]

Then:

\[
D(i,j)=\min
\begin{cases}
D(i-1,j)+1 & \text{delete}\\
D(i,j-1)+1 & \text{insert}\\
D(i-1,j-1)+\delta & \text{match or substitute}
\end{cases}
\]

### State count and running time

There are \((m+1)(n+1)\) index-pair states. Each state examines at most three transitions, so:

\[
T(m,n)=O(mn)
\]

The full table uses \(O(mn)\) memory. If only the distance value is needed, one can compute row by row keeping the current row and previous row, reducing space to \(O(\min(m,n))\) by choosing the appropriate dimension.

The key point is that many paths in the recursion tree lead to the same pair \((i,j)\). When recognizing the state as an index pair, we compute each cell once rather than recomputing the same prefixes across many branches.

## 8. Distinguishing overlapping subproblems from independent subproblems

Not every algorithm that breaks a problem into smaller pieces has overlapping subproblems.

### Divide and conquer with independent subproblems

Merge sort divides the array into two disjoint halves, sorts each half, and merges. The two subproblems process different elements. Even though their sizes may be equal, they are not the same input state.

Recurrence relation:

\[
T(n)=2T(n/2)+\Theta(n)
\]

The two branches must solve two distinct subarrays. One cannot merge them into a single subproblem merely because both have size \(n/2\).

### Overlapping subproblems

In Fibonacci, two branches can both request FIB(k) with the exact same index k. In grid paths, many distinct paths can request the result of the same coordinate. These are identical states as problems, so results can be shared.

### Comparison

| Characteristic | Independent divide and conquer | Overlapping subproblems |
| --- | --- | --- |
| Relation between branches | Solve distinct sub-data | Can request the same state |
| Natural structure | Recursion tree | State graph that can converge |
| Summing costs | Sum costs of subproblems | Avoid re-adding already computed states |
| Common technique | Divide and conquer | Memoization or tabulation |
| Examples | Merge sort | Fibonacci, edit distance, grid paths |

An algorithm can combine both: dividing a problem into parts, while those parts can still share dependencies on certain common states. Examine actual state structure, not just the technique name.

## 9. How to identify the right state

Choosing the state is the most important step when detecting overlap. A state with too little information can wrongly merge two different problems; a state with too much information can miss opportunities to share results.

A good state must:

1. Contain all information affecting the subproblem result.
2. Not contain history that no longer affects the future of the problem.
3. Be comparable or encodable into a stable key.
4. Have transition relations to smaller states or already known results.
5. Have clear base conditions.

### Example: 0/1 knapsack

A common state is:

\[
DP(i,w)=\text{maximum value from the first }i\text{ items with capacity }w
\]

The result depends on both item count considered \(i\) and capacity \(w\). If caching only by \(i\), two calls with the same item count yet different capacities will be mistaken for one state.

If \(n\) is the number of items and \(W\) is integer capacity, there are at most \((n+1)(W+1)\) states. Basic dynamic programming takes \(O(nW)\) time and space. When \(W\) is binary-encoded, this is an example of a pseudo-polynomial algorithm in the capacity value.

### States containing sets

In the Hamiltonian path or traveling salesman problem, state may require a set of visited vertices and the current vertex, such as \((S,v)\). Storing only \(v\) is insufficient because continuation possibilities depend on which vertices have already been used.

State count can reach \(O(n2^n)\), so even with memoization, running time can still be exponential. Memoization eliminates recomputing the same state; it does not guarantee the number of unique states is small.

## 10. From recursion tree to dependency graph

To systematically check for overlap:

1. Write the recursive definition or recurrence relation.
2. List the state that each call represents.
3. Draw the first few levels of the call tree.
4. Mark nodes that have the same state.
5. Merge nodes with the same state into a single vertex in the dependency graph.
6. Count unique vertices and edges/transitions.
7. Determine a computation order so all dependencies are solved beforehand.
8. Compute the cost of each state and lookup/store costs.

Fibonacci example:

~~~text
F(5)
  -> F(4), F(3)
F(4)
  -> F(3), F(2)
F(3)
  -> F(2), F(1)
F(2)
  -> F(1), F(0)
~~~

In the call tree, F(3) and F(2) appear multiple times. In the state graph, each index has only one vertex F(k), with dependency edges from F(k) to F(k-1) and F(k-2).

If the dependency graph is acyclic and finite, it can be computed in topological order. For recursive states decreasing in k, smallest-to-largest order is a natural topological order.

## 11. Estimating benefits and costs of caching

Memoization reduces recomputation but pays a price to store and look up results.

### Time

Let \(N\) be the number of unique states, \(E\) the number of transitions, and \(C(s)\) the cost of computing state \(s\) alone. A general model is:

\[
T_{\mathrm{memo}}
=O\left(
\sum_{s\in S}C(s)
+|E|\cdot C_{\mathrm{lookup}}
\right)
\]

If each state has at most \(d\) transitions, \(d\) is constant, and cache lookup takes \(O(1)\) expected time, running time can be \(O(N)\) when processing each state takes constant time.

With long keys or complex data structures, \(C_{\mathrm{lookup}}\) can depend on key size. For example, hashing a string of length \(L\) can take \(O(L)\) time if the hash is not precomputed.

### Space

The cache must store results for computed states. If there are \(N\) states and each result takes \(O(1)\) machine words, cache space is \(O(N)\). If results vary in size, sum actual sizes:

\[
S_{\mathrm{cache}}=\sum_{s\in S}\operatorname{size}(\operatorname{result}(s))
\]

Besides the cache there may be:

- Hash table metadata and keys.
- Recursion stack.
- Memory for pending states.
- Copies of input data or intermediate results.

Thus, memoization usually trades space to reduce time. With a very large state space, the cache may exceed RAM limits.

### When caching may not be helpful

- Each state is requested only once.
- The number of unique states is close to the original call count.
- Cache lookup and storage overhead outweighs the work saved.
- Cache space exceeds allowable limits.
- State cannot be encoded or compared stably.
- Results depend on mutable data not tracked by the cache.

Do not add memoization merely because a function is recursive. First verify that states repeat and that the benefit exceeds storage overhead.

## 12. Recursion can have repeated states without dependency cycles

In ordinary dynamic programming, a state usually depends on smaller states. These relations form a directed acyclic graph (DAG), so each state can be computed once in an appropriate order.

If a state depends cyclically back on itself, simple memoization alone may not suffice. For example, when state solve(s) calls solve(s) again before the result has been written to the cache, the algorithm can recurse infinitely.

For problems with cycles, different models are needed, such as:

- Analyzing states via fixed points.
- Using graph algorithms to handle strongly connected components.
- Using dynamic programming on a DAG after transforming states.
- Using iterative algorithms until convergence if the problem has guaranteed properties.

Therefore, when designing memoization, check both whether states repeat and whether the dependency structure progresses toward base cases.

## 13. Common mistakes

- **Equating call count with state count:** a call tree can have many nodes with the same state.
- **Merging states by size alone:** two problems of the same size with different data or parameters can yield different results.
- **Counting states while ignoring transitions:** a state can have many edges or large processing cost.
- **Assuming memoization always makes an algorithm linear:** the number of unique states can still be exponential.
- **Forgetting cache costs:** keys, hashing, comparison, allocation, and storing results all have costs.
- **Ignoring the stack:** memoization reduces recomputation, yet deep recursive calls still need stack space.
- **Using cache keys missing parameters:** can return wrong results for a different state.
- **Confusing subproblems of the same size with identical subproblems:** two different halves of an array in merge sort are not the same state.
- **Computing unnecessary states:** tabulation may compute unreachable state regions; memoization usually computes only requested states.
- **Ignoring dependency cycles:** standard caching does not automatically resolve cyclic recursion.
- **Forgetting result size:** few states with large individual results can still use substantial memory.

## 14. Analysis procedure before summing recursive costs

When encountering a recursive algorithm, follow this sequence:

1. Write down clearly the state each call represents, including all parameters affecting the result.
2. Identify base cases and how states move closer to those conditions.
3. Draw the call tree for small inputs to observe converging branches.
4. Mark calls with the same state, not merely the same size.
5. Construct the unique state set and dependency graph.
6. Count states, transitions, and the cost of each state.
7. If overlap exists, evaluate memoization or tabulation.
8. Compute running time after eliminating state recomputation.
9. Compute cache space, stack, and temporary data alive simultaneously.
10. State clearly the cost model, cache key assumptions, and result sizes.

## Conclusion

Before summing the costs of a recursion tree, determine whether each node represents a new subproblem or merely repeats an already encountered state. The call tree counts executions; the state graph shows how many distinct subproblems exist and how they depend on one another.

When multiple branches request the same state, memoization or tabulation can compute the result once and share it. The benefit depends on the number of unique states, transition count, per-state processing cost, and memory overhead. Identifying the right state is essential both to avoid recomputation and to preserve correctness; omitting parameters can produce wrong results, while including unnecessary ones misses opportunities to save work. Only after identifying the dependency structure do we have the basis to set up recurrence relations and evaluate time and space accurately.
