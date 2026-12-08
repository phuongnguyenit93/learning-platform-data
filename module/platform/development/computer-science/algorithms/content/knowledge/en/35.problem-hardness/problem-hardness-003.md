# Polynomial, Pseudo-Polynomial, and Exponential Algorithms

**Topic:** Computer Science Algorithms · Problem Hardness

## 1. Why distinguish these three running-time regimes?

When evaluating algorithms, we often hear:

- “The algorithm runs in **polynomial** time.”
- “Dynamic programming has **O(nW)** complexity, so isn't that polynomial too?”
- “Brute force has **O(2ⁿ)**, so it is **exponential**.”

These statements are only meaningful when **input size** is properly defined. In complexity theory, input size is the **number of symbols or bits used to represent the entire input**, not the numeric value of an arbitrary parameter.

For example, knapsack capacity W=1,000,000:
- The numeric value W is one million.
- The binary representation of W takes **20 bits**.
- An algorithm with a loop from 0 to W performs roughly one million steps in W, even though W itself takes only 20 bits in the input data.

If b is the number of bits of W, then W can be on the order of \(2^b\). Thus **O(nW)** can become **O(n2ᵇ)** in terms of b. It is polynomial in *the value W*, yet not necessarily polynomial in *the number of bits encoding W*. This is the core distinction between **polynomial** and **pseudo-polynomial**.

This lesson presents definitions, how to determine input size, examples of **0/1 Knapsack**, **Subset Sum**, **2ⁿ brute force**, connections to **weakly/strongly NP-hard**, choosing algorithms by constraints, and a **standalone runnable Java 17 program**.

## 2. Input size in bits

Suppose the input contains n items, each with weight w[i] and value v[i], along with capacity W.

If positive integers are encoded in **binary**, the number of bits to represent a number x≥1 is:

\[
\operatorname{bits}(x)=\lfloor\log_2x\rfloor+1.
\]

Examples:

| Value x | Binary bit count |
|---:|---:|
| 1 | 1 |
| 7 | 3 |
| 15 | 4 |
| 16 | 5 |
| 1,000,000 | 20 |
| 1,000,000,000 | 30 |
| 1,073,741,824 = 2³⁰ | 31 |

When there are n items, the total input length L also includes the representation of **n weights, n values, W**, and structural encoding. One must not write L=log W for every problem while ignoring the items. Yet when analyzing dependence on **a numeric parameter**, that parameter's bit count grows only as the logarithm of its magnitude.

### 2.1. Binary and unary

- Binary represents W in O(log(W+1)) bits.
- Unary represents W with W tally marks/identical symbols, requiring Θ(W) symbols.

If an algorithm takes O(nW), it can be polynomial when numeric data is encoded in **unary**, because the input length is already as large as W. Yet for data normally encoded in binary, O(nW) can be exponential in the representation length of W.

This is why **pseudo-polynomial** does not mean “polynomial but slightly slow” or “almost polynomial”: the term precisely describes **the parameter measuring size**.

### 2.2. Recognizing via scaling experiments

Hold the number of items n fixed and double the capacity W:
- An O(nW) algorithm roughly **doubles** the number of states in W.
- Yet the bit count representing W increases by only about **one bit**.
- If W is scaled by 2^k, the steps in W can scale by 2^k, even though the binary description of W only grows by k bits.

A tiny change in **representation length** can still cause a massive increase in cost.

## 3. Polynomial time

An algorithm is said to run in **polynomial time** if its running time is bounded by:

\[
\boxed{T(L)=O(L^c)}
\]

for some **constant c** independent of L, where L is the **input length** under the chosen encoding model.

Common examples:
- Scanning an array of n elements: O(n).
- Two nested loops over n elements: O(n²).
- Comparison sorting with an algorithm guaranteed O(n log n) comparisons.
- BFS/DFS: O(V+E) operations on a standard graph representation, treating vertex/edge operations as unit cost.

These bounds are polynomial in the **number of represented elements**, provided primitive operations have suitable costs. For multi-bit integers, multiplication, division, comparison, or addition each have their own **bit cost**; one must not silently assume operations on giant numbers are always O(1) when performing a strict bit-level analysis.

### 3.1. Linear example in Java

Find the first index of a value in an array:

~~~text
Input: [4, 1, 7, 1]
Find 7 -> index 2
Find 9 -> index -1
~~~

The program scans at most n elements and compares values. For fixed `int` elements, time is **O(n)** and auxiliary memory is **O(1)**. The step count does not grow with the numeric values of elements: arrays [1,2,3] and [1,1000000000,3] both examine at most 3 positions.

### 3.2. Polynomial does not mean always fast

O(n⁸) is still polynomial in n yet can be unusable in practice. Conversely, an exponential O(2ⁿ) algorithm can sometimes be fast when n≤20.

Hence there are **two distinct questions**:
1. What is the algorithm's complexity class as a function of input size?
2. Given concrete bounds on n, W and implementation constants, which method actually runs fast enough?

The polynomial/pseudo-polynomial/exponential classification answers the first question; practical algorithm selection requires the second as well.

## 4. Exponential time

