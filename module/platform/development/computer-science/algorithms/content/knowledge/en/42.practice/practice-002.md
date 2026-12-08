# From Brute Force to Preprocessing, Greedy, or Dynamic Programming

Brute force is usually the easiest first solution to think of: enumerate all possibilities, check the conditions, and pick the best result. Its advantages are staying close to the problem definition, being easy to verify, and serving as an **oracle** for small data. However, when the number of possibilities grows as \(2^n\), \(n!\), or each query rescans the entire dataset, that approach can exceed the time limit.

To optimize, you must first find **what work the program is repeating**, what structure the data has, and what properties the optimization requirement satisfies. Three key directions:

- **Preprocessing**: precompute information reused across many queries, such as prefix sums, frequency tables, sorted data, indexes, or coordinate compression.
- **Greedy**: make a local choice at each step when you can prove that the choice belongs to at least one optimal solution.
- **Dynamic programming (DP)**: define subproblem states, exploit overlapping subproblems, and build the answer via an exact recurrence.

These three directions exploit different structures. Preprocessing reduces repeated query cost; greedy eliminates unnecessary choices through a proven rule; DP caches subproblem results to avoid recomputation. Some problems combine multiple directions, such as sorting then greedy, or sorting and binary search then DP.

This lesson belongs to the **Integrated Practice** group. We use three running examples:

1. **Prefix sum** to speed up many range sum queries.
2. **Interval scheduling** to select the maximum number of non-overlapping intervals with greedy.
3. **0/1 knapsack** to maximize value within a capacity limit using DP.

At the end of the lesson is a complete Java 17+ program implementing all three approaches and comparing them against brute-force/naive oracles on small inputs. The goal is to know **when optimization is possible, what must be proved, and how to test**.

## 1. State the Problem Correctly Before Optimizing

Clearly identify:

- **Input:** what data and what maximum size?
- **Output:** a single value, a subset of elements, an ordering, or a concrete solution?
- **Constraints:** are there negative numbers, duplicate elements, mutable data, weights, or capacity limits?
- **Objective:** find any valid solution or optimize count / total value / cost?
- **Conventions:** closed or half-open intervals, whether touching intervals are compatible, whether an item can be used once or multiple times?
- **Budget:** time, RAM, numeric magnitude, and stack depth.

A small change in the problem statement can change the appropriate algorithm:

- Selecting the **maximum number of non-overlapping intervals** differs from maximizing the **total weight of intervals**.
- 0/1 knapsack (each item taken at most once) differs from unbounded knapsack.
- Prefix sums fit static arrays; interleaved point updates may need a Fenwick Tree.
- BFS finds a path with the fewest edges, unlike Dijkstra which finds a path with minimum total weight.

A fast algorithm for a misunderstood problem is still a wrong solution. Therefore, write down the contract and boundary conditions clearly before optimizing.

## 2. Brute Force as Baseline and Oracle

Brute force enumerates candidates directly from the definition, checks each candidate, and picks the matching result.

| Problem | Brute force | Typical cost |
|---|---|---:|
| Find pair with sum X | Check all pairs i<j | O(n²) |
| Find triple with sum X | Check all triples | O(n³) |
| Choose optimal subset | Try every bitmask | O(2ⁿ) |
| Try every ordering | Enumerate permutations | O(n!) |
| Select non-overlapping intervals | Try every subset | O(2ⁿ) or more if checking is slow |
| q range sum queries | Scan elements each time | O(qn) |

Brute force is valuable because it is easy to build, follows the problem statement closely, and is usually easy to prove. It also serves as an **independent oracle** for verifying fast algorithms on small data.

Brute force does not need to be discarded in all cases. For small n, a brute-force solution may be fast enough and less bug-prone. The suitable threshold depends on test count, per-branch cost, language, and time limit; there is no single cutoff for every problem.

Distinguish two roles:

- **Production brute force:** runs on real inputs; may be too slow.
- **Oracle brute force:** runs on small, controlled inputs to cross-check optimized solutions.

## 3. Reading Complexity to Find Bottlenecks

If there are q queries and each query scans n elements, total time is on the order of:

\[
O(qn).
\]

If both q and n are large, look for reusable information. But if q=1, building an O(n) preprocessing structure may bring no benefit.

Some indicators:

- Two nested loops: often O(n²).
- Three nested loops: often O(n³).
- Trying all subsets: O(2ⁿ).
- Trying all permutations: O(n!).
- Sort then scan: often O(n log n).
- One loop where each step scans the rest: still can be O(n²).
- DP with n states, trying C choices per state: often O(nC).

| Input pattern | Direction to consider |
|---|---|
| Very small n | Brute force, bitmask, backtracking |
| Many queries on static data | Preprocessing/index |
| Need structured selection order | Sort + greedy/sweep |
| Repeated subproblem states | DP or memoization |
| Small value domain | Frequency/counting/bitset |
| Large domain, few distinct values | Hashing/coordinate compression |

This table is only a guide. Count total operations, memory, and significant constants rather than reasoning from n alone.

## 4. Process for Moving from Brute Force to a Better Solution

**Step 1 — Write a correct baseline.** Implement or describe brute force to clarify validity conditions and expected answers.

