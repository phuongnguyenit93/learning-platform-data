# Exchange arguments in greedy algorithms

A greedy algorithm constructs a solution step by step by choosing the option that looks best at the current moment. This approach is often simple and efficient, yet a locally good choice does not automatically lead to the globally best solution. To prove a greedy algorithm correct, we must show that the choice made by the algorithm can always appear in at least one optimal solution.

An **exchange argument** is an important technique for making that argument. We start from any optimal solution, replace part of its decisions with the greedy choice, and prove that the solution after replacement remains valid and is no worse. If the replacement can be repeated for each step, we transform an optimal solution into the solution produced by the greedy algorithm.

This lesson belongs to the chapter **Specification and Correctness** of the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. This module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement. In this lesson, the focus is how to prove the correctness of a greedy algorithm by comparing the solution produced by the algorithm with an optimal solution.

## Learning objectives

After this lesson, you will be able to:

- Explain the greedy choice and why its correctness must be proved.
- Describe the structure of an exchange argument proof.
- Identify the element or decision to replace in an optimal solution.
- Prove that the replacement preserves feasibility and does not worsen the objective value.
- Use an exchange argument to prove the earliest-finish-time activity selection algorithm.
- Recognize cases where an exchange argument cannot be applied directly and common proof mistakes.

## 1. Optimization problems and the greedy choice

An optimization problem requires finding a valid solution that maximizes or minimizes an objective function. A problem can be described by three components:

1. **Input set:** the data the problem receives.
2. **Feasible solution set:** options that satisfy all problem constraints.
3. **Objective function:** the value used to compare feasible solutions.

For example, in the activity selection problem, the input is a set of activities, each having a start time and a finish time. A feasible schedule is a set of non-overlapping activities. The goal is to select the largest number of activities.

A greedy algorithm builds a solution by repeating a local selection rule. At each step, the algorithm:

- Examines the options that remain feasible in the current state.
- Picks an option evaluated as best according to the greedy rule.
- Commits that choice and updates the state.
- Continues until the solution is complete.

For example, when scheduling activities to pick as many as possible, a natural rule is always picking the activity that finishes earliest among currently feasible activities. This choice leaves more time for subsequent activities. However, that intuition is not yet a proof: we need to show why an optimal schedule can always be adjusted to start with the activity chosen by the algorithm.

### Two properties to consider

When proving a greedy algorithm, two points usually need to be clarified:

- **The greedy choice can belong to an optimal solution:** there exists at least one optimal solution containing the choice the algorithm just made.
- **The remaining problem has suitable structure:** after committing that choice, the unsolved remainder is still a subproblem that we can solve by the same principle.

The first point is usually proved by exchange. The second point relates to optimal substructure: the remainder of an optimal solution must be an optimal solution for the corresponding subproblem. If the remainder were not optimal, we could replace it with a better solution and improve the original solution, contradicting optimality.

## 2. Idea of an exchange argument

Suppose the greedy algorithm chooses \(g\) at the first step. Let \(O\) be any optimal solution. If \(O\) already contains \(g\), we can leave it unchanged. If not, we find a decision \(o\) in \(O\) that can be replaced with \(g\).

We form a new solution:

\[
O' = (O \setminus \{o\}) \cup \{g\}
\]

The notation above only illustrates replacing one element; in other problems, the exchange may replace an edge, swap the order of several elements, or replace an entire group of decisions.

For the exchange to be useful, two things must be proved:

1. **Feasibility:** \(O'\) still satisfies all constraints of the problem.
2. **Non-degrading quality:** for a maximization problem, the objective value of \(O'\) is no smaller than that of \(O\); for a minimization problem, the objective value of \(O'\) is no larger than that of \(O\).

Since \(O\) is already optimal, there cannot be a feasible solution better than it. Therefore, if \(O'\) is no worse than \(O\), then \(O'\) is also an optimal solution. We have proved that there exists an optimal solution containing the greedy choice \(g\).

Then, we commit \(g\), remove choices that are no longer feasible, and consider the subproblem. Repeating the argument at each step shows that there always exists an optimal solution sharing the same choices as the greedy algorithm. Hence, the solution produced by the algorithm is optimal.

### General argument template

An exchange proof typically has the following structure:

1. Pick an optimal solution \(O\) for the current problem.
2. Let \(g\) be the greedy choice at the next step.
3. If \(O\) does not yet contain \(g\), identify the decision \(o\) to be replaced.
4. Construct solution \(O'\) by replacing \(o\) with \(g\).
5. Prove \(O'\) remains feasible.
6. Compare the objective function to prove \(O'\) is no worse than \(O\).
7. Conclude \(O'\) is also optimal and contains \(g\).
8. Consider the remaining problem after committing \(g\), then use induction or repeat the argument.

The hardest part usually lies in steps 4 through 6: one must find a concrete replacement and prove it preserves all constraints. One cannot merely say that the greedy choice “looks better”.

## 3. Complete example: selecting the maximum number of non-overlapping activities

Given \(n\) activities. Activity \(i\) has start time \(s_i\) and finish time \(f_i\), with \(s_i < f_i\). Two activities are compatible if the earlier activity finishes no later than the later activity starts.

We need to select a subset of activities of maximum size such that no two selected activities overlap.

### Greedy algorithm

The greedy rule is to choose the activity that finishes earliest among currently feasible activities. After selecting an activity, keep only activities that start at or after the finish time of the just-selected activity.

~~~text
ACTIVITY-SELECTION(activities):
    sort activities by nondecreasing finish time
    selected = []
    last_finish = -infinity

    for activity in activities:
        if activity.start >= last_finish:
            append activity to selected
            last_finish = activity.finish

    return selected
~~~

Sorting ensures activities are examined in non-decreasing finish time order. The condition start >= last_finish ensures the new activity does not overlap with the most recently selected activity.

### Proving the first choice is safe

Let \(g\) be the activity with the earliest finish time across the entire set of activities. We need to prove there exists an optimal schedule containing \(g\).

Consider any optimal schedule \(O\). Sort the activities in \(O\) chronologically. Let \(o\) be the first activity in this schedule.

Because \(g\) has the earliest finish time among all activities:

\[
f_g \leq f_o
\]

If \(O\) already contains \(g\), the conclusion already holds. If not, replace \(o\) with \(g\), obtaining schedule \(O'\).

We check two conditions:

- **The schedule remains feasible:** \(g\) is the first activity so no activity in the schedule has to precede it. Every subsequent activity in \(O\) starts no earlier than \(f_o\). Since \(f_g \leq f_o\), they also start no earlier than \(f_g\), so they do not overlap with \(g\).
- **The number of activities is unchanged:** we only replaced one activity with another, so \(|O'|=|O|\).

Because \(O\) is optimal and \(O'\) remains feasible with the same number of activities, \(O'\) is also optimal. Thus, there always exists an optimal schedule starting with the activity \(g\) chosen by the greedy algorithm.

This is the exchange step: replacing the first activity of an optimal schedule with the earliest-finishing activity, without reducing the number of selectable activities.

### Proving subsequent steps

After choosing \(g\), the remaining selectable activities are those \(i\) satisfying:

\[
s_i \geq f_g
\]

Call this set \(R_g\). The remainder of an optimal schedule containing \(g\) must be an optimal schedule for the activity selection problem on \(R_g\). If the remainder were not optimal, we could replace it with a better schedule on \(R_g\), still compatible with \(g\), and obtain a better original schedule. That contradicts optimality.

Therefore, after committing \(g\), the remaining problem has the same form as the original problem but on a smaller set of activities. We can reapply the exchange argument to the next greedy choice. By induction on the number of remaining activities, every choice of the algorithm can belong to an optimal solution.

Because the algorithm stops when no feasible activities remain, the final set of activities is an optimal schedule.

### Example with concrete data

Consider the following activities:

| Activity | Start \(s_i\) | Finish \(f_i\) |
| --- | ---: | ---: |
| A | 1 | 4 |
| B | 3 | 5 |
| C | 0 | 6 |
| D | 5 | 7 |
| E | 8 | 9 |
| F | 5 | 9 |
| G | 6 | 10 |
| H | 8 | 11 |

The algorithm examines by finish time:

1. Select A, finishing at 4.
2. B and C start before 4, so skip them.
3. Select D because it starts at 5, not earlier than finish time 4.
4. Select E because it starts at 8, not earlier than finish time 7.

The result is schedule \(\{A,D,E\}\), consisting of three activities. The exchange proof above guarantees that no feasible schedule can select more than three activities.

### Complexity

Sorting \(n\) activities takes \(O(n\log n)\). The subsequent scan checks each activity once, taking \(O(n)\). Total time is:

\[
O(n\log n) + O(n) = O(n\log n)
\]

If the sorted list of activities and result list must be stored, auxiliary memory depends on the implementation; the scan itself only needs a few variables and the output list. This analysis describes the algorithm's cost. The exchange proof above is what guarantees the algorithm returns an optimal solution.

## 4. Another example: proving Kruskal's algorithm finds a minimum spanning tree

Exchange arguments also appear in Kruskal's algorithm. Given a connected undirected weighted graph. The goal is to find a spanning tree of minimum total weight, called a minimum spanning tree (MST).

Kruskal sorts edges in increasing order of weight. It scans each edge in turn and adds the edge to the current forest if the edge's two endpoints currently belong to two different connected components. If both endpoints are already in the same component, skip the edge because adding it would create a cycle.

### Invariant to prove

We use the invariant:

**After every edge addition by Kruskal, the current forest is part of at least one minimum spanning tree.**

Initially, the forest has no edges and can lie inside every spanning tree. Assume the invariant holds before considering edge \(e\). If the two endpoints of \(e\) are already in the same component, the algorithm skips it and the invariant does not change.

Consider the case \(e=(u,v)\) connects two different components of the forest. By the inductive hypothesis, there exists a minimum spanning tree \(T\) containing all edges of the current forest.

If \(e\) already belongs to \(T\), we can add \(e\) to the forest while keeping \(T\) containing the new forest.

If \(e\) does not yet belong to \(T\), adding \(e\) to \(T\) creates exactly one cycle. On the path in \(T\) connecting \(u\) to \(v\), there must be at least one edge \(f\) connecting two different components of the current forest. Edge \(f\) does not belong to the current forest, because edges of the forest only connect vertices within the same component.

Kruskal chose edge \(e\) of minimum weight among edges currently connecting two different components. Hence:

\[
w(e) \leq w(f)
\]

Removing \(f\) from \(T\) and adding \(e\), we obtain:

\[
T' = T - \{f\} + \{e\}
\]

Graph \(T'\) remains connected and acyclic, so it is still a spanning tree. Its weight is no greater than \(T\):

\[
w(T') = w(T) - w(f) + w(e) \leq w(T)
\]

Because \(T\) is a minimum spanning tree, \(T'\) must also be a minimum spanning tree. Furthermore, \(T'\) contains the edges of the new forest because \(f\) is not in the forest and \(e\) has been added. The invariant is maintained.

When the algorithm finishes on a connected graph, the forest has one component and is a spanning tree. By the invariant, it lies in a minimum spanning tree; since both are spanning trees with the same number of edges, that forest itself is a minimum spanning tree.

This is also an exchange proof: if the greedy edge is not yet in the optimal tree under consideration, we remove a suitable edge on the cycle and replace it with the greedy edge of no greater weight.

## 5. A wrong greedy rule: choosing the largest coin first

Not every local selection rule can be proved by an exchange argument. Consider a currency system with denominations \(1\), \(3\), and \(4\), and we need to make sum \(6\) using the fewest coins.

The greedy rule “always take the largest coin not exceeding the remaining amount” picks:

\[
4 + 1 + 1 = 6
\]

The result uses three coins. Yet the optimal solution is:

\[
3 + 3 = 6
\]

using only two coins.

Here, the initial choice of coin \(4\) cannot be exchanged to form an optimal solution containing coin \(4\), because every way to represent sum \(6\) containing coin \(4\) needs at least two more \(1\) coins. The optimal solution \(\{3,3\}\) cannot replace a \(3\) coin with a \(4\) coin while keeping the sum equal to \(6\).

This example shows that the intuition “pick the largest element” is insufficient for a proof. A greedy algorithm is correct only for problems whose structure allows local choices to be extended into an optimal solution. Another denomination system might allow the same greedy rule to be correct, yet a proof is needed for that specific denomination system and its assumptions.

## 6. How to find a suitable exchange

When designing a proof, start from the characteristics of the greedy choice and the constraints of a solution:

### For scheduling problems

If the greedy choice finishes early, examine how that finish time affects later activities. Replacing the first activity of an optimal schedule with an earlier-finishing activity usually preserves all subsequent activities.

If the greedy choice starts earliest or has the shortest duration, inspect more carefully. Those criteria do not automatically preserve space for the remainder and can lead to counterexamples.

### For tree and graph problems

If the greedy choice is an edge, examine which cycle or cut adding that edge creates in the graph. One can look for another edge on the cycle to remove, so that the structure stays valid and total weight does not increase.

### For allocation problems

If the greedy choice allocates a quantity of resource to an object, compare with an optimal allocation. Prove that one can shift a portion of resource from one object to another without violating limits and without worsening the objective.

### For ordering problems

If a solution is a sequence of decisions, compare the first position where the optimal solution differs from the greedy solution. Swapping two decisions may produce a solution starting like the greedy one while keeping feasibility and cost.

In every case, do not choose an exchange merely because it is easy to write. Check all constraints that can be affected, including constraints with preceding parts, succeeding parts, and the entire solution.

## 7. What must be proved in an exchange argument

A valid replacement needs to be checked systematically:

| Question | What must be shown |
| --- | --- |
| What is the starting solution? | It is an arbitrary optimal solution, or optimal for the current subproblem |
| What is the greedy choice? | State the rule and the currently feasible set of choices |
| Which decision is replaced? | Identify the specific element, edge, position, or group of decisions |
| Is feasibility preserved? | Check all constraints after replacement |
| How does the objective function change? | Prove it is no worse toward maximization or minimization |
| Why is it still optimal? | The new solution is feasible and no worse than the original optimal solution |
| Can subsequent steps apply? | Identify the subproblem and prove the remainder is optimal |

For a maximization problem, if \(F(O') \geq F(O)\) and \(O\) already maximizes \(F\), then \(O'\) is also optimal. For a minimization problem, use the reverse inequality direction: \(F(O') \leq F(O)\). Comparisons must be based on the true objective function, not merely the count of decisions if the problem optimizes a different quantity.

If there are multiple optimal solutions or multiple tied greedy choices, we only need to prove there exists an optimal solution compatible with the choice selected by the algorithm. There is no need to prove that every optimal solution already contains that choice.

## 8. Using induction to complete the proof

An exchange usually proves that there is an optimal solution containing the greedy choice at the current step. To prove the entire algorithm correct, we combine this result with induction.

A common presentation is induction on the number of remaining decisions:

- **Base case:** if no choices remain or the subproblem has size zero, the empty solution is optimal for that subproblem.
- **Inductive hypothesis:** the greedy algorithm produces an optimal solution for every subproblem with fewer than \(k\) choices.
- **Inductive step:** for a problem with \(k\) choices, the exchange tells us there exists an optimal solution starting with greedy choice \(g\). The remainder of that optimal solution must be optimal for the subproblem after committing \(g\). By the inductive hypothesis, the greedy algorithm solves this subproblem optimally. Combining \(g\) with the subsolution yields an optimal solution for the original problem.

An equivalent approach is maintaining an invariant: after each step, there exists at least one optimal solution containing all choices the algorithm has committed so far. The exchange guarantees the invariant continues to hold at the next step. When the algorithm terminates, the entire greedy solution is an optimal solution.

## 9. Common mistakes in greedy proofs

- **Describing only intuition:** saying a choice “leaves more opportunities” without proving it via concrete inequalities or feasibility relations.
- **Not picking an optimal solution to compare against:** an exchange must start from an optimal solution, not an arbitrary solution.
- **Not identifying the replaced part:** state clearly which decision is replaced and how the new solution is built.
- **Checking only the objective while forgetting feasibility:** a solution with a better value that violates constraints is invalid.
- **Not checking the remainder:** a safe choice at the first step is insufficient if the remaining subproblem is not solved optimally.
- **Using the wrong inequality direction:** maximization and minimization problems have opposite comparison directions.
- **Assuming all optimal solutions must contain the greedy choice:** usually it suffices to prove at least one optimal solution contains that choice.
- **Ignoring ties:** if multiple choices share the same value, ensure tie-breaking rules still satisfy the argument.
- **Generalizing from a single example:** one successful example only illustrates the technique; it does not prove the greedy rule works for all inputs.

## 10. Process for writing an exchange proof

When completing a solution for a greedy problem, the following sequence can be used:

1. State precisely the optimization problem, constraints, and objective function.
2. Describe the greedy rule and identify the feasible choice set at each state.
3. Identify the state or subproblem after committing a choice.
4. Choose an arbitrary optimal solution for the current state.
5. Compare the first choice of the optimal solution with the greedy choice.
6. Construct a concrete exchange.
7. Prove the solution after exchange remains feasible.
8. Prove the objective value does not worsen.
9. Conclude that an optimal solution with the greedy choice exists.
10. Use optimal substructure and induction or an invariant to prove all remaining steps.
11. After proving correctness, separately analyze time, memory, and related resources.

Correctness proofs and complexity analysis answer two different questions. The exchange guarantees the algorithm solves the optimization problem correctly; loop or data-structure analysis tells how many resources the algorithm requires.

## Conclusion

An exchange argument shows that the greedy choice can be introduced into an optimal solution without losing feasibility or worsening the objective function. When this argument is repeated for each step and the remaining subproblem is proved to be solved optimally, we can conclude that the greedy algorithm produces a globally optimal solution.

To argue rigorously, always start from an optimal solution, identify the exact part to replace, check all constraints, compare the objective function, and finish with induction or an invariant. If no valid exchange can be found, greedy intuition is not enough to conclude the algorithm is correct; look for another proof structure or test the selection rule with counterexamples.
