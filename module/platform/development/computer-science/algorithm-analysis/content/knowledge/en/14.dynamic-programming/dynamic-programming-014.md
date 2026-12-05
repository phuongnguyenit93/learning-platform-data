# Pitfalls of omitting transition loops or counting unreachable states

In the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also covers lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions with respect to input scale.

This lesson belongs to the chapter **Dynamic Programming**. A dynamic programming program can have a correct recurrence relation yet still return the wrong result because the loop does not iterate over all valid transitions, or because the program treats an unreachable state as if it already had a valid value. These two errors often appear together: an incomplete loop misses a predecessor so the best result is not considered; conversely, wrongly initializing an unreachable state can create a spurious transition and make the result look valid.

To avoid errors, dynamic programming should be viewed as a computation on a state graph. We must properly define the states, list all transition edges completely, use only already-computed predecessor values, and clearly distinguish states that have a solution from states that do not.

## 1. State and transition model

A dynamic programming problem can be represented by a directed graph:

\[
G=(\mathcal S,\mathcal E)
\]

Where:

- \(\mathcal S\) is the set of states.
- \(\mathcal E\) is the set of valid transitions between states.
- Base states contain known initial values.
- The value of a state is computed from predecessor states according to the rules of the problem.

For a minimization problem, a common transition form is:

\[
dp[v]=\min_{(u,v)\in\mathcal E}
\{dp[u]+w(u,v)\}
\]

For a maximization problem:

\[
dp[v]=\max_{(u,v)\in\mathcal E}
\{dp[u]+w(u,v)\}
\]

These formulas also require base conditions and a way to handle when there is no valid predecessor. If a state cannot be reached from base states, it does not have a finite optimal value in the usual sense.

### 1.1. What is the role of the transition loop?

The transition loop is the part of the code that enumerates allowed choices or predecessors. For example:

~~~text
for each state v in valid_order:
    for each predecessor u of v:
        candidate = dp[u] + weight(u, v)
        dp[v] = min(dp[v], candidate)
~~~

The inner loop must examine every valid predecessor required by the recurrence relation. If it examines only a subset, the algorithm is solving a different problem: it optimizes over a restricted set of transitions.

A formula written with min or max notation can hide a large loop. For instance:

\[
dp[i]=\min_{0\leq j<i}\{dp[j]+cost(j,i)\}
\]

means all j in the valid domain must be examined, unless there is a proof or data structure that allows replacing the full traversal.

### 1.2. Reachable and unreachable states

A state v is reachable if there exists a valid sequence of transitions from at least one base state to v.

If no such sequence exists, the state is unreachable. Its value depends on the problem:

- For shortest path problems, the value is usually \(+\infty\).
- For longest path problems, the value is usually \(-\infty\).
- For counting-ways problems, the number of ways is 0.
- For reachability problems, the value is false.

An arbitrary numeric value such as 0 cannot be used for every type of problem. The initialization value must be the identity element appropriate for the recurrence's combining operation.

### 1.3. Three things that must hold simultaneously

A DP solution must guarantee:

1. **Transition completeness:** every valid way to enter a state is considered.
2. **Reachability correctness:** only predecessor states with valid values are used; unreachable states do not generate spurious candidates.
3. **Ordering correctness:** before using a predecessor state, its value has already been computed correctly.

Missing any one of these conditions can make the result wrong even if the general formula looks reasonable.

## 2. Error of omitting part of a transition loop

Consider the problem of finding the minimum cost to go from state 0 to state X. We have jump steps in set C; from x we can transition to x+c if it does not exceed X, with cost 1 per step.

Definition:

\[
dp[x]=\text{minimum number of steps to reach sum }x
\]

Formula:

\[
dp[0]=0
\]

\[
dp[x]=\min_{\substack{c\in C\\c\leq x}}
(dp[x-c]+1)
\]

To compute dp[x], every valid c in set C must be examined.

Suppose \(C=\{1,3,4\}\), X = 6. The optimal solution is 3 + 3, needing 2 steps. If the loop only checks c = 1 and c = 4, the algorithm never considers transitioning from 3 to 6 with jump step 3. It may return a larger result or wrongly conclude that the state is unreachable, depending on the implementation.

~~~text
MIN-STEPS(C, X):
    dp[0] = 0
    for x = 1 to X:
        dp[x] = INF
        for each c in C:
            if c <= x:
                dp[x] = min(dp[x], dp[x - c] + 1)
    return dp[X]
~~~