**Step 2 — Find repeated work.** Does a query rescan the same data? Do multiple calls solve the same state? Can many candidates be ruled out by a general argument?

**Step 3 — Identify structure.**

- Static data, many queries → preprocessing.
- Local choice rule with proof → greedy.
- Overlapping subproblems and recurrence → DP.
- If none fit, consider data structures, divide and conquer, graph algorithms, branch and bound, or another approach.

**Step 4 — Prove.** State why the preprocessed table holds enough info, why greedy never loses optimality, or why the DP recurrence covers all choices.

**Step 5 — Analyze time and memory.** Include sorting, table construction, number of states, queries, reconstruction, and overflow.

**Step 6 — Differential testing.** Generate small inputs, run both brute force and the fast solution, and compare results.

**Step 7 — Measure on representative data.** Only after correctness is established should you benchmark to see whether further optimization is needed.

## 5. First Direction: Preprocessing

Preprocessing fits when a relatively stable dataset is queried many times. Instead of recomputing from scratch, we build an auxiliary structure once.

Examples:

- Prefix sums for range sums.
- Prefix frequencies for occurrence counts.
- Sorting a copy for binary search.
- Hash map for key lookups.
- Coordinate compression for large domains with few distinct values.
- Sparse table for min/max on static arrays.
- Sweep line to batch multiple queries into one scan.

### 5.1. Prefix Sum

Given array:

\[
a[0],a[1],\ldots,a[n-1].
\]

Define:

\[
prefix[0]=0,\qquad
prefix[i+1]=prefix[i]+a[i].
\]

Sum of closed range [l,r]:

\[
\boxed{\sum_{i=l}^{r}a[i]=prefix[r+1]-prefix[l]}
\]

with \(0\le l\le r<n\).

Example:

~~~text
a      = [4, -2, 7, 1, 3]
prefix = [0,  4, 2, 9,10,13]
~~~

Sum of range [1,3]:

\[
prefix[4]-prefix[1]=10-4=\boxed{6}.
\]

The sum of the whole array is prefix[5]−prefix[0]=13.

Brute force computes one range in O(n); prefix sum answers in O(1) after O(n) preprocessing. With q queries:

| Approach | Total time |
|---|---:|
| Scan each range | O(qn) |
| Build prefix then query | O(n+q) |

If the array changes, old prefixes become stale. Updating one element can affect many later prefixes; when updates interleave with queries, consider a Fenwick Tree or segment tree.

### 5.2. Prefix Frequency

If you need to ask "how many elements equal x in range [l,r]?", for a fixed x you can build:

\[
count_x[i+1]=count_x[i]+[a[i]=x].
\]

Answer:

\[
count_x[r+1]-count_x[l].
\]

If there are many different values of x over a large domain, do not mechanically build a table for every x; use a map storing positions or an appropriate structure.

### 5.3. Sort and Binary Search

If there are many "does x appear?" queries:

- Scan each time: O(qn).
- Sort a copy: O(n log n).
- Binary search per query: O(log n).

Total:

\[
O(n\log n+q\log n).
\]

If there is only one query, sorting can be more expensive than scanning. Count the number of reuses to evaluate whether preprocessing amortizes.

### 5.4. Coordinate Compression

When values are very large or negative but there are only k distinct values:

1. Take a copy of the values.
2. Sort.
3. Deduplicate.
4. Assign each value a rank from 0 to k−1.

Example:

~~~text
values = [1000000000, -7, 1000000000, 42]
unique = [-7, 42, 1000000000]
rank   = [2, 0, 2, 1]
~~~

Compression preserves relative order:

\[
x<y\iff rank(x)<rank(y).
\]

However, rank **does not preserve arithmetic distances**. Never replace values with ranks in formulas requiring sums, differences, or actual distances.

## 6. When Is Preprocessing Worth It?

If q brute-force queries cost O(n) each, while preprocessing takes O(P) and each subsequent query takes O(log n):

\[
T_{\text{naive}}=O(qn)
\]

\[
T_{\text{prepared}}=O(P+q\log n).
\]

Preprocessing is usually worthwhile when q is sufficiently large and construction cost is reasonable. Ask:

- Does the data change between queries?
- How much RAM does the auxiliary table consume?
- Can the queries actually use that table?
- Can queries be processed offline via sort/sweep?
- Must queries be answered immediately upon arrival, or can all queries be read upfront?

**Online** means answering as each query arrives without knowing future queries. **Offline** allows reading all queries, sorting and processing them in a convenient order, and then restoring output order. A fast offline algorithm is unsuitable if an application needs immediate responses.

## 7. Second Direction: Greedy

Greedy builds a solution step by step. Each step picks an option according to a local rule and continues with what remains.

Rules may include picking the earliest-finishing interval, the lightest edge satisfying an invariant, or the smallest choice that preserves optimality. **Greedy does not mean "pick whatever looks best".** You must prove that the choice can always appear in at least one optimal solution.

Two properties are usually needed:

1. **Greedy-choice property:** there exists an optimal solution containing the greedy choice.
2. **Optimal substructure:** after fixing that choice, what remains is a subproblem of the same form.

Having optimal substructure alone does not guarantee greedy works; you may still need to evaluate multiple choices with DP.

## 8. Greedy Example: Interval Scheduling

Given half-open intervals:

\[
[start,end),\qquad start<end.
\]

