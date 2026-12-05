# State space and the semantic meaning of a state

When designing dynamic programming, the first important decision is to determine **which subproblem a state represents**. Each state must describe enough information to determine the remaining choices and the result to be computed. If a state lacks information, two different subproblems may be mistakenly merged. If a state stores history that no longer affects the future, the number of states increases and reusing results becomes inefficient.

The **state space** is the set of states that the dynamic programming model allows or needs to consider. Each state has a specific meaning, such as the number of ways to reach a cell, the maximum value for a capacity, or the length of an increasing subsequence ending at a position. A DP table is only a way to store results; the array or table itself does not define the meaning of a state.

This lesson belongs to the **Dynamic Programming** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module focuses on analyzing correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. In this lesson, we construct a state model precise enough to prove transitions, count the number of states, and evaluate time and memory.

## Learning objectives

After this lesson, you will be able to:

- Distinguish between a state, a DP value, a state space, and the memory cells used to store results.
- Write a single sentence that precisely defines the meaning of each state.
- Identify which historical information affects future choices and costs.
- Distinguish between under-specified states, sufficient states, and redundant states.
- Identify the state domain, base states, valid states, and reachable states.
- Formulate transitions suitable for minimization, maximization, counting, or feasibility checking.
- Analyze the number of states, the number of transitions, time, and memory.
- Choose between dense tables, sparse storage, memoization, tabulation, and memory compression.
- Explain how to prove correctness from the state meaning and transition formula.

## 1. State, DP value, and state space

These three concepts are closely related but not synonymous.

- A **state** is the description or identifying key of a subproblem, usually consisting of one or more parameters.
- A **DP value** is the result stored for that subproblem: minimum cost, maximum value, number of ways, length, or a Boolean value.
- The **state space** is the set of states that the model can consider.

For example, in the grid path problem:

- State \((r,c)\) represents the cell at row \(r\), column \(c\).
- The value \(dp[r][c]\) can be the number of paths to that cell or the minimum cost to reach it.
- The state space consists of the valid coordinate pairs of the grid.

The same state key can store different types of DP values depending on the question. Therefore, looking at array names like dp, ways, or best is not enough to understand the algorithm. It is necessary to clearly describe the subproblem and the meaning of the stored value.

A state is also not synonymous with a cell in an array. If the state is a pair \((i,j)\), it can be stored in dp[i][j]. If the state is a subset \(S\) and a vertex \(v\), \(S\) can be encoded as a bitmask and stored in dp[mask][v]. The storage structure is an implementation choice; the state is the logical model.

## 2. Defining a state with one precise sentence

A good practice is to write the sentence:

> DP at [parameters] is [the quantity to optimize, count, or check] in the subproblem defined by [conditions].

Examples:

- ways[i] is the number of ways to make sum \(i\) from the allowed set of coins.
- best[i] is the minimum cost to complete the first \(i\) jobs.
- dp[i][c] is the maximum value when considering only the first \(i\) items with capacity limit \(c\).
- lis[i] is the length of the longest increasing subsequence ending exactly at position \(i\).
- dp[r][c] is the minimum cost to go from the starting cell to cell \((r,c)\).

Descriptions that sound similar can represent different subproblems. For instance:

- “Best up to position \(i\)” could mean ending exactly at \(i\), or the best across the entire prefix from the beginning to \(i\).
- “Cost at cell \((r,c)\)” could be the cost from the source to that cell, or the cost from that cell to the destination.
- “Number of ways to make sum \(x\)” needs to clarify whether order, position, or coins of the same denomination are distinguished.
- “Best value” needs to clarify whether it is minimum or maximum, and whether choosing empty is allowed.

A clear definition sentence helps determine base states, transitions, and the final answer. If it cannot be written without vague phrases like “best so far,” the model is not yet clear enough to reason about.

## 3. A state must retain enough information for the future

A good state retains all historical information that can affect valid choices and remaining costs. Historical details that no longer have an effect can be discarded.

A useful criterion is: if two different histories lead to the same state \(s\), then from that point onward the remaining part of the problem must be identical with respect to the set of valid actions, future costs, and how the result is computed. For counting problems, the state must also allow summing the counts of prefixes accurately. When this condition holds, the algorithm can share a single value DP[s] for those histories.

