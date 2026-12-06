# Counting states over subsets, intervals, and multiple parameters

## Learning objectives

After this lesson, you can:

- Determine what information a dynamic programming (DP) state needs to store to fully describe the remaining part of the problem.
- Count the number of states when the state index is a subset, a contiguous interval, or multiple parameters.
- Distinguish the number of states from the number of transitions examined from each state.
- Estimate time by the total work over transitions and estimate memory by the number of stored states.
- Analyze examples of subset DP, the Traveling Salesperson Problem (TSP), interval DP, and multidimensional DP.
- Distinguish the theoretical state space from the number of states actually reached.
- Recognize when sparse tables, memoization, or rolling dimensions can be used to reduce memory.
- Evaluate the impact of parameter bounds and arithmetic size on practical complexity.

## 1. What is a DP state and why must we count it?

Dynamic programming divides a problem into subproblems with states. A state must retain enough information to determine the optimal result, the number of ways, or the value to be computed for the corresponding part of the problem. Once the state and transition relation are identified, complexity can be estimated by counting the number of states to compute and the amount of work to compute each state.

A basic analysis approach is:

\[
\text{Time}
\approx
\text{number of states computed}
\times
\text{average cost to compute one state}.
\]

This is a useful upper bound when the cost per state is uniformly bounded. If the number of transitions varies significantly across states, one should sum directly:

\[
T=\sum_{s\in\mathcal S_{\mathrm{computed}}}
\left(
C_{\mathrm{local}}(s)+
\sum_{t\in Next(s)}C_{\mathrm{transition}}(s,t)
\right),
\]

where \(\mathcal S_{\mathrm{computed}}\) is the set of states actually computed and \(Next(s)\) is the states or choices examined when processing \(s\).

Memory usually depends on the number of states held simultaneously:

\[
S=O\bigl(|\mathcal S_{\mathrm{stored}}|\cdot B_{\mathrm{state}}\bigr),
\]

where \(B_{\mathrm{state}}\) is the storage size for one state value, key, and metadata. In a model where each value occupies a fixed number of memory words, we often write concisely \(O(|\mathcal S_{\mathrm{stored}}|)\).

Three index forms commonly cause the number of states to grow in different ways:

1. **Subset:** a state represents a subset of \(n\) elements, commonly encoded by a bitmask.
2. **Interval:** a state represents a contiguous interval \([l,r]\) in a sequence.
3. **Multiple parameters:** a state is determined by the product of two or more indices, such as \((i,j,k)\).

Counting the domain of each index accurately is the first step in evaluating time and memory.

## 2. State counting procedure

Before writing formulas, answer four questions:

- Which variables identify a state?
- Which values can each variable take?
- Are there any index combinations that are invalid or do not need to be computed?
- Does the algorithm compute the entire state space or only reachable states?

If a state is \(s=(x_1,\ldots,x_m)\), where \(x_i\) has \(N_i\) values, the maximum number of combinations is:

\[
|\mathcal S|\leq\prod_{i=1}^{m}N_i.
\]

Equality holds when every combination is valid. If there are constraints among indices, the number of states can be smaller than this product.

For example, if two indices satisfy \(0\leq j\leq i\leq n\), the number of pairs is not \((n+1)^2\), but rather:

\[
\sum_{i=0}^{n}(i+1)
=\frac{(n+1)(n+2)}{2}
=\Theta(n^2).
\]

The asymptotic order is the same, but the constant factor differs by nearly a factor of two. With more constraints, exact counting can change even the order of growth.

## 3. Subset DP: a space of \(2^n\) sets

Given a set of \(n\) distinct elements. Each element has two choices: belong or not belong to the subset. Therefore, the number of subsets is:

\[
2^n.
\]

If each DP state corresponds to a subset \(S\), the state space has at most \(2^n\) states.

### Encoding subsets with a bitmask

Elements can be numbered from 0 to \(n-1\). An \(n\)-bit integer **mask** represents a subset:

