# Possible states versus states actually reachable

*Chapter: Dynamic Programming*

When designing dynamic programming (DP), we often describe a state using one or more parameters and then count the number of value combinations of those parameters. The product of the value domains creates a **candidate state space**. However, not every combination can occur in a valid process. Part of the space may never be reachable from the initial states.

Distinguishing these two quantities helps us properly understand the cost of an algorithm:

- **The number of possible states** is the number of states in the domain that the DP definition allows considering.
- **The number of reachable states** is the number of states that can actually be generated from the initial states via valid state transitions.

If the candidate domain has \(N\) states but only \(|R|\) states are reachable, with \(|R|\ll N\), an implementation that processes only reachable states can save substantial time and memory. Conversely, a dense DP table may still iterate over all \(N\) cells, including unreachable ones.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. In DP, accurately counting the states examined and the states actually processed is the basis for evaluating cost in terms of input size.

## 1. What is a DP state?

A DP state summarizes the information needed to solve a subproblem. A state must contain enough information to:

1. Identify the subproblem being solved.
2. Compute the state's result from related states.
3. Ensure that two different histories with the same state do not need to be distinguished further for the remainder of the problem.

Examples:

- \(dp[i]\): the best result after considering \(i\) elements.
- \(dp[i][w]\): the best result when considering \(i\) items with weight limit \(w\).
- \(dp[i][j]\): the number of ways or cost related to two prefixes of lengths \(i\) and \(j\).
- \(dp[S]\): the result associated with the subset having bitmask \(S\).

The state parameters generate a candidate value domain. If \(i\) runs from 0 to \(n\) and \(w\) runs from 0 to \(W\), the number of index pairs is:

\[
N=(n+1)(W+1).
\]

This is the number of cells that can be allocated in a two-dimensional table. It does not yet tell us how many cells correspond to situations that can actually occur.

## 2. Three sets of states to distinguish

To avoid using the phrase “possible states” in multiple senses, we separate three sets:

**Candidate domain \(D\):** all parameter combinations that the data structure or loops of the algorithm can represent.

**Valid state set \(V\):** states satisfying the invariants and constraints of the problem. A state may be representable by indices yet remain semantically meaningless.

**Reachable state set \(R\):** valid states that can be generated from the initial states by a sequence of valid state transitions.

Typically:

\[
R\subseteq V\subseteq D.
\]

For example, with \(dp[i][w]\), the candidate domain may contain all \(0\le i\le n\), \(0\le w\le W\). If item weights are all positive integers, state \((i,w)\) might be unreachable because no subset of the first \(i\) items has total weight equal to \(w\). Some states may even be excluded from the start by constraints such as \(w\) exceeding the total weight considered so far.

In some literature, “state space” is used to refer to the set of all valid states, excluding meaningless combinations. When analyzing a specific algorithm, clearly define the domain being counted to avoid comparing two quantities with different scopes.

## 3. Modeling states as a directed graph

We can view DP as a directed graph:

- Each vertex is a state.
- An edge \(u\to v\) represents a valid transition from state \(u\) to state \(v\).
- The initial vertex set \(S_0\) contains the starting states.

The reachable state set is the closure of \(S_0\) under transition edges:

\[
R=\{v\mid \text{there is a path from some }s\in S_0
\text{ to }v\}.
\]

Equivalently, \(R\) is the smallest set satisfying:

1. \(S_0\subseteq R\).
2. If \(u\in R\) and there is a valid state transition \(u\to v\), then \(v\in R\).

If the state graph is a DAG (directed acyclic graph), we can compute DP in topological order. This is a common structure when each transition increases the step index, increases the number of elements considered, or decreases a non-negative integer quantity.

### 3.1. Reachability does not depend solely on the index domain

Two states whose indices lie within bounds can still differ in reachability. Reachability depends on:

- The initial states.
- The conditions of state transitions.
- The specific input data.
- Invariants that must be maintained across every step.

Therefore, merely seeing \(0\le i\le n\) and \(0\le w\le W\) is not enough to assert that every pair \((i,w)\) is meaningful or reachable.

