# Cost as state count times transition cost under valid conditions

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. We also consider lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Dynamic Programming** chapter. A common estimate is: the time of dynamic programming equals the number of states times the transition cost. This formula is very useful, but only holds when we count the number of computed states accurately, each state is processed a bounded number of times, and the costs of enumerating as well as evaluating transitions are fully accounted for.

A more general formula is:

\[
T=\sum_{s\in\mathcal S_{\mathrm{computed}}} C(s)
\]

Where \(\mathcal S_{\mathrm{computed}}\) is the set of states actually computed and \(C(s)\) is the total cost of processing state s, including enumerating choices or predecessor states, reading stored values, computing candidates, and writing the result.

If every state has processing cost at most C and S states are computed, we have:

\[
T=O(SC)
\]

To conclude \(\Theta(SC)\), one must also prove there are enough states and each state genuinely incurs cost of that same order. In many problems, only the upper bound \(O(SC)\) is what we need or can prove.

## 1. Dynamic programming consists of states and transitions

Dynamic programming solves a problem by representing subproblems as **states**. Each state contains enough information to determine the remaining part of the problem and the result to store. A **transition** describes how to compute the value of the current state from one or more other states.

For example, for the problem of finding Fibonacci numbers:

\[
F(0)=0,\quad F(1)=1
\]

\[
F(i)=F(i-1)+F(i-2),\quad i\geq 2
\]

The state is the index i. There are n+1 states if computed from 0 to n. Each non-base state only reads the two previous states, performs one addition, and stores the result.

If a table is used and each state is computed once, the time is \(\Theta(n)\). We can express this as the number of states times the maximum number of transitions per state:

\[
S=n+1,\qquad C=O(1)
\]

\[
T=O(SC)=O(n)
\]

### 1.1. A state is not just a cell in a table

A state is an information configuration of a subproblem. It can be represented by:

- A single index, such as \(dp[i]\).
- A pair of indices, such as \(dp[i][j]\).
- A tuple of multiple parameters, such as \(dp[i][w][k]\).
- A vertex, subset, bitmask, or system configuration.
- A composite key in a hash table or dictionary.

The number of variables used to describe a state does not by itself determine the number of states. If a state has the form \((i,j)\), with i having n values and j having m values, the maximum number of combinations is nm. If a state has three components with domain sizes n, m, and q, the product n m q is an upper bound on the number of combinations, though many combinations may be invalid or unreachable.

### 1.2. Transitions are work that must be counted

A state may have a few simple transitions, or may need to examine thousands of choices.

For example:

\[
dp[i]=\min_{1\leq j\leq i}\{dp[i-j]+cost(j)\}
\]

To compute dp[i], the algorithm examines i choices of j. If each choice is processed in \(O(1)\), the cost of state i is \(O(i)\), not \(O(1)\).

For i from 1 to n, the total number of choices is:

\[
1+2+\cdots+n=\Theta(n^2)
\]

There are n states, yet one cannot say the time is \(O(n)\) just because each state is computed once. One must multiply the number of states by the number of transitions examined per state, or sum the transitions directly.

## 2. Counting the number of states S

The first step is to identify the set of states and the number of states actually computed.

Suppose a state has the form:

\[
dp[i_1,i_2,\ldots,i_d]
\]

and the j-th component has \(r_j\) valid values. The maximum number of combinations is:

\[
S_{\max}=\prod_{j=1}^{d}r_j
\]

This is an upper bound if we iterate over the entire table. The number of valid or reachable states may be smaller.

### 2.1. One-dimensional example

If dp[i] is defined for \(0\leq i\leq n\), the number of states is n+1, hence:

\[
S=\Theta(n)
\]

### 2.2. Two-dimensional example

If dp[i][j] is defined with \(0\leq i\leq n\) and \(0\leq j\leq m\), the number of states in the full table is:

\[
S=(n+1)(m+1)=\Theta(nm)
\]

If m = n, the number of states is \(\Theta(n^2)\). If m is a constant independent of n, the number of states is only \(\Theta(n)\).

### 2.3. Three-dimensional example