Exponential-time algorithms typically have complexity of the form:

\[
\boxed{O(c^n)},\qquad c>1,
\]

where n is the number of decisions/elements that can grow with input length.

Example: enumerating all subsets of n items:
- Each item has two choices: **take** or **skip**.
- There are exactly **2ⁿ** subsets.
- If a DFS maintains the running total weight/value, a branch can be updated in O(1) operations.
- The number of nodes in a full binary tree is 2^(n+1)−1, so time is **Θ(2ⁿ)** if all subsets must be visited.

Stack memory during DFS branch-by-branch traversal is **O(n)**; it is unnecessary to store all 2ⁿ subsets at once.

### 4.1. Illustrative numbers

| Number of items n | Number of subsets 2ⁿ |
|---:|---:|
| 10 | 1,024 |
| 20 | 1,048,576 |
| 30 | 1,073,741,824 |
| 40 | 1,099,511,627,776 |

With n=20, over a million subsets may still be feasible depending on per-branch work. With n=40, over a trillion subsets is usually too large. That is why an exponential algorithm can work well for small n yet explode as n grows.

### 4.2. Exponential bounds and real inputs

An O(2ⁿ) bound describes an algorithm/execution path, not that every input has the same practical difficulty. **Branch and bound**, **memoization**, or pruning conditions can greatly speed up many cases without eliminating the worst-case bound unless a stronger proof exists.

**Meet-in-the-middle** can reduce subset enumeration problems from O(2ⁿ) down to roughly O(2^(n/2)) in half-array combinations, trading off memory and merging work. Although 2^(n/2) is much smaller than 2ⁿ, it is still **exponential in n**.

## 5. Pseudo-polynomial time

A **pseudo-polynomial** algorithm has running time polynomial in certain **numeric values in the input** and structural size, yet not necessarily polynomial in the **bit count encoding** those values.

For example:

\[
T(n,W)=O(nW).
\]

If W is represented in b bits, W can be on the order of 2ᵇ, and T can be on the order of O(n2ᵇ). This is a pseudo-polynomial algorithm in capacity W.

Typical signs:
- A DP table whose axis is **total weight, total money, total value, or target sum**.
- Loops running from 0 up to a large value S/W/B, rather than from 0 up to the **digit count** of that value.
- Doubling that number nearly doubles the states/cost, even though its binary string grows by only about one bit.

**Pseudo-polynomial is not always exponential in n.** An O(nW) algorithm can be extremely fast when W is small even for large n, and extremely slow when W is large even for just a few items.

### 5.1. Comparing dependence on n and W

| Algorithm | Typical cost | Primary dependence |
|---|---|---|
| Array scan | O(n) | Number of elements n |
| Brute-force all subsets | O(2ⁿ) | Number of items n |
| 0/1 Knapsack DP by capacity | O(nW) | n and **value W** |
| Subset Sum DP by target sum | O(nS) | n and **value S** |
| Enumerate all k-combinations | O(C(n,k)) result generations | Result count can be exponential |
| Meet-in-the-middle subset sum | O(2^(n/2)) plus log factor depending on implementation | n, not target sum S |

When W is tiny and n is large, DP by W can beat subset enumeration. When W is huge and n is tiny, brute force can beat DP by W. You cannot inspect a single Big-O symbol without plugging in concrete bounds.

## 6. The 0/1 Knapsack problem

There are n items. Item i has positive integer weight w[i] and nonnegative integer value v[i]. Each item can be taken **0 or 1 time**. The knapsack has capacity W≥0. Maximize:

\[
\max\sum_{i=1}^n v_i x_i
\]

subject to:

\[
\sum_{i=1}^n w_i x_i\le W,
\qquad x_i\in\{0,1\}.
\]

Taking no items is valid and gives value 0.

This problem differs from **fractional knapsack**, where fractions of items can be taken and a greedy strategy by v_i/w_i solves it. For **0/1 Knapsack**, greedy by ratio does not guarantee optimality.

### 6.1. Small example

~~~text
weight = [2, 3, 4, 5]
value  = [3, 4, 5, 8]
~~~

With W=7, taking item w=2, v=3 and item w=5, v=8 gives total weight 7 and value **11**. This is optimal.

With W=9, taking item w=4, v=5 and item w=5, v=8 gives value **13**.

With W=10, taking items w=2, v=3; w=3, v=4; w=5, v=8 gives value **15**.

| W | Example optimal selection | Value |
|---:|---|---:|
| 0 | Take no items | 0 |
| 5 | Item of weight 5 | 8 |
| 7 | Items of weights 2 and 5 | 11 |
| 9 | Items of weights 4 and 5 | 13 |
| 10 | Items of weights 2, 3, and 5 | 15 |

Two algorithmic approaches will find the same optimum yet have different complexity natures: **2ⁿ enumeration DFS** and **O(nW) dynamic programming**.

## 7. Solving 0/1 Knapsack by enumeration — exponential

For each item i, try two choices:
1. Do not take item i.
2. Take item i (if total weight still does not exceed W at the end).

