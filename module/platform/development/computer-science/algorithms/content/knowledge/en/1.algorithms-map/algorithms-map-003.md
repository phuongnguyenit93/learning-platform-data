# Decision, Search, Enumeration, Counting, and Optimization Problems

In the algorithms map, a single real-world problem can be formulated as several **problem forms** depending on the question that needs to be answered. Given the same input data, asking "does one exist?", "find one", "list all of them", "how many?", and "which one is best?" leads to different output types, solution strategies, and computational costs.

## 1. General Model: Instances, Solutions, and Constraints

Let **x** be an instance of a problem, such as a set of items and a desired target sum. Let **y** be a candidate solution. A relation **valid(x, y)** states whether candidate y satisfies the requirements of x. Then:

- **S(x) = { y | valid(x, y) }** is the solution set of instance x.
- **S(x) = ∅** means the instance has no solution.
- If solutions must be compared, add an **objective function f(x, y)** (cost, time, profit, total weight, etc.) and specify **minimization** or **maximization**.
- It must be clearly defined which solutions count as distinct. For instance, if items at different positions share the same value, two selections by position may still be two distinct solutions.

This is a convenient modeling framework; not every decision problem must be written as a solution-existence relation. However, for "does a solution satisfying the condition exist?" problems, this framework clearly shows the relationship among the five forms.

## 2. Five Problem Forms Differ by Output

| Form | Characteristic Question | Required Result | When No Solution Exists |
| --- | --- | --- | --- |
| **Decision** | Does a valid solution exist? | A **Yes/No** or `true`/`false` value | `false` |
| **Search** | Find one valid solution. | One solution y in S(x) | Report that no solution exists |
| **Enumeration** | Find all valid solutions. | All distinct solutions, without omissions or duplicates per convention | Empty list |
| **Counting** | Exactly how many solutions exist? | The integer **\|S(x)\|** | `0` |
| **Optimization** | Which valid solution minimizes/maximizes f? | Optimal value, optimal solution, or both, depending on specification | Report infeasible if feasible region is empty |

Distinguish **verifying a solution** from **finding a solution**. Given y, checking valid(x, y) may be very fast; that does not mean finding a y or counting all y will be fast.

Similarly, the **optimal value** and a **solution achieving that value** are two different kinds of results. In a scheduling problem, knowing the minimum completion time is 12 hours does not mean you have constructed the concrete schedule.

## 3. A Running Example: Subset Selection

Suppose there are four positionally distinct items with weights **[2, 3, 5, 7]**. Each item can be chosen **at most once** (0/1 model); selection order does not create a new solution.

With **target T = 10**, a valid solution for the first four forms is a subset whose sum equals 10.

- **Decision:** "Is there a subset summing to 10?" → **Yes**.
- **Search:** Return one solution, such as **[2, 3, 5]**.
- **Enumeration:** There are exactly two solutions: **[2, 3, 5]** and **[3, 7]**.
- **Counting:** The result is **2**, without needing to output the two subsets.

For the **optimization problem**, we impose a capacity constraint **C = 10** and ask: "Choose a subset with sum **at most 10** to maximize the sum." The optimal value is **10**; both **[2, 3, 5]** and **[3, 7]** achieve the optimum. If the specification asks for one optimal solution, returning either suffices; if it asks for all optimal solutions, that becomes an enumeration requirement as well.

**Modeling note:** The first four forms use the constraint **sum = 10**. The optimization problem uses the feasible region **sum ≤ 10** and objective **maximum sum**. To compare difficulty or convert between forms, you must explicitly state constraints, the objective function, and the output type—not rely solely on the problem form's name.

If T is replaced by an unattainable value, decision returns `false`, search reports no solution, enumeration returns `[]`, and counting returns `0`. If the empty subset is allowed, sum 0 always has at least one solution: the **empty set**.

## 4. How the Algorithm Changes with the Requirement

Consider the binary choice tree of n items: at each step, either **include** or **skip** the current item. Every leaf corresponds to a subset by position; there are at most **2^n** leaves.