If state dp[i][j][k] has three domains of sizes n+1, m+1, and q+1 respectively, the full table has:

\[
S=(n+1)(m+1)(q+1)=\Theta(nmq)
\]

One should not automatically call this \(O(n^3)\) unless m and q are of the same order as n. When parameters are independent, keeping them in the expression makes the conclusion more accurate.

### 2.4. Valid states and reachable states

Three sets can differ:

1. All index combinations that can be formed.
2. States that are valid according to the problem definition.
3. States actually computed by the algorithm during execution.

Bottom-up typically iterates over a predetermined table region, which may include unnecessary states if the iteration domain is not optimized. Top-down with memoization typically computes only the states called from the initial state.

When using the formula \(O(SC)\), state clearly whether S is the number of combinations in the table, the number of valid states, or the number of states actually computed. If a tight bound for a specific implementation is desired, one must count the exact set that the implementation traverses.

## 3. Counting transitions and processing cost per state

Let \(E_s\) be the set of transitions or choices that the algorithm examines when computing state s. If each transition has cost \(c_e\), the cost of the state is:

\[
C(s)=C_{\mathrm{base}}(s)+\sum_{e\in E_s}c_e
\]

Where \(C_{\mathrm{base}}(s)\) includes checking, value initialization, lookup, and result writing costs not counted inside the transitions.

Total time is:

\[
T=\sum_{s\in\mathcal S_{\mathrm{computed}}}C(s)
\]

If each state has at most C transitions, each transition costs \(O(1)\), and the base cost is also \(O(1)\), we deduce:

\[
T=O(SC)
\]

If the number of transitions varies across states, the summation formula is usually more accurate:

\[
T=O\left(S+\sum_s |E_s|\right)
\]

assuming each transition is processed in constant time.

### 3.1. Having C in a formula does not mean having C transitions

A formula can be written compactly using a min or max operation over a set of choices. The actual cost depends on the implementation:

- Iterating over all choices: the number of transitions equals the number of choices examined.
- Using a data structure to query extrema: may reduce the number of operations, but each operation on the structure has its own cost.
- Using preprocessing or auxiliary tables: cost is shifted to another phase, which must be summed.
- Using a closed-form formula: may avoid iterating over transitions, but requires proof and accounting for arithmetic cost.

For example, the expression:

\[
dp[i]=\min_{j<i}\{dp[j]+w(j,i)\}
\]

has i−1 candidates at state i. If iterated over in full, the total number of transitions is:

\[
\sum_{i=1}^{n}(i-1)=\Theta(n^2)
\]

If there is a data structure that speeds up min queries under special conditions, complexity can decrease. However, one must then analyze the data structure and the new number of update/query operations.

### 3.2. The cost of a transition can be greater than O(1)

Suppose each transition builds a new string by concatenating two strings of length at most L. If concatenation copies characters, the cost of one transition can be \(O(L)\), not \(O(1)\).

If there are S states and at most C transitions per state, the time bound is then:

\[
T=O(SCL)
\]

Similarly, if a transition copies an array of size k, sorts a list of candidates, or performs an operation on big integers, that cost must be included in the model.

The formula state count times transition count gives the right time bound only when the cost of each individual transition has been accounted for.

## 4. Conditions for using the O(S·C) formula

The formula \(O(SC)\) relies on several assumptions. Before applying it, check the following conditions.

### 4.1. Each state is computed a bounded finite number of times

In bottom-up, traversing each cell once usually satisfies this condition. In top-down, memoization is needed so that an already computed state is reused instead of re-solved.

Without memoization, the same state can be recomputed along many paths in the call tree. Then, the number of call nodes can be much larger than the number of distinct states.

### 4.2. The number of transitions per state has a known bound

If each state examines at most C choices, C must be expressed in terms of input parameters. C must not be called a constant if the number of choices grows with n.

For example, if state i examines every j from 0 to i, the number of transitions at state i is O(i), and the maximum C is O(n). With n states, a simple bound is O(n²).

### 4.3. The cost of each transition must be fully accounted for