- The \(i\)-th bit is 1 if element \(i\) is in the set.
- The \(i\)-th bit is 0 if element \(i\) is not in the set.

Example for \(n=4\):

| Binary mask | Subset |
|---|---|
| 0000 | \(\varnothing\) |
| 0001 | \(\{0\}\) |
| 0101 | \(\{0,2\}\) |
| 1110 | \(\{1,2,3\}\) |
| 1111 | Entire set |

An array **dp[mask]** has \(2^n\) cells. If each cell holds a constant-size value, memory is:

\[
S(n)=O(2^n).
\]

To iterate over all subsets, a loop typically has the form:

~~~text
for mask = 0 .. (1 << n) - 1:
    process(mask)
~~~

The loop executes \(2^n\) iterations, not counting the work inside.

In implementation, the integer type used to store mask must have at least \(n\) bits. A bit-shift expression such as \(1\ll n\) can overflow or give an incorrect result if \(n\) exceeds the width of the integer type. In that case, a bitset or a multi-word set representation must be used.

### Counting transitions when adding or removing an element

A common transition examines every element not yet in the set:

~~~text
for mask = 0 .. (1 << n) - 1:
    for bit = 0 .. n - 1:
        if bit is not in mask:
            nextMask = mask with bit added
            update(nextMask)
~~~

Each state has at most \(n\) choices. Therefore, the time upper bound is:

\[
T(n)=O(n2^n).
\]

The number of states is \(2^n\), while the number of choice checks can be \(n2^n\). These two numbers should not be confused.

If only elements not yet in mask are examined, the total number of valid transitions across all subsets is:

\[
\sum_{S\subseteq U}(n-|S|)
=n2^{n-1}.
\]

Reason: for each element \(x\), there are exactly \(2^{n-1}\) subsets not containing \(x\), and each such set has one transition adding \(x\). The exact total is still \(\Theta(n2^n)\).

## 4. Subset DP example: the Traveling Salesperson Problem

The Traveling Salesperson Problem (TSP) asks for a minimum-cost tour that visits every city exactly once and returns to the starting city.

Suppose there are \(n\geq2\) cities, numbering the starting city as 0. A dynamic programming state can be defined as:

\[
dp[S][v]
\]

which is the minimum cost of a path starting at city 0, visiting exactly the cities in the set \(S\subseteq\{1,\ldots,n-1\}\), and ending at city \(v\in S\).

The state needs to store both the set of visited cities and the last city. Storing only the set \(S\) is not sufficient, because the continuation cost depends on the ending city.

For each city \(v\neq0\), the base state is:

\[
dp[\{v\}][v]=w(0,v).
\]

States with more than one city are computed by considering the city immediately preceding \(v\).

### Counting the number of states

For each set \(S\), there are \(|S|\) choices for the last city \(v\). The number of valid states is:

\[
\begin{aligned}
N
&=\sum_{S\subseteq\{1,\ldots,n-1\}}|S|\\
&=(n-1)2^{n-2}.
\end{aligned}
\]

Therefore:

\[
N=\Theta(n2^n).
\]

### Counting transitions

To compute **dp[S][v]**, we try the city immediately before \(v\), denoted \(u\in S\setminus\{v\}\):

\[
dp[S][v]
=
\min_{u\in S\setminus\{v\}}
\left(
dp[S\setminus\{v\}][u]+w(u,v)
\right).
\]

Each state has at most \(n-2\) previous choices. Therefore, overall time is bounded by:

\[
T(n)=O(n^2 2^n).
\]

DP table memory is:

\[
S(n)=O(n2^n).
\]

After computing all states, we close the tour by choosing the ending city \(v\) and adding the cost to return to 0:

\[
\min_{v\in\{1,\ldots,n-1\}}
\left(dp[U][v]+w(v,0)\right),
\]

where \(U\) is the set of all non-starting cities.

This example shows that subset states often create exponential complexity. An algorithm may be feasible for small \(n\), but the number of states grows very rapidly as \(n\) increases.