- **Decision:** Stop immediately upon encountering the first solution and return `true`; if the entire tree is searched without success, return `false`.
- **Search:** Stop at the first solution while recording the choices made so the solution can be reconstructed.
- **Enumeration:** Do not stop at the first solution; record each solution and continue until the entire search space is explored.
- **Counting:** No need to store individual solutions; each branch returns its solution count, then **sum** the two results. If the count can be large, use a sufficiently wide integer type.
- **Optimization:** Consider only feasible candidates, compare the objective value against the best known result, and update the corresponding solution.

All these forms can share backtracking, dynamic programming, divide and conquer, branch and bound, or specialized techniques. **The problem form dictates what to return; the algorithmic technique dictates how to compute it.**

### Java 17+ Example: Five Ways to Answer on the Same Data

The program below uses backtracking to clearly expose the differences in behavior. This is a standalone Java program requiring no libraries outside the JDK. All items are non-negative; therefore, in the optimization problem, any branch whose sum already exceeds capacity can be safely pruned.

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;

public class ProblemFormsDemo {
    private static final int[] ITEMS = {2, 3, 5, 7};
    private static final int TARGET = 10;
    private static final int CAPACITY = 10;

    public static void main(String[] args) {
        System.out.println("Decision: " + exists(0, 0));

        List<Integer> one = new ArrayList<>();
        boolean found = findOne(0, 0, one);
        System.out.println("Search: " + (found ? one : "none"));

        List<List<Integer>> all = new ArrayList<>();
        enumerate(0, 0, new ArrayList<>(), all);
        System.out.println("Enumeration: " + all);

        System.out.println("Counting: " + count(0, 0));

        Best best = new Best();
        maximize(0, 0, new ArrayList<>(), best);
        System.out.println("Optimization: " + best.sum + " " + best.chosen);
    }

    // Is there at least one subset summing to exactly TARGET?
    private static boolean exists(int index, int sum) {
        if (index == ITEMS.length) {
            return sum == TARGET;
        }
        return exists(index + 1, sum + ITEMS[index])
                || exists(index + 1, sum);
    }

    // Find one solution, keeping selected items in chosen.
    private static boolean findOne(int index, int sum, List<Integer> chosen) {
        if (index == ITEMS.length) {
            return sum == TARGET;
        }

        chosen.add(ITEMS[index]);
        if (findOne(index + 1, sum + ITEMS[index], chosen)) {
            return true;
        }
        chosen.remove(chosen.size() - 1);

        return findOne(index + 1, sum, chosen);
    }

    // Enumerate every subset summing to exactly TARGET.
    private static void enumerate(int index, int sum,
                                  List<Integer> chosen,
                                  List<List<Integer>> result) {
        if (index == ITEMS.length) {
            if (sum == TARGET) {
                result.add(new ArrayList<>(chosen));
            }
            return;
        }

        chosen.add(ITEMS[index]);
        enumerate(index + 1, sum + ITEMS[index], chosen, result);
        chosen.remove(chosen.size() - 1);

        enumerate(index + 1, sum, chosen, result);
    }

    // Count solutions without building a list of solutions.
    private static BigInteger count(int index, int sum) {
        if (index == ITEMS.length) {
            return sum == TARGET ? BigInteger.ONE : BigInteger.ZERO;
        }

        return count(index + 1, sum + ITEMS[index])
                .add(count(index + 1, sum));
    }

    private static final class Best {
        int sum = -1;
        List<Integer> chosen = List.of();
    }

    // Maximize sum subject to sum <= CAPACITY.
    private static void maximize(int index, int sum,
                                 List<Integer> chosen, Best best) {
        if (sum > CAPACITY) {
            return;
        }

        if (index == ITEMS.length) {
            if (sum > best.sum) {
                best.sum = sum;
                best.chosen = new ArrayList<>(chosen);
            }
            return;
        }

        chosen.add(ITEMS[index]);
        maximize(index + 1, sum + ITEMS[index], chosen, best);
        chosen.remove(chosen.size() - 1);

        maximize(index + 1, sum, chosen, best);
    }
}
~~~

Save as **ProblemFormsDemo.java**, then compile and run:

~~~bash
javac ProblemFormsDemo.java
java ProblemFormsDemo
~~~

Output:

~~~text
Decision: true
Search: [2, 3, 5]
Enumeration: [[2, 3, 5], [3, 7]]
Counting: 2
Optimization: 10 [2, 3, 5]
~~~

**Output explanation:** The "include" branch is tried before the "skip" branch, so search encounters `[2, 3, 5]` first and enumeration lists solutions in traversal order. Counting uses **BigInteger** to avoid `int`/`long` overflow for very large solution counts. Optimization updates only when it finds a sum **strictly greater** than the current best, so when multiple solutions tie for optimal, it keeps the first optimal solution encountered.

This is a small-scale example meant to highlight output forms. Do not use this brute-force algorithm for large `n` without analyzing data limits. With negative items, pruning immediately when the running sum exceeds `CAPACITY` is no longer valid because later negative items can bring the sum back down.

## 5. Complexity: More Than Counting Checks

For n items, basic backtracking examines O(2^n) nodes/leaves in the worst case, using O(n) recursion stack space. Decision and search **can stop early**, but in the worst case they still inspect many subsets. The counting example also traverses the tree, though without storing found solutions.

If there are **k solutions**, merely printing/enumerating k solutions of length up to n can take **Ω(k·n)** output symbols. When k grows exponentially in n, you cannot expect an algorithm that outputs all solutions to run in polynomial time in n while ignoring output size. For enumeration, you must therefore care about **total time**, **time to first solution**, **delay between solutions**, and **memory**.

Counting outputs only a single number, yet **a short output does not guarantee easy computation**: determining the total number of configurations can be much harder than verifying one configuration. For many solution relations verifiable in polynomial time, complexity theory studies counting via the class **#P**. Not all counting problems are equally hard, and #P should not be conflated with NP just because both involve solutions.

### When Dynamic Programming Replaces Backtracking

For the **0/1 subset problem with non-negative integer weights** and a moderate target/capacity T, we can index states by sum:

- **Decision:** `reachable[s]` indicates whether sum s can be formed. Initialize `reachable[0] = true`; for each item w, update s from T down to w with **`reachable[s] = reachable[s] OR reachable[s-w]`**. The answer is `reachable[T]`.
- **Search:** Add parent/backtracking pointers or keep a table indexed by item count and sum to reconstruct a subset producing T; a standalone `true` value does not tell which items were chosen.
- **Counting:** `ways[s]` is the number of positional selections yielding sum s. Initialize `ways[0] = 1` and all other entries to `0`; process each item w in decreasing s order and update **`ways[s] = ways[s] + ways[s-w]`**. Use `BigInteger` if the count can exceed integer limits.
- **Optimization:** With capacity C, after marking all reachable sums from 0 to C, find the **largest s** such that `reachable[s]` is `true`. Backtrack to recover the subset; this specifically matches the objective of **maximizing total weight not exceeding C**, and does not automatically solve arbitrary optimization problems.
- **Enumeration:** The `reachable` table only records existence. Outputting **all** solutions requires backtracking over all valid choices or using another enumeration algorithm, rather than keeping only a single reconstruction path.

Updating **s in decreasing order** is a critical condition in 1D 0/1 DP: iterating upward could accidentally reuse the same item multiple times in one pass. With n items and sums 0..T, decision DP performs roughly **O(nT)** updates using **O(T)** memory; counting DP also incurs big-integer arithmetic costs. Because T is encoded in bits, O(nT) is typically **pseudo-polynomial**, not polynomial in the binary input length.

## 6. Reductions to Understand Correctly

### From Solution to Decision

If we already have a solution and can verify its validity, we have proven the decision answer is **Yes**. A search algorithm that accurately reports "no solution" also solves the decision problem. A complete enumeration algorithm returning an empty or non-empty list decides it as well; an exact counter returning **0 vs. greater than 0** does too.

However, the ability to **verify** a given solution does not automatically imply the ability to **find** a solution in similar time. Nor should an arbitrary `true`/`false` oracle be assumed sufficient to construct a witness: converting **decision → search** requires extra structure, such as the ability to fix part of a solution and repeatedly query the corresponding decision problem (self-reduction).

### From Optimization to Decision and Back

