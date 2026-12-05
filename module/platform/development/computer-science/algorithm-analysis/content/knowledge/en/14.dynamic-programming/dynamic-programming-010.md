# Cost of reconstructing the solution alongside computing the optimal value

Dynamic programming is often introduced through computing an optimal value: minimum cost, maximum profit, longest length, or number of valid ways. However, in many practical problems, knowing only the optimal value is not enough. We also need to know which jobs to select, which vertices to visit, how to parenthesize segments, or what sequence of decisions to make in order to achieve that value. Reconstructing a concrete solution from a dynamic programming table is called **solution reconstruction**.

Solution reconstruction has its own time and memory costs. We can store the best decision at each state, keep the value table to trace backward, or recompute part of the states when needed. Each approach creates a different trade-off between storage memory, recomputation time, and output length.

This lesson belongs to the **Dynamic Programming** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on distinguishing the cost of computing the optimal value from the cost of reconstructing the solution, how to store decisions and trace back, as well as memory-reduction options when the entire table cannot be kept.

## 1. The optimal value and a concrete solution are two different outputs

Consider an optimization problem. For each state \(s\), dynamic programming computes a value:

\[
V(s)=\text{optimal value of the subproblem at state }s.
\]

This value may be:

- The minimum cost to go from a point to state \(s\).
- The maximum profit achievable with a given amount of resources.
- The length of the longest common subsequence.
- The minimum number of operations to transform one string into another.
- The maximum value of a divide-and-conquer plan or a job schedule.

However, the value \(V(s)\) usually does not directly tell us which choice produced it. If a state has multiple transition options, we need to identify at least one option that achieves the extremum:

\[
\operatorname{choice}(s)
\in\arg\min_{a\in A(s)} C(s,a)
\]

or:

\[
\operatorname{choice}(s)
\in\arg\max_{a\in A(s)} C(s,a),
\]

where \(A(s)\) is the set of valid choices from state \(s\), and \(C(s,a)\) is the candidate value when choosing action \(a\), including the values of sub-states.

**Computing the optimal value** answers the question: what is the best result?

**Reconstructing the solution** answers the question: what needs to be chosen to achieve that result?

For example, a knapsack algorithm may compute a maximum total value of 42. To use the result, we also need to know which items produce the total value 42 with total weight not exceeding the capacity.

## 2. State and decision model

A dynamic programming formulation typically has four components:

1. **State:** fully describes the information needed to solve the subproblem.
2. **DP value:** the optimal value associated with the state.
3. **State transitions:** the actions or sub-states that can be chosen.
4. **Base conditions:** states that have a direct solution without further decomposition.

To reconstruct the solution, we supplement information about the decision that produced the optimal value. We can store:

- The action chosen at the state.
- The index of the chosen parent state or child state.
- The optimal split point, such as the position \(k\) that splits an interval into two intervals.
- A choice code sufficient to reproduce the next step.

This information is commonly called a **decision table**, **traceback table**, **parent array**, or **predecessor pointer** (parent/predecessor).

It is not necessary to store the entire solution at every state. We only need to store enough information to move on to smaller states and ultimately build a complete solution.

## 3. Solution reconstruction procedure

A common procedure consists of two phases.

**DP computation phase:**

- Compute the optimal values for states in dependency order.
- When examining choices, determine which choice achieves the optimal value.
- Store that choice or keep enough of the value table to determine the choice again later.

**Traceback phase:**

- Start from the state representing the original problem or the optimal ending state.
- Read the decision stored at the current state.
- Record the chosen action or element.
- Move to the corresponding sub-state.
- Repeat until reaching a base state.
- Reverse the order of the result if the traceback goes from the end back to the start.

General pseudocode:

~~~text
compute_dp():
    for state in dependency_order:
        best_value = initial_value
        best_choice = NONE

        for action in valid_actions(state):
            candidate = value_of(action, state)
            if candidate improves best_value:
                best_value = candidate
                best_choice = action

        dp[state] = best_value
        choice[state] = best_choice

