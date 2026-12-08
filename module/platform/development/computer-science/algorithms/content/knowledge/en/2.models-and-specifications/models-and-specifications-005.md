# Feasible Solutions, Objective Functions, and Optimization Criteria

In algorithm design, many problems require not only finding a *valid* result but also selecting the *best* result according to a defined criterion. For instance, a path must connect the start node to the destination, yet among valid paths we want the one with minimum total cost. To formulate this requirement accurately, one must distinguish **feasible solutions**, **objective functions**, and **optimization criteria**.

## 1. Mathematical Model of an Optimization Problem

Given a concrete input (a **problem instance**) \(I\), we specify:

- **Decision variables** \(x\): represent the choice the algorithm must make. Their values must lie in a defined domain, such as integers, real values, or binary vectors.
- **Constraints**: mandatory conditions for a candidate solution to be accepted.
- **Feasible set** \(F(I)\): all candidates satisfying value domains and all constraints.
- **Objective function** \(f_I(x)\): assigns a value to each feasible candidate for comparison, such as cost, time, distance, or profit.
- **Optimization direction**: find the minimum (**minimize**) or maximum (**maximize**) value of the objective function.

The two standard forms are:

\[
\min_{x\in F(I)} f_I(x)
\qquad\text{or}\qquad
\max_{x\in F(I)} f_I(x).
\]

A **feasible solution** is any \(x\in F(I)\). A **globally optimal solution** \(x^*\) is a feasible solution whose objective value is no worse than any other feasible solution:

\[
\begin{aligned}
\text{Min problem: }& f_I(x^*)\le f_I(y), &&\forall y\in F(I);\\
\text{Max problem: }& f_I(x^*)\ge f_I(y), &&\forall y\in F(I).
\end{aligned}
\]

The value \(f_I(x^*)\) is called the **optimal value**. Notation \(\min\) or \(\max\) returns the value, whereas \(\arg\min\) or \(\arg\max\) returns the set of candidates achieving that value. Multiple optimal solutions may share the same objective value.

Three questions must be distinguished: "Is the candidate valid?" (feasibility check), "How good is this candidate?" (evaluating the objective function), and "Does any better valid candidate exist?" (optimality check). Answering the first two is **not enough** to prove the third.

## 2. Running Example: The 0/1 Knapsack Problem

There are four items, each selectable at most once. The knapsack holds at most 7 weight units.

| Item \(i\) | Weight \(w_i\) | Value \(v_i\) |
|---|---:|---:|
| 1 | 2 | 3 |
| 2 | 3 | 4 |
| 3 | 4 | 5 |
| 4 | 5 | 8 |

Let \(x_i=1\) if item \(i\) is selected, and \(x_i=0\) otherwise. A candidate selection is a vector \(x=(x_1,x_2,x_3,x_4)\). Model:

\[
x_i\in\{0,1\},\qquad
2x_1+3x_2+4x_3+5x_4\le 7
\]

and

\[
\max f(x)=3x_1+4x_2+5x_3+8x_4.
\]

In this model, **not exceeding capacity** is a hard constraint; **total value** is what to maximize. A candidate with high value that exceeds capacity does not participate in optimality comparisons.

| Selection Plan | Weight | Value | Assessment |
|---|---:|---:|---|
| No items selected | 0 | 0 | Feasible, not optimal |
| Items 2 and 3 | 7 | 9 | Feasible, not optimal |
| Items 2 and 4 | 8 | 12 | **Infeasible** |
| Items 1 and 4 | 7 | 11 | **Optimal** |

**Why is 11 genuinely optimal?** If item 4 (weight 5) is included, only item 1 (weight 2) can also fit; the maximum value then is \(8+3=11\). Without item 4, all three items 1, 2, 3 cannot be taken together because they weigh 9; the highest-value pair still fitting the knapsack is items 2 and 3, achieving 9. Thus no feasible plan exceeds 11, and \(x^*=(1,0,0,1)\) is the optimal solution.

This argument simultaneously provides a **lower bound** for the optimal value of a max problem (we constructed a plan achieving 11) and an **upper bound** (no feasible plan exceeds 11). Since the two bounds are equal, optimality is proved.

## 3. Correctly Identifying Constraints and the Objective Function

A good specification must answer two separate issues:

1. **What is mandatory?** For example: staying within budget, traveling from source to target, assigning each job to exactly one machine. Violating a mandatory condition renders the solution infeasible.
2. **Among valid candidates, what is preferred?** For example: lowest cost, most completed jobs, smallest latency. This is the objective function and optimization direction.

Example for shortest path on a graph with nonnegative weights:

- Decision variable: path from \(s\) to \(t\).
- Feasible set: valid paths from \(s\) to \(t\).
- Objective function: sum of edge weights along the path.
- Optimization criterion: **min** total weight.

If path \(s\to a\to t\) costs \(2+3=5\), while direct edge \(s\to t\) costs 6, both paths are feasible, yet the path via \(a\) is better. If no path from \(s\) to \(t\) exists at all, the feasible set is empty; in that case no valid "optimal path" can be returned.

**Units and sign of the objective function must be clear.** "Optimize time" usually means *reduce* time; "optimize profit" usually means *increase* profit. Do not leave the word "optimize" standing alone without specifying the quantity being compared. Soft preferences (e.g., "as few schedule changes as possible") may serve as secondary objectives or penalty terms; never silently replace a hard constraint with a penalty if real requirements forbid violating it.

## 4. Optimization Criteria to Distinguish

### 4.1. Global Optimality vs. Local Optimality

**Global optimality** compares against the *entire* feasible set \(F(I)\). **Local optimality** compares only against neighboring candidates \(N(x)\subseteq F(I)\) under a defined transformation rule. For a min problem, \(x\) is a local minimum if \(f(x)\le f(y)\) for all \(y\in N(x)\); this does not guarantee \(f(x)\le f(y)\) for all \(y\in F(I)\).

Local search algorithms may stop when no improving move exists in the neighborhood, even though a better solution exists in another region. Claiming "global optimality" requires a stronger proof or an algorithm with guarantees suited to the model.

### 4.2. Single-Objective, Multi-Objective, and Secondary Priorities

With a **single objective function**, two feasible solutions are compared directly by its value. With **multiple objectives** (such as cost and time), you cannot automatically say which solution is better when one is cheaper yet slower.

Three common formulations exist:

- **Lexicographic priority**: minimize violations of the highest-priority objective first; among tied solutions, minimize cost. The priority order must be specified.
- **Weighted combination into one objective**: for example, \(f(x)=\alpha\cdot\text{cost}(x)+\beta\cdot\text{time}(x)\). Weights, units, and scales of each quantity must be defined; do not arbitrarily add dollars and minutes.
- **Pareto optimality**: a feasible solution is *nondominated* if no other feasible solution is at least as good on all objectives and strictly better on at least one objective (after aligning min/max directions). Many Pareto-optimal solutions may exist; this is not a single unique optimal value.

If multiple solutions achieve the same objective value, the problem may specify a secondary criterion such as "choose fewer items" or "choose smallest ID." If none is given, every solution achieving the extremum is optimal; the traversal order of a program does not automatically become a problem criterion.

### 4.3. Exact Optimality, Approximation, and Heuristics

- **Exact optimality**: backed by proof that the solution achieves the best value over the feasible set.
- **Guaranteed approximate solution**: the solution must still be feasible, and the algorithm has a proved quality bound under problem conditions, such as an approximation ratio.
- **Heuristic**: finds a solution that may work well in practice but lacks an automatic guarantee of optimality or approximation bound.

For instance, for a max problem with positive optimal value, a guarantee \(f(x)\ge \alpha\,\mathrm{OPT}\) (\(0<\alpha\le1\)) means the solution achieves at least fraction \(\alpha\) of the optimum. Do not cite such a ratio without proving the algorithm's assumptions and guarantee.

**Solution quality** differs from **algorithmic performance**: running faster does not mean achieving a better objective value. An algorithm running in \(O(n\log n)\) time is not thereby automatically "optimal" in cost, distance, or profit for the problem.

## 5. Proving a Solution Is Optimal

For a **max** problem, any feasible solution of value \(L\) shows \(\mathrm{OPT}\ge L\). If you simultaneously prove every feasible solution has value at most \(U\), i.e., \(\mathrm{OPT}\le U\), then \(L=U\) confirms optimality.

For a **min** problem, a feasible solution of value \(U\) gives \(\mathrm{OPT}\le U\); a proof that every feasible solution costs at least \(L\) gives \(\mathrm{OPT}\ge L\). Again, when \(L=U\), the solution is optimal.

Common proof constructions:

- **Exhaustive enumeration** of the feasible set when small enough, as in the four-item example.
- **Proving greedy choice** using the greedy-choice property, exchange arguments, or suitable invariants; not every optimization problem admits a greedy approach.
- **Dynamic programming**: define states, recurrence relations, and prove states cover all choices to consider.
- **Branch and bound**: maintain a feasible solution and bounds to prune branches that cannot improve the answer.

Merely computing \(f(x)\) for one candidate, or testing many candidates without covering all cases, is not an optimality proof.

## 6. Java 17+ Example: Checking Feasibility and Finding the Optimum

The following program iterates through all subsets of four items. Each bit of **mask** indicates whether an item is selected. It first computes weight and value, **discards infeasible plans**, and only then compares values to update the best solution.

Save as **KnapsackOptimization.java**:

~~~java
public class KnapsackOptimization {
    public static void main(String[] args) {
        int[] weights = {2, 3, 4, 5};
        int[] values = {3, 4, 5, 8};
        int capacity = 7;
        int n = weights.length;

        int bestMask = -1;
        int bestWeight = 0;
        int bestValue = Integer.MIN_VALUE;

        for (int mask = 0; mask < (1 << n); mask++) {
            int totalWeight = 0;
            int totalValue = 0;

            for (int i = 0; i < n; i++) {
                if ((mask & (1 << i)) != 0) {
                    totalWeight += weights[i];
                    totalValue += values[i];
                }
            }

            if (totalWeight > capacity) {
                continue; // Infeasible plan
            }

            if (bestMask == -1 || totalValue > bestValue) {
                bestMask = mask;
                bestWeight = totalWeight;
                bestValue = totalValue;
            }
        }

        System.out.println("Best value: " + bestValue);
        System.out.println("Total weight: " + bestWeight);
        System.out.print("Selected items:");
        for (int i = 0; i < n; i++) {
            if ((bestMask & (1 << i)) != 0) {
                System.out.print(" " + (i + 1));
            }
        }
        System.out.println();
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac KnapsackOptimization.java
java KnapsackOptimization
~~~

Standard output:

~~~text
Best value: 11
Total weight: 7
Selected items: 1 4
~~~

The program finds the item set 1 and 4, matching the proof in Section 2. Because it checks all \(2^n\) subsets and examines up to \(n\) items per subset, the runtime is \(O(n2^n)\); this approach is suitable for illustrating and testing small instances. Bit-shifting with `int` only fits small \(n\) (here \(n=4\)); it must not be treated as a general implementation for very large item counts. For large inputs, consider dynamic programming, branch and bound, or approximation algorithms depending on assumptions about weights, values, and quality requirements.

## 7. Edge Cases Affecting "Optimal" Statements

- **Empty feasible set**: no valid solution exists. For example, requiring \(x\ge0\) and \(x\le-1\) simultaneously. Do not return a dummy objective value and call it optimal.
- **Unbounded problem**: feasible solutions exist, yet the objective can improve infinitely; for instance, \(\max x\) with \(x\ge0\) has no finite optimal value.
- **Optimal bound exists but is unattainable**: for \(0<x<1\), \(\max x\) has least upper bound 1, yet no feasible candidate attains 1. Distinguish *supremum* from *maximum* when the feasible set is not closed.
- **Multiple optimal solutions**: two distinct plans may share the same best value. Uniqueness holds only when guaranteed by the problem or secondary criteria.
- **Missing or wrong constraints in the model**: an algorithm may solve the written model accurately, yet the result fails real requirements. Optimality always depends on the modeling and problem instance.

## 8. Process for Specifying and Verifying an Optimization Problem

1. Clearly define an **input instance** and **output solution** format.
2. Choose **decision variables and value domains** rich enough to represent all valid plans to consider.
3. Write **all hard constraints** defining the feasible set; check the case where no plan is valid.
4. Define the **objective function**, units, min/max direction, and priority order if multiple criteria exist.
5. Distinguish requiring just **one feasible solution** from requiring an **optimal solution**. If optimality proof is required, state the proof approach or algorithmic guarantee.
6. Test small examples: a valid but inferior plan, an attractive plan violating constraints, an optimal plan, and edge cases.

**Self-check question:** For the knapsack in Section 2, selecting items 2 and 4 yields total value 12, greater than 11. Why is it not chosen as the answer? **Answer:** weight \(3+5=8>7\) violates the constraint; the objective function is optimized only over the feasible set.