## 4. Counting candidate states

If a state has \(d\) components with independent index domains:

\[
s=(x_1,x_2,\ldots,x_d),
\]

and component \(x_j\) has \(m_j\) values, the maximum number of candidate states is:

\[
\boxed{N=\prod_{j=1}^{d}m_j.}
\]

Examples:

| State form | Index domain | Number of candidate states |
|---|---|---:|
| \(dp[i]\) | \(0\le i\le n\) | \(n+1\) |
| \(dp[i][w]\) | \(0\le i\le n,\ 0\le w\le W\) | \((n+1)(W+1)\) |
| \(dp[i][j]\) | \(0\le i\le n,\ 0\le j\le m\) | \((n+1)(m+1)\) |
| \(dp[i][j][k]\) | Three domains of sizes \(n+1,m+1,K+1\) respectively | \((n+1)(m+1)(K+1)\) |
| \(dp[S]\) | \(S\) is a subset of \(n\) elements | \(2^n\) |
| \(dp[S][v]\) | Subset \(S\), position \(v\) among \(n\) elements | \(n2^n\) |

This is a structural upper bound. The valid state set and reachable set can be much smaller.

## 5. Main example: the subset sum problem

Given positive integers \(a_1,a_2,\ldots,a_n\) and a limit \(S\). We want to know whether any subset sums to a target value.

State definition:

\[
dp[i][s]=
\begin{cases}
\text{true},&\text{if there is a subset of the first }i\text{ elements with sum }s,\\
\text{false},&\text{otherwise.}
\end{cases}
\]

Candidate domain:

\[
0\le i\le n,\qquad 0\le s\le S.
\]

Therefore:

\[
N=(n+1)(S+1).
\]

Initial condition:

\[
dp[0][0]=\text{true}.
\]

With the next element having value \(a_{i+1}\), the state transitions are:

\[
dp[i+1][s]\gets dp[i+1][s]\lor dp[i][s]
\]

and if \(s+a_{i+1}\le S\):

\[
dp[i+1][s+a_{i+1}]
\gets dp[i+1][s+a_{i+1}]\lor dp[i][s].
\]

A sum is reachable only if it is the sum of an actual subset. Numbers in the interval \([0,S]\) that cannot be formed from the elements considered still belong to the candidate domain, but do not belong to the reachable set.

### 5.1. Illustration with two elements

Consider:

\[
a=[4,6],\qquad S=10.
\]

Reachable states by layer \(i\):

| Elements considered \(i\) | Reachable sums \(s\) |
|---:|---|
| 0 | \(\{0\}\) |
| 1 | \(\{0,4\}\) |
| 2 | \(\{0,4,6,10\}\) |

The candidate domain has:

\[
N=(2+1)(10+1)=33
\]

states \((i,s)\). Yet the number of reachable states is only:

\[
R=1+2+4=7.
\]

States such as \((1,1)\), \((1,2)\), \((2,3)\), or \((2,8)\) lie in the index domain but cannot be generated from the initial state \((0,0)\).

This example shows that:

\[
R\le N,
\]

and for some inputs, the inequality can be very loose.

### 5.2. Bound from the number of subsets

After considering \(i\) elements, there are only \(2^i\) ways to choose or not choose each element. Hence the number of distinct reachable sums cannot exceed:

\[
|R_i|\le\min(2^i,S+1).
\]

If element values produce many duplicate sums, the number of reachable states is even smaller. If the limit \(S\) is small, the number of sums is bounded by \(S+1\), regardless of how many subsets there are.

## 6. Dense tables may process unreachable states as well

A straightforward implementation uses a Boolean table:

~~~python
def subset_sum_dense(a, S):
    n = len(a)
    dp = [[False] * (S + 1) for _ in range(n + 1)]
    dp[0][0] = True

    for i, x in enumerate(a):
        for s in range(S + 1):
            if dp[i][s]:
                dp[i + 1][s] = True
                if s + x <= S:
                    dp[i + 1][s + x] = True

    return dp[n][S]