### Example: paths on a grid

Suppose we count the number of paths from the top-left cell to a cell \((i,j)\), only allowed to move down or right. Many different paths can reach the same cell. If subsequent moves depend only on the current coordinates and fixed blocked cells, the prior path history no longer matters.

Therefore, the state \((i,j)\) is sufficient. There is no need to store the entire sequence of steps taken to compute the number of paths to that cell.

### Example: same location but different resources

In a shortest-path problem with a fuel limit, two journeys might both reach city \(v\), but one journey has 8 liters of fuel remaining and the other has 2 liters. Subsequent choices differ, so storing only city \(v\) is not enough.

A suitable state could be:

\[
s=(v,f),
\]

where \(f\) is the remaining amount of fuel. If the number of refuelings or elapsed time also affects later choices, those quantities may also need to be included in the state.

### Example: limit on the number of direction changes

If paths on a grid are restricted by the number of turns (direction changes), coordinates \((r,c)\) are no longer sufficient. Two paths reaching the same cell may have used different numbers of turns. We may need the state:

\[
dp[r][c][d],
\]

where \(d\) is the number of turns already used, or additionally the previous movement direction if the rule depends on direction.

The principle is to add only components that distinguish histories with different futures. One should not add the entire sequence of steps if only a few properties of the history affect the future.

## 4. State space and related sets of states

Let \(S\) be the state space. A state typically consists of one or more components:

- An index \(i\), for example the position being considered in a sequence.
- A pair of indices \((i,j)\), for example two prefixes of two strings.
- A coordinate \((r,c)\) on a grid.
- An index together with remaining resource \((i,w)\).
- A subset or bitmask \(M\), possibly accompanied by the current position.
- A tuple of parameters describing the stage, position, and conditions of the problem.

If a state has \(k\) components and the \(q\)-th component has \(m_q\) values, the maximum number of combinations is:

\[
|S|\leq\prod_{q=1}^{k}m_q.
\]

This is usually an upper bound on the number of candidate states. Not every combination is valid or reachable.

Four concepts should be distinguished:

- **Candidate space:** all state keys permitted by the DP structure.
- **Valid states:** keys corresponding to meaningful subproblems.
- **Reachable states:** states that can arise from the initial state(s) through valid transitions.
- **Computed states:** states that the algorithm actually evaluates and stores results for.

In addition, **allocated space** refers to the cells or memory entries reserved by the implementation. A dense table may allocate every cell in the index domain, including invalid or unreachable states. Memoization usually stores only the states that are called.

For example, the table dp[i][w] may be allocated for all \(0\leq i\leq n\) and \(0\leq w\leq W\), so it has \((n+1)(W+1)\) cells. However, some states may be unreachable due to problem constraints or because no transition produces them.

## 5. Under-specified states and redundant states

### Under-specified: mistakenly merging subproblems

Suppose we need to solve 0/1 knapsack. There are \(n\) items, item \(i\) has weight \(w_i\) and value \(v_i\), and the maximum capacity is \(W\).

If we define dp[i] as “the best value after considering i items,” this state does not specify the capacity limit. Two different choices may both consider \(i\) items but have used different amounts of weight, so subsequent choices are not the same.

A common sufficient state is:

\[
DP(i,c)=\text{maximum value achievable when considering only the first }i
\text{ items and total weight does not exceed }c.
\]

Here both \(i\) and \(c\) are necessary.

### Over-specified: storing unnecessary history

For the grid path problem, if the state stores the entire path traversed before reaching \((i,j)\), two different histories will produce two different cache keys, even though the remaining part of the problem is identical. The number of states can grow with the number of paths instead of just the number of cells.

A good state should eliminate history that does not affect the future. However, one must not drop information just to reduce dimensionality; one must prove that the dropped information is genuinely unnecessary.

| State design | Consequence |
|---|---|
| Under-specified | Merges different subproblems, may give wrong results |
| Sufficient | Shares results while preserving the exact subproblem meaning |
| Over-specified | Creates many equivalent states, increasing time and memory |

## 6. State meaning determines transitions

Only after defining the state do we construct the transition formula. A DP formulation usually has four components:

1. **State meaning:** what value is stored and what conditions apply.
2. **Base states:** cases whose results are known directly.
3. **Transitions:** how to compute the current state from related states.
4. **Answer:** which state or aggregation of states answers the original problem.

For a minimization problem, if at state \(s\) there is a set of valid actions \(A(s)\), action \(a\) incurs immediate cost \(w(s,a)\) and transitions to the next state \(next(s,a)\), one transition form is:

\[
dp[s]=\min_{a\in A(s)}
\left(w(s,a)+dp[next(s,a)]\right).
\]

For a maximization problem, replace min with max. If the goal is counting ways, we usually sum the counts of the choices. If the goal is feasibility checking, we combine Boolean results.

The state definition must ensure that the action set \(A(s)\), immediate cost, and next state are well-defined. If one needs to read back discarded history to know whether an action is valid, the current state is not sufficient.

## 7. Base states, invalid states, and unreachable states

The following three kinds of states need to be distinguished.

### 7.1. Base states

These are states that can be answered directly without depending on smaller states. For example:

\[
dp[0]=0
\]

for a value maximization problem when no items have been considered yet.

### 7.2. Invalid states

A key may lie within the index domain of the array but not represent a valid subproblem. For example, negative capacity in knapsack is not a valid state. It can be excluded by not creating transitions to it or by assigning an appropriate sentinel value.

### 7.3. Valid but unreachable states

A state may be mathematically meaningful but impossible to generate from the initial state under the transition rules. In a full-table computation, this state may still be allocated but does not contribute to the answer.

One should not equate “unreachable” with “optimal value equals 0.” In counting problems, 0 ways can be a valid result. In minimization problems, unreachable states are often represented by \(+\infty\); in maximization problems, \(-\infty\) or a separate feasibility flag can be used. Sentinel values must be compatible with the combining operation and must not cause overflow during computation.

## 8. DP value depends on the type of question

One state space can store different types of values. The type of question must be identified before choosing the combining operation.

| Objective | Value stored at state | Common combining operation |
|---|---|---|
| Minimization | Minimum cost | min |
| Maximization | Maximum value | max |
| Counting ways | Number of valid ways | Addition |
| Existence check | Whether a solution exists or not | Logical OR |
| Universal check | All choices satisfy | Logical AND |

For example, with the same states representing a prefix and a total amount, the coin change problem can ask for the number of ways to make amount \(x\), the fewest coins to make \(x\), or whether \(x\) can be made at all. The index space may be similar, but the DP value meaning and transitions differ.

Sometimes a state needs to store multiple quantities simultaneously. If we need to find both the minimum cost and the number of paths achieving that minimum cost, we can store:

\[
dp[s]=(bestCost[s],ways[s]).
\]

When combining predecessors, choose the predecessors with smaller cost; if costs are equal, add the number of ways from those predecessors. A pair-valued structure keeps both pieces of information without losing the secondary objective.

## 9. Example: state of Fibonacci

For the Fibonacci sequence:

\[
F(0)=0,\qquad F(1)=1,\qquad
F(n)=F(n-1)+F(n-2)\quad(n\ge2).
\]

We define state \(n\) as the index of the Fibonacci number to compute, and the value at state \(n\) is:

\[
dp[n]=F(n).
\]

Transition:

\[
dp[n]=dp[n-1]+dp[n-2],\qquad n\ge2.
\]

Base states:

\[
dp[0]=0,\qquad dp[1]=1.
\]

Pseudocode computing from small to large:

~~~text
fib(n):
    if n == 0:
        return 0

    dp[0] = 0
    dp[1] = 1

    for i = 2 to n:
        dp[i] = dp[i - 1] + dp[i - 2]

    return dp[n]
~~~

The state space consists of indices \(0,1,\ldots,n\), having \(n+1\) states. Each state after the two base states requires one addition, so the time is \(O(n)\). If the entire table is stored, the memory is \(O(n)\).

Because state \(i\) depends only on the two immediately preceding states, we can keep only the two most recent values to reduce auxiliary memory to \(O(1)\). Memory compression does not change the mathematical meaning of a state; it only changes how values still needed for subsequent transitions are stored.

## 10. Example: paths on a grid