Suppose the goal is to **maximize f(x, y)** over valid solutions. Given a threshold t, we pose the decision problem:

**"Does there exist a valid solution y with f(x, y) ≥ t?"**

If the optimal value f* is known, the answer is **Yes if and only if f* ≥ t**, provided the feasible region is non-empty. Conversely, if the objective is an integer within a known finite range and threshold queries can be answered accurately, we can **find the optimal value via binary search on the threshold**; recovering an actual optimal solution still requires reconstruction/backtracking. For minimization, flip the threshold direction to **f(x, y) ≤ t**.

You must distinguish the threshold question **"value at least t"** from the exact question **"value equal to t"**. The equality condition **is not necessarily monotonic** in t; thus you cannot blindly binary search on answers to "is there a sum equal to exactly t?".

### Enumeration, Counting, and Optimization Are Not Mechanically Interchangeable

- Full enumeration allows counting by list size and optimization by comparing objectives, but may generate enormous output.
- Knowing the **number of solutions** does not tell what those solutions are or which is optimal.
- Knowing **one optimal solution** does not tell how many optimal solutions exist or enumerate all of them.
- For the same real-world problem statement, changing the definition of a "solution" or "distinct candidates" changes both counting and enumeration results.

These relationships aid algorithm design and problem reductions, but **do not prove that the five forms always share the same computational difficulty**.

## 7. Identifying the Problem Form and Avoiding Mistakes

When reading a problem, first identify the **input data**, **solution constraints**, **exact required output**, **no-solution handling**, and **bounds on n, T, C**. Only then choose data structures and algorithms.

| Cues in the Problem | Common Form | What Must Be Clarified |
| --- | --- | --- |
| "Is it possible...?", "does there exist...?" | Decision | Is `true`/`false` alone enough, or is a proof/witness needed? |
| "Find a way...", "output a path..." | Search | Is any valid solution accepted or are there extra constraints? |
| "Find all...", "print every configuration..." | Enumeration | How are solutions distinguished, and is output order specified? |
| "How many ways...?" | Counting | Exact count, modulo a number, or just an estimate? |
| "Shortest", "cheapest", "largest" | Optimization | Objective function, feasible region, return value only or also the solution? |

Common mistakes:

1. **Returning one solution when all are requested.** Finding the first solution is insufficient for enumeration and counting.
2. **Double counting due to undefined solution identity.** Selecting items by position differs from selecting by value; permutations differ from combinations. Agree on the representation.
3. **Confusing optimization with arbitrary search.** One valid candidate is not necessarily the best; claiming optimality requires a supporting algorithm or proof.
4. **Forgetting no-solution and empty-set cases.** In subset problems, the empty set has sum 0. Optimization over an empty feasible region must not default to 0 unless the specification permits it.
5. **Integer overflow when counting.** Solution counts can reach `2^n`; if exact results are required, pick an appropriate integer type. If modulo m is requested, state clearly that the output is only the remainder.
6. **Applying pruning or DP outside valid conditions.** Pruning when `sum > T` is safe only when subsequent numbers are non-negative; sum-based DP must check value domains and limits.
7. **Confusing pseudo-polynomial with polynomial.** Huge capacities can make `O(nC)` DP infeasible even when n is small.
8. **Assuming counting is cheap because it outputs one number.** Output character count and computational effort are two different concepts.

## 8. Self-Check

**Question 1.** A problem asks "determine whether a set of tasks can be partitioned into two groups with equal total time." Which form is this?  
**Answer:** Decision; if it also asks to output the partition when possible, a search requirement is added.

**Question 2.** A problem asks to "print all simple paths from vertex s to t." Can you stop immediately upon finding the first path?  
**Answer:** No. This is enumeration; all simple paths must be generated, and the number of paths can be very large.

**Question 3.** With `[2, 3, 5, 7]`, if asked only "how many subsets sum to 10?", what is the output?  
**Answer:** The number **2**. Printing the two subsets solves an extra enumeration task, not the required output of the counting problem.

**Key Takeaway:** Write one clear sentence defining the **required output** before coding. The output question determines whether you are solving a decision, search, enumeration, counting, or optimization problem; only then comes selecting backtracking, dynamic programming, or another technique.