The loop above represents the transition set correctly, but needs an added check for whether dp[x-c] is reachable before adding. The safe version is presented in a later section.

### 2.1. Why can omitting one transition corrupt later states as well?

The value dp[x] may be used to compute many states greater than x. If a good transition is missed at x, the error is not confined to a single cell:

- dp[x] may be greater than the optimal value.
- States depending on x may continue receiving wrong values.
- A final result can be wrong even if the final state checks all its direct transitions.

Therefore, checking only the loop of the target state is not enough. One must verify that every intermediate state is computed from all of its predecessors.

### 2.2. Time bounds must be based on the actual loop

If there are X+1 states and each state examines at most K jump steps, the time bound is:

\[
O(XK)
\]

If a version of the code examines only a subset of the jump steps, the runtime might be lower, but the result no longer solves the defined problem. Complexity analysis does not replace verifying transition completeness.

## 3. Example: shortest path on a DAG

Given a directed acyclic graph (DAG) with edge weights, we want to find the shortest path from source s to reachable vertices.

Let:

\[
dist[v]=\text{shortest path cost from s to v}
\]

Initialization:

\[
dist[s]=0,\qquad dist[v]=+\infty\quad(v\ne s)
\]

Traverse vertices in topological order. For each vertex u, all outgoing edges \(u\to v\) must be examined:

\[
dist[v]=\min(dist[v],dist[u]+w(u,v))
\]

Pseudocode:

~~~text
DAG-SHORTEST-PATH(G, s):
    for each vertex v:
        dist[v] = INF
    dist[s] = 0

    for each vertex u in topological_order(G):
        if dist[u] == INF:
            continue

        for each edge (u, v, weight) leaving u:
            dist[v] = min(dist[v], dist[u] + weight)

    return dist
~~~

The condition that dist[u] equals INF prevents expanding an unreachable vertex. The inner loop traverses all edges leaving u, so it does not miss paths that could improve dist[v].

### 3.1. Concrete example

Consider the edges:

| Edge | Weight |
|---|---:|
| s → a | 2 |
| s → b | 10 |
| a → b | 3 |
| b → t | 1 |
| a → t | 9 |

A valid topological order is s, a, b, t.

- From s: dist[a] = 2, dist[b] = 10.
- From a: examine both outgoing edges; dist[b] is improved to 5, dist[t] to 11.
- From b: dist[t] is improved to 6.
- Result: shortest path to t has cost 6.

If the loop at a only checks edge a → t and skips a → b, state b keeps the value 10. When processing b, dist[t] becomes 11. The result is wrong because the path s → a → b → t of cost 6 was skipped early on.

### 3.2. Why is topological order needed?

If b is processed before a in the example above, b may be expanded with dist[b] = 10 before the better path through a is discovered. If we do not return to process b afterward, the improvement to dist[b] does not propagate to t.

Topological order guarantees every predecessor u of v is processed before v. Because the graph has no cycles, such an order exists.

For graphs with cycles, this single-pass topological argument cannot be used. One must choose an algorithm suited to the cycle structure and weights, such as Bellman–Ford for shortest paths with negative edges within the algorithm's conditions. Necessary relaxation passes must not be omitted merely because one loop has visited every vertex once.

## 4. Unreachable data: wrong initialization produces spurious solutions

A serious mistake is initializing every state to 0 and treating 0 as a valid result. This is only valid for certain problems and specific base states.

For a minimization problem, if every dp[v] initially equals 0, the algorithm may treat every state as already reachable with cost 0. Transitions from states with no path can generate spurious candidates.

### 4.1. Coin change example

Given coins of denominations \(C=\{4,6\}\). Ask whether sum X can be formed using these coins, or what the minimum number of coins needed is.

For X = 5, there is no way to form sum 5.

Define dp[x] as the minimum number of coins to form sum x. Correct initialization:

\[
dp[0]=0
\]

\[
dp[x]=+\infty\quad(x>0)
\]

Transition:

\[
dp[x]=\min_{\substack{c\in C\\c\leq x\\dp[x-c]<\infty}}
(dp[x-c]+1)
\]

If every dp[x] is initialized to 0, dp[5] will remain 0 even though there is no way to form sum 5. This result is not only wrong about the number of coins; it also confuses “cannot be formed” with “formed without needing any coins”.

### 4.2. Identity elements depend on the optimization operation

| Problem type | Initialization value for unreachable state |
|---|---|
| Minimize cost | \(+\infty\) |
| Maximize score or weight | \(-\infty\) |
| Count ways | 0 |
| Check reachability | false |
| Find maximum over choice set | \(-\infty\) before checking choices |
| Find minimum over choice set | \(+\infty\) before checking choices |

