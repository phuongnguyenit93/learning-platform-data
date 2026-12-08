# Proving Optimality via Bounds and Solution Verification

## 1. What Does "Optimal" Mean?

A **correct** algorithm produces a result satisfying the specification. An **optimal** algorithm must also achieve a clearly stated best criterion. In algorithmics, the following two questions are distinct:

1. **Does the algorithm have optimal computational cost?** For example: to find the maximum element in an unsorted array, can fewer than n − 1 comparisons be used in the worst case?
2. **Does the solution returned by the algorithm have an optimal objective value?** For example: does the returned coin change use the fewest coins among all valid ways to make change?

An algorithm can find the true optimal solution yet run slowly; conversely, a fast algorithm might return only a near-optimal solution. You must specify which property is being proven, under what **inputs**, **model of computation**, **objective function**, **assumptions**, and **cost evaluation type**.

This lesson focuses on two mutually supporting tools:

- **Proof via bounds:** establish a limit that every solution or every algorithm in scope must obey, then match it against a specific approach.
- **Solution verification:** use an independent reference solution, an alternative checker, or exhaustive enumeration to catch bugs and validate the specified conditions.

Verification through testing increases confidence; a large number of test cases alone **does not replace** a general proof.

## 2. Formalizing the Problem Before Seeking Bounds

An "optimality" claim is meaningful only when all of the following questions are answered.

| Question | Examples to clarify |
| --- | --- |
| What are valid inputs? | Can the array be empty, have duplicates, or be pre-sorted? |
| What is the right output? | Return the max value, its first index, or all tied indices? |
| What is the optimality criterion? | Fewest comparisons, least time, least memory, or smallest solution value? |
| How is cost measured? | Comparisons, RAM time, disk accesses, recursion steps? |
| What is the comparison scope? | All comparison-based algorithms, all deterministic algorithms, or known algorithms? |
| Which case is analyzed? | Best, worst, average, expected, or amortized? |
| What is the data size? | n elements, vertices V and edges E, target value T, or bit length? |
| Is preprocessing allowed? | Is data already sorted, or must sorting cost be included in the task? |

For example, claiming "binary search is optimal O(log n)" requires stating that the data is **already sorted**, arbitrary position access is O(1), and the goal is locating the target position/boundary in the comparison model. If the input is an arbitrary array or the time to build a lookup structure has not been counted, that conclusion does not apply automatically.

We also must distinguish:

- **Upper bound on algorithm cost:** guarantees a specific algorithm uses *at most* an asymptotic cost level, such as O(n).
- **Lower bound on problem difficulty:** proves *every* permitted algorithm in the model must spend *at least* a cost level on a quantified case, such as Ω(n).
- **Tight bound:** when upper and lower bounds match in order, optimal cost within the scope is Θ(n).

Big O, Ω, and Θ describe **asymptotic growth rates**; they do not imply two algorithms share the same constant time factors. A worst-case conclusion also does not automatically imply average-case or memory optimality.

## 3. Template for Proving Optimal Algorithm Cost

Suppose a problem class has input size n and cost model C.

**Step 1 — Construct an algorithm and upper bound.** Exhibit a correct, terminating algorithm A with worst-case cost U(n). This proves the problem *can* be solved within that bound.

**Step 2 — Prove a lower bound for all valid algorithms.** Establish L(n) such that any algorithm in the model needs at least L(n) cost in the worst case. The proof must quantify over **all algorithms**, not merely exhibit one situation making algorithm A slow.

**Step 3 — Match the bounds.** If U(n) = O(f(n)) and L(n) = Ω(f(n)), then the optimal worst-case complexity in the model is Θ(f(n)). Knowing only O(n log n) and Ω(n) is insufficient to claim asymptotic optimality: the gap between the bounds might still be improvable.

**Step 4 — State the exact scope of the conclusion.** Record assumptions about operations, data, algorithms considered, and cost metric. A lower bound for *comparison-based algorithms* does not automatically become a lower bound for algorithms using lookup tables or specialized key-domain structures.