Reading a fixed-width integer can be treated as \(O(1)\) in the RAM model. However, copying an array, concatenating strings, traversing a list, or computing on integers with thousands of bits may not be constant time.

If a transition operation costs D, the appropriate bound is \(O(SCD)\), plus auxiliary costs.

### 4.4. Do not omit initialization and storage costs

Initializing a table of S cells usually takes \(O(S)\) time if a default value must be written to every cell. Memo lookup, key management, state allocation, and storing results also have costs.

If C is at least 1 and each state has a constant number of operations, \(O(S)\) is usually absorbed into \(O(SC)\). However, if there are states with no transitions, or C is defined solely as the number of successful transitions, the base cost must be stated separately.

### 4.5. Evaluation order must ensure dependent states are ready

Bottom-up needs to traverse in topological order of the dependency graph or in an appropriate index order. Top-down needs to ensure base states and recursion rules do not create unhandled dependency cycles.

Counting states and transitions does not replace proving that the evaluation order yields the correct result.

## 5. Example 1: Fibonacci with memoization

Recurrence:

\[
F(0)=0,\quad F(1)=1
\]

\[
F(n)=F(n-1)+F(n-2)
\]

If naive recursion without caching results is used, the same state such as F(n−2) can be recomputed many times. The call tree has a number of nodes growing exponentially.

Using memoization:

~~~text
FIB(n):
    if n <= 1:
        return n

    if memo[n] is computed:
        return memo[n]

    memo[n] = FIB(n - 1) + FIB(n - 2)
    return memo[n]
~~~

There are n+1 states from 0 to n. Each non-base state makes at most two child calls; already-computed calls just look up the table.

Therefore:

\[
S=\Theta(n),\qquad C=O(1)
\]

and:

\[
T(n)=O(n)
\]

Memo memory is \(O(n)\), and recursion stack depth is \(O(n)\). If bottom-up is used and only the two previous values are kept, time remains \(O(n)\) while auxiliary memory can be \(O(1)\).

The decisive point is that memoization causes each state to be expanded only once. If the memo check is omitted, the formula state count times transition count no longer describes the actual number of calls.

## 6. Example 2: 0/1 Knapsack problem

There are n items. Item i has weight \(w_i\) and value \(v_i\). The knapsack has maximum capacity W. Each item can only be chosen or not chosen.

Let:

\[
dp[i][c]
\]

be the maximum value achievable when considering the first i items with capacity c.

Base condition:

\[
dp[0][c]=0
\]

For item i:

\[
dp[i][c]=
\begin{cases}
dp[i-1][c], & c<w_i\\
\max(dp[i-1][c],dp[i-1][c-w_i]+v_i), & c\geq w_i
\end{cases}
\]

There are at most \((n+1)(W+1)=\Theta(nW)\) states. Each state examines at most two choices: skip the item or take the item. Each choice requires a constant number of operations and table accesses in the RAM model.

Therefore:

\[
S=\Theta(nW),\qquad C=O(1)
\]

\[
T(n,W)=O(nW)
\]

If implemented by iterating over the full table and computing each cell with a fixed number of operations, the time is typically \(\Theta(nW)\).

### 6.1. Why is this pseudo-polynomial time?

W is the numeric value of capacity, not the number of bits used to represent W. The binary representation length of W is only \(\Theta(\log W)\).

If W is very large yet represented in few bits, an \(O(nW)\) algorithm can take a very long time. Thus, this is a pseudo-polynomial algorithm: polynomial time in the numeric value W, but not necessarily polynomial in the input encoding length.

When reporting complexity, write \(O(nW)\); do not simplify to \(O(n)\) unless W is a constant.

### 6.2. Optimizing memory down to O(W)

We can use a one-dimensional array dp[c]. When processing each item, iterate c in decreasing order:

~~~text
KNAPSACK-01(weights, values, n, W):
    dp[0 .. W] = 0

    for i = 1 to n:
        for c = W down to weights[i]:
            dp[c] = max(
                dp[c],
                dp[c - weights[i]] + values[i]
            )

    return dp[W]
~~~