Base states must be assigned separate values according to the problem definition. One should not replace everything with the identity element and forget to assign the starting states.

## 5. Avoiding adding or combining with unreachable states

Even when initialized with INF, checking before computing a candidate is still necessary. In bounded integer models, the expression INF + w can overflow or turn into a very small negative value.

Safe version:

~~~text
for each state v in valid_order:
    for each predecessor u of v:
        if dp[u] == INF:
            continue

        candidate = dp[u] + cost(u, v)
        dp[v] = min(dp[v], candidate)
~~~

For maximization problems, check whether the predecessor state equals negative infinity. For counting problems, a state with 0 ways usually contributes nothing, though multiplication or addition must still follow the specific counting formula.

### 5.1. INF is a representative value, not mathematical infinity

In implementation, INF is usually a finite constant chosen sufficiently large. One must ensure:

- Every valid result lies in a range smaller than INF.
- Adding an edge cost or weight does not cause overflow.
- INF is not used as a valid value to continue transitioning.
- Comparisons and data types have a sufficiently wide range.

If a safe sentinel cannot be chosen, use a data pair consisting of a reachability flag and a value:

~~~text
reachable[v] = false
value[v] = arbitrary_initial_value
~~~

When updating, generate a candidate from u only if reachable[u] is true. This approach cleanly separates reachability state from numeric value.

### 5.2. Do not confuse value 0 with an uncomputed state

In memoization, the value 0 can be a valid answer. For example, the number of ways to form sum 0 is 1 in many counting problems, while the maximum value can be 0 when no elements are chosen.

If the condition memo[state] not equal to 0 is used to check whether it has been computed, states with answer 0 will be recomputed many times. This can sharply increase runtime and cause unnecessary repeated recursion.

Store the computation status separately:

~~~text
if computed[state]:
    return memo[state]

memo[state] = solve_dependencies(state)
computed[state] = true
return memo[state]
~~~

If the problem has cyclic dependencies, three states may be needed: unvisited, computing, and finished computing. The computing flag helps detect unexpected dependency cycles.

## 6. Distinguishing uncomputed from unreachable

These two concepts are different:

- **Uncomputed:** the algorithm has not yet performed the computation for the state.
- **Unreachable:** by the structure of the problem, there is no valid sequence of transitions from base states to that state.
- **Computed and reachable:** has a valid value.
- **Computed and unreachable:** concluded that the state has no solution.

If a single sentinel value is used for both “uncomputed” and “unreachable”, the algorithm may fail to distinguish whether it needs to compute or return an infeasible result.

A clear representation:

| Memo state | Meaning |
|---|---|
| UNSEEN | Not yet requested for computation |
| COMPUTING | Currently computing; revisiting may indicate a cycle |
| DONE_REACHABLE | Computed and has a solution |
| DONE_UNREACHABLE | Computed and concluded to have no solution |

In a DP on a DAG, the COMPUTING state usually does not occur if the order and dependency relations are right. In memoized recursion, this flag is useful for detecting an unmodeled cycle.

### 6.1. Top-down pseudocode with memoization and reachability

~~~text
SOLVE(state):
    if status[state] == DONE_REACHABLE:
        return memo[state]

    if status[state] == DONE_UNREACHABLE:
        return UNREACHABLE

    if status[state] == COMPUTING:
        report dependency cycle

    status[state] = COMPUTING
    best = IDENTITY_FOR_MIN

    for each valid predecessor p of state:
        result = SOLVE(p)

        if result is reachable:
            best = min(best, result.value + transition_cost(p, state))

    if no valid candidate was found:
        status[state] = DONE_UNREACHABLE
        return UNREACHABLE

    memo[state] = best
    status[state] = DONE_REACHABLE
    return best
~~~

The pseudocode uses a minimization problem for illustration. For maximization or counting-ways problems, the combining operation and identity value need to change. A base state must be handled separately and marked DONE_REACHABLE with the corresponding base value.

## 7. Loop order errors that change the allowed transition set

There are algorithms with the same number of states and the same surface-level formula, yet the loop traversal direction determines whether a state can reuse just-updated data.

### 7.1. 0/1 knapsack: capacity must be traversed in decreasing order

With n items, each item can be chosen at most once. Using a one-dimensional array:

~~~text
for each item i:
    for capacity c = W down to weight[i]:
        dp[c] = max(
            dp[c],
            dp[c - weight[i]] + value[i]
        )