Common techniques for establishing lower bounds include:

- **Adversary argument:** after each operation, show how many possibilities still cannot be ruled out.
- **Decision tree / information content:** if K possibilities must be distinguished, a bounded-branching tree needs enough depth to have at least K leaves.
- **Reduction:** solving problem B too fast would yield a way to solve problem A faster than A's proven lower bound; input/output transformation costs must be counted.
- **Must-inspect-data argument:** prove each element or piece of information can alter the result; do not merely say "it seems you must read everything."

## 4. Example 1: Finding the Maximum Needs n − 1 Comparisons

### 4.1. Specification

Given a nonempty integer array, not assumed sorted, of length n ≥ 1. Return the **smallest index** of an element holding the maximum value; do not modify the array. We count comparisons **between two data elements**; loop condition checks and null handling are excluded from this metric.

One approach: maintain index `best`, sequentially compare `a[i]` with `a[best]`, and update `best` when encountering a **greater** value. Using `>` instead of `>=` preserves the first index if multiple elements tie for maximum.

### 4.2. Upper Bound and Correctness

Initially `best = 0`. After inspecting the first i elements, the invariant is: **`best` points to the first maximum element in segment `a[0..i−1]`**.

- Initialization: for one element, `best = 0` holds.
- Maintenance: when inspecting `a[i]`, if greater than the old maximum, update; if equal or smaller, keep `best`. Thus the first maximum of the inspected segment is always stored.
- Termination: after traversing all n elements, `best` is the index of the first maximum of the whole array.

The loop runs for `i = 1, 2, …, n − 1`, making **n − 1 comparisons between data elements**. Thus cost under the chosen metric is n − 1, time O(n), auxiliary space O(1). For n = 1, comparison count is 0.

### 4.3. Lower Bound via Adversary

Consider first the input subset with **n pairwise distinct values**. Initially, any element could be the maximum. After one comparison between two elements, the smaller element is proven **unable** to be the maximum; one comparison can eliminate from the candidate list at most **one** previously uneliminated element. To uniquely identify the maximum, at least n − 1 candidates must be eliminated. Hence every comparison-only algorithm requires **at least n − 1 comparisons in the worst case**.

Reasoning over the subset of distinct values suffices to prove a lower bound for the general problem that allows duplicates: an algorithm solving all inputs must also solve that subset accurately.

We now have:

~~~text
Lower bound for the problem (comparison model): n - 1.
Upper bound of the scan algorithm:            n - 1.
Conclusion: the algorithm achieves the optimal worst-case comparison count.
~~~

State it precisely: the scan algorithm is **optimal in comparison count** within this model; this statement does not mean optimal real machine time on every system, memory accesses, or inputs with additional structure. If the array is guaranteed ascending and only the maximum value is needed, reading the last element suffices; the problem assumptions have changed.

## 5. Example 2: Comparison-Based Sorting Has Lower Bound Ω(n log n)

With n **distinct** keys, there are n! distinct input orders. A sorting algorithm that determines order solely by comparing two keys can be modeled by a **decision tree**; on the distinct-keys subset, each comparison has two outcomes (< or >).

To distinguish all n! permutations, the tree needs at least n! leaves. A binary tree of worst-case depth h contains at most 2^h leaves, so:

~~~text
2^h >= n!
h >= ceil(log2(n!))
log2(n!) = Theta(n log n)
=> Worst-case number of comparisons is Omega(n log n).
~~~

Comparison-based merge sort runs in O(n log n), so combining lower and upper bounds proves Θ(n log n) is optimal **in the comparison sorting model**.

This does not contradict O(n + k) counting sort when keys are integers in a finite range of k values, because that algorithm directly exploits **key values and key domain**, not restricted to pairwise key comparisons. A fair comparison must also account for O(k) memory, input conditions, and key representation.