A simple, easy-to-prove oracle with **no pruning**:
- DFS i from 0 to n.
- Carry the current total weight and total value.
- When i=n, increment the **leaves** counter. If total weight ≤W, update best.
- Since each item has exactly two branches, all 2ⁿ subsets are examined.

Complexity:

\[
\boxed{\Theta(2^n)\text{ time},\quad O(n)\text{ stack}}.
\]

If n=4, the number of leaves is **16** for every capacity W, even W=0. Because the oracle does not prune, it still traverses overweight choices and discards them at the leaves. This is an implementation easy to verify for exact leaf counts, not a performance-optimized choice.

If brute force were implemented by **recomputing the sum of n items** for each bitmask, the bound would become O(n2ⁿ). Accumulating sums during DFS explains why the sample program uses O(2ⁿ) rather than O(n2ⁿ) update operations.

### 7.1. Practical limits

With n≤20, there are at most 1,048,576 leaves; brute force suffices as an oracle for small tests. With n=40 there are over one trillion leaves; unsuitable for simple verification.

In the Java demo, the brute-force branch is capped at **n≤20**. This is an **operational limit** to avoid excessive runtime, not a mathematical definition of brute force.

## 8. Solving 0/1 Knapsack by capacity DP — pseudo-polynomial

Define:

\[
dp_i[c]=\text{maximum value selectable from the first i items with weight}\le c.
\]

For item i with weight w and value v:

\[
dp_i[c]=
\begin{cases}
dp_{i-1}[c],& c<w,\\
\max(dp_{i-1}[c],dp_{i-1}[c-w]+v),&c\ge w.
\end{cases}
\]

These are the two choices: **skip / take once** for item i. Subproblems use only i−1 items, so the current item is never picked repeatedly.

Initialization:

\[
dp_0[c]=0
\]

for all c≥0 (no items). The answer is dp_n[W].

### 8.1. Space compression from O(nW) to O(W)

Instead of keeping all rows by i, use a single array dp[c]. For each item:
- Iterate c from **W down to w**.
- Update dp[c]=max(dp[c],dp[c−w]+v).

**Must iterate c descending.** Because dp[c−w] has not yet been updated for the current item, it still holds the result for i−1 items. Iterating ascending can reuse item i multiple times, accidentally turning it into **unbounded knapsack**.

Single-item counterexample:
- w=2, v=3, W=4.
- Correct 0/1 Knapsack must return **3** since the item can be taken only once.
- If iterating ascending and using the newly updated dp[2]=3 for dp[4], it could produce **6** (taking the same item twice), violating the 0/1 constraint.

### 8.2. Correctness proof by invariant

Before processing item i, dp[c] is the best value from items 1..i−1 within capacity c. At c≥w_i, there are two cases:
- Skip item i: use old dp[c].
- Take item i: use the result from i−1 items with capacity c−w_i, plus v_i.

Since c iterates descending, dp[c−w_i] is still the old result. Taking the max of the two cases is correct for i items. After n passes, dp[W] is optimal.

### 8.3. Exact complexity

With n items and integer **value W**, there are at most n×(W+1) updates; each update is a comparison and addition:

\[
\boxed{O(nW)\text{ time},\quad O(W)\text{ space}}.
\]

This upper bound is **pseudo-polynomial**, not general polynomial in bit count. If W has b bits, W can be around 2ᵇ, so the state count grows **exponentially in b**.

The demo code allocates an array of **W+1** states and checks W≤1,000,000 to avoid accidentally allocating too much. **The demo's resource cap does not alter the algorithm's nature**; a larger W may demand a different method, not mean the problem has no solution.

### 8.4. When W is huge yet total weight is small

If W≥∑w[i], with all nonnegative values, every item can be taken; the optimal value is ∑v[i]. This is a special optimization. In general, one can replace W by min(W,∑w[i]) when building weight-based DP.

Yet that **does not turn the method into general polynomial in bits**, because total weight can also be a giant integer value. One must distinguish data-dependent state reduction from a polynomial proof for all inputs.

## 9. Subset Sum — another pseudo-polynomial example

Given n **nonnegative** integers a[0..n−1] and a target sum S≥0. Ask whether a **subset** summing to exactly S can be chosen.

Let:

\[
reachable_i[s]=
\text{can sum s be formed from the first i elements?}
\]

Initialize reachable[0]=true because the empty subset has sum 0.

For value x:

\[
reachable_{\text{new}}[s]
=reachable_{\text{old}}[s]
\lor
(s\ge x\land reachable_{\text{old}}[s-x]).
\]

Just like 0/1 Knapsack, compress into one dimension and iterate s **from S down to x**, so each element is taken at most once.

~~~text
numbers = [3, 4, 5]
target 9  -> true: 4 + 5
target 2  -> false
target 12 -> true: 3 + 4 + 5
target 0  -> true: empty subset
~~~

Complexity:

\[
\boxed{O(nS)\text{ time},\quad O(S)\text{ space}}.
\]

This is **pseudo-polynomial** in the value S. If S is binary-encoded with b bits, S can be around 2ᵇ.

### 9.1. Why restrict inputs to nonnegative?

