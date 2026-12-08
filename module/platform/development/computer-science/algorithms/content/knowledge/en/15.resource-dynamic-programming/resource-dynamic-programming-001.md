# 0/1 Knapsack and the Take-or-Skip Choice

**The 0/1 Knapsack problem** is a foundational example of **resource-based dynamic programming**. There are several items, each having a **weight** and a **value**. Given a limited capacity, we want to select a subset of items whose total weight does not exceed the capacity and whose **total value is maximized**. Each item can be chosen **at most once—either taken once or not taken at all**: that is the meaning of the **take/skip** choice and the *0/1* notation.

This problem helps train three core skills: defining a subproblem state with sufficient information, proving the state transition recurrence by partitioning all solutions according to **taking or skipping the last item**, and compressing memory from a two-dimensional table to one dimension without **reusing the same item**. The last detail is especially important: scanning capacity in the wrong direction can make a seemingly plausible program mistakenly solve the **unbounded knapsack** problem instead.

## 1. Specification and Assumptions to State Clearly

Given `n` items indexed from 0 to n−1. Item `i` has:

- A positive integer weight `w[i] > 0`.
- A nonnegative integer value `v[i] >= 0`.

There is a knapsack with a nonnegative integer capacity `W >= 0`. We need to find decision variables `x[i]` satisfying:

\[
x_i \in \{0,1\}, \qquad
\sum_{i=0}^{n-1} w_i x_i \le W,
\]

and **maximize**:

\[
\sum_{i=0}^{n-1} v_i x_i.
\]

Here `x[i]=1` means **taking item i**, and `x[i]=0` means **skipping item i**. The weight constraint is **at most W**, not strictly equal to W. If all items are too heavy or W=0, we are allowed to **take no items**, giving an optimal value of 0.

Within the scope of the Java 17 program in this lesson:
- Every item's weight is **greater than 0**, value is **nonnegative**, and capacity is **nonnegative**.
- Each item is a distinct record, even if two items have the same weight and value. Two identical records can still be **two separate items**, but each record can be chosen at most once.
- The primary goal is the **optimal value**; when needed, we also reconstruct **one optimal subset of items**.
- There are no extra constraints such as at most k items, dependencies between items, a second volume dimension, or selection order. If a problem has such constraints, the state must be redesigned.
- The empty set is allowed: it is not mandatory to pick at least one item.

If a problem requires **exactly W** instead of **at most W**, or allows picking each item type **multiple times**, the recurrence and initialization must be reconsidered. Do not apply a 0/1 solution to another problem just because both are named "knapsack".

### Concrete Example

| Item | Weight | Value | Value / Weight Ratio |
| --- | ---: | ---: | ---: |
| A | 2 | 3 | 1.5 |
| B | 3 | 4 | 1.33… |
| C | 4 | 5 | 1.25 |
| D | 5 | 8 | 1.6 |

If `W=5`, choosing D (weight 5, value 8) is better than choosing A+B (weight 5, value 7). The optimal answer is **8**, selecting **[D]**.

If `W=7`, choosing **A+D** has total weight 7 and total value 11. Other options such as B+C (value 9), A+C (value 8), or A+B (value 7) are all inferior. The optimal answer is **11**, with an optimal item set **[A,D]**.

To avoid confusion, the following examples use **0-based item indexing**, while the DP row index `i` represents the **number of first items considered**, running from 0 to n.

## 2. Why Is Trying All Subsets So Expensive?

Each item has exactly two decisions: take or skip. With n items, there are **2^n** potential subsets. A brute-force approach iterates over every bitmask, computes the total weight and total value, discards subsets exceeding the capacity, and picks the maximum value.

This approach is semantically correct because it examines every feasible solution, but for large n it is very slow. If each subset's sums are recomputed in O(n), the total time is **O(n·2^n)**; there are more efficient ways to maintain sums, yet the number of subsets still grows exponentially in basic enumeration.

Dynamic programming exploits the fact that **many different decision sequences lead to the exact same subproblem**. For instance, once we have considered the same i items and have the same remaining capacity for subsequent items, we do not need to re-solve the remaining optimization problem separately for each prior history.

The core mindset is not "try everything recursively", but rather **define a state that safely merges equivalent histories** and reuse known results to eliminate redundant computation.

## 3. Two-Dimensional DP State Definition

We define:

\[
dp[i][c] =
\text{maximum value selectable from the first i items, with capacity at most c}.
\]

Range:
- `0 <= i <= n`: number of first items allowed to be considered.
- `0 <= c <= W`: available capacity.