**Common reasoning mistake:** "Merge sort is O(n log n), so no algorithm can be faster." An upper bound on one algorithm does not prove a limit on all algorithms. An optimality conclusion emerges only after an independent lower bound proof.

## 6. Optimal **Solution Value** via Lower and Upper Bounds

For a minimization problem, let F be the set of all feasible solutions and f(x) the cost of solution x:

~~~text
OPT = min { f(x) : x in F }.
~~~

To certify a candidate solution x* as optimal, we need:

1. **Feasibility certificate:** x* ∈ F.
2. **Upper bound from solution:** U = f(x*) so OPT ≤ U.
3. **Valid lower bound:** prove L ≤ f(x) for all x ∈ F, i.e., L ≤ OPT.
4. **Matching bounds:** if L = U, it follows that L ≤ OPT ≤ U and hence OPT = f(x*).

For a **maximization** problem, bound directions flip: a feasible solution gives a **lower bound** L = f(x*) ≤ OPT, while an argument over all feasible solutions gives an **upper bound** OPT ≤ U. When L = U, the solution is optimal.

If L < U in a minimization problem, **we cannot conclude** x* is suboptimal. The lower bound might simply be too weak. Also, even when a solution is proven optimal in value, the algorithm that found it may still take suboptimal time.

### Example: Coin Change with Fewest Coins

Suppose we have an unlimited supply of coins with denominations {1, 4, 6}, each coin positive, and must make **exact sum 8** using **the fewest coins**.

**Lower bound:** one coin has value at most 6; using k coins gives total value at most 6k. To reach 8, we must have k × 6 ≥ 8, so:

~~~text
OPT >= ceil(8 / 6) = 2.
~~~

**Upper bound:** the change [4, 4] sums to 8 and uses exactly 2 coins; it is a feasible solution, so OPT ≤ 2.

**Conclusion:** 2 ≤ OPT ≤ 2, hence **OPT = 2**; [4, 4] is a globally optimal solution.

If we apply greedy by picking the largest denomination first, we get [6, 1, 1] with 3 coins. That solution is feasible yet **not optimal**. This is a concrete counterexample to the greedy rule on this denomination system.

The bound ceil(T / maxCoin) is valid for all T ≥ 0 and all positive denomination systems, yet is **not always tight**. If no solution reaching the bound is found, a stronger proof or exact method such as exhaustive search, dynamic programming, or branch-and-bound must be used. Never force a candidate to match a bound by violating the "sum exactly to T" constraint.

## 7. Solution Verification: Oracle, Exhaustive Search, and Property Checks

An **oracle** is an independent way to obtain the right answer for test cases. It may be slower than the algorithm under test, yet must be easy to justify and have a clear domain of applicability.

A practical workflow:

1. **Build a simple baseline:** e.g., exhaustive search over all solutions for small sizes; compare against the main algorithm.
2. **Define an equivalence criterion:** if multiple optimal solutions exist, compare **feasibility and objective value**, without requiring both methods to return the same representation.
3. **Cover boundaries:** n = 1, duplicates, negatives, all equal, no solution exists, tied costs, maximum data within test scope.
4. **Systematic testing:** enumerate all inputs in a small domain or generate random data with a fixed seed, preserving the smallest counterexample when discrepancies appear.
5. **Property checks:** output does not violate pre/postconditions, array is unmodified when forbidden by contract, solution is always feasible; property-preserving transformations (metamorphic testing) can be applied.
6. **Analyze cost separately:** count operations under the model or run controlled benchmarks; do not use timings on a few inputs as a lower bound proof for all algorithms.

For finding the maximum, streaming the data with a library to get the max value and then finding its **first occurrence** can serve as an independent oracle for the index. For small coin change, exhaustively trying all coin choices is an oracle for the minimum count. Exhaustive search can become very slow as target T grows, so use it only as a small cross-check or replace it with a proven exact method.

### 7.1. Java 17 Example: Verifying Both Forms of Optimality