Two intervals [a,b) and [c,d) are disjoint if:

\[
b\le c\quad\text{or}\quad d\le a.
\]

The goal is to select the **maximum number of intervals** such that no two overlap.

Brute force tries every subset of n intervals and checks every pair in the subset. Cost can reach O(2ⁿ n²).

### Greedy Rule

1. Sort by end time ascending; break ties by start ascending.
2. Pick the first interval.
3. For each subsequent interval, if start ≥ end of the last selected interval, pick it.
4. Continue to the end.

Example:

~~~text
[1,3), [2,5), [4,7), [6,9), [8,10), [9,11)
~~~

Greedy selects:

~~~text
[1,3), [4,7), [8,10)
~~~

Count is 3. Intervals [1,3) and [3,5) are compatible because they only touch at the boundary under the half-open convention.

### Proof by Exchange Argument

Let g be the earliest-finishing interval in the entire input. Consider any optimal solution O and sort the intervals in O by finish time. Let x be the first interval of O.

Since g finishes no later than x:

\[
end(g)\le end(x).
\]

Every subsequent interval y in O starts at or after end(x), because intervals in O do not overlap. Therefore:

\[
start(y)\ge end(x)\ge end(g).
\]

Replacing x with g does not cause g to overlap any remaining interval. The number of selected intervals stays the same, yielding an optimal solution starting with g.

After selecting g, only intervals starting at or after end(g) remain under consideration. What remains is a smaller interval scheduling problem. Repeating this argument by induction proves greedy always yields the maximum count.

### Complexity

- Sort n intervals: O(n log n).
- Single scan: O(n).
- Copy and output: O(n) memory in the illustrative implementation.

Total time:

\[
\boxed{O(n\log n).}
\]

## 9. When Greedy Fails

Consider coin change with denominations:

\[
\{1,3,4\}
\]

and we need to make sum 6 with the fewest coins.

Greedy takes the largest coin first:

~~~text
4 + 1 + 1 = 6
~~~

using 3 coins. But the optimum is:

~~~text
3 + 3 = 6
~~~

using only 2 coins.

Thus the "take the largest coin" rule does not work for every denomination system. For arbitrary denominations, DP solves it generally:

\[
dp[x]=1+\min_{c\le x}dp[x-c].
\]

Before using greedy, state the local rule, look for small counterexamples, and prove it via exchange/cut/stays-ahead. Also verify tie-breaking and boundary definitions.

An important variant: unweighted interval scheduling maximizing **count** uses earliest finish; maximizing **total interval weight** generally requires weighted interval scheduling DP.

## 10. Third Direction: Dynamic Programming

DP fits when a problem has:

1. Describable subproblem states.
2. Multiple brute-force calls solving the same state.
3. Larger answers built from subproblem answers via a recurrence.

Two implementation styles:

- **Top-down memoization:** natural recursion, caching each state's result.
- **Bottom-up tabulation:** computing states in an order where all dependencies are already computed.

### Six Steps to Design DP

1. **State:** define the state and its exact meaning.
2. **Recurrence:** list choices and transition relations.
3. **Base case:** what are the values of the smallest states?
4. **Order:** in what order are states computed so dependencies are ready?
5. **Answer:** which state holds the final result?
6. **Memory:** can dimensions be compressed, or must reconstruction info be kept?

A state must contain enough information to determine the rest of the problem. Too little state breaks the recurrence; too much state increases time and memory.

## 11. DP Example: 0/1 Knapsack

There are n items. Item i has weight \(w_i>0\) and value \(v_i\ge0\). The knapsack has maximum capacity C. Each item can be taken **at most once**. Find the maximum total value with total weight not exceeding C.

Brute force tries every subset, of which there are \(2^n\).

### State and Recurrence

Let:

\[
dp[i][c]
\]

be the maximum value considering the first i items with maximum capacity c.

For item i:

- Skip: \(dp[i-1][c]\).
- Take if \(w_i\le c\): \(dp[i-1][c-w_i]+v_i\).

Hence:

\[
dp[i][c]=
\begin{cases}
dp[i-1][c], & w_i>c,\\
\max(dp[i-1][c],dp[i-1][c-w_i]+v_i),&w_i\le c.
\end{cases}
\]

Base case:

\[
dp[0][c]=0.
\]

Answer:

\[
\boxed{dp[n][C].}
\]

Example:

| Item | Weight | Value |
|---:|---:|---:|
| 1 | 2 | 3 |
| 2 | 3 | 4 |
| 3 | 4 | 5 |
| 4 | 5 | 8 |

With C=7, choose items 1 and 4, total weight 7, total value:

\[
3+8=\boxed{11}.
\]

### Compressing to One Dimension

The recurrence only uses row i−1. We can use a single array:

~~~text
for each item (weight, value):
    for c from capacity down to weight:
        dp[c] = max(dp[c], dp[c-weight] + value)
~~~

**Iterating c downward** is mandatory for 0/1 compression. When processing the current item, dp[c−weight] still holds results before this item, so the item cannot be used a second time.

If you iterate c upward, dp[c−weight] may already include the effect of the current item; the recurrence becomes a form of **unbounded knapsack**, allowing items to be reused.

Complexity:

\[
\boxed{O(nC)\text{ time},\quad O(C)\text{ memory}.}
\]

O(nC) is **pseudo-polynomial** because it depends on the numeric value C, not just the number of bits representing C. If C is huge, the dp array can be too large; sparse DP, meet-in-the-middle, or another approach is needed depending on the data.

If you need to print the chosen items, keeping only the final optimal value may not suffice; you must store decisions, predecessors, or use a reconstruction strategy.

## 12. Comparing the Three Directions

| Criterion | Preprocessing | Greedy | DP |
|---|---|---|---|
| Exploits | Reusable information | Proven local choice | Subproblem states, recurrence |
| Situation | Many static queries | Structured selection order/invariant | Overlapping subproblems |
| Proof | Formula/index correctness | Exchange or equivalent argument | Induction on states |
| Example | Prefix sum O(n+q) | Interval O(n log n) | Knapsack O(nC) |
| Risk | Mutating data invalidates table | Invalid greedy choice | Wrong state/recurrence/order |

They can be combined:

- Sort intervals then greedy earliest finish.
- Sort by end, binary search predecessor, then DP for weighted interval scheduling.
- Prefix sums speed up cost calculation inside DP transitions.
- Coordinate compression lets Fenwick Tree/segment tree operate over compact indexes.

The name of the technique matters less than the **proof structure** of the entire algorithm.

## 13. Closely Related Problems Requiring Different Directions

**Unweighted interval scheduling:** maximize interval count; greedy earliest finish.

**Weighted interval scheduling:** maximize total weight; sort by end, find p(i) as the last compatible interval via binary search, then:

\[
OPT(i)=\max(OPT(i-1),weight_i+OPT(p(i))).
\]

**Coin change:** greedy works only for certain coin systems; DP handles arbitrary denominations.

**Range sum:** one query can scan; many static queries use prefix sums; point updates interleaved with queries use Fenwick; complex range updates can use a segment tree.

A more powerful structure is not automatically better. Choose the lowest complexity that fully satisfies the contract.

## 14. Proving Correctness for Each Direction

### Preprocessing

Prove that the precomputed information relates exactly to the answer. For prefix sums:

\[
prefix[r+1]-prefix[l]
=\sum_{i=0}^{r}a[i]-\sum_{i=0}^{l-1}a[i]
=\sum_{i=l}^{r}a[i].
\]

Terms before l cancel out, leaving exactly the queried range.

### Greedy

Prove that the local choice can appear in an optimal solution, and the remainder is a subproblem of the same form. Interval scheduling uses an exchange argument replacing the first choice with the earliest-finishing interval.

### DP

Prove that the recurrence considers all and only valid choices. For 0/1 knapsack, every solution either excludes item i or includes item i; these two cases cover all subsets. Induction on item count proves dp correctness.

Passing many tests does not substitute for a general proof.

## 15. Brute Force as Oracle: Differential Testing

An effective testing workflow:

1. Write a simple, trustworthy algorithm.
2. Write the optimized algorithm.
3. Generate small, controlled inputs.
4. Run both on the same inputs.
5. Compare outputs; if they differ, keep the smallest failing input.

| Fast algorithm | Oracle |
|---|---|
| Prefix sum | Direct range addition |
| Greedy interval | Try all subsets of intervals |
| 0/1 knapsack DP | Try all subsets of items |

Small inputs are especially helpful for edge cases: single-element arrays, negative numbers, zero sums, touching intervals, identical intervals, zero capacity, items heavier than the knapsack, and multiple optimal solutions with the same value.

Random testing should accompany fixed tests and stress tests. Use a fixed seed for reproducibility; when a mismatch is found, shrink the input and save it as a regression test.

## 16. Java 17+: Complete Program

Save the program as **FromBruteForceToOptimizedStrategiesDemo.java**. The program implements:

- Prefix sums and range sums over closed ranges.
- Greedy interval scheduling over half-open intervals [start,end).
- 1D 0/1 knapsack DP, iterating capacity downward.
- Brute-force oracles for interval scheduling and knapsack.
- Direct-scan oracle for prefix sums.
- Differential tests using a fixed seed.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Random;
import java.util.StringJoiner;

public class FromBruteForceToOptimizedStrategiesDemo {

    // ---------- PREPROCESSING: PREFIX SUM ----------

    static long[] prefixSums(long[] values) {
        if (values == null) {
            throw new IllegalArgumentException(
                "values must not be null"
            );
        }

        long[] prefix = new long[values.length + 1];
        for (int i = 0; i < values.length; i++) {
            prefix[i + 1] = Math.addExact(
                prefix[i], values[i]
            );
        }
        return prefix;
    }

    // Inclusive range [left, right].
    static long rangeSum(
        long[] prefix, int left, int right
    ) {
        if (prefix == null || prefix.length == 0) {
            throw new IllegalArgumentException(
                "invalid prefix array"
            );
        }
        int n = prefix.length - 1;
        if (left < 0 || left > right || right >= n) {
            throw new IllegalArgumentException(
                "invalid inclusive range"
            );
        }
        return Math.subtractExact(
            prefix[right + 1], prefix[left]
        );
    }

    static long bruteRangeSum(
        long[] values, int left, int right
    ) {
        long total = 0L;
        for (int i = left; i <= right; i++) {
            total = Math.addExact(total, values[i]);
        }
        return total;
    }