reconstruct(start_state):
    result = empty_sequence
    state = start_state

    while state is not a base state:
        action = choice[state]
        append action to result
        state = next_state(state, action)

    return result
~~~

In some problems, traceback starts from the final state, such as \(dp[n][W]\), and works backward to a base state. In path problems, we usually start from the destination and follow the parent array back to the source.

The traceback direction depends on how states and transitions are defined. The important thing is that each step must follow a valid optimal decision that was established during the DP computation phase.

## 4. Additional cost of storing decisions

Suppose there are \(S\) DP states. If each state stores a constant-size decision, the decision table requires:

\[
O(S)
\]

additional memory.

If the DP value table also requires \(O(S)\), total memory usually remains \(O(S)\) asymptotically, but the constant factor can increase significantly because both values and decisions must be kept.

For example:

| Component | Capacity |
|---|---:|
| DP value table | \(O(S)\) |
| One choice per state | \(O(S)\) |
| Buffer storing the reconstructed solution | \(O(L)\) |
| Recursive traceback stack, if used | \(O(H)\) |

Here \(L\) is the number of steps or elements in the output solution, and \(H\) is the depth of the recursive traceback procedure. Not every problem requires all four memory regions; it is necessary to specify clearly which regions are counted as auxiliary memory.

Reconstruction time usually depends on the number of decisions traced. If each traceback step costs \(O(1)\) and the solution consists of \(L\) steps:

\[
T_{\mathrm{reconstruct}}=O(L).
\]

If we need to build a result string, list, or structure with \(L\) elements, writing the output alone requires \(\Omega(L)\) time. Therefore, an \(O(L)\) bound is optimal with respect to output size when each element is produced in constant time.

## 5. Store the best choice or recompute from the value table?

There are two common ways to trace back.

### 5.1. Store the choice immediately when computing a state

When the best value for state \(s\) is found, store the corresponding choice:

~~~text
if candidate < best:
    best = candidate
    choice[state] = action
~~~

Advantages:

- Fast traceback because every state already has its choice ready.
- No need to re-evaluate state transitions.
- It may be possible to keep only the decision table if the value table is no longer needed after computation finishes, depending on the algorithm.

Costs:

- Requires memory for choices at the states.
- If the number of choices is large or each choice requires long data, storage capacity may no longer be constant per state.
- Cases where multiple choices achieve the same optimum must be handled consistently.

### 5.2. Recompute decisions during traceback

If the DP value table is still kept, we can re-examine valid choices and find one that satisfies the recurrence equation:

~~~text
reconstruct(state):
    while state is not base:
        for action in valid_actions(state):
            if candidate_value(action, state) == dp[state]:
                choose action
                state = next_state(state, action)
                break
~~~

Advantages:

- No need to store a separate decision table.
- Can save memory if the DP table is already being kept.

Disadvantages:

- Must re-check the choices at every traced state.
- Must ensure accurate comparisons, especially when values are real numbers.
- If the DP table has been compressed or discarded, there may not be enough information to check the choices.

Let \(d(s)\) be the number of choices to check at state \(s\). If traceback traverses a set of states \(P\), the time to find the decisions again is bounded by:

\[
O\left(\sum_{s\in P}d(s)\right).
\]

If the number of choices per state is bounded by a constant, this cost is \(O(L)\). If each state has many choices, rescanning can become much more significant.

## 6. Example 1: reconstructing the item set in the 0/1 knapsack problem

Given \(n\) items. Item \(i\) has weight \(w_i\) and value \(v_i\). The knapsack has capacity \(W\). Each item may be selected at most once.

Let:

\[
dp[i][c]
=\text{maximum value using items }1,\ldots,i
\text{ with capacity }c.
\]

With non-negative weights and values, the recurrence is:

\[
dp[i][c]=
\begin{cases}
dp[i-1][c], & w_i>c,\\
\max(dp[i-1][c],\ dp[i-1][c-w_i]+v_i), & w_i\leq c.
\end{cases}
\]

Base condition:

\[
dp[0][c]=0.
\]

We compute the table in increasing order of \(i\) and \(c\) from 0 to \(W\). There are \(O(nW)\) states, and each state checks at most two choices, so:

\[
T_{\mathrm{value}}=O(nW).
\]

### 6.1. Reconstruction by comparing two choices

After computation finishes, the optimal value is \(dp[n][W]\). Starting from \(i=n\), \(c=W\):

~~~text
selected = empty list
i = n
c = W

while i > 0:
    if dp[i][c] == dp[i - 1][c]:
        # Có thể bỏ món i mà vẫn giữ giá trị tối ưu
        i = i - 1
    else:
        # Món i được chọn trong phương án tối ưu đã xác định
        append i to selected
        c = c - w[i]
        i = i - 1

reverse(selected)
~~~

When both choices achieve the optimal value, the equality condition above chooses to skip item \(i\). This is a valid tie-breaking rule; the result may differ from another optimal solution but still achieves the optimal value.

Each loop iteration decreases \(i\) by one, so there are at most \(n\) steps:

\[
T_{\mathrm{reconstruct}}=O(n).
\]

Reversing the selected list takes \(O(k)\), where \(k\leq n\), so total reconstruction time remains \(O(n)\). If the list of \(k\) items must be output, the time to write the output is also \(O(k)\).

### 6.2. Storing a decision table

Instead of re-comparing values, we can store:

\[
take[i][c]=
\begin{cases}
1,&\text{if item }i\text{ is selected in the optimal solution},\\
0,&\text{if item }i\text{ is skipped}.
\end{cases}
\]

During computation:

~~~text
skip = dp[i - 1][c]
take_value = -infinity
if w[i] <= c:
    take_value = dp[i - 1][c - w[i]] + v[i]

if take_value > skip:
    dp[i][c] = take_value
    take[i][c] = true
else:
    dp[i][c] = skip
    take[i][c] = false
~~~

During traceback, read the take array; if true, add item \(i\) and decrease the capacity by \(w_i\). Then decrease \(i\) in all cases.

The take table has \(O(nW)\) cells, each requiring only one bit or a corresponding storage unit. The value computation cost remains \(O(nW)\), reconstruction time is \(O(n)\), and extra memory is \(O(nW)\).

### 6.3. What if only a 1D array is used?

To compute the 0/1 knapsack value, we can use an array:

\[
dp[c],\qquad 0\leq c\leq W,
\]

and iterate \(c\) in decreasing order for each item. Value memory decreases from \(O(nW)\) to \(O(W)\).

However, after finishing the update for an item, the 1D array no longer separately retains the rows \(dp[i-1][c]\). Therefore, the 2D traceback method above cannot be used without storing additional information.

Options include:

- Storing the take decision table, which still costs \(O(nW)\) memory for traceback.
- Keeping the necessary DP rows, which uses more memory than keeping just one row.
- Recomputing parts of the DP during traceback, trading time for memory.
- Using divide-and-conquer or checkpoint techniques if the problem and recurrence structure support them.

Key point: optimizing memory for the **value** does not automatically preserve enough information to reconstruct the **solution**.

## 7. Example 2: reconstructing the longest common subsequence (LCS)

Given two strings \(X\) of length \(m\) and \(Y\) of length \(n\). An LCS is a common subsequence of maximum length; characters in a subsequence preserve their relative order but need not be contiguous.

Let:

\[
dp[i][j]=LCS(X[1..i],Y[1..j]).
\]

Recurrence:

\[
dp[i][j]=
\begin{cases}
dp[i-1][j-1]+1,&X_i=Y_j,\\
\max(dp[i-1][j],dp[i][j-1]),&X_i\ne Y_j.
\end{cases}
\]

Base conditions:

\[
dp[0][j]=dp[i][0]=0.
\]

There are \(O(mn)\) states, each computed in \(O(1)\), so the time to compute the LCS length is \(O(mn)\). The optimal value is \(dp[m][n]\).

### 7.1. Traceback from the last cell