**Key interpretation:** `dp[i][c]` is the optimal value when **selecting only from items 0..i−1** with **total weight not exceeding c**. `c` is not necessarily the used weight, nor is it required to fill capacity c exactly.

### Base Cases

With no items available, the maximum value is 0 for every capacity:

\[
dp[0][c] = 0 \qquad (0 \le c \le W).
\]

If `c=0` and all weights are positive, no item can be selected:

\[
dp[i][0] = 0 \qquad (0 \le i \le n).
\]

These base values hold because **the empty set is allowed** and **using the full capacity is not required**. In Java, a newly allocated `long[][]` array is zero-initialized, so we can rely directly on that behavior for the problem as defined.

**Do not blindly use all-zero initialization** if the problem requires total weight **exactly equal to c**, or requires picking at least one item. In those cases, **unreachable** states must be distinguished from states with value 0, for example by using `-INF` for capacities that cannot be achieved exactly.

## 4. State Transition Recurrence: "Skip" or "Take"

Consider state `dp[i][c]` with `i >= 1`, meaning we can choose from the first i items. Let the last item under consideration be item `i−1`, with weight `wi` and value `vi`.

Every feasible solution for this state falls into **exactly one of two cases**:

**Case 1 — skip item i−1.** We only choose from the previous i−1 items, so the best value is:

\[
skip = dp[i-1][c].
\]

**Case 2 — take item i−1.** Valid only when `wi <= c`. After spending `wi` capacity and gaining `vi` value, the remaining items are chosen from the **previous i−1 items**, with capacity `c−wi`:

\[
take = dp[i-1][c-w_i] + v_i.
\]

Since every solution either takes or skips the last item, the optimal recurrence is:

\[
dp[i][c] =
\begin{cases}
dp[i-1][c], & w_i > c,\\[3pt]
\max\big(dp[i-1][c],\,dp[i-1][c-w_i]+v_i\big),&w_i\le c.
\end{cases}
\]

**Crucial point:** both branches read **row i−1**. The take branch must not read `dp[i][c−wi]` from the same row, because doing so would allow reusing item i−1 multiple times. The index i is the information that prevents an item from being chosen again.

### Bottom-up Pseudocode

~~~text
dp[0][c] = 0, for all c from 0 to W

for i = 1 .. n:
    wi = weight[i-1]
    vi = value[i-1]

    for c = 0 .. W:
        dp[i][c] = dp[i-1][c]           // skip item
        if wi <= c:
            dp[i][c] = max(
                dp[i][c],
                dp[i-1][c-wi] + vi       // take item exactly once
            )

answer = dp[n][W]
~~~

For each state, we only examine the two valid choices and take the larger value. The result is only the **optimal value**; reconstructing the chosen items will be handled separately.

## 5. Filling the Table by Hand for A, B, C, D

We build the table with items:

~~~text
A: weight=2, value=3
B: weight=3, value=4
C: weight=4, value=5
D: weight=5, value=8
~~~

First, consider `W=5`. Each row shows the maximum value using **at most** c capacity units after allowing the item named in that row.

| Considered | c=0 | c=1 | c=2 | c=3 | c=4 | c=5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| No items | 0 | 0 | 0 | 0 | 0 | 0 |
| A | 0 | 0 | 3 | 3 | 3 | 3 |
| A,B | 0 | 0 | 3 | 4 | 4 | 7 |
| A,B,C | 0 | 0 | 3 | 4 | 5 | 7 |
| A,B,C,D | 0 | 0 | 3 | 4 | 5 | **8** |

Interpretation of several cells:

- `dp[1][2]=3`: take A with weight 2, value 3.
- `dp[2][5]=7`: compare **skipping B** (3) with **taking B** (`dp[1][2]+4 = 3+4=7`); choose take.
- `dp[3][4]=5`: item C with weight 4, value 5 is better than skipping C (value 4).
- `dp[3][5]=7`: item C does not improve upon A+B (7); taking C leaves c=1, yielding 5.
- `dp[4][5]=8`: compare skipping D (`dp[3][5]=7`) with taking D (`dp[3][0]+8=8`); choose D.

Thus `dp[4][5]=8`, corresponding to **taking D**. It is impossible to take D and another item within W=5 because D consumes the entire capacity.

### When Capacity Increases to W=7

Now we add two columns c=6 and c=7. Full table:

| Considered | c=0 | c=1 | c=2 | c=3 | c=4 | c=5 | c=6 | c=7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| No items | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| A | 0 | 0 | 3 | 3 | 3 | 3 | 3 | 3 |
| A,B | 0 | 0 | 3 | 4 | 4 | 7 | 7 | 7 |
| A,B,C | 0 | 0 | 3 | 4 | 5 | 7 | 8 | 9 |
| A,B,C,D | 0 | 0 | 3 | 4 | 5 | 8 | 8 | **11** |