~~~

At each layer \(i\), the loop still iterates over all \(S+1\) sum values. The if condition prevents transitioning from an unreachable state, but does not eliminate the cost of scanning past that cell.

Therefore:

\[
T_{\mathrm{dense}}(n,S)=O(nS),
\]

and the full table requires:

\[
M_{\mathrm{dense}}(n,S)=O(nS).
\]

If only two consecutive layers are stored, memory can be reduced to \(O(S)\), but time remains \(O(nS)\) because each layer still scans the entire sum domain.

Key point: the number of reachable states \(|R|\) may be small, yet a dense implementation does not automatically run in \(O(|R|)\) time.

## 7. Sparse processing only on reachable states

We can maintain a set of sums that are actually reachable:

~~~python
def subset_sum_sparse(a, S):
    reachable = {0}

    for x in a:
        next_reachable = set(reachable)
        for s in reachable:
            if s + x <= S:
                next_reachable.add(s + x)
        reachable = next_reachable

    return S in reachable
~~~

At each step, the algorithm iterates only over sums already reached in the previous layer. The new set contains:

- Every old sum, corresponding to not choosing the new element.
- Every old sum plus the value of the new element, corresponding to choosing that element.

If \(R_i\) is the set of reachable sums after considering \(i\) elements, the expected cost of hash set operations is typically:

\[
O\left(\sum_{i=0}^{n-1}|R_i|\right)
\]

assuming hash set insertion and lookup take \(O(1)\) expected time. The memory of the two active sets is \(O(\max_i|R_i|)\). If all layers need to be retained for traceback or solution reconstruction, memory can be \(O(\sum_i|R_i|)\).

Since \(|R_i|\le S+1\), the worst-case bound is still \(O(nS)\). However, if each layer has few reachable sums, the sparse approach can substantially reduce actual work.

### 7.1. Why does the sparse approach not miss any states?

Proof by induction on the number of elements considered:

**Base case:** When no elements have been considered, only the empty set can be chosen, with sum 0. Thus \(R_0=\{0\}\) is exact.

**Inductive step:** Assume \(R_i\) contains all sums that can be formed from the first \(i\) elements. For the new element \(a_{i+1}\), every subset of \(i+1\) elements belongs to one of two groups:

- Does not contain the new element, so its sum belongs to \(R_i\).
- Contains the new element, so its sum equals \(s+a_{i+1}\) with \(s\in R_i\).

The algorithm generates the exact union of these two groups while discarding sums exceeding the limit \(S\). Therefore, the new set contains exactly the reachable states after \(i+1\) elements.

## 8. Example: DP on a grid with obstacles

Given an \(m\times n\) grid, starting at cell \((0,0)\), only allowed to move right or down, with some cells blocked.

The candidate state space is:

\[
D=\{(i,j)\mid 0\le i<m,\ 0\le j<n\}.
\]

Number of candidate states:

\[
N=mn.
\]

The initial state is \((0,0)\). A state transition can go:

\[
(i,j)\to(i+1,j)
\]

or:

\[
(i,j)\to(i,j+1),
\]

if the target cell is within the grid and not blocked.

A cell with valid coordinates that lies behind an impassable wall may be unreachable from the starting cell. The reachable state set \(R\) is then the set of cells that have a valid path from \((0,0)\).

### 8.1. Counting reachable states

Suppose the grid has many obstacles dividing the lower region into disconnected components. All \(mn\) cells still belong to the candidate coordinate domain, but only cells in the directed reachable region from the starting point are reachable.

If a dense table is used:

~~~python
for i in range(m):
    for j in range(n):
        if blocked[i][j]:
            continue
        dp[i][j] = ways_from_top + ways_from_left
~~~

the two loops still iterate over \(mn\) cells, even if a large portion are unreachable.

If DFS/BFS is used from the starting cell, we only visit reachable cells. With each cell having at most two outgoing edges, the time is:

\[
O(|R|+|E_R|)=O(|R|),
\]