Start at \((i,j)=(m,n)\):

- If \(X_i=Y_j\), that character belongs to an optimal LCS; record it and move to \((i-1,j-1)\).
- If \(X_i\ne Y_j\), compare \(dp[i-1][j]\) and \(dp[i][j-1]\). Move to the cell with the larger value.
- If both cells are equal, either direction can be chosen; both can lead to an optimal LCS.
- Stop when \(i=0\) or \(j=0\).

Pseudocode:

~~~text
i = m
j = n
answer = empty sequence

while i > 0 and j > 0:
    if X[i] == Y[j]:
        append X[i] to answer
        i = i - 1
        j = j - 1
    else if dp[i - 1][j] > dp[i][j - 1]:
        i = i - 1
    else:
        j = j - 1

reverse(answer)
~~~

Each step decreases at least one index, so there are at most \(m+n\) steps:

\[
T_{\mathrm{reconstruct}}=O(m+n).
\]

The LCS length does not exceed \(\min(m,n)\), so storing and reversing the result takes \(O(\min(m,n))\) memory. Total time for value computation and reconstruction remains \(O(mn)\), while reconstruction is of smaller order than table computation when \(m,n\) are large.

### 7.2. If only two rows are stored to compute the length

We can compute the LCS length using two consecutive DP rows, using \(O(\min(m,n))\) memory instead of \(O(mn)\). However, when only the last two rows remain, earlier cells needed for traceback have been overwritten.

To reconstruct the subsequence, we can:

- Keep the entire dp table.
- Store additional decisions or necessary information for each cell.
- Use a divide-and-conquer algorithm such as Hirschberg's: compute forward and backward rows to find an optimal split point, then recursively reconstruct the two halves.

Hirschberg's algorithm reconstructs an LCS in \(O(mn)\) time and auxiliary memory linear in the length of the shorter string, excluding output storage and recursion stack cost. This technique saves table memory but requires recomputing DP rows in subproblems.

## 8. Example 3: reconstructing optimal parenthesization in matrix-chain multiplication

Given \(n\) matrices \(A_1,\ldots,A_n\) whose dimensions are compatible for multiplication in order. Matrix multiplication is associative, so different parenthesizations of the same product can have different costs.

Let:

\[
m[i][j]=\text{minimum multiplication cost for }A_i\cdots A_j.
\]

If the matrix dimensions are described by \(p_0,p_1,\ldots,p_n\), the recurrence is:

\[
m[i][j]=
\min_{i\leq k<j}
\left(
m[i][k]+m[k+1][j]+p_{i-1}p_kp_j
\right).
\]

Base conditions:

\[
m[i][i]=0.
\]

We additionally store:

\[
split[i][j]
=\text{position }k\text{ that achieves the minimum cost}.
\]

During reconstruction, use split to build the expression tree:

~~~text
build(i, j):
    if i == j:
        return "A" + i

    k = split[i][j]
    left = build(i, k)
    right = build(k + 1, j)
    return "(" + left + " x " + right + ")"
~~~

Computing the table has \(O(n^2)\) states and each state tries \(O(n)\) split points:

\[
T_{\mathrm{value}}=O(n^3).
\]

The split table has \(O(n^2)\) elements. The final expression tree has \(n\) leaves and \(n-1\) multiplication nodes, so building the tree or parenthesized string takes \(O(n)\) time if each node is created in constant time and the output is concatenated using an appropriate structure.

This example illustrates that the decision to store need not be a simple action like take/skip. It can be a split point, a parent edge, or a transition index.

## 9. Reconstructing the shortest path in a directed acyclic graph

A path problem can also be formulated using dynamic programming. On a directed acyclic graph (DAG), we can iterate through vertices in topological order. Let:

\[
dist[v]=\text{shortest path length from source }s\text{ to }v.
\]

When examining edge \(u\to v\) with weight \(w(u,v)\), if:

\[
dist[u]+w(u,v)<dist[v],
\]

we update:

\[
dist[v]=dist[u]+w(u,v),
\qquad parent[v]=u.
\]