At the final cell:
- **Skip D:** `dp[3][7]=9` (can pick B+C).
- **Take D:** `dp[3][7−5]+8 = dp[3][2]+8 = 3+8=11` (pick A+D).

Hence `dp[4][7]=11`, with an optimal solution **[A,D]**. This clearly illustrates that DP must consider **all take/skip options**, rather than greedily picking the smallest weight or highest value-to-weight ratio at each step.

## 6. Proof of Correctness by Induction

Let predicate `P(i)` state: for every capacity c from 0 to W, `dp[i][c]` is the maximum value over all subsets of the **first i items** with total weight at most c.

**Base case `i=0`:** there are no items to take, leaving only the empty set with total weight 0 and value 0. Since c≥0, `dp[0][c]=0` holds for all c.

**Inductive hypothesis:** assume `dp[i−1][c]` is correct for all c.

**Inductive step:** consider an optimal subset of the first i items at capacity c. It either **does not contain item i−1** or **contains item i−1**. If it does not contain it, its value cannot exceed `dp[i−1][c]` by the inductive hypothesis. If it contains it, we must have `wi≤c` and the remainder is a subset of the first i−1 items with capacity c−wi, so its value cannot exceed `dp[i−1][c−wi]+vi`. Conversely, each branch of the recurrence constructs a valid subset by keeping an optimal solution for i−1 items and (if applicable) adding the new item. Taking the maximum of the two branches therefore equals the optimal value.

**Conclusion:** `dp[n][W]` is the optimal value for all n items and capacity W.

Both **directions** of the argument must be verified: every valid solution belongs to one of the branches (nothing is missed), and every candidate built by a branch is valid (no item is used twice). That is the foundation of correctness; running a few tables correctly only serves as testing.

## 7. Reconstructing a List of Taken Items

The two-dimensional DP table allows **backtracking** choices from `(i=n,c=W)` back to the base state.

Rule when all values are nonnegative and weights are positive:
1. If `dp[i][c] == dp[i−1][c]`, there is an optimal plan that **skips item i−1**. We can choose to **skip** on ties to make the output deterministic.
2. If `dp[i][c] > dp[i−1][c]`, the branch taking item i−1 strictly improved the result. Add that item to the list and decrease c by `w[i−1]`.
3. Decrement i and continue until i=0.
4. The resulting list is in reverse order, so reverse it to output in input order.

For W=7:
- `dp[4][7]=11 > dp[3][7]=9`: take D, remaining c=2.
- `dp[3][2]=3 == dp[2][2]=3`: skip C.
- `dp[2][2]=3 == dp[1][2]=3`: skip B.
- `dp[1][2]=3 > dp[0][2]=0`: take A.
- Reverse the chosen list `[D,A]` to obtain **[A,D]**.

### What If There Are Multiple Optimal Solutions?

If `dp[i][c]==dp[i−1][c]`, it is possible that **both the take and skip branches are optimal**; the rule above prefers skipping. This is a **tie-breaking policy** to return *one* solution, and it does not claim the solution is unique or uses the fewest items.

If a problem asks for **all optimal solutions**, the **number of optimal solutions**, or the **fewest items among solutions with equal value**, additional data and/or secondary comparison rules must be added. Counting solutions can grow very large and cannot be inferred merely by counting how many times two branches tie.

If only a one-dimensional DP array is used and overwritten per item, comparing `dp[i]` and `dp[i−1]` **cannot be applied directly**, since earlier rows are no longer stored. To reconstruct from 1D, you must either store additional decision metadata guaranteed to be correct, or keep the 2D table / per-stage decision bitsets.

## 8. Compressing Memory to One Dimension O(W)

To compute **only the optimal value**, there is no need to keep all rows of the table. Each `dp[i][c]` only depends on row `i−1`. We can use a single array `best[c]` and process items one by one:

~~~text
best[c] = 0 for all c from 0 to W

for each item (weight=wi, value=vi):
    for c from W down to wi:
        best[c] = max(best[c], best[c-wi] + vi)

answer = best[W]
~~~

**Why must c be traversed in descending order?** Since `wi>0`, we have `c−wi<c`. When iterating from W down to wi, indices smaller than `c−wi` **have not yet been updated by the current item**, so `best[c−wi]` still holds the result from the **previous stage**. The take branch therefore only uses previously processed items, and the current item is added at most once.