Iterating c downward ensures dp[c - w_i] is still the result from previous items, so each item is used only once. If iterating upward, a newly updated value could be reused in the same pass, turning the problem into unbounded knapsack.

The number of updates is still at most n(W+1), so time is \(O(nW)\), while table memory drops to \(O(W)\).

This is an example showing that space optimization does not necessarily change the number of logical states or the time order, but can change how state layers are stored.

## 7. Example 3: Longest common subsequence (LCS)

Given two strings X of length m and Y of length n. Find the length of the longest common subsequence.

Let \(dp[i][j]\) be the LCS length of the two prefixes X[0..i−1] and Y[0..j−1].

Base conditions:

\[
dp[i][0]=0,\qquad dp[0][j]=0
\]

State transition:

\[
dp[i][j]=
\begin{cases}
dp[i-1][j-1]+1,&X[i-1]=Y[j-1]\\
\max(dp[i-1][j],dp[i][j-1]),&X[i-1]\ne Y[j-1]
\end{cases}
\]

There are \((m+1)(n+1)=\Theta(mn)\) states. Each state compares two characters and reads at most two predecessor dp cells (or one diagonal cell when the two characters are equal), which is \(O(1)\) cost if array access and character comparison are constant time.

Therefore:

\[
T(m,n)=O(mn)
\]

A full table uses \(O(mn)\) memory. If only the length is needed, two consecutive rows can be stored to reduce memory to \(O(\min(m,n))\), while time remains \(O(mn)\).

If the resulting subsequence needs to be traced back, additional information must be stored or an appropriate traceback technique used. Memory and time costs for reconstructing the result must be accounted for separately according to output requirements.

### 7.1. Comparing LCS with knapsack

| Problem | Number of states | Max transitions per state | Time |
|---|---:|---:|---:|
| 0/1 Knapsack | \(\Theta(nW)\) | 2 | \(O(nW)\) |
| LCS | \(\Theta(mn)\) | At most 2 predecessor dp values | \(O(mn)\) |

The number of transitions per state is constant, yet the number of states can be the product of multiple input parameters. That is why complexity is not necessarily just O(n).

## 8. Example 4: Longest path in a directed acyclic graph

For a directed acyclic graph (DAG), we can compute the length of the longest path ending at each vertex.

Let \(dp[v]\) be the weight of the longest path ending at v. Initialize \(dp[v]=0\) for vertices allowed as starting points and \(-\infty\) for the remaining vertices; equivalently, one can add a super-source with weight-0 edges to every vertex. For each edge \(u\to v\):

\[
dp[v]=\max(dp[v],dp[u]+w(u,v))
\]

We process vertices in topological order. Each vertex is a state, and each edge is examined when updating the target vertex.

Let V be the number of vertices and E be the number of edges. The number of states is V. However, the number of transitions from state u depends on the out-degree of u. The total number of transitions across all vertices is:

\[
\sum_{u\in V}\deg^+(u)=E
\]

If each edge is processed in \(O(1)\), total time is:

\[
T(V,E)=O(V+E)
\]

One should not multiply V by the maximum out-degree if the exact total number of edges can be counted. The bound \(O(V\cdot \Delta)\), where \(\Delta\) is the maximum out-degree, is an upper bound that may be true but is usually looser than \(O(V+E)\).

This example yields the general formula in terms of the state graph:

\[
T=O(|\mathcal S|+|\mathcal E|)
\]

if each state and each transition edge is processed in constant time.

## 9. When transition cost differs across states

Suppose each state s has \(c(s)\) transitions, each costing \(O(1)\). Then:

\[
T=O\left(S+\sum_s c(s)\right)
\]

If a few states have far more transitions than others, using this sum is usually more accurate than multiplying S by the maximum number of transitions.

For example, in a sparse graph, most vertices have low degree and the sum of out-degrees equals E. Transition traversal time is O(E), not always requiring O(VΔ) if E is smaller.

### 9.1. Average bounds do not replace sum bounds

If on average each state has C transitions, the total number of transitions is SC by definition of the average. However, when the cost of some states is especially large, check whether the average calculation included all states and whether any non-transition costs were omitted.