The parent array stores the vertex immediately preceding \(v\) on the best path recorded.

After processing the vertices in topological order, if destination \(t\) is reachable, trace back:

~~~text
path = empty list
v = t

while v != NONE:
    append v to path
    if v == s:
        break
    v = parent[v]

reverse(path)
~~~

If the path has \(L\) vertices, traceback time is \(O(L)\), and the parent array uses \(O(V)\) memory for \(V\) vertices. The time to compute distances via topological traversal and edge relaxation is \(O(V+E)\), where \(E\) is the number of edges.

A DAG guarantees that edges follow topological order, so the traceback path does not form a cycle. For problems with cycles, parent update rules must be designed to guarantee that the parent chain terminates and does not form a loop.

## 10. General cost formulas

Let:

- \(S\): number of states computed.
- \(E\): total number of state transitions examined during the DP computation phase.
- \(P\): set of states traversed when reconstructing a solution.
- \(d(s)\): number of choices that must be checked at state \(s\) if decisions are not pre-stored.
- \(L\): size of the generated output.

If each state is computed by examining all transitions and each transition costs constant time:

\[
T_{\mathrm{DP}}=O(S+E).
\]

If the best decision is stored for each state and each traceback step takes \(O(1)\):

\[
T_{\mathrm{reconstruct}}=O(|P|+L).
\]

In many problems, each traceback step produces one output element, so \(|P|=O(L)\), and we can write:

\[
T_{\mathrm{reconstruct}}=O(L).
\]

If decisions are not stored and choices must be scanned to find them again:

\[
T_{\mathrm{reconstruct}}
=O\left(\sum_{s\in P}d(s)+L\right).
\]

Additional memory when storing one constant-size choice per state is \(O(S)\). If a state needs to store a list of multiple choices, space depends on the total number of choices retained.

Total time:

\[
T_{\mathrm{total}}
=T_{\mathrm{DP}}+T_{\mathrm{reconstruct}}.
\]

If \(T_{\mathrm{DP}}\) is much larger than \(L\), reconstruction may not change the asymptotic order of total time. Even so, it must still be accounted for and can significantly increase memory.

## 11. The output can determine the lower bound

Suppose the algorithm must return a sequence of \(L\) elements. In a model where writing one element costs \(O(1)\), generating the output alone requires:

\[
\Omega(L)
\]

time.

Therefore, an \(O(L)\) reconstruction procedure is optimal with respect to output size. One cannot expect to reconstruct a path of length \(L\) in \(o(L)\) time if every vertex must be output.

If only the optimal value is needed, the algorithm may not need to produce a long output. For example, computing the LCS length returns only a single integer; reconstructing the LCS string must produce up to \(\min(m,n)\) characters.

When comparing two algorithms, the output requirement must be agreed upon. An algorithm returning only the optimal value and an algorithm returning both the value and the solution are not performing the same task.

## 12. Store one decision or store the entire solution at each state?

An easy-to-write but potentially expensive implementation is to store the entire best solution inside each DP cell. For example, at each knapsack state, we copy the list of currently selected items to form a new list.

If there are \(S\) states and each intermediate solution has maximum length \(L\), storing copies can take up to:

\[
O(SL)
\]

memory, and copying time can also increase correspondingly.

Usually it is better to store a decision code or a pointer to the previous state:

~~~text
choice[state] = selected_action
~~~

or:

~~~text
parent[state] = predecessor_state
~~~

After DP completes, build the solution only once by following the pointers. This approach usually reduces memory from storing multiple solution copies down to \(O(S)\) for the decision table, plus \(O(L)\) for the output.

If a state can have multiple optimal predecessors and only **one** solution is required, storing one predecessor suffices. If **all** optimal solutions are needed, all optimal branches must be stored or regenerated; the number of solutions can grow exponentially.

## 13. Handling multiple equally optimal solutions

A state may have multiple choices that achieve the same optimal value. For example:

\[
dp[s]=\min(dp[s_1]+c_1,\ dp[s_2]+c_2).
\]

If both sides are equal, both transitions are valid in an optimal solution.

There are three common requirements:

1. **Return any single optimal solution:** store one choice achieving the optimum; on ties, break ties according to a fixed rule.
2. **Return an optimal solution under a secondary criterion:** add a tie-breaking rule, such as fewer elements, lexicographically smaller order, or prioritizing a specific action.
3. **Enumerate all optimal solutions:** store or regenerate all transitions achieving the optimum and traverse the entire graph of optimal choices.

The third case can have a very large output. If there are \(K\) solutions, enumeration time is at least \(\Omega(K)\), not counting the size of each solution. A decision table that keeps only one choice cannot satisfy the requirement of listing all solutions.

When floating-point numbers are involved, exact equality comparisons may be inappropriate due to floating-point error. Exact arithmetic, scaled integers, or a well-defined tolerance threshold may be needed. Comparison rules during traceback must be consistent with those used when computing DP.

## 14. Reducing memory via divide-and-conquer reconstruction

Some problems allow reconstructing a solution without keeping the entire DP table. The general idea is:

1. Split the original problem into two parts.
2. Compute DP information from the start up to a boundary.
3. Compute DP information from the end back to that boundary.
4. Combine the two results to determine a split point lying on an optimal solution.
5. Recursively reconstruct the solutions in the two parts.

Hirschberg's algorithm for LCS is an example. Instead of keeping the entire \(m\times n\) table, the algorithm uses forward and backward DP rows to find the split position. Then it solves the two subproblems. Time remains \(O(mn)\), but auxiliary memory is reduced to linear in the length of the shorter string, excluding output and recursion stack.

This technique is useful when:

- The 2D DP table is too large to fit in RAM.
- The formula can compute values on a boundary using small memory.
- An optimal split point can be found by combining results from both sides.

Not every DP problem has a suitable split. To apply it, one must prove that the chosen split point lies on at least one optimal solution.

## 15. Checkpoints and partial recomputation

Another option is to store milestones (checkpoints) instead of storing decisions at every state. For example, in layered DP:

- Store the value table at certain layers spaced \(q\) steps apart.
- When needing to reconstruct a segment, recompute the intermediate layers from the nearest checkpoint.
- Build the decisions within that segment and then continue to the previous segment.

If there are \(n\) layers, storing one checkpoint every \(q\) layers can reduce the number of tables that must be kept, but requires additional recomputation time. The exact cost depends on the size of each layer, the number of checkpoints, and the number of recomputations.

General trade-offs:

| Approach | Decision memory | Reconstruction time |
|---|---:|---:|
| Store decisions at every state | \(O(S)\) | Typically \(O(L)\) |
| Keep value table and infer choices | No separate decision table needed | Additional choice-scanning cost |
| Checkpoints and recomputation | Lower than storing all states, depending on checkpoint spacing | Increases due to recomputation |
| Divide-and-conquer reconstruction | Can reduce table memory | Usually requires recomputing parts of DP |

There is no single always-best choice. One must consider RAM limits, allowed time, data access costs, and the complexity of proving reconstruction correctness.

## 16. Correctness of the reconstruction procedure

A correct reconstruction procedure must guarantee three properties.

**Optimal decision:** for every traced state, the stored decision must achieve the optimal value according to that state's recurrence equation.

**Progress:** after each step, the procedure must move to a smaller state under a well-founded order, or advance toward a base state. This guarantees termination.

**Consistency:** consecutive decisions must form a valid solution. For example, in 0/1 knapsack, when selecting item \(i\), the next state must reduce capacity and decrease the item index; the same item must not be selected again.

This can be proved by induction on states:

1. At a base state, the empty solution or direct solution is valid and optimal.
2. Assume the reconstruction procedure is correct for smaller sub-states.
3. The decision stored at the current state achieves the optimum according to the recurrence.
4. Combining that decision with the optimal solution reconstructed from the sub-state yields a valid solution whose value equals the DP value.