Given a grid with \(R\) rows and \(C\) columns, 0-indexed. Starting at cell \((0,0)\), one may only move right or down.

### 10.1. Counting the number of paths

Define:

\[
dp[r][c]=\text{number of paths from }(0,0)\text{ to }(r,c).
\]

The state consists of two indices: row and column. The coordinates sufficiently determine the current position because subsequent moves depend only on the position and fixed blocked cells.

There is only one way to stand at the starting cell without having taken any steps:

\[
dp[0][0]=1.
\]

To reach \((r,c)\), the last step must come from the cell above \((r-1,c)\) or the cell to the left \((r,c-1)\):

\[
dp[r][c]=dp[r-1][c]+dp[r][c-1].
\]

Only sum predecessor cells that exist and are valid. The first row and first column can be handled with separate boundary conditions. The answer is \(dp[R-1][C-1]\).

The state space has \(RC\) states. Each state is computed in constant time from at most two previous states, so the time is \(O(RC)\). A full table uses \(O(RC)\) memory.

For a 3-row, 4-column grid with no blocked cells:

| \(r\backslash c\) | 0 | 1 | 2 | 3 |
|---|---:|---:|---:|---:|
| 0 | 1 | 1 | 1 | 1 |
| 1 | 1 | 2 | 3 | 4 |
| 2 | 1 | 3 | 6 | 10 |

The value at each cell is the number of ways to reach that cell. The table shows that the state is the coordinate, while the DP value is the number of paths corresponding to that coordinate.

### 10.2. Minimizing path cost

If each cell has a cost \(cost[r][c]\), we can use the same state key but define a different value:

\[
dp[r][c]=\text{minimum cost of a path from }(0,0)
\text{ to }(r,c),
\]

including both the starting cell and the current cell.

Base state:

\[
dp[0][0]=cost[0][0].
\]

For the remaining cells:

\[
dp[r][c]=cost[r][c]+
\min\left(dp[r-1][c],dp[r][c-1]\right),
\]

taking only predecessors within the grid that can be reached. \(+\infty\) can be used for invalid predecessors if the implementation handles this value safely.

The state space still has \(RC\) states, each state having at most two predecessors, so the time is \(O(RC)\). A full table uses \(O(RC)\) memory; if only the final result is needed, a single row can be stored, reducing memory to \(O(C)\).

The two examples above use the same coordinates but have different objectives: one problem counts paths, the other minimizes cost. Therefore, the DP value, combining operation, and base states differ.

If the problem adds a limit on the number of direction changes, the state \((r,c)\) is no longer sufficient. We need to add the number of direction changes or the previous movement direction, because that information affects valid future steps.

## 11. Example: 0/1 knapsack and the meaning of the two dimensions

There are \(n\) items. The \(i\)-th item has weight \(w_i\) and value \(v_i\). Each item can be chosen at most once. The knapsack has capacity \(W\). We want to maximize total value such that total weight does not exceed \(W\).

Define:

\[
dp[i][c]=
\text{maximum value achievable when considering only the first }i
\text{ items and total weight does not exceed }c.
\]

Where:

- \(i\) specifies which items are allowed to be used.
- \(c\) is the allowed capacity.
- The DP value is the maximum total value of a valid subset of items.

Base states:

\[
dp[0][c]=0,\qquad dp[i][0]=0.
\]

When considering the \(i\)-th item, there are two choices:

- Do not choose the item: the value is \(dp[i-1][c]\).
- Choose the item if \(w_i\le c\): the value is \(dp[i-1][c-w_i]+v_i\).

Therefore:

\[
dp[i][c]=
\begin{cases}
dp[i-1][c], & c<w_i,\\
\max(dp[i-1][c],dp[i-1][c-w_i]+v_i), & c\ge w_i.
\end{cases}
\]

Using only row \(i-1\) on the right-hand side ensures each item is chosen at most once. If row \(i\) were mistakenly used, an item could be taken multiple times, turning the problem into the variant that allows repetition.

Pseudocode:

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

return dp[n][W]
~~~

The answer is \(dp[n][W]\). There are \((n+1)(W+1)\) states, and each state performs a constant number of operations, so the time is \(O(nW)\) and table memory is \(O(nW)\).