## 5. Counting states over contiguous intervals

In interval DP, a state is determined by two endpoints \(l,r\), usually representing the interval:

\[
[l,r],\qquad 1\leq l\leq r\leq n.
\]

For example:

\[
dp[l][r]
\]

may be the optimal cost to process the interval from position \(l\) to position \(r\).

Not every pair \((l,r)\) in the \(n\times n\) square is valid. Only pairs satisfying \(l\leq r\) are valid.

The number of non-empty intervals is:

\[
\begin{aligned}
N
&=\sum_{l=1}^{n}(n-l+1)\\
&=n+(n-1)+\cdots+1\\
&=\frac{n(n+1)}{2}\\
&=\Theta(n^2).
\end{aligned}
\]

Therefore, the 2D table **dp[n][n]** has \(O(n^2)\) cells, but only about half of the cells correspond to valid intervals.

If empty intervals are allowed or half-open bounds \([l,r)\) are used, the counting formula changes slightly, but the number of states remains \(\Theta(n^2)\).

### Computation order by interval length

An interval state usually depends on shorter intervals. Therefore, it can be computed by length:

~~~text
for length = 1 .. n:
    for left = 1 .. n - length + 1:
        right = left + length - 1
        compute dp[left][right]
~~~

The number of inner-loop iterations when the length equals **length** is \(n-\text{length}+1\). Total number of state computations:

\[
\sum_{\ell=1}^{n}(n-\ell+1)
=\frac{n(n+1)}{2}
=\Theta(n^2).
\]

## 6. Interval DP example: matrix-chain multiplication

Given a chain of \(n\) matrices \(A_1,A_2,\ldots,A_n\). Matrix multiplication is associative, so we can place parentheses in many ways. The goal is to find a parenthesization with the minimum scalar multiplication cost.

Define:

\[
dp[i][j]
\]

as the minimum number of scalar multiplications to compute the product \(A_iA_{i+1}\cdots A_j\).

If \(i=j\), there is only one matrix, so:

\[
dp[i][i]=0.
\]

For \(i<j\), try a split position \(k\) between \(i\) and \(j\):

\[
dp[i][j]
=
\min_{i\leq k<j}
\left(
dp[i][k]+dp[k+1][j]+p_{i-1}p_kp_j
\right),
\]

where the dimensions of matrix \(A_i\) are \(p_{i-1}\times p_i\).

### Number of states

Each state is a valid interval \([i,j]\), so there are:

\[
N=\frac{n(n+1)}{2}=\Theta(n^2)
\]

states.

### Number of transitions

An interval of length \(\ell\) has \(\ell-1\) split positions. Total number of split checks across all intervals is:

\[
\begin{aligned}
R
&=\sum_{\ell=2}^{n}(n-\ell+1)(\ell-1)\\
&=\frac{n(n-1)(n+1)}{6}\\
&=\Theta(n^3).
\end{aligned}
\]

Each transition performs a constant number of operations, so:

\[
T(n)=O(n^3).
\]

The table storing **dp[i][j]** values requires:

\[
S(n)=O(n^2).
\]

This is a classic example of the difference between the number of states and the number of transitions: there are \(\Theta(n^2)\) states, but each state can examine \(O(n)\) split points, leading to \(\Theta(n^3)\) time.

## 7. Multi-parameter states: product of value domains

Many problems require states with two or more indices. If the state is:

\[
dp[i][j][k],
\]

and the value domains have \(N_i,N_j,N_k\) possibilities respectively, the maximum number of states is:

\[
N=N_iN_jN_k.
\]

In general, with \(m\) indices:

\[
N=\prod_{q=1}^{m}N_q
\]

if every combination is valid.

For example, if:

- \(i\) has \(n+1\) values.
- \(j\) has \(m+1\) values.
- \(k\) has \(B+1\) values.

Then the maximum number of states is:

\[
(n+1)(m+1)(B+1)
=\Theta(nmB)
\]