Therefore, the constructed solution is optimal.

## 17. Guaranteeing traceback termination

A serious bug is when the parent table or decision table forms a cycle. Then traceback can loop infinitely.

To avoid this error:

- Design transitions so that each step decreases an index, reduces problem size, or follows topological order.
- Never update predecessors in a way that creates a cycle in the state graph.
- Clearly define base states and the stopping condition of the traceback loop.
- A step-count limit based on the number of states or layers can be added as a defensive check in production programs.

In index-ordered DP, for example where \(dp[i][j]\) depends on cells with smaller indices, traceback usually decreases \(i\), \(j\), or both. In a DAG, tracing parent backward goes against topological order, so it cannot return to a vertex that came after itself.

If multiple choices are equally optimal, every stored choice must still advance toward a smaller state. Do not choose a transition merely because its value is equal if that transition does not guarantee termination.

## 18. I/O cost and out-of-memory decision storage

When the number of states is very large, the decision table may not fit in RAM. In that case, the cost of storing and reading decisions can become a significant portion of total time.

If each decision record has size \(r\) bytes and there are \(S\) states, the raw storage size is:

\[
S\cdot r\text{ bytes}.
\]

If data is read in blocks of size \(B\), the minimum number of block reads depends on layout and traceback order. Backward traceback may read cells in non-sequential order, causing many random accesses.

Several ways to reduce cost:

- Store decisions in compact encodings, such as one bit for take/skip or a few bits for direction.
- Lay out decisions according to the commonly used traceback order.
- Group data into blocks and keep nearby blocks in cache/buffer.
- Use checkpoints to reduce the amount of data that must be written and read.
- Consider recomputation when CPU cost is lower than random I/O cost.

The RAM model may treat accessing one cell as \(O(1)\), whereas the I/O model must count block reads and writes. The two models answer two different performance questions.

## 19. Empirical measurement of reconstruction cost

When evaluating a DP implementation, the value-computation phase and the reconstruction phase should be measured separately:

- Time to build the value table.
- Time to create the decision table.
- Traceback time.
- Number of states traversed during reconstruction.
- Output length.
- Peak memory of the value table, decision table, and result buffer.
- Number of bytes read/written if decisions are stored outside RAM.

Multiple input sizes should be run and trends recorded. For example, if the number of states quadruples when each dimension doubles, the \(O(mn)\) table computation time may nearly quadruple, while the traceback path length grows only as \(m+n\).

Measurements can be affected by memory allocation, cache, garbage collection, string concatenation, and output storage. If string concatenation creates a new copy at every step, total cost can be higher than linear. Using a buffer or list structure and converting once helps reflect the expected \(O(L)\) cost more closely.

## 20. Summary table of examples

| Problem | Value computation cost | Reconstruction information | Typical reconstruction time |
|---|---:|---|---:|
| 0/1 Knapsack | \(O(nW)\) | DP table or take/skip decisions | \(O(n)\) |
| LCS | \(O(mn)\) | DP table or traceback directions | \(O(m+n)\) |
| Matrix-chain multiplication | \(O(n^3)\) | Split points split[i][j] | \(O(n)\) to build tree/parenthesization |
| Shortest path on a DAG | \(O(V+E)\) | Predecessor array parent | \(O(L)\) |

The upper bounds assume each read of a decision or predecessor takes constant time and the output is constructed efficiently. DP table and decision memory must be summed separately.

## 21. Procedure for choosing a reconstruction strategy

When designing a dynamic programming algorithm, follow this sequence:

1. **Determine the output:** does the problem need only the optimal value, one optimal solution, or all optimal solutions?
2. **Identify the ending state:** which DP cell or state represents the original problem?
3. **Identify the optimal decision:** what action, predecessor, or split point does each state need to store?
4. **Choose a storage method:** store decisions separately, infer from the value table, or use checkpoints/divide-and-conquer.
5. **Verify progress:** every traceback step must advance toward a base state.
6. **Compute reconstruction time:** count the number of traversed states, choices to scan, and output construction cost.
7. **Compute memory:** sum the DP table, decision table, result buffer, and traceback stack.
8. **Handle ties:** decide whether any optimal solution, a solution with a secondary criterion, or all solutions are required.
9. **Check correctness:** prove that stored decisions achieve optimality and combine into a valid solution.
10. **Measure when needed:** separately measure table computation, traceback, allocation, and I/O.