To prove a worst-case bound, one can use:

\[
\sum_s c(s)\leq S\cdot \max_s c(s)
\]

This is a general upper bound. If the exact sum of transitions is known or a tighter bound exists, use that information.

### 9.2. Transitions may generate multiple duplicate candidates

A state can be produced from multiple predecessors. If the algorithm enumerates all predecessors, every edge or choice still has to be counted. The fact that multiple choices lead to the same target state does not mean they are free.

Conversely, if we can merge duplicate choices before processing, the actual number of transitions can decrease. One must analyze the exact implementation, not just count the final distinct states.

## 10. Top-down and bottom-up: different numbers of computed states

Two dynamic programming implementation styles can compute different sets of states.

### 10.1. Top-down with memoization

Top-down starts from the target state to be answered, recursively calls dependent states, and caches the result once computed.

Advantages:

- Computes only the states actually visited from the initial query state.
- Can save work if most of the table is unreachable.
- Transition formulas are often close to the natural recursive definition.

Important condition: every computed state must be identified and stored. If memo lookup is inefficient or state keys are built by copying large data, key creation and lookup costs must be counted.

If the number of reachable states is R and each state examines at most C transitions costing D, the time has the form:

\[
O(RCD)
\]

plus initialization and lookup costs.

### 10.2. Bottom-up

Bottom-up determines an evaluation order for states and fills the table from base states up to the target state.

Advantages:

- Avoids recursion call overhead.
- Predictable memory layout and access order.
- Can optimize storage by keeping only the most recent dependency layers.

If iterating over the entire table of S states, time depends on the total number of transitions examined across the entire table. Unnecessary states still incur cost if the loops traverse them.

### 10.3. Comparison

| Aspect | Top-down with memo | Bottom-up |
|---|---|---|
| State set | Usually reachable states | Usually the traversed table domain |
| Avoiding recomputation | Via memoization | Each cell traversed in order |
| Overhead | Recursion, memo lookup, and management | Loops, table initialization |
| Dependency order | Follows recursive calls | Must choose topological or valid order |
| Memory optimization | Stores reached states | Can compress layers if dependencies allow |

Neither approach is always faster. If the table is dense and almost every state is needed, bottom-up usually has lower management overhead. If the state space is very sparse, top-down with memo can avoid computing many unnecessary cells.

## 11. When state count times transition count is no longer enough

The formula \(O(SC)\) can be wrong or overly optimistic if the following costs are ignored.

### 11.1. Not caching results so states are recomputed

A state can be called from multiple parent states. Without memoization, the same subproblem is solved repeatedly. Then the number of calls no longer equals the number of distinct states.

The fix is to count the actual call tree, or add memoization and then analyze the number of distinct states and transitions.

### 11.2. Number of choices grows with state size

If state i examines i choices, C is not a constant. With n states, total transitions can be \(\Theta(n^2)\).

One should not write “each state has one transition” merely because the recurrence has a single min or max expression. One must count the number of values in the domain of the min/max operation.

### 11.3. Cost per transition is non-constant

A transition might:

- Copy a string or array.
- Construct a complex object.
- Search in a data structure.
- Sort a set of candidates.
- Perform an operation on big integers.
- Iterate over a list or subset.

If each transition costs D, D must be multiplied or added into the total.

### 11.4. Building state keys takes time

Top-down often uses tuples, strings, or composite structures as memo keys. If building and hashing a key takes O(d) for d components, or copying a string of length L, lookup cost is not necessarily O(1).

The RAM model usually treats operations on fixed-size keys as constant time. For keys whose size grows with the input, they must be accounted for separately.

### 11.5. Arithmetic on big integers

If dp values can contain O(n) bits, addition or comparison is no longer \(O(1)\) in the bit model. Then, arithmetic cost depends on representation length.

For example, adding two L-bit integers costs \(O(L)\) in the basic bit-operation model. If each state performs C big-integer additions, the time bound can be \(O(SCL)\).

### 11.6. Traceback and solution reconstruction

Computing the optimal value may only require storing one integer per state. However, reconstructing the solution may require storing decisions, tracing back through the table, or building a result list.