This is pseudo-polynomial complexity if \(W\) is encoded in binary: the representation length of \(W\) is only \(O(\log W)\). When evaluating complexity in terms of input size, the parameter \(W\) must be stated explicitly.

The two-dimensional table can be compressed into one dimension over capacity, but capacity must be iterated in decreasing order:

~~~text
for each item i:
    for c = W down to weight[i]:
        dp[c] = max(
            dp[c],
            value[i] + dp[c - weight[i]]
        )
~~~

Iterating downward ensures dp[c - weight[i]] still holds the value from the previous row, so each item is used only once. If iterating upward, a newly updated state could be reused in the same pass, turning the problem into the variant that allows choosing an item multiple times.

If dimension \(i\) is dropped, we no longer know which items have been considered. If dimension \(c\) is dropped, we no longer know the capacity limit. Both dimensions carry necessary information.

## 12. Example: longest increasing subsequence

Given a sequence \(A[0],A[1],\ldots,A[n-1]\). We want to find the length of the longest increasing subsequence, where elements are kept in index order but need not be contiguous.

Define:

\[
L[i]=\text{length of the longest increasing subsequence ending exactly at position }i.
\]

The state must specify that the subsequence **ends at i**. Each element by itself forms an increasing subsequence of length 1:

\[
L[i]=1
\]

before considering preceding elements.

If \(j<i\) and \(A[j]<A[i]\), we can append \(A[i]\) to an increasing subsequence ending at \(j\):

\[
L[i]=1+\max_{\substack{0\le j<i\\A[j]<A[i]}}L[j],
\]

with the convention that the maximum of an empty set is 0. The answer is not necessarily \(L[n-1]\), because the longest increasing subsequence can end at any position:

\[
\operatorname{LIS}(A)=\max_{0\le i<n}L[i].
\]

There are \(n\) states. To compute state \(i\), we examine at most \(i\) previous positions. The total number of pairs checked is:

\[
\sum_{i=0}^{n-1}i=\Theta(n^2).
\]

Thus the time is \(O(n^2)\) and memory is \(O(n)\). Another LIS algorithm achieves \(O(n\log n)\) by maintaining an array of best tail values by length. That array has a different state meaning from \(L[i]\); one should not mix the two interpretations in the same formula.

## 13. Multiple ways to define states and reconstructing a solution

One problem can have multiple valid state models. For the grid path problem, one can define:

- \(dp[r][c]\) as the minimum cost from the source to cell \((r,c)\).
- \(costToGo[r][c]\) as the minimum cost from cell \((r,c)\) to the destination.

The two definitions view the same grid from two opposite directions. With DP from the source, initialize at the starting cell and examine predecessors. With DP toward the destination, initialize at the destination cell and examine successor cells. One must not mix the initialization of one direction with the transition formula of the other.

DP values usually give only the optimal answer and do not necessarily reveal the choices that produced that answer. To reconstruct a specific solution, one can additionally store decisions or trace back through predecessor states.

In the knapsack problem, besides the value table, we can store whether item \(i\) was chosen at state \((i,c)\). Or we can trace back by comparing:

- If the value equals \(dp[i-1][c]\), item \(i\) can be skipped.
- If the value equals \(v_i+dp[i-1][c-w_i]\), choose item \(i\) and move back to \((i-1,c-w_i)\).

When multiple choices have the same value, there may be multiple optimal solutions. If only one solution is to be returned, the algorithm needs a consistent tie-breaking rule. Storing extra decisions can increase memory, though it usually does not change the time order if each state stores only a constant amount of information.

## 14. Dependency graph and evaluation order

Each state can be viewed as a vertex of a graph. There is a directed edge from state \(t\) to state \(s\) if computing DP at \(s\) requires the DP result at \(t\).

If the dependency graph has no cycles, it is a directed acyclic graph (DAG). We can compute DP in a topological order so that every dependent-upon state is processed before any state that needs it.

For example, if DP at 2 needs results at 0 and 1, and DP at 3 needs results at 2 and 1, we can compute in the order 0, 1, 2, 3.

In common problems:

- Grid: compute top-to-bottom and left-to-right if each cell depends on the cell above and to the left.
- Knapsack: increase the number of items considered, since row \(i\) depends on row \(i-1\).
- LIS in the form \(L[i]\): increase index \(i\), since \(L[i]\) depends on indices \(j<i\).