## 22. Common pitfalls

- **Assuming the optimal value is the solution:** a number such as minimum cost does not indicate the sequence of actions that achieved it.
- **Storing the full solution at every state:** copying lists or strings in every cell can cause memory and time to grow dramatically.
- **Compressing the DP table and still expecting direct traceback:** old rows or states may have been overwritten.
- **Neither storing decisions nor keeping enough values:** then the optimal step cannot be determined again.
- **Ignoring ties:** an arbitrary choice may suffice for one optimal solution, but not if enumerating all or prioritizing a secondary criterion is required.
- **Undercounting output cost:** generating \(L\) elements requires at least \(\Omega(L)\) time in standard models.
- **Using inconsistent floating-point comparisons:** traceback may fail to recognize the transition that produced the DP value due to rounding error.
- **Creating cycles in the predecessor table:** traceback fails to terminate if pointers return to an already visited state.
- **Confusing reconstruction time with DP computation time:** the two phases involve different numbers of states and different costs.
- **Ignoring I/O:** large decision tables can cause traceback to be limited by reads/writes rather than CPU operations.

## 23. Self-check

**Question 1.** How does computing the optimal value differ from reconstructing the solution?

**Answer:** Computing the optimal value finds the best numerical result of the problem; reconstructing the solution rebuilds the actions, items, or path that produce that number.

**Question 2.** If there are \(S\) states and each state stores a constant-size choice, how much memory does the decision table require?

**Answer:** \(O(S)\), because each state stores a constant amount of information.

**Question 3.** If a solution has \(L\) steps and each traceback step takes \(O(1)\), what is the reconstruction time?

**Answer:** \(O(L)\), excluding output cost if the output has a different structure requiring conversion.

**Question 4.** In 0/1 knapsack, why must the item index \(i\) be decreased after each step during traceback?

**Answer:** Because state \(dp[i][c]\) considers only items from 1 to \(i\). Decreasing \(i\) ensures an already decided item is not reconsidered and eventually reaches the base row.

**Question 5.** Why are two DP rows enough to compute the LCS length, yet insufficient to trace back an LCS directly?

**Answer:** Two rows hold only the values needed for the next computation; cells in older rows have been overwritten, whereas traceback needs to know the path through the earlier table.

**Question 6.** If multiple transitions achieve the optimal value and only one optimal solution is needed, what should be done?

**Answer:** One optimal transition can be stored according to a fixed tie-breaking rule. If all solutions are needed, all optimal transitions must be retained or regenerated.

**Question 7.** When is storing separate decisions advantageous over inferring decisions from the DP table?

**Answer:** When rescanning many choices is expensive or the value table will be freed; storing decisions enables fast, direct traceback in exchange for additional memory.

**Question 8.** Why must a traceback procedure guarantee that every step advances toward a base state?

**Answer:** To prevent infinite loops or cycles in the predecessor table, while proving that solution reconstruction terminates.

## Conclusion

Dynamic programming can compute the optimal value without yet producing a concrete solution. To reconstruct the solution, we must store decisions, predecessors, or keep enough of the value table to infer optimal transitions during traceback. If there are \(S\) states and each state stores a constant-size decision, decision memory is \(O(S)\); if the solution has \(L\) steps, traceback typically takes \(O(L)\) time when each step is determined in \(O(1)\). Knapsack, LCS, matrix-chain multiplication, and shortest paths show different ways to store information depending on state structure. When memory must be reduced, recomputation, checkpoints, or divide-and-conquer can be used, but the extra time must be accounted for. Always distinguish value computation time, reconstruction time, table memory, and output construction cost to evaluate an algorithm completely.