If negative numbers are allowed, intermediate sums can be negative and fall outside indices 0..S; the `boolean[S+1]` algorithm no longer represents all intermediate sums. Handling negatives requires an offset negative/positive sum range, a hash set of reachable sums, or another strategy.

The Java code **rejects negative numbers** rather than silently skipping them. Zeros remain valid: they create no new sums, yet do not break correctness.

### 9.2. Bitset and performance optimization

Using a bitset, shifts and ORs can update multiple states in one machine word, boosting performance for moderate S. However, the number of state bits remains proportional to S, so this is still a **pseudo-polynomial** approach in target sum S and does not automatically become polynomial in the bits representing S.

## 10. Comparing n, W, S, and input length

For example, W=1,000,000 is encoded in **20 bits**. Using direct DP with W+1 states still needs memory proportional to about one million elements, not 20 elements.

When W grows as \(W=2^b\):

\[
O(nW)=O(n2^b).
\]

Thus even though nW looks like “multiplying two parameters” and is polynomial in the **numeric value of W**, it can be exponential in **b, the number of bits**.

Conversely, with brute force by item count:
- If n=20, 2²⁰≈1,048,576 subsets are needed.
- If W=10⁹, capacity DP must inspect around one billion states per item (absent features reducing capacity).
- In that scenario, brute force in n can be more practical despite its **exponential-in-n** bound.

There is no universal rule that “polynomial is always faster than pseudo-polynomial, and pseudo-polynomial is always faster than exponential” for all **practical input bounds**. Complexity classes describe **asymptotic growth**, while choosing an algorithm requires looking at concrete parameters.

### 10.1. A decision table

| Constraint pattern | Direction to consider |
|---|---|
| Very small n, huge W | Subset enumeration, meet-in-the-middle, or branch and bound |
| Moderate W, larger n | Capacity DP O(nW) |
| Small total value V even if W is large | Value-based DP (storing minimum weight) O(nV) |
| Exact needed, moderate n and moderate W | Weight-based 0/1 DP |
| Only provably good approximation needed | Consider FPTAS for 0/1 Knapsack |
| Small S in Subset Sum | Sum-based DP, optionally bitset-optimized |
| Both n and numeric values are very large | Exploit structure, approximation, or advanced methods; do not expect naive brute force/DP to always suffice |

## 11. DP by total value: trading one pseudo-polynomial parameter for another

Besides using capacity W as the state axis, 0/1 Knapsack can use **total value** as the axis.

Let \(V=\sum_i v_i\), and:

\[
minWeight_i[v]=
\text{minimum weight to achieve exact total value v from the first i items}.
\]

Unreachable states have value +∞.

Transition for an item with weight w and value `value`:
- Skip: keep minWeight[v].
- Take: minWeight[v+value] = min(minWeight[v+value], minWeight[v]+w), iterating v descending so items are not reused.

After processing all items, pick the largest v satisfying minWeight[v]≤W.

Cost by total value:

\[
O(nV)\text{ time},\quad O(V)\text{ space}.
\]

This is still **pseudo-polynomial** if binary-encoded item values can be very large. However, it helps when W is large while total value V is small. Do not call it general polynomial time just because W was removed from the formula.

When using `long` values in real code, beware that \(\sum_i v_i\) may overflow `long`, aside from V being too large to allocate an array. Value-based DP is covered here as an algorithmic model and omitted from the Java demo to avoid huge table allocations outside the lesson's scope.

## 12. Weakly NP-hard, strongly NP-hard, and the meaning of pseudo-polynomiality

Problems such as **0/1 Knapsack** (the appropriate decision version) and **Subset Sum** are classic examples of **weakly NP-complete** problems. The optimization version of Knapsack is **NP-hard**.

The word **weakly** does not mean “always easy.” It merely reflects the role of **numeric values** in hardness: some problems have pseudo-polynomial algorithms and therefore become polynomial when numeric values are kept small enough or encoded in unary.

**Strongly NP-hard** describes problems that remain NP-hard even when key numeric values are bounded by a polynomial in the structural input size (under an appropriate encoding). A classic example is **3-Partition**.

Under standard assumptions, if a strongly NP-hard problem had a **general pseudo-polynomial algorithm**, then on polynomially bounded numeric instances that algorithm would become polynomial, implying P=NP. Therefore, **unless P=NP**, no general pseudo-polynomial algorithm is expected for those strongly NP-hard problems.

### 12.1. Do not reason backward incorrectly

- Having a pseudo-polynomial algorithm **does not mean P=NP**. O(nW) DP for 0/1 Knapsack does not prove Knapsack has a polynomial-time algorithm in bits.
- Having a pseudo-polynomial algorithm does not mean the problem is “easy” when W or S is very large.
- Having **no known** pseudo-polynomial algorithm does not automatically prove strong NP-hardness.
- NP-hard classification is a property of the **problem**, whereas O(nW), O(2ⁿ) are properties of a **specific algorithm**.
- If **P=NP** were proven in the future, many conditional conclusions here would need reinterpretation. Currently neither P=NP nor P≠NP is proven.

## 13. FPTAS: from pseudo-polynomial to guaranteed approximation