when the parameters are large.

### Example: three-dimensional dynamic programming

Suppose a problem processes two strings and an operation budget. The state could be:

\[
dp[i][j][b],
\]

where:

- \(i\) is the number of leading characters processed from the first string.
- \(j\) is the number of leading characters processed from the second string.
- \(b\) is the remaining or used budget.

If the lengths of the two strings are \(n,m\) and the budget has bound \(B\), the maximum number of states is:

\[
(n+1)(m+1)(B+1).
\]

If each state has at most 3 transitions, time is \(O(nmB)\). If each state must try \(O(B)\) budget choices, time can reach \(O(nmB^2)\). The same number of states with different numbers of transitions leads to different running times.

## 8. Multi-parameter example: the 0/1 knapsack problem

There are \(n\) items, each with a weight and a value. The knapsack has capacity \(W\). Each item may be chosen at most once.

A commonly used state:

\[
dp[i][w]
\]

is the maximum value achievable when considering only the first \(i\) items and total weight does not exceed \(w\).

Let \(weight_i\) and \(value_i\) be the weight and value of the \(i\)-th item, respectively. For \(weight_i\leq w\), the transition formula is:

\[
dp[i][w]
=
\max\left(
dp[i-1][w],
dp[i-1][w-weight_i]+value_i
\right).
\]

If \(weight_i>w\), the item can only be skipped and the value equals \(dp[i-1][w]\).

Index domain:

\[
0\leq i\leq n,\qquad 0\leq w\leq W.
\]

Maximum number of states:

\[
N=(n+1)(W+1)=\Theta(nW).
\]

Each state has two choices:

- Do not take the \(i\)-th item.
- Take the \(i\)-th item, if capacity suffices.

Because each state has a constant number of transitions, time is \(O(nW)\). Memory for the 2D table is also \(O(nW)\).

This is a pseudo-polynomial algorithm: polynomial time in the numerical value \(W\), but not necessarily polynomial in the number of bits needed to represent \(W\). If \(W\) is very large while having a short binary encoding, the DP table may be infeasible.

### Rolling dimensions to reduce memory

The 0/1 knapsack recurrence only needs the previous item's row. A 1D array can be used:

~~~text
dp[0 .. W] = 0

for i = 1 .. n:
    for w = W down to weight[i]:
        dp[w] = max(
            dp[w],
            dp[w - weight[i]] + value[i]
        )
~~~

Iterate **w** in decreasing order so the current item is not used multiple times in the same pass. Time remains \(O(nW)\), while memory drops from \(O(nW)\) to \(O(W)\).

Rolling dimensions changes the number of states stored simultaneously, without changing the number of logical states that must be processed over the whole algorithm.

## 9. Constraints between indices reduce the number of states

The product of domains formula is an upper bound. If indices are related, the number of valid states can be significantly smaller.

### Example: ordered indices

If state **dp[i][j]** is only valid when \(0\leq j\leq i\leq n\), the number of states is:

\[
N=\sum_{i=0}^{n}(i+1)
=\frac{(n+1)(n+2)}{2}.
\]

If a square matrix is allocated, we may reserve \(O(n^2)\) cells even though some cells are unused. If a sparse table is stored or only valid pairs are stored, the number of entries can be close to the true number of states.

### Example: sum of components not exceeding a budget

Suppose a state has three non-negative indices \((i,j,k)\), with the constraint:

\[
i+j+k\leq B.
\]

If each individual index can range from 0 to \(B\), the domain product gives an upper bound of \((B+1)^3\). However, the number of valid triples is:

\[
\binom{B+3}{3}=\Theta(B^3).
\]

Here the asymptotic order is still \(B^3\), but the constant factor is smaller. With more constraints or sparser domains, the difference can be larger.

## 10. Theoretical state space and reachable states

Not every DP algorithm computes every state in the index domain.

There are two common implementation approaches:

- **Tabulation (bottom-up):** usually iterates over a structured table and computes many or all valid states.
- **Memoization (top-down):** computes a state only when it is called from the initial state, then caches the result to avoid recomputation.

Let:

- \(N\) be the total number of valid states by definition.
- \(R\) be the number of states actually reachable from the root state.

We always have:

\[
R\leq N.
\]

With a dense table, memory is usually \(O(N)\). With memoization and a hash table, data memory can be \(O(R)\), plus the overhead of the lookup structure and recursion stack.

Top-down time also depends on the number of reachable states and the transitions traversed from them. However, each hash table lookup has an expected cost, and managing recursion has its own overhead. One should not conclude that top-down is always faster than bottom-up just because it can skip unreachable states.

### When is a sparse table beneficial?

A sparse table is appropriate when:

- The theoretical state space is very large.
- Only a small fraction of states are reachable.
- State keys can be stored compactly and looked up efficiently.
- Hash table overhead does not overwhelm the memory saved.

If nearly all states are computed, a contiguous array usually saves metadata and has better memory locality.

## 11. Counting transitions: work inside the state loop

After counting states, we must check how many choices one state has to try.

Let \(deg(s)\) be the number of transitions examined from state \(s\). If each transition costs \(O(1)\), total time is:

\[
T=O\left(
|\mathcal S_{\mathrm{computed}}|
+\sum_{s\in\mathcal S_{\mathrm{computed}}}deg(s)
\right).
\]

If every state has at most \(q\) transitions, we have a simple bound:

\[
T=O(Nq).
\]

Some common patterns:

| State form | Number of states | Max transitions per state | Typical time bound |
|---|---:|---:|---:|
| One subset mask | \(2^n\) | \(O(n)\) | \(O(n2^n)\) |
| Subset and last element | \(O(n2^n)\) | \(O(n)\) | \(O(n^2 2^n)\) |
| Interval \([l,r]\) | \(O(n^2)\) | \(O(n)\) split points | \(O(n^3)\) |
| Two indices \((i,j)\) | \(O(nm)\) | \(O(1)\) | \(O(nm)\) |
| Three indices \((i,j,k)\) | \(O(nmB)\) | \(O(B)\) | \(O(nmB^2)\) |

The table shows typical patterns, not mandatory rules. One must count the choices accurately in the specific problem.

## 12. Number of states, time, and memory are three different quantities

A DP table with \(N\) states does not automatically have \(O(N)\) time, because each state may examine multiple transitions. Conversely, an algorithm may process \(N\) states while keeping only a few rows or layers at a time.

It is necessary to distinguish:

- **Number of logical states:** the number of distinct subproblems defined.
- **Number of computed states:** the number of states that a run actually processes.
- **Number of simultaneously stored states:** the number of DP values that must be kept at the same time.
- **Number of transitions:** the total number of choices or edges in the state graph examined.

For example, 0/1 knapsack has \(O(nW)\) logical states. The 2D version stores \(O(nW)\) values at once. The 1D rolling version still processes layers of states for each \(i\), but stores only \(O(W)\) values simultaneously.

For subset DP, if states depend on smaller sets and need to be accessed later, rolling memory can be harder. Dependency order must be checked before discarding a layer of data.

## 13. Practical memory estimation

Big-O analysis usually assumes each DP cell holds a constant-size value. This may not hold if values are very large integers, strings, sets, or complex objects.

If there are \(N\) states and each value occupies \(B\) bytes on average, the payload needs approximately:

\[
M_{\mathrm{payload}}=NB.
\]

If a hash table is used, keys, buckets, pointers, and load factor must be added. If a contiguous array is used, capacity and data type must be accounted for. If big integers are used, the size per value depends on the number of bits of the result.

For example, a DP table of \(2^n\) cells where each cell is an 8-byte integer needs at least:

\[
8\cdot2^n\text{ bytes}
\]

for the payload, excluding memory management overhead.

Some reference values:

| \(n\) | \(2^n\) states | Payload if each state is 8 bytes |
|---:|---:|---:|
| 10 | 1,024 | 8 KiB |
| 20 | 1,048,576 | 8 MiB |
| 25 | 33,554,432 | 256 MiB |
| 30 | 1,073,741,824 | 8 GiB |

The table shows that an exponential number of states grows very rapidly. Practical memory limits can make a subset DP algorithm infeasible before time becomes the bottleneck.

## 14. How to choose a state representation

A good representation needs enough information for transitions without keeping redundant data.

When designing, check:

- Can two different histories be merged into the same state if all future decisions depend only on the retained information?
- Is it necessary to store both the subset and the last element, or is the subset alone enough?
- For interval DP, is it necessary to store both endpoints or can a boundary index be used?
- For multi-parameter DP, can any index be inferred from the remaining indices?
- Can the state be encoded into an integer or bitmask to reduce overhead?
- Can values be stored layer by layer or with rolling dimensions while still preserving all dependent states?

Merging two non-equivalent states can break correctness. Conversely, keeping too much information increases the number of states and memory unnecessarily.

### Example: why does TSP need to store the last city?

Two paths may have visited the same set of cities \(S\), yet ended at different cities. The cost to continue to city \(v\) depends on the last city of the preceding path. Therefore, a state with only the mask is not enough to determine the optimal cost of the remaining part. An extra **last** index is needed.

This is why the number of TSP states is \(O(n2^n)\), not just \(O(2^n)\).

## 15. Computation order and dependency relations

A DP can only be computed correctly if dependent states already have results before the current state is used.

- Subset DP is usually computed in increasing order of the number of 1-bits, or in a topological order of transitions.
- Interval DP is usually computed in increasing order of interval length.
- Multi-parameter DP is usually traversed in an order of indices such that every predecessor state has already been computed.

Traversal order also affects the ability to roll memory. If states in layer \(i\) depend only on layer \(i-1\), two layers can be kept. If they depend on many older layers, those layers must be kept or the recurrence must be restructured.

### Example with interval DP

In matrix-chain multiplication, **dp[i][j]** depends on **dp[i][k]** and **dp[k+1][j]**, both of which are shorter intervals than \([i,j]\). Therefore, iterating in increasing order of length guarantees that sub-intervals have already been computed.

If one iterates arbitrarily over **i** or **j**, uninitialized cells may be accessed.

## 16. Optimizing the number of states and transitions

There are two different optimization directions:

1. Reduce the number of states to compute or store.
2. Reduce the number of transitions to examine in each state.

Some techniques:

- Eliminate unreachable states by checking validity conditions.
- Use a sparse table when reachable states are much fewer than the whole space.
- Compress states by dropping derivable indices.
- Use bitmasks and bitwise operations to check or update subsets.
- Exploit monotonicity or structure of the transition function to reduce split points.
- Roll dimensions if only previous layers are needed.
- Store predecessors instead of copying the entire path at each state.

For example, matrix-chain interval DP has \(O(n^2)\) states and \(O(n)\) split points per state. If a problem has additional mathematical properties that restrict the set of split points or optimize the minimum search, time can decrease while the number of states remains unchanged. This shows that transition optimization and state optimization are two separate issues.

## 17. Limitations of state-count analysis

Counting states is foundational, but the following factors still need to be considered:

- **Non-constant transition cost:** a transition may need to copy strings, compare sets, or perform big-number operations.
- **Big-number arithmetic:** adding, multiplying, or comparing large integers is not necessarily \(O(1)\).
- **Sparse tables:** lookups have overhead and performance depends on the data structure.
- **Computing reachable states:** memoization can skip many states, but function call and table lookup costs must be accounted for.
- **Output memory:** storing a full path or solution may require additional memory beyond the DP value table.
- **Parallelizability:** many states in the same layer may be independent, but memory for concurrent tasks and synchronization must be accounted for.
- **Parameter bounds:** pseudo-polynomial DP may be infeasible when a numerical parameter is very large.