If transitions form cycles, a simple ordered DP evaluation may not apply directly. Some problems require fixed-point algorithms, DP on cycles with special structure, or model transformations to restore acyclicity.

### Memoization and tabulation

Two common implementation approaches use the same state meaning.

**Memoization (top-down)** starts from the target state to be answered, recursively calls dependent states, and caches the result once computed:

~~~text
solve(state):
    if state is a base state:
        return baseValue(state)

    if memo contains state:
        return memo[state]

    answer = combine(
        solve(nextState1),
        solve(nextState2),
        ...
    )
    memo[state] = answer
    return answer
~~~

The advantage is that it computes only the states that are requested and reached. This approach is convenient when the candidate space is large but only a small fraction of states can occur. It uses an additional recursion stack.

**Tabulation (bottom-up)** determines an order such that dependent states have already been computed beforehand:

~~~text
initialize base states
for state in dependency-compatible order:
    compute dp[state] from predecessor states
return answer state
~~~

This approach does not need a recursion stack and the evaluation order is usually explicit. However, a dense table may compute unnecessary states as well.

These two approaches do not change the meaning of a state. If top-down and bottom-up produce different results, one should check the state definition, base conditions, transitions, and evaluation order.

## 15. Deriving time and memory from the state space

The time complexity of DP can be estimated as the total cost of processing the states that are actually computed:

\[
T\approx
\sum_{s\in S_{\mathrm{computed}}}
\text{cost of processing state }s.
\]

If there are \(N\) computed states and each state examines at most \(K\) transitions, each taking \(O(1)\), then:

\[
T(N)=O(NK).
\]

When \(K\) is a constant, the time is linear in the number of visited states. If each state iterates over \(O(n)\) choices, that factor must be multiplied in.

| Problem | State | Max number of states | Transitions per state | Typical time |
|---|---|---:|---:|---:|
| Fibonacci | \(i\) | \(O(n)\) | \(O(1)\) | \(O(n)\) |
| Grid paths | \((r,c)\) | \(O(RC)\) | At most 2 | \(O(RC)\) |
| 0/1 Knapsack | \((i,c)\) | \(O(nW)\) | At most 2 | \(O(nW)\) |
| Basic LIS | \(i\) | \(O(n)\) | \(O(n)\) | \(O(n^2)\) |
| LCS | \((i,j)\) | \(O(mn)\) | At most 3 | \(O(mn)\) |
| Visited vertex subset and current vertex | \((M,v)\) | \(O(n2^n)\) | Possibly \(O(n)\) | Possibly \(O(n^2 2^n)\) |

If a state has \(d\) dimensions with sizes \(N_1,\ldots,N_d\) respectively, the maximum number of candidate states is:

\[
N=\prod_{i=1}^{d}N_i.
\]

Adding a dimension can make the number of states grow very rapidly. Therefore, every new dimension must be justified by information needed for the subproblem.

If each state stores a value of \(O(1)\) machine word size, a dense DP table requires \(O(|S|)\) memory. If each value has variable size, the actual representation size must be summed. Besides the table, there may be a recursion stack, state queue, metadata, and input data.

For the knapsack problem, \(O(nW)\) is pseudo-polynomial because it depends on the numeric value \(W\), not just the number of bits needed to represent \(W\). For bitmask states, the number of states can grow exponentially as \(2^n\), even if each state requires only a small amount of work.

## 16. Dense tables and sparse state storage

A multidimensional table is convenient when indices lie in small, contiguous ranges and most states can be used. But if the domain is very large and only a small fraction of states are reachable, a dense table can waste memory.

### Dense table

If the state is \((i,j)\) with \(0\le i\le n\) and \(0\le j\le W\), we can allocate a two-dimensional array. Index access is fast and memory cost is predictable:

\[
O(nW).
\]

### Sparse table or map

If only a small fraction of pairs \((i,j)\) are needed, a map or hash map can be used to store the computed states. Memory is proportional to the number of visited states:

\[
O(|S_{\mathrm{visited}}|).
\]