since \(|E_R|\le2|R|\). Memory for the queue or stack and the visited set is \(O(|R|)\).

If the goal is to count paths, we can propagate DP values in topological order over the reached cells. One must ensure the processing order respects all dependency edges.

## 9. Valid states are not necessarily reachable

A state can satisfy all local constraints and still have no path from the initial state.

For example, in the subset sum problem with numbers \([4,6]\), state \((2,8)\) has:

- \(i=2\) within the domain of elements considered.
- \(s=8\) within the sum domain from 0 to 10.
- Yet no subset of \(\{4,6\}\) sums to 8.

Thus this state is a valid index combination, but unreachable under transitions from \((0,0)\).

Another example is path DP on a graph: vertex \(v\) exists in the graph and can be used as a state, but if there is no path from source \(s\) to \(v\), the state “reached \(v\) from \(s\)” is unreachable.

## 10. Bounding reachability using invariants

We can deduce which states are unreachable without running the entire algorithm. The primary tool is an invariant.

An invariant is a condition that holds in the initial state and is preserved across every state transition. If a state violates the invariant, it cannot be reachable.

Examples:

- If all elements are even and the initial sum is 0, every reachable sum in the subset sum problem is even.
- If every step only increases coordinate \(i\) or \(j\), any state reachable from \((0,0)\) must satisfy \(i,j\ge0\).
- If an operation increases the number of chosen elements by exactly one, the layer index \(i\) must match the number of operations performed.
- If total resources cannot grow beyond the input total, a state with resources exceeding that bound cannot be reachable.

For the example \([4,6]\), the greatest common divisor is 2, so every reachable sum must be divisible by 2. This eliminates odd sums. However, the even condition is only necessary, not sufficient: sums 2 and 8 are also even yet still unreachable. An invariant can help shrink the search domain without necessarily characterizing the exact reachable set.

## 11. Counting reachable states by induction or graph traversal

There are two common ways to determine the reachable set:

**Mathematical analysis:** describe the states that can be generated using invariants, formulas, or induction. This approach can yield tight bounds without enumerating every state.

**State graph traversal:** start from \(S_0\), use BFS, DFS, or a queue to generate new states, marking them to avoid duplicate processing.

General pseudocode:

~~~text
reachable = tập rỗng
frontier = các trạng thái khởi đầu

while frontier không rỗng:
    lấy một trạng thái u khỏi frontier
    nếu u đã được đánh dấu:
        tiếp tục
    đánh dấu u là đã đạt tới
    với mỗi trạng thái v sinh từ u:
        nếu v hợp lệ và chưa được đánh dấu:
            thêm v vào frontier
~~~

If each state is marked only once and each edge from a reachable state is examined a constant number of times, the traversal time is:

\[
O(|R|+|E_R|).
\]

For DP, the graph is usually a DAG so topological order can be used instead of a general queue. If states have cycles, cycles must be handled according to the problem semantics; one cannot assume a topological pass exists.

## 12. Bottom-up, top-down, and the meaning of “computed”

There is an important distinction between states reachable in the forward transition direction and states evaluated in an implementation.

### 12.1. Dense bottom-up

Dense bottom-up typically iterates over the index domain:

~~~python
for i in range(n + 1):
    for s in range(S + 1):
        tinh_dp(i, s)
~~~

The loops may compute or inspect every candidate state, including unreachable ones. The number of states traversed is close to \(N\), even if only \(R\) states have meaningful values.

### 12.2. Sparse bottom-up

Sparse bottom-up maintains a list or set of currently reachable states, and generates next states only from them. If the data structure supports efficient insertion and lookup, the number of states processed can be close to \(R\).

### 12.3. Top-down with memoization

Top-down starts from the target state to be answered and recurses to its dependent states. The set of evaluated states is the **dependency closure** of the target state: the states needed to solve the target state.

This set is not necessarily identical to the reachable set when moving forward from initial states. The two concepts use opposite relation directions:

- Forward reachable: from initial states following the problem's transitions.
- Evaluated by top-down: from the query state following the dependency edges of the recurrence relation.

Memoization ensures each state is computed at most once, but the number of computed states depends on the query and dependency structure. If a query only needs a small portion of the entire domain, top-down can avoid computing the rest.

### 12.4. Do not equate the three quantities

When analyzing, record separately:

- \(N=|D|\): number of candidate states.
- \(r=|R|\): number of reachable states under the defined transitions.
- \(Q\): number of states actually evaluated or traversed by the algorithm.

For dense bottom-up, \(Q\) can be close to \(N\). For sparse bottom-up, \(Q\) can be close to \(R\). For top-down, \(Q\) is the number of states in the dependency closure of the query. Depending on the direction in which transitions are defined, \(Q\) can differ from \(R\).

## 13. Complexity in terms of processed states

Suppose each state \(u\) has a set of transitions \(Succ(u)\). Let:

\[
E_R=\sum_{u\in R}|Succ(u)\cap R|.
\]

If the algorithm processes each reachable state once and examines each transition a constant number of times, the time bound is typically:

\[
T_{\mathrm{sparse}}=O(|R|+|E_R|).
\]

If each state has at most \(c\) transitions, where \(c\) is a constant:

\[
T_{\mathrm{sparse}}=O(|R|).
\]

For a dense table, if the algorithm iterates over all candidate states and performs constant work per cell:

\[
T_{\mathrm{dense}}=O(N).
\]

If each cell examines \(d\) choices or transitions:

\[
T_{\mathrm{dense}}=O(Nd).
\]

These formulas must include the cost of generating transitions and looking up results. If each transition must scan a large set or sort a list, the cost per edge is no longer constant.

## 14. Memory analysis

The number of states stored and the number of states computed can also differ.

- A dense table stores the entire domain: \(O(N)\) cells.
- A two-layer table stores only the current and previous layers: can reduce to the number of states in two layers.
- A sparse set stores only reachable states: \(O(|R|)\) elements, plus data structure overhead.
- Memoization stores evaluated states: typically \(O(Q)\) entries, plus recursion stack.

For subset sum:

- A full table requires \(O(nS)\) memory.
- A two-layer rolling table requires \(O(S)\).
- A two-layer sparse set requires \(O(\max_i|R_i|)\) live elements.

If subset traceback is needed to know which elements were selected, decisions or all layers may have to be stored. Thus memory optimization for the final value can differ from memory optimization for solution reconstruction.

## 15. When is the reachable state set much smaller?

The reachable set is often sparse when there are strong structural constraints:

- **Arithmetic constraints:** only sums satisfying divisibility, parity, or resource bounds are reachable.
- **Graph constraints:** only vertices with a path from the source are reachable.
- **Ordering constraints:** only prefixes or intervals satisfying invariants are generated.
- **Combinatorial constraints:** only a fraction of bitmasks can occur due to forbidden edges or choices.
- **Query constraints:** top-down only needs to compute states depended upon by the current query.

For example, in subset DP, the domain has \(2^n\) masks. If transitions only add one element following a tight dependency relation, the number of reachable masks can be smaller than \(2^n\). However, if every element can be added in any valid order, most or all subsets can be reachable.

One cannot claim that sparse DP is always faster. There are problems where nearly every state is reachable, in which case the overhead of hash sets or dynamic allocation can exceed that of a contiguous dense table.

## 16. Exploiting bounds and invariants to shrink the state domain

Before choosing an implementation, look for necessary conditions for a state to be reachable.

### 16.1. Upper and lower bounds

If a state stores total weight \(w\) after considering \(i\) items, then:

\[
0\le w\le \min(W,\sum_{j=1}^{i}weight_j).
\]

Values larger than the total weight considered so far cannot be reached. If index \(i\) is fixed, the sum domain can be smaller than \(W+1\).

### 16.2. Parity or congruence

If every step adds only a number divisible by \(d\), and the initial sum is divisible by \(d\), every reachable sum state must also be congruent to 0 modulo \(d\).