Even though index `i` is no longer written on the array, the **outer loop over items still carries the stage-i semantics**. Compressing 2D → 1D is a **storage** optimization; it does not remove the 0/1 constraint from the model.

### Counterexample When Scanning in the Wrong Direction

Suppose there is **only one** item A with weight 2, value 3, and capacity W=4. The true 0/1 answer is **3**: A cannot be taken twice.

If c is updated in **ascending** order from 2 to 4:
1. At c=2, `best[2]` becomes 3.
2. At c=4, computing `best[4]=max(best[4],best[2]+3)` reads **`best[2]` already updated in the same pass**.
3. The wrong result `best[4]=6` is produced, equivalent to taking A twice.

When updating in **descending** order from 4 down to 2:
1. At c=4, `best[2]` from the previous stage is still 0, so `best[4]` becomes 3.
2. Only afterward is `best[2]=3` updated.
3. `best[4]` preserves the correct optimal value 3.

| Capacity scan order for one item A(2,3), W=4 | best[4] | Meaning |
| --- | ---: | --- |
| Descending from 4 down to 2 | **3** | 0/1: A is used only once |
| Ascending from 2 up to 4 | **6** | Accidentally allows A twice |

**Do not merely memorize "descending is 0/1, ascending is unbounded".** State the deeper reason: should the read fetch from the **previous stage** or is it allowed to fetch from the **current stage**? The problem definition itself dictates the update direction.

### Comparison with Unbounded Knapsack

In **unbounded knapsack**, each item type can be taken multiple times. When choosing an item of weight wi, we are allowed to add the value of a state that has **already used that very item** in the same stage. With positive weights, an **ascending** loop over c implements that reuse.

For **0/1 knapsack**, reading same-stage updates violates the at-most-once constraint. If you choose an ascending loop, you must use two separate arrays `previous[]` and `current[]` instead of reading and writing the same array.

## 9. Complete Java 17 Program: 2D Table, 1D Compression, and Testing