    // ---------- GREEDY: INTERVAL SCHEDULING ----------

    // Nonempty half-open interval [start, end).
    record Interval(int start, int end) {
        Interval {
            if (start >= end) {
                throw new IllegalArgumentException(
                    "interval must satisfy start < end"
                );
            }
        }
    }

    static List<Interval> greedyIntervals(
        Interval[] input
    ) {
        if (input == null) {
            throw new IllegalArgumentException(
                "intervals must not be null"
            );
        }

        Interval[] sorted = input.clone();
        for (Interval interval : sorted) {
            if (interval == null) {
                throw new IllegalArgumentException(
                    "null interval"
                );
            }
        }

        Arrays.sort(
            sorted,
            Comparator.comparingInt(Interval::end)
                .thenComparingInt(Interval::start)
        );

        List<Interval> chosen = new ArrayList<>();
        boolean hasChosen = false;
        int lastEnd = 0;

        for (Interval interval : sorted) {
            if (!hasChosen || interval.start() >= lastEnd) {
                chosen.add(interval);
                lastEnd = interval.end();
                hasChosen = true;
            }
        }
        return List.copyOf(chosen);
    }

    // Exact oracle for small n: enumerate all subsets and
    // check every selected interval pair for overlap.
    static int bruteIntervalCount(Interval[] intervals) {
        if (intervals == null) {
            throw new IllegalArgumentException(
                "intervals must not be null"
            );
        }
        int n = intervals.length;
        if (n > 20) {
            throw new IllegalArgumentException(
                "brute oracle is limited to 20 intervals"
            );
        }

        for (Interval interval : intervals) {
            if (interval == null) {
                throw new IllegalArgumentException(
                    "null interval"
                );
            }
        }

        int best = 0;
        int limit = 1 << n;

        for (int mask = 0; mask < limit; mask++) {
            int count = Integer.bitCount(mask);
            if (count <= best) {
                continue;
            }

            boolean compatible = true;
            for (int i = 0; i < n && compatible; i++) {
                if ((mask & (1 << i)) == 0) {
                    continue;
                }
                for (int j = i + 1; j < n; j++) {
                    if ((mask & (1 << j)) == 0) {
                        continue;
                    }

                    Interval a = intervals[i];
                    Interval b = intervals[j];
                    boolean disjoint =
                        a.end() <= b.start()
                        || b.end() <= a.start();

                    if (!disjoint) {
                        compatible = false;
                        break;
                    }
                }
            }

            if (compatible) {
                best = count;
            }
        }
        return best;
    }

    static String formatIntervals(List<Interval> intervals) {
        StringJoiner joiner = new StringJoiner(", ", "[", "]");
        for (Interval interval : intervals) {
            joiner.add(
                "[" + interval.start() + ","
                + interval.end() + ")"
            );
        }
        return joiner.toString();
    }

    // ---------- DYNAMIC PROGRAMMING: 0/1 KNAPSACK ----------