In return, lookup and allocation incur overhead; traversal order may be less sequential and memory locality worse than an array. If most states are used, a dense table is usually simpler and more efficient.

For example, states of the form \((i,j,k)\) with:

\[
0\le i\le n,\quad 0\le j\le W,\quad 0\le k\le K
\]

have a candidate space of \((n+1)(W+1)(K+1)\) states. But if only a small fraction of combinations are reachable from the initial state, memoization may compute only that fraction. Sparse storage saves memory when state density is low, but does not change the worst-case bound if the algorithm can still visit nearly the entire space.

## 17. Compressing memory without losing meaning

After identifying the right state, one can look for ways to store less while still keeping enough values needed for the future. Compression is correct only when the overwrite order does not destroy old values that are still needed.

### Fibonacci

DP at \(i\) depends only on DP at \(i-1\) and \(i-2\). Thus there is no need to keep the whole array:

~~~text
fib(n):
    if n == 0:
        return 0

    prev2 = 0
    prev1 = 1

    for i = 2 to n:
        current = prev1 + prev2
        prev2 = prev1
        prev1 = current

    return prev1
~~~

Time remains \(O(n)\), while auxiliary memory decreases from \(O(n)\) to \(O(1)\).

### Grid paths

If only the final result is needed, a single row can be stored and updated from left to right:

~~~text
for i = 0 to R - 1:
    for j = 0 to C - 1:
        if i == 0 and j == 0:
            dp[j] = 1
        else:
            from_top = dp[j] if i > 0 else 0
            from_left = dp[j - 1] if j > 0 else 0
            dp[j] = from_top + from_left
~~~

When updating from left to right:

- dp[j] before updating is the value from the row above.
- dp[j-1] after updating is the value on the left in the current row.

By properly understanding the meaning of each cell before and after updating, we preserve the original formula while reducing memory from \(O(RC)\) to \(O(C)\).

### 0/1 Knapsack

The table can be compressed to one dimension over capacity, but capacity must be iterated in decreasing order. If iterated in increasing order, a newly updated state could be reused in the same pass, causing an item to be selected multiple times. The update order is part of correctness, not merely an optimization detail.

Memory should not be compressed before determining dependency relationships and when a value is no longer used. If a state still needed for a later step is overwritten, the algorithm will be wrong.

## 18. Proving correctness from state meaning

A clear state definition helps prove the algorithm. The common proof method is induction on the evaluation order or on subproblem size.

For each state \(s\), we need to prove:

1. **Base case:** base states have correct values according to the definition.
2. **Inductive hypothesis:** dependent states are computed correctly.
3. **Transition step:** the formula considers all valid choices and does not include invalid choices.
4. **Conclusion:** the value computed for the current state matches the defined meaning.
5. **Answer:** the final state or state aggregation returns the correct solution to the original problem.

### Example argument for 0/1 knapsack

With \(dp[i][c]\) being the maximum value when considering the first \(i\) items and capacity not exceeding \(c\), every optimal solution belongs to exactly one of two groups:

- Item \(i\) is not chosen. Then the best value is \(dp[i-1][c]\).
- Item \(i\) is chosen. Then \(w_i\le c\), and the remainder must be the best solution on the first \(i-1\) items with capacity \(c-w_i\), having value \(dp[i-1][c-w_i]+v_i\).

The two groups cover all solutions and the formula takes the larger value. By induction on \(i\), the DP table computes correctly.

If the state had only \(i\) without \(c\), we could not express what capacity the remainder must satisfy. This is why an under-specified state also makes the transition proof incomplete.

## 19. Signs of a poorly defined state

Re-examine the state if you encounter any of the following signs:

- Unable to write the transition formula without reading back the entire history.
- The same state key corresponds to histories with different sets of future choices.
- The transition formula needs many special conditions to patch incorrectly merged cases.
- Unable to state the meaning of the DP value in one clear sentence.
- Base conditions do not match the state definition.
- The evaluation order has unresolved dependencies.
- Dimensionality is too large because the state stores details that do not affect the future.
- DP results are right on small examples but fail when changing input order or edge cases.
- Failure to distinguish an unreachable state from a state with a valid value of 0.
- Counting table cells instead of the number of states actually computed.