The program below does four things: scans for the first maximum index while counting comparisons; compares against a library-based oracle; tests **all** arrays of length 1..5 over value domain {−1, 0, 1}; and uses exhaustive search to verify the coin-change solution alongside the bounding certificate.

~~~java
import java.util.Arrays;

public final class BoundsAndOracleDemo {
    private BoundsAndOracleDemo() {}

    public record MaxResult(int index, int comparisons) {}

    // Contract: a is non-null and non-empty; return the first max index.
    // Count only comparisons between array elements. Do not modify a.
    public static MaxResult firstMax(int[] a) {
        if (a == null || a.length == 0) {
            throw new IllegalArgumentException("a must be non-empty");
        }

        int best = 0;
        int comparisons = 0;

        for (int i = 1; i < a.length; i++) {
            comparisons++;
            if (a[i] > a[best]) {
                best = i;
            }
        }

        return new MaxResult(best, comparisons);
    }

    // Independent result oracle; intended for test comparisons.
    private static int oracleFirstMax(int[] a) {
        int maxValue = Arrays.stream(a).max().orElseThrow();

        for (int i = 0; i < a.length; i++) {
            if (a[i] == maxValue) {
                return i;
            }
        }

        throw new AssertionError("Unreachable for a non-empty array");
    }

    // Exhaust every array of length 1..5 over {-1, 0, 1}.
    private static int verifySmallArrays() {
        int tested = 0;

        for (int n = 1; n <= 5; n++) {
            int possibilities = 1;
            for (int j = 0; j < n; j++) {
                possibilities *= 3;
            }

            for (int code = 0; code < possibilities; code++) {
                int[] a = new int[n];
                int remaining = code;

                for (int i = 0; i < n; i++) {
                    a[i] = remaining % 3 - 1;
                    remaining /= 3;
                }

                int[] before = a.clone();
                MaxResult actual = firstMax(a);

                if (actual.index() != oracleFirstMax(a)
                        || actual.comparisons() != n - 1
                        || !Arrays.equals(a, before)) {
                    throw new AssertionError(Arrays.toString(a));
                }

                tested++;
            }
        }

        return tested;
    }

    // Exhaustive exact oracle for SMALL targets and positive coins.
    // Returns Integer.MAX_VALUE if no exact combination exists.
    private static int exactMinCoins(int[] coins, int remaining) {
        if (remaining == 0) {
            return 0;
        }

        int best = Integer.MAX_VALUE;
        for (int coin : coins) {
            if (coin > 0 && coin <= remaining) {
                int sub = exactMinCoins(coins, remaining - coin);
                if (sub != Integer.MAX_VALUE) {
                    best = Math.min(best, sub + 1);
                }
            }
        }

        return best;
    }

    public static void main(String[] args) {
        int[] data = {4, 9, 2, 9, 6};
        MaxResult found = firstMax(data);
        System.out.println(
                "maximum: index=" + found.index()
                + ", value=" + data[found.index()]
                + ", comparisons=" + found.comparisons()
        );

        System.out.println("verifiedArrays=" + verifySmallArrays());

        int[] coins = {1, 4, 6};
        int target = 8;

        // ceil(target / 6), calculated without floating-point rounding.
        int lowerBound = target / 6 + (target % 6 == 0 ? 0 : 1);
        int[] witness = {4, 4};
        int witnessSum = 0;
        for (int coin : witness) {
            if (Arrays.stream(coins).noneMatch(v -> v == coin)) {
                throw new AssertionError("Invalid denomination");
            }
            witnessSum += coin;
        }
        if (witnessSum != target) {
            throw new AssertionError("Infeasible witness");
        }

        int oracle = exactMinCoins(coins, target);

        int left = target;
        int greedyCount = 0;
        for (int coin : new int[]{6, 4, 1}) {
            greedyCount += left / coin;
            left %= coin;
        }
        if (left != 0) {
            throw new AssertionError("Greedy did not reach target");
        }

        System.out.println(
                "coins: lowerBound=" + lowerBound
                + ", feasible=" + witness.length
                + ", oracle=" + oracle
                + ", greedy=" + greedyCount
        );
    }
}
~~~