~~~

Traversing c in decreasing order ensures that when updating dp[c], cell dp[c - weight[i]] still represents the result before considering item i. Thus item i is not reused in the same pass.

If c is traversed in increasing order:

~~~text
for each item i:
    for capacity c = weight[i] to W:
        dp[c] = max(
            dp[c],
            dp[c - weight[i]] + value[i]
        )
~~~

then dp[c - weight[i]] may already have been updated using item i itself. That item may be chosen multiple times, accidentally turning the problem into unbounded knapsack.

This is a loop-order error: every cell is still visited, but the predecessor value read no longer belongs to the state layer required by the 0/1 formula.

### 7.2. Reversing order can be right for another problem

In the unbounded coin change problem, if a coin can be used multiple times, traversing sums in increasing order can be appropriate:

~~~text
dp[0] = 0
for x = 1 to X:
    for each coin c:
        if c <= x and dp[x - c] is reachable:
            dp[x] = min(dp[x], dp[x - c] + 1)
~~~

Here, dp[x-c] is smaller than x so it has already been computed in the increasing order; reusing a denomination is right according to the problem model.

Therefore, there is no general rule that a loop must always increase or always decrease. Traversal direction must stem from the meaning of the states and how many times a choice is allowed to be used.

### 7.3. LCS: requires the right dependency order

For LCS, dp[i][j] depends on dp[i-1][j], dp[i][j-1], and dp[i-1][j-1]. Traversing i increasing and j increasing ensures predecessor cells already have values.

If both dimensions are traversed backward without changing the formula or storage method, the program may read uncomputed cells or default values. The loop still runs the right number of iterations, but the order does not respect the dependency graph.

## 8. When should unreachable data be skipped?

In a top-down DP, only states reachable from the initial state are called. In bottom-up, there may be many states in the table that cannot be reached. We can skip them if we have proved there is no valid transition path from base states.

For example, the grid path problem with obstacles. A blocked cell cannot be entered. Cells behind a closed wall may also be unreachable from the starting point.

Safe implementation:

- Mark blocked cells as invalid.
- Initialize remaining cells with the appropriate identity element.
- Update only from valid and reachable predecessors.
- Do not treat the default value of an unreachable cell as a path with a cost.

### 8.1. State pruning must preserve all optimal solutions

An algorithm can skip a state if there is a proof that the state cannot affect the answer. For example, in some optimization problems, a state dominated by another state can be eliminated.

However, one must not prune merely because the current value “looks bad”. One must prove that no extension of the eliminated state can produce a better solution than the retained solution.

Improper pruning is like omitting transitions: it loses a valid branch in the search space.

### 8.2. Unreachable states in counting DP

For counting-ways problems, the value 0 is often both a valid value of a computed state and the identity element when summing ways. If only dp[state] = 0 is used, we do not know whether that state has not yet been computed or has been computed and has 0 ways.

If this distinction affects memoization, store an extra computed flag. If bottom-up traverses the entire table in complete order, the value 0 may suffice for addition, though one must still ensure all dependencies have been processed.

## 10. Proving correctness: completeness, validity, and ordering

A reliable DP proof should have the following parts.

### 10.1. Base cases

Prove that base states are initialized according to the definition. Do not assign finite values to unreachable states if the problem requires distinguishing them.

### 10.2. Completeness of transitions

For a state v, prove that every valid solution ending at v must pass through at least one predecessor belonging to the enumerated set Pred(v).

If the optimal formula takes min or max, prove that the traversed predecessor set contains the predecessor of an optimal solution.

### 10.3. Validity of transitions

Prove that every examined transition obeys the problem constraints. For example:

- Does not exceed capacity.
- Does not use an item more times than allowed.
- Does not pass through a blocked cell.
- Does not violate ordering or prefix conditions.
- Does not enter a nonexistent state.

### 10.4. Computation order

Prove that each predecessor state already has its correct value before being used. For DP on a DAG, topological order satisfies this condition. For indexed tables, it can usually be proved by increasing or decreasing order of one or more indices.

### 10.5. Induction

Assume all predecessor states are computed correctly. Because the loop examines transitions completely and examines only valid transitions, the min/max or summation operation will produce the right value for the current state. Combined with the base cases, it follows that every state computed in order is correct.

### 10.6. Unreachable states

If there is no reachable predecessor, the algorithm must keep the state as unreachable. One must prove no valid transition from a reachable state was missed; otherwise, concluding unreachability is wrong.

## 11. Small test suite to detect bugs