Other common mistakes include writing the formula before defining the state, picking the wrong final state, updating in the wrong order during memory compression, forgetting transition costs, and assuming memoization automatically makes the state space small.

A good state does not necessarily have the fewest formal dimensions. It needs enough information to prove transitions correct and be compact enough to compute efficiently.

## 20. State space design procedure

When starting a dynamic programming problem, follow these steps:

1. **Identify the question to answer.** Minimization, maximization, counting ways, or feasibility checking?
2. **Identify decisions and progress.** Which elements, positions, times, or resources have been processed?
3. **Write the state meaning in words.** Use the sentence “DP at ... is ... in the problem ...”.
4. **Find historical information that still affects the future.** Keep only the information needed to determine valid choices and subsequent costs.
5. **Define the domain of each component.** Where do indices start, what are the bounds, and which values are invalid?
6. **Identify base states.** Which subproblems can be answered directly?
7. **Write transitions.** Which state does each choice lead to, and what does it contribute?
8. **Check completeness.** Prove that every valid solution is represented through the transitions.
9. **Check non-redundancy.** See if a dimension can be dropped or storage compressed while retaining enough information.
10. **Count states and transitions.** Compute time and memory from the size of the space that actually needs to be examined.
11. **Determine the evaluation order.** Ensure every dependent-upon state has its result ready before being used.
12. **Test with small examples and edge cases.** Cross-check the state meaning against the algorithm's behavior.

## 21. Self-check exercises

**Question 1.** How do a state and a DP value differ?

**Answer:** The state identifies the subproblem; the DP value is the answer or information stored for that subproblem.

**Question 2.** Why can coordinates \((r,c)\) be sufficient for a grid path problem moving only right or down, yet insufficient when limiting the number of direction changes?

**Answer:** When considering only two monotonic directions, subsequent choices are determined by coordinates. If the number of direction changes is limited, the direction history and number of turns already used affect remaining choices, so more information must be added to the state.

**Question 3.** With DP at \((i,c)\) for 0/1 knapsack, what do the two components \(i\) and \(c\) mean?

**Answer:** \(i\) is the number of first items allowed to be considered; \(c\) is the maximum capacity. The DP value is the maximum total value achievable within those two limits.

**Question 4.** Does a candidate space with 10,000 states mean a top-down algorithm definitely computes all 10,000 states?

**Answer:** No. Top-down with memoization computes only the states that are called and reached from the initial state.

**Question 5.** In the longest increasing subsequence problem, why does DP at \(i\) need to be defined as the subsequence ending exactly at \(i\)?

**Answer:** This definition allows examining a previous last element \(j<i\) with \(A[j]<A[i]\), then appending \(A[i]\). If defined as the best within the prefix, the transition formula would have to be different.

**Question 6.** Why does compressing 0/1 knapsack DP require iterating capacity in decreasing order?

**Answer:** So that values at smaller capacities still belong to the previous item's pass, preventing the current item from being reused multiple times in the same pass.

**Question 7.** How does a valid but unreachable state differ from an invalid state?

**Answer:** A valid state is mathematically meaningful but does not arise from the initial state via transitions. An invalid state does not represent a meaningful subproblem, such as negative capacity in the knapsack problem.

**Question 8.** If a state has at most \(K\) transitions, each transition takes \(O(1)\), and \(N\) states are computed, what bound does the DP time have?

**Answer:** \(O(NK)\). If \(K\) is a constant, the time is \(O(N)\).

**Question 9.** Do top-down and bottom-up change the mathematical meaning of a state?

**Answer:** No. They differ in how states are traversed and stored; the state definition, DP value, and transitions must remain consistent.

**Question 10.** When should sparse state storage be considered?

**Answer:** When the candidate space is large but only a small fraction of states are actually reached. Lookup, allocation, and locality overhead should be weighed against a dense table.

## Conclusion

The state space models the subproblems that dynamic programming needs to solve. Each state must have a clear meaning, retain enough information to determine remaining decisions, and not carry redundant history. After defining the state, determine the stored value, valid domain, base states, and transitions; finally count the number of states and processing cost to derive time and memory. Dense tables, sparse storage, memoization, tabulation, and memory compression are ways to implement that model. A good state definition makes proving correctness and evaluating complexity transparent.