Save as **BoundsAndOracleDemo.java**, then compile and run:

~~~bash
javac BoundsAndOracleDemo.java
java BoundsAndOracleDemo
~~~

Exact stdout:

~~~text
maximum: index=1, value=9, comparisons=4
verifiedArrays=363
coins: lowerBound=2, feasible=2, oracle=2, greedy=3
~~~

Since 3¹ + 3² + 3³ + 3⁴ + 3⁵ = 363, the program checked all 363 arrays in the chosen domain. Each case verified the index, comparison count, and array immutability. That result **does not prove** the method works on arbitrary-length `int` arrays; the general proof comes from the invariant and bounding argument in Section 4.

The coin-change oracle exhaustively tries choices for the first coin and then handles the remainder. Because every denomination is positive, each call decreases `remaining`; induction on `remaining` shows this traversal finds the minimum coin count if a solution exists. For small `remaining` like 8, this oracle is reasonable; do not use it unchecked for large targets because recursive branches can grow exponentially.

In this example, **the matching-bounds certificate L = U = 2 is the mathematical reason confirming optimality**. The value oracle = 2 serves as an additional cross-check and bug detector in the program.

## 8. Ways to Construct Bounds for Combinatorial Optimization

Not every problem has a bound as simple as coin count. The following approaches can be used, always stating the bound direction:

| Technique | How it is used | What must be proven |
| --- | --- | --- |
| Constraint relaxation | Allow more solutions; for **minimization**, the relaxed optimum is a **lower bound**; for **maximization**, an **upper bound** | Every original solution remains feasible in the relaxed problem; objective matches accordingly |
| Feasible solution | Any valid solution gives an **upper bound** for minimization or a **lower bound** for maximization | Check all constraints and compute objective value accurately |
| Branch-and-bound | Estimate the best possible value in a branch, prune if it cannot beat the current best | Bound must hold for **all** solutions in the branch |
| Duality / inequalities | Derive objective limits from constraints; e.g., weak duality in linear programming | Applicability conditions and inequality direction |
| Exchange argument | Show a greedy choice can appear in an optimal solution, then induct on the remainder | Swapping neither breaks feasibility nor worsens the objective |
| Dynamic programming | Rely on optimal substructure to compute best values across states | State holds enough info, transitions are complete, base cases and evaluation order are right |

**Relaxation example:** the 0/1 knapsack problem maximizes value under a weight limit. If we temporarily allow taking **fractions** of items, the solution set widens; the optimal value of the relaxed problem is an **upper bound** on the 0/1 optimum. If a feasible 0/1 solution achieves that exact upper bound, it is optimal. If they do not match, the relaxed result is only a limit, not a proof that a candidate is optimal.

When branch-and-bound finds a feasible solution U for a minimization problem and every unvisited branch has lower bound L_branch ≥ U, all those branches can be pruned, thereby certifying U as optimal. If a bound is miscomputed or a feasible branch was overlooked, the optimality certificate becomes invalid.

## 9. Verifying Properly When Multiple Optimal Answers Exist

For example, in a shortest-path problem there may be two different paths with the same minimum total weight. If the main algorithm returns path A and the oracle returns path B, directly comparing vertex sequences will report "mismatch" even though both are right.

Two layers must be separated:

1. **Feasibility:** path starts/ends properly, each edge exists, no constraints are violated; coin change sums to T; selected intervals do not overlap.
2. **Objective value:** does total weight, coin count, job count, or cost equal the oracle's optimal value?

Comparing **identical representations** is required only when the contract specifies an extra tie-breaking rule, such as "return the lexicographically smallest path among optimal paths."

Useful transformations for property testing:

- For finding the maximum, permuting the array must not change the maximum **value**, though the index may change.
- Appending an element smaller than the current maximum must not change the maximum **value**; the first maximum's position may change if inserted before it.
- For coin change with positive denominations, changing the **listing order** of denominations must not change the optimal coin count.
- For shortest paths, renaming vertices by a bijection preserving edges/weights must not change the optimal distance between corresponding vertices.

These tests help detect bugs yet must still accompany necessary preconditions and proofs.

## 10. Common Pitfalls

1. **Confusing "valid output" with "optimal output."** A feasible solution need not achieve the best objective value; bounds, exchange proofs, DP, or exact methods are needed.
2. **Confusing a fast algorithm with one returning good solutions.** Greedy can run fast yet fail to optimize the solution, as in coin change {1, 4, 6}.
3. **Treating one algorithm's upper bound as every algorithm's lower bound.** Algorithm A running in O(n²) does not preclude another algorithm running in O(n log n).
4. **Omitting the model of computation.** Comparison sorting lower bounds do not apply verbatim to counting sort or operations exploiting the key domain.
5. **Equating non-equivalent metrics.** Fewer comparisons do not guarantee less real time if allocations, I/O, or memory accesses dominate; worst-case optimality does not mean average-case optimality.
6. **Ignoring preprocessing costs.** Fast querying in a prebuilt structure may not be optimal if the real task has only one query and build cost was omitted.
7. **Using invalid bounds.** A bound must hold for *every* feasible solution in scope; an intuitive estimate or single test sample is insufficient.
8. **Concluding a solution is suboptimal just because bounds do not meet.** When L < U, the solution may already be optimal while the bound is still loose.
9. **Comparing tied solutions wrongly.** Comparing representations rather than feasibility and objective value triggers false failures.
10. **Using an unverified oracle.** Two methods sharing the same bug or wrong assumption may agree on many cases; build a simple, independently justified oracle and test boundaries.
11. **Equating small-domain exhaustion with a general proof.** Checking 363 cases covers only those 363 cases; invariants, induction, or bounding arguments generalize.
12. **Forgetting the no-solution case.** When F is empty, an "optimal solution" may not exist; the contract must define how infeasibility is reported instead of fabricating a finite objective value.

## 11. Practical Workflow and Checklist

When needing to assert that an algorithm or solution is optimal:

1. Write the input, output, and error-case specification; identify the size variable.
2. Lock down the optimality criterion: computational cost or solution value; minimization or maximization.
3. For **computational cost**, prove the algorithm is correct and achieves the upper bound; separately prove a lower bound over all algorithms in the same model and case type; match bound orders.
4. For **solution value**, verify solution feasibility, record the candidate value and a properly directed bound over the full solution domain; if both bounds match, record the optimality certificate.
5. Build an independent oracle for small datasets; check boundary cases, intuition-trapping cases, and invariant properties.
6. If discrepancies arise, shrink the counterexample and check the contract, tie-breaking rules, bound direction, and input conditions.
7. Write a properly scoped conclusion: **optimal in which quantity, in which model, in which case, and by which proof**.

| Self-check question | Sign it is satisfied |
| --- | --- |
| Is the optimization target clearly identified? | Time/comparisons/memory or objective function f is stated |
| Does the lower bound truly apply to all compared methods? | Assumptions, quantification, and independent argument are provided |
| Is the upper bound proven? | Correct algorithm or verified feasible solution is provided |
| Do both bounds match? | If yes, conclude optimality; if not, report only the remaining gap |
| Is the oracle independent with clear usage limits? | Exhaustive or easily proven reference for small cases exists |
| Does verification handle multiple tied answers? | Checks feasibility and objective value, plus tie-breaking if specified |
| Are testing and proof kept distinct? | Clearly states which domain testing covers and which domain the proof covers |

The core of optimality-proof thinking is **not merely presenting a good option**, but establishing what the best *achievable* limit is. Valid bounds form a mathematical certificate; reference solutions and independent tests help find counterexamples, verify adherence to specifications, and spot gaps in proofs.