If k elements must be output, writing the result alone requires \(\Omega(k)\) time. Distinguish value computation time, traceback time, and solution output time.

## 12. Dynamic programming memory: state count does not automatically equal peak memory

If one value is stored per state, table memory is usually O(S). However, this is only the state storage portion.

Total memory may also include:

- Memo table or dp array.
- Recursion stack.
- Transition lists or auxiliary structures.
- Input and output data.
- Intermediate objects created during transitions.
- Parent or decision tables used for traceback.

If each state stores a fixed-size value, the table uses O(S). If each state stores a string or subset of size depending on n, memory can be O(Sn) or larger.

### 12.1. Memory compression requires proving dependencies

Memory can be reduced if the current state depends only on a few previous layers.

For example, Fibonacci only needs two previous values. 0/1 Knapsack can be compressed from a two-dimensional table to one dimension if capacity is iterated in decreasing order. LCS only needs two rows if only the length is required.

Memory compression does not automatically reduce the number of logical states or transitions to examine. Thus, time may remain O(SC) while memory drops significantly.

### 12.2. Sparse tables and dense tables

If only a small fraction of state combinations are valid, storing a dense table can take O(S_max) memory even if only R states are used. A dictionary or hash table storing only reachable states can use O(R) memory, but incurs key and lookup overhead.

Compare:

- Maximum number of states by domain product.
- Number of valid states.
- Number of reachable states.
- Storage structure management cost.

## 13. Procedure for analyzing dynamic programming time

To avoid wrong conclusions, analyze in the following order:

1. **Define the state:** which subproblem does the state represent and what parameters does it include?
2. **Determine the domain of each parameter:** how many valid values does each component have?
3. **Count states:** compute the number of states traversed or reached, not just the dimensionality of the table.
4. **Write state transitions:** list the exact predecessors or choices examined.
5. **Count transitions per state:** if varying by state, use the sum \(\sum_s c(s)\).
6. **Compute the cost of one transition:** table reads, comparisons, copies, searches, big arithmetic, and object creation.
7. **Check uniqueness:** is each state computed once via bottom-up order or memoization?
8. **Add auxiliary costs:** initialization, lookup, key creation, traceback, and output.
9. **Analyze memory:** number of stored values, size of each value, stack, and temporary data.
10. **State the model and parameters:** keep n, m, W, V, E, or bit length separate if they are independent.

A general way to write this:

\[
T=O\left(
T_{\mathrm{init}}+
\sum_{s\in\mathcal S_{\mathrm{computed}}}
\left(
C_{\mathrm{lookup}}(s)+
\sum_{e\in E_s}C_{\mathrm{transition}}(e)
\right)
+T_{\mathrm{reconstruct}}
\right)
\]

If lookup and transition costs are all O(1), there are S states, and at most C transitions per state, the expression simplifies to O(SC), plus the reconstruction part if any.

### 13.1. Quick checklist

| Question | If the answer is yes | Consequence to account for |
|---|---|---|
| Is each state computed exactly once? | Has memo or bottom-up order | Can count by state |
| Does each state have at most C transitions? | C is bounded | Use the O(SC) bound |
| Is each transition O(1)? | Fixed-size data and operations | No need to multiply by D |
| Are there unreachable states? | Top-down skips them | Count the actual R states |
| Does transition count vary? | Some states examine many choices | Use the sum \(\sum_s c(s)\) |
| Is there copying or big arithmetic? | Cost depends on size | Include that cost in each transition |
| Is solution traceback needed? | Must build or output result | Add traceback and output cost |

## 14. Common mistakes

**Counting table dimensions instead of state count.** A two-dimensional table can have nm states, not just n or m.

**Assuming transition count is always constant.** A state may have to examine all previous choices, making the transition count grow with n.

**Forgetting memoization.** Having few distinct states does not mean the call tree has only that many nodes if the same state is re-solved many times.

**Ignoring the cost of a single transition.** String concatenation, array copying, searching, and big-integer arithmetic can cost more than O(1).