For **maximization 0/1 Knapsack with nonnegative values**, there exists an **FPTAS** (Fully Polynomial-Time Approximation Scheme): for any accuracy \(0<\epsilon<1\), the algorithm returns a valid solution of value at least:

\[
\boxed{(1-\epsilon)\,OPT}
\]

in time **polynomial in the input size and 1/epsilon**, rather than depending directly on a huge W.

One idea is **value scaling**:
1. Discard items individually heavier than W (they cannot appear in any feasible solution).
2. If no feasible item has positive value, the answer 0 is trivial.
3. Let \(V_{\max}\) be the maximum value of a feasible item and \(K=\epsilon V_{\max}/n\).
4. Replace \(v_i\) with \(v'_i=\lfloor v_i/K\rfloor\).
5. Run DP by **scaled total value**, storing minimum weight.
6. Reconstruct the items of the best solution fitting within W.

With values scaled as above:

\[
\sum_i v'_i\le nV_{\max}/K=n^2/\epsilon.
\]

Thus the scaled-value table can be processed in roughly O(n³/epsilon) operations in a simple DP. Because flooring loses less than K per item, the optimal solution loses at most nK=epsilon Vmax≤epsilon OPT. Hence the recovered value is ≥(1−epsilon)OPT.

**Conditions:** K must be chosen properly, infeasible items filtered, OPT=0 handled, and division/rounding computed carefully. This is an **algorithm sketch and approximation proof**, not a promise that running the raw weight-based DP code becomes an FPTAS.

### 13.1. PTAS vs FPTAS

**PTAS:** for fixed epsilon, runtime is polynomial in input size, yet the polynomial exponent can depend on 1/epsilon.

**FPTAS:** runtime is polynomial simultaneously in **input size and 1/epsilon**. FPTAS is a stronger guarantee than PTAS.

Do not call an algorithm “very fast in experiments” an FPTAS without a **proof of approximation quality and runtime**.

## 14. Standalone runnable Java 17: three complexity classes

Save file **ComplexityClassesDemo.java**. The program includes:
1. **firstIndexOf:** O(n) linear search, polynomial example.
2. **knapsackDp:** 0/1 Knapsack via DP by W, O(nW) time and O(W) memory, pseudo-polynomial.
3. **knapsackBrute:** full enumeration of 2ⁿ subsets, Θ(2ⁿ), used as an oracle for small n.
4. **subsetSum:** DP by sum S, O(nS), pseudo-polynomial.
5. Input validation, demo resource limits, and value-sum overflow checks via Math.addExact.

**Note:** items have **positive** weights and **nonnegative** values; Subset Sum numbers are **nonnegative**. Whenever another problem allows negative values, zero weights, or negative sums, a different model/state or dedicated correctness proof is required. The code does not silently change its contract to make tests “seem to pass.”

~~~java
import java.util.Arrays;
import java.util.Objects;

public final class ComplexityClassesDemo {
    private ComplexityClassesDemo() {
    }

    // Safe memory limit for the DEMO program.
    // Not a mathematical limit of DP.
    private static final int MAX_DP_TARGET = 1_000_000;
    private static final int MAX_BRUTE_ITEMS = 20;

    public record DpResult(long bestValue, long transitions) {
    }

    public record BruteResult(long bestValue, long leaves) {
    }

    // POLYNOMIAL: O(n) in the number of elements.
    public static int firstIndexOf(int[] a, int target) {
        Objects.requireNonNull(a, "array");
        for (int i = 0; i < a.length; i++) {
            if (a[i] == target) {
                return i;
            }
        }
        return -1;
    }

    private static void checkItems(
            int[] weights, long[] values) {
        Objects.requireNonNull(weights, "weights");
        Objects.requireNonNull(values, "values");
        if (weights.length != values.length) {
            throw new IllegalArgumentException(
                    "Different item array lengths");
        }
        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException(
                        "Weights must be positive; values nonnegative");
            }
        }
    }

    private static void checkNonnegativeCapacity(int capacity) {
        if (capacity < 0) {
            throw new IllegalArgumentException(
                    "Capacity must be nonnegative");
        }
    }

    // PSEUDO-POLYNOMIAL: O(nW) time, O(W) space.
    // 0/1, so capacity must iterate DESCENDING.
    public static DpResult knapsackDp(
            int[] weights, long[] values, int capacity) {
        checkItems(weights, values);
        checkNonnegativeCapacity(capacity);
        if (capacity > MAX_DP_TARGET) {
            throw new IllegalArgumentException(
                    "Capacity exceeds the demo memory limit");
        }

        long[] dp = new long[capacity + 1];
        long transitions = 0;

        for (int i = 0; i < weights.length; i++) {
            int weight = weights[i];
            long value = values[i];

            for (int c = capacity; c >= weight; c--) {
                long withItem = Math.addExact(
                        dp[c - weight], value);
                dp[c] = Math.max(dp[c], withItem);
                transitions++;
            }
        }

        return new DpResult(dp[capacity], transitions);
    }

    private static final class SearchState {
        long bestValue;
        long leaves;
    }

    // EXPONENTIAL: visits ALL 2^n leaves, no pruning.
    private static void enumerate(
            int index, long usedWeight, long totalValue,
            int[] weights, long[] values,
            int capacity, SearchState result) {
        if (index == weights.length) {
            result.leaves++;
            if (usedWeight <= capacity) {
                result.bestValue =
                        Math.max(result.bestValue, totalValue);
            }
            return;
        }

        // Skip current item.
        enumerate(index + 1, usedWeight, totalValue,
                weights, values, capacity, result);

        // Take current item.
        enumerate(index + 1,
                Math.addExact(usedWeight, weights[index]),
                Math.addExact(totalValue, values[index]),
                weights, values, capacity, result);
    }

    public static BruteResult knapsackBrute(
            int[] weights, long[] values, int capacity) {
        checkItems(weights, values);
        checkNonnegativeCapacity(capacity);

        if (weights.length > MAX_BRUTE_ITEMS) {
            throw new IllegalArgumentException(
                    "Too many items for exhaustive demo");
        }

        SearchState state = new SearchState();
        enumerate(0, 0, 0, weights, values, capacity, state);
        return new BruteResult(state.bestValue, state.leaves);
    }

    // PSEUDO-POLYNOMIAL: O(nS) time, O(S) space.
    // Nonnegative numbers, each element used at most once.
    public static boolean subsetSum(int[] numbers, int target) {
        Objects.requireNonNull(numbers, "numbers");
        if (target < 0 || target > MAX_DP_TARGET) {
            throw new IllegalArgumentException(
                    "Target out of supported demo range");
        }

        for (int number : numbers) {
            if (number < 0) {
                throw new IllegalArgumentException(
                        "Subset Sum numbers must be nonnegative");
            }
        }

        boolean[] can = new boolean[target + 1];
        can[0] = true;

        for (int x : numbers) {
            if (x > target) {
                continue;
            }
            for (int s = target; s >= x; s--) {
                if (can[s - x]) {
                    can[s] = true;
                }
            }
        }
        return can[target];
    }

    public static void main(String[] args) {
        int[] lookup = {4, 1, 7, 1};
        System.out.println("Linear search target 7: "
                + firstIndexOf(lookup, 7));
        System.out.println("Linear search target 9: "
                + firstIndexOf(lookup, 9));

        int[] weights = {2, 3, 4, 5};
        long[] values = {3, 4, 5, 8};

        DpResult dp7 = knapsackDp(weights, values, 7);
        BruteResult brute7 =
                knapsackBrute(weights, values, 7);

        System.out.println("Knapsack DP W=7: "
                + dp7.bestValue());
        System.out.println("Knapsack brute W=7: "
                + brute7.bestValue());
        System.out.println("DP transitions W=7: "
                + dp7.transitions());
        System.out.println("Brute leaves n=4: "
                + brute7.leaves());
        System.out.println("Knapsack DP W=9: "
                + knapsackDp(weights, values, 9).bestValue());
        System.out.println("Knapsack DP W=10: "
                + knapsackDp(weights, values, 10).bestValue());
        System.out.println("Knapsack DP W=0: "
                + knapsackDp(weights, values, 0).bestValue());
        System.out.println("Empty knapsack: "
                + knapsackDp(
                    new int[0], new long[0], 7).bestValue());

        int[] numbers = {3, 4, 5};
        System.out.println("Subset sum target 9: "
                + subsetSum(numbers, 9));
        System.out.println("Subset sum target 2: "
                + subsetSum(numbers, 2));
        System.out.println("Subset sum target 12: "
                + subsetSum(numbers, 12));
        System.out.println("Subset sum target 0: "
                + subsetSum(numbers, 0));
        System.out.println("Empty subset target 0: "
                + subsetSum(new int[0], 0));

        int w = 1_000_000;
        System.out.println("Binary bits for W=1000000: "
                + Integer.toBinaryString(w).length());

        try {
            knapsackDp(new int[]{-2}, new long[]{4}, 5);
            System.out.println("Reject negative weight: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject negative weight: true");
        }

        try {
            knapsackDp(weights, values, 1_000_001);
            System.out.println("Reject oversized capacity: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject oversized capacity: true");
        }

        try {
            subsetSum(new int[]{3, -1}, 2);
            System.out.println(
                    "Reject negative subset element: false");
        } catch (IllegalArgumentException expected) {
            System.out.println(
                    "Reject negative subset element: true");
        }

        int[] manyWeights = new int[21];
        Arrays.fill(manyWeights, 1);
        try {
            knapsackBrute(manyWeights, new long[21], 10);
            System.out.println(
                    "Reject too many brute items: false");
        } catch (IllegalArgumentException expected) {
            System.out.println(
                    "Reject too many brute items: true");
        }
    }
}
~~~