A good report should clearly state the cost model being used, rather than just writing the number of cells in the table.

## 18. Procedure for analyzing a new DP problem

When encountering a dynamic programming problem, proceed as follows:

1. **Define the state in words:** explain precisely which subproblem each state represents.
2. **List the indices:** subset, interval endpoints, position, budget, count, or other parameters.
3. **Count value domains:** compute the number of values for each index.
4. **Apply constraints:** eliminate invalid combinations and count valid states.
5. **Identify root and target states:** avoid computing unnecessary regions.
6. **Write transitions:** identify every choice to examine from a state.
7. **Count total transitions:** use a sum over states if the number of choices is non-uniform.
8. **Compute time:** sum initialization, transition, lookup, and solution reconstruction costs.
9. **Compute memory:** distinguish logical states, simultaneously stored states, and size per value.
10. **Examine optimization options:** sparse tables, rolling dimensions, bitmasks, state compression, or transition optimization.
11. **Check parameter ranges:** especially for DP with pseudo-polynomial or exponential complexity.
12. **State assumptions:** number types, encoding, data size, and storage structure.

## 19. Common pitfalls

- **Counting the product of domains while forgetting constraints.** Interval DP has only pairs \(l\leq r\), not all pairs.
- **Equating the number of states with time.** One state may try many transitions.
- **Counting states while forgetting an auxiliary index.** TSP needs both the visited set and the last city.
- **Assuming every theoretical state is computed.** Memoization may compute only reachable states.
- **Assuming unreachable states occupy no memory in all implementations.** A dense table may still allocate all cells.
- **Confusing rolling dimensions with reducing the number of logical states.** Rolling dimensions mainly reduces the number of values stored simultaneously.
- **Ignoring value size.** Big integers, strings, and dynamic structures increase storage per state.
- **Mistaking \(O(nW)\) as polynomial under all encodings of \(W\).** This can be pseudo-polynomial complexity.
- **Using an inappropriate traversal order.** Dependent states may not have been computed yet.
- **Omitting solution reconstruction memory.** Storing predecessors or full paths can add extra cost.

## 20. Self-check

### Question 1

A DP has one state for each subset of an \(n\)-element set. What is the maximum number of states?

**Answer:** \(2^n\), because each element has two choices: belong or not belong to the subset.

### Question 2

An interval DP has states \([l,r]\), with \(1\leq l\leq r\leq n\). How many non-empty states are there?

**Answer:** \(n(n+1)/2=\Theta(n^2)\), because for each \(l\), there are \(n-l+1\) choices for \(r\).

### Question 3

A DP has \(O(n^2)\) states and each state tries \(O(n)\) split points. What is the time complexity?

**Answer:** \(O(n^3)\), because there are at most \(O(n)\) transitions per state.

### Question 4

0/1 Knapsack has table **dp[i][w]** with \(n\) items and capacity \(W\). Can memory be reduced to \(O(W)\) while keeping \(O(nW)\) time?

**Answer:** Yes. Use a 1D array and iterate weight in decreasing order to avoid reusing the current item. The number of logical states across the entire process remains \(O(nW)\), but only \(O(W)\) values are kept at once.

### Question 5

TSP uses state \((S,v)\). Why not use only \(S\)?

**Answer:** The continuation cost depends on the last city of the path. Two paths visiting the same set of cities but ending at different cities have different continuation costs, so \(v\) must also be stored.

## Conclusion

State counting is a foundational step in analyzing dynamic programming, but the index structure must be counted accurately. Subsets typically create \(2^n\) states; contiguous intervals create \(n(n+1)/2=\Theta(n^2)\) states; multiple parameters typically create a product of value domains, which can shrink when constraints exist. Time also depends on the number of transitions examined from each state, while memory depends on the number of values stored simultaneously and the size of each value. Distinguishing theoretical states from reachable states, dense tables from sparse tables, and logical states from simultaneously stored cells helps properly evaluate an algorithm's scalability.