The program below is designed to be self-contained:
- `Item` stores an ID, weight, and value; the example enforces **positive integer weights** and **nonnegative values**.
- `solve2D` returns the **optimal value** and **a list of chosen IDs**, breaking ties by skipping.
- `solve1D` computes only the optimal value and scans capacity in **descending** order to preserve 0/1 semantics.
- `brute` is an oracle checking every subset on small inputs.
- `verifySmall` tests **15,080 cases** to detect discrepancies between 2D DP, 1D DP, and brute force.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class ZeroOneKnapsackDemo {
    record Item(String id, int weight, long value) {
        Item {
            if (id == null || id.isBlank() || weight <= 0 || value < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
        }
    }

    record Solution(long maxValue, List<String> chosenIds) {}

    static void checkInput(Item[] items, int capacity) {
        if (items == null || capacity < 0
                || capacity == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid input");
        }
        for (Item item : items) {
            if (item == null) {
                throw new IllegalArgumentException("Null item");
            }
        }
    }

    // O(nW) time, O(nW) memory; supports reconstruction.
    static Solution solve2D(Item[] items, int capacity) {
        checkInput(items, capacity);
        int n = items.length;
        long[][] dp = new long[n + 1][capacity + 1];

        for (int i = 1; i <= n; i++) {
            Item item = items[i - 1];
            int weight = item.weight();
            long value = item.value();

            for (int c = 0; c <= capacity; c++) {
                long best = dp[i - 1][c]; // skip item
                if (weight <= c) {
                    long take = Math.addExact(
                            dp[i - 1][c - weight], value);
                    best = Math.max(best, take);
                }
                dp[i][c] = best;
            }
        }

        List<String> reversed = new ArrayList<>();
        int remaining = capacity;
        for (int i = n; i >= 1; i--) {
            Item item = items[i - 1];

            // On optimal value ties, prefer skipping the item.
            if (dp[i][remaining] > dp[i - 1][remaining]) {
                reversed.add(item.id());
                remaining -= item.weight();
            }
        }
        Collections.reverse(reversed);
        return new Solution(dp[n][capacity], reversed);
    }

    // O(nW) time, O(W) memory; returns value only.
    static long solve1D(Item[] items, int capacity) {
        checkInput(items, capacity);
        long[] best = new long[capacity + 1];

        for (Item item : items) {
            for (int c = capacity; c >= item.weight(); c--) {
                long take = Math.addExact(
                        best[c - item.weight()], item.value());
                best[c] = Math.max(best[c], take);
            }
        }
        return best[capacity];
    }

    // Exhaustive oracle, used only for very small n.
    static long brute(Item[] items, int capacity) {
        int n = items.length;
        if (n > 20) {
            throw new IllegalArgumentException("Too many items");
        }
        long answer = 0;

        for (int mask = 0; mask < (1 << n); mask++) {
            long totalWeight = 0;
            long totalValue = 0;
            for (int i = 0; i < n; i++) {
                if ((mask & (1 << i)) != 0) {
                    totalWeight += items[i].weight();
                    totalValue += items[i].value();
                }
            }
            if (totalWeight <= capacity) {
                answer = Math.max(answer, totalValue);
            }
        }
        return answer;
    }

    static int verifySmall() {
        int checked = 0;

        // Each item has 12 configurations:
        // weight in {1,2,3}, value in {0,1,2,3}.
        for (int n = 0; n <= 3; n++) {
            int patterns = 1;
            for (int i = 0; i < n; i++) {
                patterns *= 12;
            }

            for (int code = 0; code < patterns; code++) {
                int remaining = code;
                Item[] items = new Item[n];

                for (int i = 0; i < n; i++) {
                    int choice = remaining % 12;
                    remaining /= 12;
                    items[i] = new Item(
                            "T" + i, 1 + choice / 4, choice % 4);
                }

                for (int capacity = 0; capacity <= 7; capacity++) {
                    long expected = brute(items, capacity);
                    long actual2D = solve2D(
                            items, capacity).maxValue();
                    long actual1D = solve1D(items, capacity);
                    if (actual2D != expected
                            || actual1D != expected) {
                        throw new AssertionError(
                                "items=" + Arrays.toString(items)
                                + " capacity=" + capacity
                                + " expected=" + expected
                                + " 2D=" + actual2D
                                + " 1D=" + actual1D);
                    }
                    checked++;
                }
            }
        }
        return checked;
    }

    public static void main(String[] args) {
        Item[] items = {
            new Item("A", 2, 3),
            new Item("B", 3, 4),
            new Item("C", 4, 5),
            new Item("D", 5, 8)
        };

        Solution c5 = solve2D(items, 5);
        Solution c7 = solve2D(items, 7);

        System.out.println("capacity5=" + c5.maxValue()
                + " picks=" + c5.chosenIds());
        System.out.println("capacity7=" + c7.maxValue()
                + " picks=" + c7.chosenIds());
        System.out.println("dp1D5=" + solve1D(items, 5));
        System.out.println("dp1D7=" + solve1D(items, 7));
        System.out.println("verified=" + verifySmall());
    }
}
~~~

Save as **ZeroOneKnapsackDemo.java**; with **JDK 17 or higher**, run:

~~~bash
javac ZeroOneKnapsackDemo.java
java ZeroOneKnapsackDemo
~~~

**Exact expected output:**

~~~text
capacity5=8 picks=[D]
capacity7=11 picks=[A, D]
dp1D5=8
dp1D7=11
verified=15080
~~~

### Why Does the Java Example Use `long` for Values?

The total value can exceed the 32-bit `int` range when there are many items, even if individual item values are small. `long[][]` and `long[]` arrays widen the representable range, and `Math.addExact` throws an error if the sum still overflows `long`, preventing silent overflow during transitions. This does not mean Java can hold arbitrarily large values: for extreme inputs, an appropriate numeric type or constraint must be used.

`capacity` and weights remain `int` because they serve as array indices along an integer resource axis. The program rejects `Integer.MAX_VALUE` to prevent `capacity+1` from overflowing `int`, yet even a W smaller than that limit can still be **too large to allocate an array**. You must check the problem's memory limits and the actual runtime environment.

### Why Does Verification Run Exactly 15,080 Cases?

Each item is generated from 3 weight choices and 4 value choices, giving **12 configurations**. For n from 0 to 3, the number of configuration sequences is:

\[
12^0+12^1+12^2+12^3=1+12+144+1728=1885.
\]

Each sequence is tested against capacities from 0 to 7, which is **8** values. The total number of comparisons is **1885 × 8 = 15,080**. For each case, `brute` evaluates every subset while both DP solvers return their values; any mismatch throws an `AssertionError`.

These cases cover the empty set, small item counts, zero values, overweight items, duplicate weights/values, and exact capacity boundaries. Exhaustive testing on a small domain is a strong QA tool, but **it does not replace an inductive proof** for all valid n and W.

### Are Reconstructed Items in the Correct Order?

`solve2D` iterates backward from the last item, records the IDs of items actually taken, and then calls `Collections.reverse`. Therefore `chosenIds` matches the input item order. For example, capacity7 is reconstructed as `[A,D]`, not `[D,A]`.

If items have **duplicate IDs**, the ID list may not distinguish individual items; the optimal value remains correct because the algorithm operates on **array indices**. If exact per-item auditing is required in a real system, use a unique identifier or return the original indices.

## 10. Time and Space Analysis: O(nW) Is Pseudo-Polynomial

With n items and integer capacity W:
- There are **(n+1)(W+1)** 2D DP cells. Each cell evaluates at most two options in O(1), yielding **O(nW)** time for sufficiently large n and W.
- The 2D table uses **O(nW)** space, plus at most O(n) chosen IDs in the output.
- The compressed 1D array has **W+1** cells, using **O(W)** auxiliary space and still **O(nW)** time.
- Brute force iterates over 2^n subsets and scans n items each time, so the demonstration implementation takes **O(n2^n)** time.

Although it looks like a polynomial in n and W, **O(nW) is called pseudo-polynomial**. The reason: if W is given in binary, the number of digits needed to represent W is only O(log W). When W is huge, iterating over all capacities 0..W can consume enormous time and memory relative to the bit-length of the input.

For example, n=100 with W=10^9 requires roughly one billion cells in a 1D array, infeasible under typical memory limits. When W is large but the **sum of values is small**, one can sometimes swap the DP axis: store the **minimum weight required to reach a given total value**. When n is small, **meet-in-the-middle** can be considered; when approximation is allowed, value scaling/rounding techniques exist. Each direction requires its own proof and trade-off analysis, not just renaming variables and reusing every formula verbatim.

### Operation Counting Details

If w[i]>W, item i cannot be taken at any capacity up to W. The 1D version skips the update loop for that item; the 2D version still copies the previous row's values. Skipping overweight items can improve constant factors, though it does not change the general O(nW) bound.

If only the optimal value is needed, 1D typically saves substantial RAM. If item reconstruction is needed, the 2D table is simpler to explain and more reliable; do not try to recover items solely from the final `best[c]` array without storing sufficient per-stage data.

## 11. Why Can't Greedy Be Used in General for 0/1 Knapsack?

An intuitive strategy is to **prioritize items with the highest value-to-weight ratio**. This rule is optimal for **fractional knapsack** with linear values where **taking a fraction of an item is allowed**, but in general it is **not optimal for 0/1** because items cannot be split.

Counterexample:

| Item | Weight | Value | Density |
| --- | ---: | ---: | ---: |
| P | 10 | 60 | 6 |
| Q | 20 | 100 | 5 |
| R | 30 | 120 | 4 |

With W=50, greedy by density picks P then Q, using 30 units of capacity for a total value of **160**. There is no room left to take R whole (weight 30). Yet picking **Q+R** uses exactly 50 capacity and yields **220**, which is better.

Because each item only has a 0/1 choice, you cannot "trade part of P for part of R" as in the optimality proof of fractional knapsack. Strategies prioritizing **largest value**, **smallest weight**, or **best density** all lack a general optimality guarantee for arbitrary 0/1 inputs.

Dynamic programming does not claim that every item subset must be examined explicitly. It uses **optimal substructure** to combine the take and skip choices and avoid re-solving the same state (i,c). That is why 0/1 knapsack is a canonical problem in resource-based DP.

## 12. Distinguishing 0/1, Unbounded, Bounded, and Fractional

| Variant | Each item/type can be taken | Typical method | Key watchouts |
| --- | --- | --- | --- |
| **0/1 knapsack** | Item i: 0 or 1 time | DP `dp[i][c]` with take/skip; 1D descending c | Must not reuse an item |
| **Unbounded knapsack** | Each type: unlimited times | DP may read same stage; 1D ascending c | Values/weights must keep the problem well-defined |
| **Bounded knapsack** | Each type has a limited quantity | Quantity DP; binary splitting of counts | Must encode each type's specific limit |
| **Fractional knapsack** | Take fraction from 0 to 1 | Greedy by value/weight density | Value scales linearly with taken fraction |

In the **bounded** problem, if a type has 5 copies, it is not automatically equivalent to a single 0/1 item of weight w and value v; one can create individual copies or represent the count via groups 1,2,2 and solve 0/1 on the groups, provided the grouping **preserves every allowed count**.

In the **unbounded** problem, if an item has weight 0 and positive value, the objective can be **unbounded above**, because infinitely many copies can be taken at zero capacity cost. In 0/1, an item of weight 0 and positive value can still only be taken once; the algorithm can be extended to handle it, though this program intentionally **requires weight>0** to keep the recurrence and loops easy to verify.

## 13. The "Exact Capacity" Variant and Unreachable States

The main problem's condition is `sum(weight) <= W`. However, some problems require `sum(weight) == W`, often called **exact-fill knapsack**. In that case, `dp[i][c]` can be defined as the maximum value achievable at **exactly** total weight c.

The difference lies in the initialization:

~~~text
dpExact[0][0] = 0
dpExact[0][c > 0] = -INF   // no way yet to reach exactly c
~~~

During transitions, you must check that the source state is not `-INF` before adding an item's value; otherwise you could produce spurious solutions or overflow. In our main problem, because **leaving capacity unused** is allowed, every `dp[i][c]` has at least the empty-set solution, so an all-zero base is valid.

Example with a single item of weight 3 and W=5:
- **At-most capacity:** the optimal value equals the value of item 3 since total weight 3 ≤ 5.
- **Exact fill:** there is no way to use the items to reach exact weight 5, so the state is unreachable.

Never reuse a recurrence/initialization merely because the problem name includes "knapsack" while ignoring the difference between `<=` and `==`.

## 14. Edge Cases to Check

| Input / Scenario | Correct Result or Policy |
| --- | --- |
| n=0, W≥0 | Choose empty set, value 0 |
| W=0, all weights>0 | Cannot take any item, value 0 |
| One item lighter than W | Can take it if it yields good value |
| One item with weight>W | Item cannot be taken |
| Two items with identical weight and value | Still two separate items; both can be taken if they fit |
| Item with value=0 | Usually unnecessary to take; example's tie-breaker prefers skipping |
| Item with weight=0 | Outside example contract; handle deliberately if allowed |
| Negative W or negative weight | Invalid under current definition |
| One item with very large value | Use `long` and check sum overflow |
| Multiple solutions with same optimal value | Return one solution per defined tie-breaking policy |
| Single item A(2,3), W=4 | Exact value 3, must not take A twice |
| W in the billions | DP over W may be infeasible in memory/time |

### Common Implementation Mistakes

**1. Confusing i with item index.** Row `dp[i]` represents the **first i items**, so the newest item has index `i−1`. Accessing `items[i]` when i=n goes out of bounds.

**2. Using the same row in the take branch.** Writing `dp[i][c-w]+v` instead of `dp[i-1][c-w]+v` can reuse the same item multiple times, solving a different variant.

**3. Compressing to 1D and scanning c ascending.** With item A(2,3) and W=4, the buggy algorithm returns 6 instead of 3. Scan descending to read values from the previous stage.

**4. Initializing with 0 for an exact-fill problem.** From an unreachable weight c, 0 can be misinterpreted as a valid solution. Use an unreachable marker and check it before adding.

**5. Forgetting the skip-item case.** If the current item is too heavy or unhelpful, the answer may remain `dp[i-1][c]`. Never unconditionally add the current item's value.

**6. Using greedy by ratio and claiming optimality.** The P,Q,R counterexample with W=50 refutes this claim for 0/1 knapsack.

**7. Using `int` for large total values.** Totals can overflow; use `long`, `Math.addExact`, or an appropriate arithmetic policy.

**8. Backtracking from the final 1D DP array as if previous rows remained.** Historical data has been overwritten; reconstruction requires saving per-stage decisions or states.

**9. Assuming `dp[c]` is always the value of a knapsack using weight exactly c.** In the at-most variant, `dp[c]` is optimal for capacity **at most c**; actual used weight may be smaller.

**10. Concluding O(nW) is polynomial in input bit-length.** This is pseudo-polynomial cost; overly large W still cannot be allocated.

**11. Losing original records/IDs.** If results require item names or positions, metadata must be kept when defining items; an array of optimal values alone cannot reconstruct records without proper tracking.

**12. Trying to count all optimal subsets from a single traceback path.** One path yields one solution; counting all optimal solutions is a separate problem and may require large integer types.

## 15. Self-Audit for Recurrence and Testing

A quality audit checklist for knapsack problems:
1. State precisely **what `dp[i][c]` means**, and whether the constraint is `<=c` or `==c`.
2. Prove every subset belongs to **one of the two branches** (take or skip item i−1).
3. Allow the take branch only when `wi<=c`.
4. Verify the take branch uses the **previous i−1 items**, never reusing i.
5. List base cases and the valid domain of c.
6. If compressing the array, check the **scan direction of c**; if scanning ascending for 0/1, immediately test with item A(2,3), W=4.
7. Run brute force on small n to cross-check optimal values, especially with duplicate items, value=0, capacity=0, overweight items, and tied solutions.
8. When reconstructing items, verify **total weight ≤W**, total value equals `dp[n][W]`, and no item index is repeated.
9. Check numeric types and memory when W is large; avoid generalizing from a single sample input.
10. Document the optimization objective, input domain, and tie-breaking policy.

### Independent Brute-Force Testing

For n≤20, we can enumerate every `mask` from 0 to `2^n−1`; bit i equal to 1 means taking item i. For each mask:
- Compute `sumWeight` and `sumValue`.
- Consider it only if `sumWeight<=W`.
- Update the maximum value among valid masks.

This oracle does not use the DP recurrence, making it effective at catching bugs in 2D DP or 1D update order. The Java program used this exact cross-check across 15,080 small test cases. Alongside testing, an inductive proof guarantees algorithmic correctness on all valid inputs under an appropriate arithmetic model.

## 16. Practice Exercises with Guided Answers

**Exercise 1 — hand calculation.** Items A(2,3), B(3,4), C(4,5), D(5,8), capacity 5. Compute `dp[4][5]` and list the chosen items.

*Answer:* `dp[4][5]=max(dp[3][5],dp[3][0]+8)=max(7,8)=8`; take D.

**Exercise 2 — larger capacity.** Same data, capacity 7. Which plan is optimal?

*Answer:* Take A+D with weight 2+5=7 and value 3+8=11. Subset B+C has value 9, which is inferior.

**Exercise 3 — identify the two branches.** Which states does `dp[i][c]` in 0/1 knapsack depend on? Why can't we use `dp[i][c-wi]` when taking the item?

*Answer:* Skipping uses `dp[i−1][c]`; taking (if wi≤c) uses `dp[i−1][c−wi]+vi`. Using the same row i would allow item i to be counted multiple times.

**Exercise 4 — faulty 1D compression counterexample.** One item has weight=2, value=3, and W=4. Why is returning 6 from an ascending c loop wrong?

*Answer:* It reads `best[2]=3` just updated by that very item to produce `best[4]=6`, taking the same item twice; 0/1 allows at most once, so the right answer is 3.

**Exercise 5 — complexity check.** With n=100 and W=10^6, how many cells do the 2D and 1D tables have?

*Answer:* The 2D table has `(100+1)(1,000,000+1)` cells, roughly 101 million; the 1D table has `1,000,001` cells. Both still take about O(nW) operations, though memory differs greatly.

**Exercise 6 — changing the target condition.** A problem requires total weight **exactly** equal to W, with only one item of weight 3 and W=5. Is initializing all states to 0 correct?

*Answer:* No. The unreachable exact-fill state 5 must carry an **unreachable** marker, not 0; only `dp[0][0]=0` is valid in the base row, while positive capacities are unreachable.

**Exercise 7 — greedy comparison.** Given W=50 and items P(10,60), Q(20,100), R(30,120). What value does greedy by value/weight return, and what is the 0/1 optimum?

*Answer:* Greedy takes P+Q for 160; Q+R yields 220 and is optimal for these three items.

**Exercise 8 — multiple optimal solutions.** Given A(2,3), B(2,3), W=2. What is the optimal value? How many distinct index subsets achieve the optimum?

*Answer:* The optimal value is 3. Two distinct subsets `{A}` and `{B}` are both optimal; the example's reconstruction picks one according to its tie-breaking policy. If the problem asks to **count** optimal solutions, a counting DP must also be solved.

**Exercise 9 — compress or keep the table.** When is 1D better than 2D, and when is keeping 2D more convenient?

*Guidance:* When only the value is needed and W is fairly large → 1D saves memory. When item reconstruction or per-stage inspection is needed → 2D is easier to prove and trace. Never use 1D to reconstruct arbitrarily without historical state.

## Takeaways

- **0/1 Knapsack:** each item can only be **taken or skipped**, at most once; the goal is maximizing total value with total weight **at most W**.
- **State:** `dp[i][c]` is the optimal value using the **first i items** and capacity at most c.
- **Transition:** skip item `dp[i−1][c]`, or take item `dp[i−1][c−wi]+vi` if it fits; take `max`.
- **Proof:** every solution belongs to either the take or skip branch, and both branches preserve feasibility; proof by induction on the item count.
- **Reconstruction:** compare values between rows i and i−1 to determine whether an item was taken; break ties according to a stated rule.
- **1D Compression:** scan c in **descending order**, so `best[c−wi]` still holds the value before processing the current item. Scanning ascending turns it into unbounded knapsack.
- **Complexity:** O(nW) time, O(nW) space when keeping the table or O(W) when compressed. This is **pseudo-polynomial** in W.
- **No general greedy:** 0/1 does not allow splitting items; always prove rather than applying fractional knapsack's density rule.
- **Always check the specification:** "at most" capacity differs from "exact fill", one copy per item differs from unlimited types, and item IDs differ from table column indices.