### 14.1. Compiling and running

With **JDK 17 or newer**, save under the exact filename and run:

~~~bash
javac -encoding UTF-8 ComplexityClassesDemo.java
java ComplexityClassesDemo
~~~

**Expected stdout:**

~~~text
Linear search target 7: 2
Linear search target 9: -1
Knapsack DP W=7: 11
Knapsack brute W=7: 11
DP transitions W=7: 18
Brute leaves n=4: 16
Knapsack DP W=9: 13
Knapsack DP W=10: 15
Knapsack DP W=0: 0
Empty knapsack: 0
Subset sum target 9: true
Subset sum target 2: false
Subset sum target 12: true
Subset sum target 0: true
Empty subset target 0: true
Binary bits for W=1000000: 20
Reject negative weight: true
Reject oversized capacity: true
Reject negative subset element: true
Reject too many brute items: true
~~~

### 14.2. Why are the results like that?

**firstIndexOf:** scans at most n elements. [4,1,7,1] has 7 at 0-based index 2, while 9 does not appear so it returns −1.

**knapsackDp:** for W=7, the optimal value is 11. The `transitions` counter counts **the number of actual loop state-update iterations**, not all n×(W+1) potential entries:
- Item w=2: updates c=7..2, 6 times.
- Item w=3: c=7..3, 5 times.
- Item w=4: c=7..4, 4 times.
- Item w=5: c=7..5, 3 times.
- Total: 6+5+4+3=**18**.