Small examples can expose loop and reachability bugs before testing large data. Cases should be built targeting each assumption.

### 11.1. Only one reachable path

Create an input where only a single transition sequence leads to the answer. If the loop omits a transition type, the algorithm will fail to find the solution.

### 11.2. Multiple paths, where the optimal path is indirect

Use a graph with the best path passing through multiple intermediate states and a more expensive direct edge. This case detects failure to propagate improvements across states.

### 11.3. Unreachable state

Create an isolated state or a sum that cannot be formed. Check that the algorithm returns INF, false, 0 ways, or an appropriate “does not exist” result, instead of a finite default value.

### 11.4. State with value equal to 0

If 0 is a valid answer, check that memoization does not confuse it with an uncomputed state. This is a common error when using 0 as a sentinel.

### 11.5. Transition right at the boundary

Test choices at index 0, index n, capacity equal to exact weight, sum equal to exact target, or segment of minimum length.

### 11.6. Case with multiple predecessors

Create a state with multiple incoming paths. Ensure the loop checks all predecessors and updates min/max properly, not stopping after the first candidate without a proved condition.

### 11.7. Cross-checking with brute force

For small n, one can write a simple independent brute-force algorithm to compute the answer. Compare DP results on many small inputs, including cases with no solution. Brute force does not replace a proof, but it is very useful for finding implementation bugs.

## 12. Impact on time and memory complexity

Skipping a loop can make a program run faster, but that is not a valid optimization if it drops necessary transitions. Conversely, traversing unreachable states as well can make the program spend extra time without contributing to the answer.

Let S be the number of states in the table and E be the number of valid transitions:

- DP traversing a dense table and all transitions: typically \(O(S+E)\) if each transition is O(1).
- Top-down DP with memoization: typically \(O(R+E_R)\), where R is the number of reachable states and E_R is the number of transitions expanded from those states.
- DP traversing all candidate combinations even when unreachable: may cost according to the maximum table domain instead of the part actually needed.
- DP using a data structure to merge or optimize transitions: must add the update and query costs of that structure.

### 12.1. Dense table and sparse representation

If the state domain has size S but only R states are reachable, with R much smaller than S, a hash table or dictionary can save memory. However, looking up and storing keys has overhead; in the RAM model, hash lookup is usually assumed expected O(1), not an absolute worst-case guarantee for every implementation.

A dense table is advantageous when most states are used and accessed by contiguous indices. A sparse table is suitable when the state space is large while the number of reachable states is small.

### 12.2. Do not discard states just to reduce memory

If a state can affect the optimal solution, removing it from the table can lose information needed for later states. A state can only be discarded when it is proved that:

- It is unreachable.
- It is dominated by another state under a result-preserving relation.
- Its value can be reconstructed from data still stored.
- That piece of information is no longer needed by any future transition.

Memory compression is changing how information is stored. It must preserve all values needed for unprocessed transitions.

## 13. Common mistakes

**Traversing only a few predecessors.** A min or max formula may require examining an entire choice domain. Dropping a valid candidate can lose the optimal solution.

**Initializing all states to 0.** For minimization or maximization problems, 0 is usually not the value representing an unreachable state.

**Adding weights to INF.** Adding to a sentinel can overflow or create spurious candidates. Check reachability before combining.

**Using 0 as an uncomputed flag.** If the value 0 is a valid answer, the state will be recomputed or misidentified. Store a separate computed flag.

**Traversing in the wrong direction.** 0/1 knapsack traverses capacity in decreasing order; traversing in increasing order can reuse items in the same pass. Different traversal directions can represent a different problem.

**Processing a state before its predecessors.** A loop with enough iterations but not in topological order may read unupdated values.

**Pruning by intuition.** Dropping a state because its temporary value looks poor can eliminate a better extension. A dominance relation or bound must be proved.

**Not distinguishing uncomputed and unreachable.** A state that has been computed and concluded to have no solution is not the same as a state not yet requested for computation.

**Counting states while forgetting transitions.** One state may examine O(n) choices. Total time may be O(n²) even if the number of states is only O(n).

**Using test results to replace a proof.** Tests can find counterexamples but do not prove the loop covers all valid transitions.

## 14. Checklist for reviewing a dynamic programming implementation

When a DP solution returns the wrong result or has unusual complexity, review in order:

1. **Rewrite the state definition:** state clearly what the state represents and when it is reachable.
2. **List the base states:** assign the right value to each starting state.
3. **Write the predecessor set:** determine all states that can transition into the current state.
4. **Cross-check the loop:** verify whether lower bound, upper bound, filter conditions, and traversal direction cover the predecessor set.
5. **Check reachability:** before using a predecessor's value, confirm it has a solution.
6. **Separate computation flags:** distinguish uncomputed, computing, computed with solution, and computed with no solution.
7. **Check ordering:** ensure all dependencies are computed beforehand or memoized.
8. **Check combining operations:** min, max, summing ways, or logic operations must use the right identity element.
9. **Check numeric types:** sentinel, overflow, integer width, and valid values.
10. **Count states and transitions:** compare the actual loop iterations with the expected time bound.
11. **Test boundary cases:** unreachable states, answer 0, multiple predecessors, and choices at the boundary.
12. **Compare with brute force on small inputs:** find counterexamples and identify omitted transitions or spurious states.

### 14.1. Review table template

| Component | Verification question | Sign of error |
|---|---|---|
| Base states | Do values match the definition? | All initial states are assigned the same value |
| Transition set | Have all valid choices been enumerated? | Loop examines only part of the domain |
| Reachability | Does the predecessor actually have a solution? | INF or default value is used as a finite number |
| Ordering | Has the predecessor already been computed? | Reading unupdated cell |
| Memo | Is computed distinguished from uncomputed? | Answer 0 is recomputed |
| Optimization | Is the eliminated state truly dominated? | Pruning based only on intuition |
| Complexity | Has the total number of transitions been counted? | Only multiplying state count by an assumed cost |

## 15. Self-check exercises

**Exercise 1.** A minimization DP has state x and transitions from x−c for all c in set C. Why can examining only one denomination in C give the wrong result?

**Exercise 2.** For the coin change problem with C = {4, 6}, why must state x = 5 be treated as unreachable?

**Exercise 3.** In the shortest path on a DAG problem, why must vertex u be skipped if dist[u] = INF before relaxing outgoing edges?

**Exercise 4.** A DP uses 0 to represent uncomputed states, yet the valid answer for some states is also 0. State how to fix this.

**Exercise 5.** Why can traversing capacity in increasing order in the one-dimensional array version of 0/1 knapsack turn the problem into unbounded knapsack?

**Exercise 6.** A state has 20 valid predecessors, but the loop visits only 19. What condition could allow omitting the remaining predecessor while remaining correct?

**Exercise 7.** Why does top-down with memoization usually not need to compute states unreachable from the initial state, whereas bottom-up may traverse the entire table?

**Exercise 8.** A DP has S states and E transitions. Each transition is O(1). Write the appropriate time bound when traversing the transition edge list.

**Exercise 9.** If a state is eliminated because its “current value is poor”, what must be proved before accepting the pruning?

**Exercise 10.** Distinguish the UNSEEN and DONE_UNREACHABLE states in memoization.

### Suggested answers

1. The optimal solution may use the omitted denomination. In that case, the loop does not examine the full transition set according to the recurrence relation.
2. No combination of 4 and 6 sums to 5. For the minimum-coins problem, dp[5] must keep the value INF or an unreachable flag.
3. INF represents having no path from the source. Relaxing from it can create spurious candidates or cause overflow when adding weights.
4. Use a separate computed flag array or a multi-valued memo status; do not infer computed solely from a dp value equal to 0.
5. The value dp[c - w_i] may already contain the contribution of item i in the same pass, so that item can be used repeatedly.
6. Only when there is a proof that the predecessor cannot improve the result, is dominated by another candidate, or has been equivalently merged without losing solutions.
7. Top-down only calls dependencies from the root state, so states without a call path are not requested. Bottom-up usually traverses a fixed table domain, including unnecessary cells.
8. \(O(S+E)\), if each state and each transition is processed in constant time.
9. One must prove that no extension of the eliminated state can produce a better solution or affect the answer; comparing only current values is insufficient.
10. UNSEEN means no computation has been performed yet. DONE_UNREACHABLE means it has been computed and proved that no solution reaches that state.

## Conclusion

A dynamic programming solution is only correct when the loop examines all necessary transitions, predecessor values are used in the right order, and unreachable states are not treated as valid results. Missing one transition can lose the optimal solution; wrongly initializing or combining unreachable states can produce spurious solutions.

Model DP with a state graph, clearly specifying base cases, predecessors, ordering, and identity elements. In code, distinguish uncomputed from unreachable, check sentinels before operations, and choose loop direction according to the semantics of the problem. Finally, count both states and transitions to verify complexity, then use boundary cases and small brute-force tests to find implementation bugs.