Then the state can be represented by the quotient \(w/d\) if all other conditions remain preserved. However, if any transition step adds a number not divisible by \(d\), this reduction is no longer valid.

### 16.3. Relationships between state components

A two-dimensional DP may use indices \((i,j)\) while an invariant forces \(j\le i\). Then the triangular domain has:

\[
N_{\mathrm{valid}}=\sum_{i=0}^{n}(i+1)
=\frac{(n+1)(n+2)}2
=\Theta(n^2),
\]

instead of the \((n+1)^2\) states of the square. If there are additional constraints, the reachable set can be even smaller.

## 17. Optimizing sparse states with a frontier

In many step-by-step DPs, we do not need to store all states reached across all layers. We only need to keep the **frontier**: the set of active states used to generate the next layer.

Subset sum example:

~~~python
reachable = {0}

for x in a:
    next_reachable = set()
    for s in reachable:
        next_reachable.add(s)
        if s + x <= S:
            next_reachable.add(s + x)
    reachable = next_reachable
~~~

In each iteration, reachable contains only the sums after the processed elements. After creating next_reachable, the old set can be freed if traceback is not needed.

If each layer has at most \(R_{\max}\) reachable states, frontier memory is \(O(R_{\max})\), instead of storing all \(O(\sum_i |R_i|)\) states across every layer.

However, a frontier is sufficient only if the transition formula for the next layer needs only the current layer. If a state needs to reference many older layers, we must retain additional data or store traceback information.

## 18. Bitsets: representing many states with word operations

For the subset sum problem, a bitset can be used to represent the set of reachable sums. Bit \(s\) equals 1 if sum \(s\) is reachable. When adding an element of value \(x\), left-shifting the bitset by \(x\) positions represents the new sums:

\[
B_{\mathrm{new}}=B\ \lor\ (B\ll x).
\]

Then mask to bits not exceeding \(S\).

Pseudocode:

~~~text
bits = 1        # chỉ tổng 0 đạt tới
for x in a:
    bits = bits OR (bits shifted left by x)
    bits = bits AND mask_of_bits_0_through_S
~~~

A bitset still represents a domain of up to \(S+1\) states, but processes many states in a single machine-word operation. If a machine word has \(w\) bits, a shift and OR on a bitset of length \(S+1\) bits typically takes \(O((S+1)/w)\) word operations.

A bitset does not change the number of reachable states; it changes the representation and processing cost. This illustrates that the number of states, the number of abstract operations, and the number of machine operations can be distinct quantities.

## 19. Situations where states should not be discarded just because they have not been seen yet

A state not yet generated in one part of the process is not necessarily unreachable later. To discard a state, one must prove it does not belong to the transition closure from initial states, or does not belong to the dependency closure needed for the query.

Common mistakes:

- Examining only one transition branch and forgetting the remaining branch.
- Treating a necessary condition as a sufficient condition.
- Pruning states exceeding a bound without proving every transition preserves the bound.
- Discarding a state because its current DP value is 0, even though 0 may be a valid value rather than a marker for “unreachable.”
- Using the same sentinel value for both a non-existent state and a state with a valid result equal to that sentinel.

Keep clearly separated:

- Uncomputed state.
- Computed state with value 0.
- Unreachable state.
- Reachable state with no solution for a secondary objective.

In code, a separate visited array or key set can be used to distinguish an evaluated state from the stored DP value.

## 20. Procedure for analyzing the number of states

When designing or reading a DP algorithm, follow these steps:

1. **Define the state.** State the meaning of each component and the information it stores.
2. **Count the candidate domain.** Multiply the number of values of each index component to get the bound \(N\).
3. **State the initial states.** Identify the set \(S_0\).
4. **Write the state transitions.** Record conditions and transition directions for every choice.
5. **Find invariants.** Deduce combinations that cannot be valid or cannot be reachable.
6. **Estimate the reachable set.** Use formulas, induction, bounds, or graph traversal.
7. **Determine the implementation.** Dense table, rolling table, sparse set, memoization, or bitset.
8. **Count states actually processed.** Do not equate \(N\), \(R\), and the number of evaluated states \(Q\).
9. **Count transitions.** Compute the cost of generating and processing edges from each state.
10. **Count memory and traceback.** Determine whether to keep the full table, frontier, or decisions.
11. **Prove correctness.** Ensure no state that can affect the answer is missed.
12. **State the worst-case bound.** If using sparse DP, still consider the case where all states are reachable.