**knapsackBrute:** for n=4, there are 2⁴=**16** leaves. Because the code does not prune, it counts all 16 leaves including infeasible subsets; the optimal result is still 11.

**knapsackDp W=9 and W=10:** give values 13 and 15 respectively per the combinations in section 6. Even though increasing W increases the number of states, **the item count n does not change**, so brute force still visits exactly 16 leaves.

**subsetSum:** with [3,4,5], sum 9 is reached via 4+5; sum 2 cannot be formed; sum 12 is reached via 3+4+5; sum 0 is always reached by the empty subset, even when the array has no elements.

**Binary bits:** 1,000,000 lies between \(2^{19}\) and \(2^{20}\), so it needs exactly **20 bits**. This is a direct example explaining why one million DP states are not equivalent to 20 input bits.

**MAX_DP_TARGET=1,000,000:** only a guardrail for the demo to avoid allocating oversized tables. If W=1,000,001, the code rejects instead of attempting allocation; mathematically, DP by W is still well-defined.

**Math.addExact:** ensures no silent wrap-around to negative `long` occurs when adding item values. If a problem has total value exceeding `long`, switch to `BigInteger` or choose an appropriate value bound. The possibility of throwing `ArithmeticException` is a representation limit, not proof that a problem has become more NP-hard.

### 14.3. Runnability and demonstration scope

The code requires no external libraries and uses built-in Java 17 APIs. A single public class matches the filename. Records use Java 17 syntax. Brute force is invoked only with n=4 in the main examples; the n=21 case is **rejected before enumeration**, avoiding running around two million leaves unnecessarily.

Inputs are clearly specified: positive weights, nonnegative values, nonnegative capacity, nonnegative numbers for Subset Sum. To change the problem, first change the contract and prove that the DP states still cover all cases completely.

## 15. Testing with an independent oracle

### 15.1. Cross-checking Knapsack

With small n (e.g., n from 0 to 10) and small W:
1. Generate positive integer weights and nonnegative values.
2. Compute capacity-based DP.
3. Enumerate all subsets using DFS **without DP**.
4. Compare the optimal values of the two methods.
5. Verify that the `leaves` counter equals \(2^n\).

If DP returns more than brute force, the same item was very likely taken multiple times (ascending capacity loop). If DP returns less, a state transition may be missing or valid items skipped.

### 15.2. Cross-checking Subset Sum

With short nonnegative number arrays, build an oracle iterating over all binary masks, summing selected elements, and checking whether the sum equals S. Compare with boolean DP.

Cases to include:
- Empty array, S=0 and S>0.
- Multiple zeros.
- Element equal to S.
- Element greater than S.
- Multiple duplicate numbers.
- Sum of all elements less than S.
- Unrepresentable S, even if close to a reachable sum.
- Inputs containing negative numbers: API must reject.

### 15.3. Distinguishing testing from proof

Random testing helps catch implementation bugs, yet classifying O(nW) as **pseudo-polynomial** comes from analyzing the bit count representing W, not from timing 100 datasets. Similarly, the n=4 brute-force counter showing 16 leaves illustrates the decision tree rather than replacing the general proof of 2ⁿ leaves.

## 16. Common misconceptions