    static void validateKnapsack(
        int[] weights, int[] values, int capacity
    ) {
        if (weights == null || values == null
                || weights.length != values.length) {
            throw new IllegalArgumentException(
                "weights and values must have equal lengths"
            );
        }
        if (capacity < 0) {
            throw new IllegalArgumentException(
                "capacity must be >= 0"
            );
        }
        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException(
                    "weight must be positive and value nonnegative"
                );
            }
        }
    }

    // Descending capacity prevents reusing the current item.
    static long knapsack01(
        int[] weights, int[] values, int capacity
    ) {
        validateKnapsack(weights, values, capacity);
        long[] dp = new long[capacity + 1];

        for (int i = 0; i < weights.length; i++) {
            int weight = weights[i];
            int value = values[i];

            for (int c = capacity; c >= weight; c--) {
                long take = Math.addExact(
                    dp[c - weight], (long) value
                );
                dp[c] = Math.max(dp[c], take);
            }
        }
        return dp[capacity];
    }

    // Exact oracle for small n: enumerate every subset.
    static long bruteKnapsack(
        int[] weights, int[] values, int capacity
    ) {
        validateKnapsack(weights, values, capacity);
        int n = weights.length;
        if (n > 20) {
            throw new IllegalArgumentException(
                "brute oracle is limited to 20 items"
            );
        }

        long best = 0L;
        int limit = 1 << n;

        for (int mask = 0; mask < limit; mask++) {
            long totalWeight = 0L;
            long totalValue = 0L;

            for (int i = 0; i < n; i++) {
                if ((mask & (1 << i)) != 0) {
                    totalWeight += weights[i];
                    totalValue = Math.addExact(
                        totalValue, values[i]
                    );
                }
            }

            if (totalWeight <= capacity) {
                best = Math.max(best, totalValue);
            }
        }
        return best;
    }

    // ---------- DIFFERENTIAL TESTING ----------

    static void verifyPrefixSums(Random random) {
        int arrays = 300;
        int queriesPerArray = 20;

        for (int test = 0; test < arrays; test++) {
            int n = 1 + random.nextInt(40);
            long[] values = new long[n];

            for (int i = 0; i < n; i++) {
                values[i] = random.nextInt(41) - 20;
            }

            long[] prefix = prefixSums(values);

            for (int q = 0; q < queriesPerArray; q++) {
                int left = random.nextInt(n);
                int right = random.nextInt(n);
                if (left > right) {
                    int temp = left;
                    left = right;
                    right = temp;
                }

                long fast = rangeSum(prefix, left, right);
                long slow = bruteRangeSum(
                    values, left, right
                );

                if (fast != slow) {
                    throw new AssertionError(
                        "prefix mismatch at test " + test
                    );
                }
            }
        }

        System.out.println(
            "Prefix-sum checks: PASS ("
            + arrays + " arrays x "
            + queriesPerArray + " queries)"
        );
    }

    static void verifyIntervals(Random random) {
        int cases = 250;

        for (int test = 0; test < cases; test++) {
            int n = random.nextInt(13);
            Interval[] intervals = new Interval[n];

            for (int i = 0; i < n; i++) {
                int start = random.nextInt(20);
                int end = start + 1 + random.nextInt(7);
                intervals[i] = new Interval(start, end);
            }

            int greedy = greedyIntervals(intervals).size();
            int brute = bruteIntervalCount(intervals);

            if (greedy != brute) {
                throw new AssertionError(
                    "interval mismatch at test " + test
                    + ": greedy=" + greedy
                    + ", brute=" + brute
                );
            }
        }

        System.out.println(
            "Interval scheduling checks: PASS ("
            + cases + " cases)"
        );
    }

    static void verifyKnapsack(Random random) {
        int cases = 250;

        for (int test = 0; test < cases; test++) {
            int n = random.nextInt(17);
            int capacity = random.nextInt(31);
            int[] weights = new int[n];
            int[] values = new int[n];

            for (int i = 0; i < n; i++) {
                weights[i] = 1 + random.nextInt(12);
                values[i] = random.nextInt(31);
            }

            long fast = knapsack01(
                weights, values, capacity
            );
            long brute = bruteKnapsack(
                weights, values, capacity
            );

            if (fast != brute) {
                throw new AssertionError(
                    "knapsack mismatch at test " + test
                    + ": dp=" + fast + ", brute=" + brute
                );
            }
        }

        System.out.println(
            "Knapsack checks: PASS (" + cases + " cases)"
        );
    }

    public static void main(String[] args) {
        long[] values = {4, -2, 7, 1, 3};
        long[] prefix = prefixSums(values);

        System.out.println(
            "Prefix sums: " + Arrays.toString(prefix)
        );
        System.out.println(
            "Range sum [1,3]: " + rangeSum(prefix, 1, 3)
        );
        System.out.println(
            "Range sum [0,4]: " + rangeSum(prefix, 0, 4)
        );

        Interval[] intervals = {
            new Interval(1, 3),
            new Interval(2, 5),
            new Interval(4, 7),
            new Interval(6, 9),
            new Interval(8, 10),
            new Interval(9, 11)
        };
        List<Interval> chosen = greedyIntervals(intervals);

        System.out.println(
            "Greedy intervals: " + formatIntervals(chosen)
        );
        System.out.println(
            "Maximum compatible count: "
            + bruteIntervalCount(intervals)
        );

        int[] weights = {2, 3, 4, 5};
        int[] itemValues = {3, 4, 5, 8};
        int capacity = 7;

        System.out.println(
            "0/1 knapsack optimum: "
            + knapsack01(weights, itemValues, capacity)
        );
        System.out.println(
            "Brute-force knapsack optimum: "
            + bruteKnapsack(weights, itemValues, capacity)
        );

        Random random = new Random(551L);
        verifyPrefixSums(random);
        verifyIntervals(random);
        verifyKnapsack(random);
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac -encoding UTF-8 FromBruteForceToOptimizedStrategiesDemo.java
java FromBruteForceToOptimizedStrategiesDemo
~~~

**Exact expected stdout:**

~~~text
Prefix sums: [0, 4, 2, 9, 10, 13]
Range sum [1,3]: 6
Range sum [0,4]: 13
Greedy intervals: [[1,3), [4,7), [8,10)]
Maximum compatible count: 3
0/1 knapsack optimum: 11
Brute-force knapsack optimum: 11
Prefix-sum checks: PASS (300 arrays x 20 queries)
Interval scheduling checks: PASS (250 cases)
Knapsack checks: PASS (250 cases)
~~~

## 17. Program Analysis and Limitations

### Prefix Sum

`prefixSums` scans the array once, using `Math.addExact` to detect `long` overflow. `rangeSum` takes the difference of two prefixes via `Math.subtractExact`.

- Build prefix: O(n) time, O(n) memory.
- Per query: O(1).
- q queries: O(n+q).

The `bruteRangeSum` oracle sums elements directly without prefixes.

### Interval Scheduling

`greedyIntervals` copies the array, sorts by end then start, and selects the next interval if start≥lastEnd.

The `bruteIntervalCount` oracle checks every mask and tests each pair of selected intervals. The oracle accepts only n≤20 because it targets small tests.

- Greedy: O(n log n) time, O(n) memory for copy/output.
- Oracle: O(2ⁿ n²) worst case.

### 0/1 Knapsack

`knapsack01` uses a single dp array, iterating capacity from high to low so each item is used at most once.

The `bruteKnapsack` oracle tries every mask, summing weights and values.

- DP: O(nC) time, O(C) memory.
- Oracle: O(2ⁿ n).

The code requires positive weights, non-negative values, and non-negative capacity. If capacity is huge, `long[capacity+1]` can be too large even when n is small; that is the limitation of capacity-indexed DP.

### Overflow and Reconstruction

Prefix sums and DP values use `long`. `Math.addExact`/`subtractExact` detect overflow. If true sums exceed `long`, `BigInteger` or another representation is needed.

If the problem requires printing the selected items, the final dp value is insufficient; you must store decisions or reconstruct through a table/predecessor state.

## 18. Differential Testing and Edge Cases

The program uses seed `551L`:

| Group | Count | Oracle |
|---|---:|---|
| Prefix sum | 300 arrays × 20 queries = 6,000 | Direct scan |
| Interval scheduling | 250 cases, n≤12 | Try all subsets |
| 0/1 knapsack | 250 cases, n≤16 | Try all subsets |

The groups test distinct characteristics:

- Prefix sum: negative values, zero sums, single-element ranges, full-array ranges.
- Greedy: overlapping intervals, touching intervals, identical ends, duplicate intervals, and empty input.
- Knapsack: capacity 0, no item fits, multiple items with equal value, multiple subsets achieving the optimum.

Random tests must accompany fixed tests and stress tests. When a mismatch is found, minimize the input and save it as a regression test.

### Additional Cases to Add for Real Problems

- Very large values causing overflow.
- n=0 or n=1 if permitted by the contract.
- Many duplicates or all negative values.
- Intervals sharing start/end.
- Touching-only intervals.
- Capacity matching exactly one item or total weight.
- Multiple optimal solutions with the same value.
- Capacity too large for O(nC).
- Data mutating between preprocessing queries.

## 19. Extensions and Variants

**2D prefix sum:** use inclusion–exclusion to answer rectangle sums in O(1) after O(rows·cols) preprocessing.

**Weighted interval scheduling:** sort by end, binary search p(i) as the last compatible interval, then:

\[
OPT(i)=\max(OPT(i-1),w_i+OPT(p(i))).
\]

This is DP, not simple earliest-finish greedy.

**Bitset DP:** subset sum can use bit shifts to update many states in a single word/bitset operation.

**Meet-in-the-middle:** when n is a few dozen so 2ⁿ is too large, split input in half, enumerate subsets of each half, then sort/search combinations; in exchange, substantial memory is needed.

**Bottom-up DP:** if a dependency order exists, compute states directly instead of simulating recursion. You must prove that the order is valid.

## 20. Common Mistakes

1. Optimizing before understanding the exact output.
2. Having no baseline for comparison.
3. Confusing total call count with actual complexity.
4. Using prefix sums after data has changed.
5. Forgetting prefix[0]=0.
6. Confusing closed intervals with half-open intervals.
7. Using `int` when sums can overflow.
8. Failing to validate query indexes.
9. Sorting the original input when the caller needs the original order preserved.
10. Using coordinate compression in formulas requiring arithmetic distance.
11. Assuming preprocessing always pays off.
12. Confusing online with offline.
13. Using greedy merely because a choice seems plausible.
14. Using earliest start instead of earliest finish for interval scheduling.
15. Failing to define whether touching intervals are compatible.
16. Forgetting to sort before greedy.
17. Not handling tie-breaking explicitly.
18. Using unweighted greedy for a weighted problem.
19. Assuming coin greedy is always optimal.
20. Failing to prove the greedy-choice property.
21. DP state missing required information.
22. Recurrence omitting a valid transition.
23. Incorrect base case.
24. Computing a state before its dependencies.
25. Iterating capacity upward in 0/1 knapsack.
26. Using 0/1 DP for unbounded knapsack or vice versa.
27. Using `int` for optimal total value.
28. Failing to recognize O(nC) as pseudo-polynomial.
29. Compressing DP without keeping enough info to reconstruct.
30. Running a brute-force oracle on overly large inputs.
31. Both test versions sharing the same buggy helper function.
32. Relying solely on random tests without boundary cases.
33. Not fixing the random seed.
34. Not minimizing the input when a random test fails.
35. Checking only the optimal value, not the constructed choices.
36. Ignoring negatives/duplicates allowed by the problem.
37. Forgetting memory of preprocessing and DP tables.
38. Claiming HashMap lookup is strictly O(1) in all cases.
39. Assuming every problem with overlapping subproblems requires DP.
40. Assuming every problem with optimal substructure is greedy.
41. Confusing finding a valid solution with finding an optimal solution.
42. Benchmarking on a single input.
43. Micro-optimizing before reducing complexity class.
44. Failing to analyze DP table RAM.
45. Not updating regression tests after fixing a bug.

## 21. Self-Study Questions and Exercises

**Exercise 1.** What roles does brute force serve besides producing a slow solution?

*Answer:* As a baseline, an understandable specification, and an independent oracle for small inputs.

**Exercise 2.** With q queries, each scanning n elements, what is the total time?

*Answer:* O(qn) in the worst case.

**Exercise 3.** How is prefix sum defined?

*Answer:* prefix[0]=0 and prefix[i+1]=prefix[i]+a[i].

**Exercise 4.** How is the closed range sum [l,r] computed from prefix?

*Answer:* prefix[r+1]−prefix[l].

**Exercise 5.** How long does building prefix sums take?

*Answer:* O(n) time and O(n) memory.

**Exercise 6.** Why are static prefix sums unsuitable for interleaved point updates and queries?

*Answer:* A single update can invalidate many subsequent prefixes.

**Exercise 7.** What property does coordinate compression preserve?

*Answer:* Relative order among distinct values.

**Exercise 8.** Does compression preserve arithmetic distances?

*Answer:* No; ranks only represent order.

**Exercise 9.** Is preprocessing always worthwhile?

*Answer:* No; you must compare construction cost against query count and post-processing query cost.

**Exercise 10.** What core properties does greedy require?

*Answer:* Greedy-choice property and optimal substructure.

**Exercise 11.** Which rule maximizes interval count in interval scheduling?

*Answer:* Pick the earliest-finishing compatible interval.

**Exercise 12.** Why are [1,3) and [3,5) compatible?

*Answer:* Half-open intervals exclude the right endpoint; the previous end equals the next start.

**Exercise 13.** What does an exchange argument prove?

*Answer:* That the first choice of an optimal solution can be replaced with the greedy choice while preserving optimality.

**Exercise 14.** What is the cost of greedy interval scheduling?

*Answer:* O(n log n) for sorting, plus O(n) for scanning.

**Exercise 15.** Coins {1,3,4}, amount 6: what does largest-first greedy give?

*Answer:* 4+1+1, requiring 3 coins.

**Exercise 16.** What is the better solution for that coin change example?

*Answer:* 3+3, requiring only 2 coins.

**Exercise 17.** When does DP apply?

*Answer:* When there are overlapping subproblems and answers are built from subproblem states.

**Exercise 18.** What are the six steps of DP design?

*Answer:* State, recurrence, base case, evaluation order, answer, memory analysis/optimization.

**Exercise 19.** What does dp[i][c] represent in 0/1 knapsack?

*Answer:* Maximum value considering the first i items with capacity at most c.

**Exercise 20.** What are the two choices in the 0/1 knapsack recurrence?

*Answer:* Skip item i, or take item i if capacity suffices.

**Exercise 21.** Why does 1D 0/1 knapsack iterate c downward?

*Answer:* So dp[c−weight] still belongs to the state before the current item, preventing item reuse.

**Exercise 22.** What problem does iterating c upward turn the recurrence into?

*Answer:* Unbounded knapsack.

**Exercise 23.** With weights [2,3,4,5], values [3,4,5,8], capacity 7, what is the optimum?

*Answer:* 11, choosing items with weights 2 and 5.

**Exercise 24.** What is the complexity of 1D 0/1 knapsack?

*Answer:* O(nC) time, O(C) memory.

**Exercise 25.** Why is O(nC) called pseudo-polynomial?

*Answer:* It depends on the numeric value C, not just the number of bits representing C.

**Exercise 26.** Does weighted interval scheduling use earliest-finish greedy?

*Answer:* Not guaranteed; weighted interval scheduling DP is typically used.

**Exercise 27.** What does the interval scheduling oracle check?

*Answer:* Enumerates all subsets and checks whether any pair of intervals overlaps.

**Exercise 28.** What does the knapsack oracle check?

*Answer:* Enumerates all item subsets, sums weight/value, and picks the maximum valid value.

**Exercise 29.** What is differential testing?

*Answer:* Running two independent implementations on the same inputs and comparing their outputs.

**Exercise 30.** Why use a fixed seed?

*Answer:* To reproduce failing cases deterministically.

**Exercise 31.** If a random test finds a mismatch, what is the next step?

*Answer:* Minimize the input and save it as a regression test.

**Exercise 32.** Can preprocessing and greedy be combined?

*Answer:* Yes; sorting intervals by end before greedy.

**Exercise 33.** Can preprocessing and DP be combined?

*Answer:* Yes; sorting by end and binary searching predecessors before weighted interval DP.

**Exercise 34.** When is the optimal value alone not enough to fulfill the requirement?

*Answer:* When the problem also asks for the chosen subset/path; decisions must be stored or reconstructed.

**Exercise 35.** Why distinguish a valid solution from an optimal solution?

*Answer:* Optimality requires proving no better solution exists.

**Exercise 36.** When should you avoid capacity-indexed DP?

*Answer:* When capacity is so large that O(nC) or O(C) exceeds the budget.

**Summary:** Moving from brute force to a better solution starts with keeping a correct baseline, locating bottlenecks, and recognizing problem structure. **Preprocessing** fits when static data is reused across many queries; **greedy** fits when a local choice is proven via an exchange or equivalent argument; **DP** fits when subproblems overlap and a recurrence covers all choices. Three examples demonstrate the three mechanisms: prefix sums bring range sum queries from O(n) to O(1), interval scheduling reduces subset enumeration to O(n log n), and 0/1 knapsack uses O(nC) DP instead of O(2ⁿ). The Java 17 program cross-checks the algorithms against independent oracles on 6,000 prefix queries, 250 interval sets, and 250 knapsack instances. Never choose greedy on intuition alone, never use preprocessing on mutated data, and never get the DP iteration direction wrong; every optimization requires a solid contract, proof, resource analysis, and independent testing.