## 21. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Equating the index domain with the reachable set | Many combinations may not be generable | Define \(D,V,R\) separately |
| Seeing a table with \(N\) cells and concluding \(N\) states are reachable | A dense table may contain many unreachable cells | Analyze transitions from initial states |
| Seeing few reachable states and concluding the code is \(O(|R|)\) | Loops may still scan the entire domain | Count actual loops and data structures |
| Assuming memoization only visits states reachable from base | Top-down follows dependency relations from the query | Identify the exact graph direction being used |
| Treating a necessary condition as sufficient | May retain unreachable states or wrongly discard states | Prove an exact characterization or call it a bound |
| Discarding states with DP value equal to 0 | 0 may be a valid value | Use a separate visited flag |
| Counting only time and ignoring memory | Dense tables, sparse sets, and memoization store differently | Analyze stored entries and lifetimes |
| Thinking sparse DP is always better | Hash and allocation overhead can be large when states are dense | Compare density and measure empirically |
| Ignoring the number of transitions | One state may generate many choices | Count \(R\) and \(E_R\) |

## 22. Self-check exercises

### Exercise 1

A DP has state \((i,w)\), with \(0\le i\le n\) and \(0\le w\le W\). How many candidate states are there?

**Answer:** \((n+1)(W+1)\).

### Exercise 2

For the number set \([4,6]\), list the reachable sums after considering 0, 1, and 2 elements.

**Answer:** Respectively \(\{0\}\), \(\{0,4\}\), and \(\{0,4,6,10\}\).

### Exercise 3

For the example above and \(S=10\), how many candidate states does \(dp[i][s]\) have? How many reachable states are there?

**Answer:** There are \(3\cdot11=33\) candidate states and \(1+2+4=7\) reachable states.

### Exercise 4

A dense DP table iterates over all \(i=0,\ldots,n\) and \(s=0,\ldots,S\), but only transitions when the current cell is true. What does the time bound remain if each cell is checked in \(O(1)\)?

**Answer:** \(O(nS)\), because the loops still scan every cell, including false cells.

### Exercise 5

Why is the condition “every reachable sum is even” not sufficient to conclude that every even sum in the interval is reachable?

**Answer:** It is only a necessary condition. With \([4,6]\), sums 2 and 8 are even but cannot be formed from the given elements.

### Exercise 6

If a sparse DP processes each reachable state once and each state generates at most 4 child states, what is the time bound in terms of \(|R|\) when marking operations have expected cost \(O(1)\)?

**Answer:** \(O(|R|)\), because the total number of transitions examined does not exceed \(4|R|\).

### Exercise 7

Top-down memoization starts from the target state. Must the set of computed states necessarily equal the set of states reachable forward from the initial states?

**Answer:** No. Top-down computes the dependency closure of the query's states; this set follows the dependency direction of the recurrence and can differ from the forward reachable set.

## 23. Conclusion

The candidate state domain indicates how many parameter combinations a DP definition can represent. The valid state set removes combinations violating problem constraints; the reachable state set further removes states that cannot be generated from initial states via valid transitions. Therefore, the number of reachable states does not exceed the number of candidate states and can be much smaller.

Actual cost depends on implementation. Dense tables typically scan nearly the entire domain \(N\); sparse DP can process only \(|R|\) states and related transitions; top-down memoization computes the dependency closure of the query, which must be distinguished from forward reachability. To optimize correctly, determine the states, invariants, initial states, and transitions before choosing a storage structure. Any state elimination requires a proof to ensure no solution is lost.