**Using average degree instead of total transitions when a worst-case bound is needed.** If state degree varies, sum the degrees or use a proven maximum bound.

**Confusing maximum state count with reachable state count.** Bottom-up may traverse the entire table; top-down with memo may compute only the reachable part.

**Ignoring initialization cost.** Creating and assigning default values to an S-cell table can cost O(S).

**Concluding memory equals time.** O(SC) time does not mean memory is O(SC). If storing one value per state, the table can be O(S), plus auxiliary data.

**Assuming table compression reduces time.** Memory compression may keep the number of states and transitions unchanged.

**Forgetting input representation length.** O(nW) in knapsack depends on the value W, so it can be pseudo-polynomial under binary encoding.

**Ignoring traceback and solution output.** Computing the optimal value and constructing a concrete solution are two parts that can have different costs.

## 15. Self-check exercises

**Exercise 1.** A table dp[i][j] has \(0\leq i\leq n\) and \(0\leq j\leq m\). Each state examines at most four transitions, each O(1). Determine the time bound.

**Exercise 2.** An algorithm has n states. State i examines i choices, each O(1). What is the total number of transitions examined?

**Exercise 3.** Why can unmemoized Fibonacci recursion not have its time analyzed simply as the number of distinct states times two transitions?

**Exercise 4.** The 0/1 knapsack problem has n items and capacity W. Why is the complexity O(nW) called pseudo-polynomial?

**Exercise 5.** For a DAG with V vertices and E edges, each vertex is a state and each edge is a transition. Why can the time be O(V+E) instead of O(V) times the maximum out-degree?

**Exercise 6.** A transition creates a new string of length at most L by copying characters. If there are S states and C transitions per state, give the time bound.

**Exercise 7.** Top-down with memo computes only R reachable states while a bottom-up table has S cells. When can top-down save work?

**Exercise 8.** A DP stores a string of length O(n) at each of S states. How large can the table memory be?

**Exercise 9.** A DP has O(SC) time and the table stores one fixed-size value per state. Why can one not conclude that memory is O(SC)?

**Exercise 10.** If only the optimal value is needed, a table can be compressed down to two rows. What important condition must be checked before compressing?

### Answer hints

1. There are \((n+1)(m+1)=\Theta(nm)\) states, with at most four O(1) transitions per state. Time is \(O(nm)\).
2. The total number of transitions is \(1+2+\cdots+n=n(n+1)/2=\Theta(n^2)\).
3. The same state F(k) is called again from multiple branches. The number of nodes in the call tree is larger than the number of distinct states; memoization is what guarantees each state is expanded only once.
4. W is a numeric value, whereas the representation length of W is only \(\Theta(\log W)\). Time polynomial in W is not necessarily polynomial in the number of input bits.
5. The sum of out-degrees of all vertices equals E. Summing transitions across all states gives O(E), plus vertex processing O(V).
6. Each transition is O(L), so time is \(O(SCL)\), plus auxiliary costs.
7. When only a small fraction of the S states are reachable from the initial state, R is significantly smaller than S and memo management overhead does not outweigh the savings.
8. It can be O(Sn) if each state keeps a string of length O(n), excluding object overhead.
9. If each state stores only one fixed-size value, the table needs O(S) cells. C is the number of transitions examined to compute time, not the number of values that must be stored simultaneously.
10. One must identify which rows the current state depends on and choose a traversal order ensuring old values are not overwritten before they are used.

## Conclusion

The formula “dynamic programming time equals number of states times transition cost” is reliable only when we accurately count the set of computed states, ensure each state is processed a bounded number of times, and fully account for the number of transitions as well as the cost of each transition. The general form sums the cost across all states; O(SC) is a convenient bound when there are S states and at most C transitions with constant cost per transition.

Separate the number of states, the number of transitions, the cost per transition, initialization cost, and traceback. For top-down, check memoization and the number of reachable states; for bottom-up, check the table region actually traversed. Keep independent parameters such as n, m, W, V, and E in the result, and distinguish time from memory. This counting approach helps evaluate dynamic programming algorithms properly and recognize when a concise formula hides a loop or an expensive operation.