1. **Calling O(nW) polynomial in the input without considering W's encoding.** With binary W, the bit count is only about log W.
2. **Taking the numeric value W as input length**, even though W=1,000,000 has only 20 bits.
3. **Thinking pseudo-polynomial means nearly polynomial**, an inaccurate description of representation length.
4. **Thinking O(2ⁿ) is always slower than O(nW)** on every dataset, without substituting concrete n, W values.
5. **Thinking O(nW) is always exponential in n**, whereas W can be a small constant.
6. **Conflating expected time with worst-case**, especially in randomized/pruned backtracking.
7. **Forgetting that arithmetic operations on multi-bit `BigInteger` are not always O(1)**.
8. **Using an ascending DP loop c for 0/1 Knapsack**, picking an item multiple times.
9. **Forgetting to initialize dp[c]=0** to represent the empty choice.
10. **Failing to reject negative/zero weights** under a positive-weight-only contract.
11. **Failing to check negative capacity**, leading to invalid array creation or indexing.
12. **Thinking 0..S Subset Sum DP supports negative numbers**, despite lacking negative states.
13. **Computing `long` value sums that overflow silently**, producing wrong answers.
14. **Ignoring O(W) memory** even when DP time looks acceptable.
15. **Treating a demo RAM limit as the problem's NP-hard nature**.
16. **Thinking a strongly NP-hard problem can have an ordinary pseudo-polynomial algorithm with no consequence**, ignoring the P≠NP condition.
17. **Thinking a problem with a pseudo-polynomial algorithm definitely belongs to P**.
18. **Confusing a problem's NP-hardness with the complexity of one specific implementation**.
19. **Equating 0/1 Knapsack optimization with fractional knapsack**, misapplying greedy.
20. **Mistaking value-sum DP O(nV) for polynomial in bits**, even though V is also a numeric value.
21. **Forgetting to distinguish PTAS and FPTAS** by dependence on 1/epsilon.
22. **Claiming an FPTAS merely because a heuristic runs fast**, without proving approximation ratio.
23. **Confusing the O(n2ᵇ) bound with O(n b²)** when W has b bits.
24. **Iterating bitmasks with overly large n**, causing 2ⁿ to overflow or iteration count to explode.
25. **Judging complexity from a single small runtime test** and generalizing unconditionally.
26. **Treating state count nW as total input bit count**, misunderstanding how complexity is measured.
27. **Failing to test empty arrays, W=0, S=0, and duplicate elements**.
28. **Failing to cross-check DP against brute force on small n**, missing regression bugs.
29. **Optimizing by capping W without proving the condition**, potentially dropping needed states.
30. **Omitting the encoding of weights, values, n, and W** when stating whether an algorithm runs in polynomial time.

## 17. Self-check questions

**Q1.** What is the input length for a positive integer W represented in binary?

**A:** \(\lfloor\log_2W\rfloor+1\) bits.

**Q2.** Why is O(nW) not necessarily polynomial in input bit-length?

**A:** Because W can be on the order of 2ᵇ with only b bits, so nW can be on the order of n2ᵇ.

**Q3.** Give an example of a simple polynomial algorithm.

**A:** Linear search in an int array takes O(n) time.

**Q4.** How many results does enumerating all subsets of n elements produce?

**A:** Exactly 2ⁿ subsets, since each element has two independent choices.

**Q5.** Is O(2ⁿ) always slower than O(nW)?

**A:** Not for all practical bounds; small n and large W can make brute force faster than DP by W.

**Q6.** What is the complexity of capacity-based DP for 0/1 Knapsack?

**A:** O(nW) time and O(W) space, i.e., pseudo-polynomial in the numeric value W.

**Q7.** Why update 0/1 DP from W down to w?

**A:** So `dp[c−w]` still holds the state from previous items, avoiding picking the current item multiple times.

**Q8.** Given a single item w=2, v=3, W=4, what is the 0/1 optimum?

**A:** 3, not 6.

**Q9.** With weight=[2,3,4,5], value=[3,4,5,8], W=7, what is the optimum?

**A:** 11, from items of weights 2 and 5.

**Q10.** With four items, how many leaves does unpruned DFS visit?

**A:** 2⁴=16 leaves.

**Q11.** What is the complexity of Subset Sum DP by sum S?

**A:** O(nS) time and O(S) space, pseudo-polynomial in S.

**Q12.** For Subset Sum [3,4,5] with S=9, what is the answer?

**A:** Yes, because 4+5=9.

**Q13.** With S=0, does a valid subset always exist?

**A:** Yes if the empty subset is allowed, as in this lesson's contract.

**Q14.** What is a well-known strongly NP-hard example?

**A:** 3-Partition.

**Q15.** Why do strong NP-hardness and a pseudo-polynomial algorithm usually not coexist if P≠NP?

**A:** Because on inputs with polynomially bounded numeric values, the pseudo-polynomial algorithm would become a polynomial algorithm for a class that remains NP-hard.

**Q16.** What does an FPTAS guarantee for an appropriate optimization problem?

**A:** Approximation quality parameterized by epsilon and time polynomial in both input size and 1/epsilon.

**Q17.** Can O(nV) DP by total value be called general polynomial in bits?

**A:** No; V is a numeric value and can grow exponentially in the bits representing it.

**Q18.** Why are both proofs and brute-force testing needed?

**A:** Proofs establish correctness and complexity class; a brute-force oracle on small n catches real implementation bugs.

**Takeaway:** **Polynomial** is measured in **input representation length**; **pseudo-polynomial** is measured in **the numeric values in the input**; **exponential** such as O(2ⁿ) grows with the number of decisions/elements. O(nW) Knapsack DP is not a polynomial-time algorithm in bits for arbitrary binary W. Choose a method by comparing **n, W, S, memory, exactness requirements, and problem hardness**, not merely looking at a Big-O formula.
