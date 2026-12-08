# Unbounded Knapsack and Update Order

**Unbounded knapsack** (also called *complete knapsack*) is a **resource-based dynamic programming** problem: there are multiple **item types**, each with a **weight/cost** and a **value/profit**, and you may take **as many copies as you like** as long as the total weight does not exceed the capacity. Compared to 0/1 knapsack, where each item can be selected at most once, this seemingly small change alters both **the transition and the traversal direction of the DP array**.

In a one-dimensional "item-by-item" implementation, the core rule is:

- **Unbounded knapsack:** For each item type, scan capacity **ascending from weight to C**, allowing the current result to reuse **that same item type**.
- **0/1 knapsack:** For each item, scan capacity **descending from C to weight**, so that each item cannot be used multiple times in the same pass.
- If you swap the loop order to **capacity outer, item type inner**, the **max-value** problem can still be solved correctly because all transitions use smaller capacities; however, in **coin-change counting**, the loop order determines whether you are **counting combinations or permutations**.

This lesson carefully analyzes three commonly confused models: **at most capacity**, **exact fill**, and **counting ways to combine resources**. Each formulation has **different state semantics, invariants, and base cases**. At the end is a runnable Java 17+ program that reconstructs the quantity of each item type and tests duplicates, zero costs, negative profits, unreachable targets, and integer overflow.

## 1. Standard Problem Statement

Given m item types (indexed 0..m−1). Type i has:

- `weight[i] > 0`: a **positive integer** weight/cost.
- `value[i]`: profit, which may be negative, 0, or positive.
- **Unlimited copies** available of this type.

Capacity `C >= 0` is an integer. We want to find integer quantities `count[i] >= 0` such that:

```text
Maximize:     sum(count[i] * value[i])
Subject to:   sum(count[i] * weight[i]) <= C
              count[i] is a nonnegative integer
              each type may be taken multiple times
```

In the **at-most capacity** variant, **taking nothing** is allowed, so the optimal value is always **≥ 0** even if some items have negative profit. Negative-profit items can simply be ignored; they are never needed to maximize value when filling the entire capacity is not required.

**The weight > 0 assumption is critical:** If an item type has `weight=0` and `value>0`, we can take infinitely many copies at zero resource cost: the max-value problem **has no finite optimum**, and no finite DP array can return a valid number. If weight=0 and value≤0, that type cannot help optimize the at-most variant, but it can cause an **infinite reconstruction loop** if traceback takes the item without reducing capacity. Therefore, the demonstration code **rejects all weight≤0** instead of silently skipping them.

### Basic Example

Suppose there are two item types:

| Type | Weight | Value | Max Copies |
| --- | ---: | ---: | --- |
| A | 2 | 3 | Unlimited |
| B | 3 | 4 | Unlimited |

Capacity `C=7`.

An optimal plan takes **2 copies of A + 1 copy of B**:

```text
Total weight = 2 + 2 + 3 = 7
Total value  = 3 + 3 + 4 = 10
```

In **0/1** knapsack with the same two items A/B, each can be taken at most once, so the best choice is **A+B** with value **7**, even though capacity 7 still has room left. This is a difference in **copy-count constraints**, not in output formatting.

## 2. Distinguishing 0/1, Unbounded, and Bounded Knapsack

| Problem | Copies per item type | Usual 1D update direction when outer loop is over items |
| --- | --- | --- |
| **0/1 knapsack** | 0 or 1 time | **Descending capacity** |
| **Unbounded/complete knapsack** | Any nonnegative integer | **Ascending capacity** |
| **Bounded knapsack** | At most `limit[i]` copies | Requires explicit quantity handling, e.g., binary splitting or a suitable monotone queue |

For example, with item A of weight 2, profit 3, and capacity 6:

- If **unbounded**: take A three times, value 9.
- If **0/1**: take A once, value 3.
- If **bounded with limit[A]=2**: take A at most twice, value 6.

The word "**item type**" does not imply only one copy is available. The specification must clarify the copy limit. In particular, when multiple entries in the input have the same weight and value, you must determine whether they represent **two independent types with unlimited copies** or **two single 0/1 items**; do not guess from the data.

### Does a Transition "Reuse Itself"?

Deeper than loop direction:

- **0/1:** When processing item i, the new state after taking i must rely on a **state from the stage before i was considered**, otherwise i could be taken multiple times.
- **Unbounded:** When processing item i, the state after taking i may rely on a **state already updated within the same stage i**, because taking another copy of i is valid.

This distinction will appear directly in the `dp[capacity]` array.

## 3. One-Dimensional State: Maximum Profit for **At-Most** Capacity

Definition:

```text
A[c] = maximum total profit achievable
       when choosing arbitrarily many copies of item types
       with total weight <= c.

Our goal is to find A[C].
```

Because choosing **empty** is valid, `A[0]=0` and `A[c]>=0` for all c.

A valid recurrence for positive integer weights:

```text
A[0] = 0

A[c] = max(
    A[c-1],                                 // leave unit c unused
    value[i] + A[c-weight[i]]               // take one more copy of type i
       for all i with weight[i] <= c
)
for c=1,2,...,C
```

Here `A[c-1]` means **allowing unused capacity**, not "adding a weight-1 item". With integer item weights, any solution with total weight at most c either already fits within c−1, or (if it uses exactly c) can drop one copy of some type i to yield a valid solution within c−weight[i]. Conversely, every transition branch yields a valid solution within c.

**Computation order:** Since `weight[i]>0`, we have `c-weight[i]<c`. Scanning `c=1..C`, every needed `A[c-weight[i]]` has already been computed. Thus the recurrence has no future dependencies and fits in a single `long[C+1]` array.

### Step-by-Step Table for A=(2,3), B=(3,4)

| Capacity c | A[c] | One choice achieving A[c] |
| ---: | ---: | --- |
| 0 | 0 | Empty |
| 1 | 0 | No item fits |
| 2 | 3 | 1 A |
| 3 | 4 | 1 B |
| 4 | 6 | 2 A |
| 5 | 7 | 1 A + 1 B |
| 6 | 9 | 3 A |
| 7 | 10 | 2 A + 1 B |

For example `A[7]`:

```text
carry = A[6]           = 9
take A = 3 + A[7-2]    = 3 + 7 = 10
take B = 4 + A[7-3]    = 4 + 6 = 10

A[7] = max(9,10,10) = 10
```

Taking A or taking B here can lead to **two reconstruction orders** for the same multiset of 2 A's and 1 B. When only the **maximum value** is asked, tie-breaking does not affect correctness.

### Why Don't We Need a State for "How Many Times Item i Was Used"?

Because usage is **unlimited**, how many times a type was used in the past does not restrict future use of that type. All constraints relevant to subsequent choices are summarized by the **remaining/target capacity**. In 0/1 knapsack, we must know which items were already processed, so stage i or reverse scanning is essential to prevent taking an item again.

## 4. Item-by-Item Implementation: Why Capacity Must Scan **Ascending**

The most common way to solve complete knapsack:

```java
long[] dp = new long[capacity + 1];

for (Item item : items) {
    for (int c = item.weight(); c <= capacity; c++) {
        dp[c] = Math.max(
                dp[c],
                dp[c - item.weight()] + item.value());
    }
}
```

The snippet above assumes `capacity>=0`, `item.weight()>0`, and valid inputs have been checked; integer overflow during addition must also be considered. The complete Java program in Section 11 validates inputs and uses `Math.addExact`.

### Per-Type Invariant

After processing types `0..i`, `dp[c]` holds the best value with weight at most c when **using only types 0..i**, with arbitrarily many copies per type.

When processing type i of weight w>0:

- Types before i are already reflected in `dp`.
- We scan c **ascending** from w to C.
- When reaching c, `dp[c-w]` may **already have been improved by type i itself** during this pass, because c−w<c.
- Therefore `dp[c-w]+value[i]` can include 2, 3, ... copies of i.
- The `max` keeps the better option between adding no more i and adding one more copy of i.

By induction on item type i and capacity c, every nonnegative copy count of type i is considered implicitly without needing a third loop over copy counts. After the last pass, `dp[C]` is the answer.

### Trace with a Single Item Type

Suppose only A has weight 2, value 3, and capacity C=6:

```text
Initially:
c:     0  1  2  3  4  5  6
dp:    0  0  0  0  0  0  0

Updating with ASCENDING c:
c=2 -> dp[2] = max(0, dp[0]+3) = 3
c=3 -> dp[3] = max(0, dp[1]+3) = 3
c=4 -> dp[4] = max(0, dp[2]+3) = 6
                  ^ dp[2] already used 1 A
c=6 -> dp[6] = max(0, dp[4]+3) = 9
                  ^ dp[4] already used 2 A

Result dp[6]=9, corresponding to 3 copies of A.
```

**If we scan c descending** with only type A:

```text
c=6 -> reads old dp[4] = 0, gets 3
c=4 -> reads old dp[2] = 0, gets 3
c=2 -> reads old dp[0] = 0, gets 3

Result dp[6]=3: only 1 copy of A can be taken.
```

That gives the **0/1 knapsack** result, not unbounded knapsack. Hence the scan direction is not a micro-optimization; it determines **whether the model permits reusing the current item**.

## 5. Why Must 0/1 Knapsack Scan Capacity Descending?

In 0/1, each item can be picked 0 or 1 time. With 1D DP and items in the outer loop:

```java
for (Item item : items) {
    for (int c = capacity; c >= item.weight(); c--) {
        dp[c] = Math.max(
                dp[c],
                dp[c - item.weight()] + item.value());
    }
}
```

When c decreases, cell `dp[c-weight]` has an index **strictly smaller than c**, so it **has not yet been updated by the current item in this pass**. The take branch only adds the item to a solution **not containing that item**, ensuring at most one copy is used.

**Short counterexample:** Item A=(weight 2, value 3), C=6.

- **Ascending** scan: `dp[6]=9`, i.e., 3 copies of A → **wrong** for 0/1.
- **Descending** scan: `dp[6]=3`, i.e., 1 copy of A → correct.

**Assumptions and exceptions:** This explanation applies when updating *one `dp` array in place*, with items in the outer loop and `item.weight()>0`. If **two separate arrays for stages i−1 and i** are used, you can read the previous stage directly without relying on scan direction, at a different memory cost. Never memorize "every DP scans ascending/descending" without understanding **which stage the source cell belongs to**.

## 6. Swapping the Loops: Capacity Outer, Items Inner

For the unbounded **max-value** problem with positive weights, the recurrence `A[c]` from Section 3 can be written as:

```java
for (int c = 1; c <= capacity; c++) {
    dp[c] = dp[c - 1];     // Using all of c is optional
    for (Item item : items) {
        if (item.weight() <= c) {
            dp[c] = Math.max(
                    dp[c],
                    dp[c - item.weight()] + item.value());
        }
    }
}
```

Here **capacity c** is the outer loop; every `dp[c-w]` has already been finalized for **capacities smaller than c**, so the optimality recurrence for `A[c]` applies directly.

**The optimal value matches the item-outer version:** Because item-type usage is unlimited and the goal is **maximum total profit**, any valid multiset of items can be formed in some item-addition order, and the optimum depends only on the multiset rather than **selection order**.

However, **do not overgeneralize** this equivalence to all DP problems:

- When **counting coin-change ways**, loop order changes whether "one way" distinguishes selection order.
- When there are **ordering constraints** (e.g., never pick the same type twice in a row), selection order matters, so the state must track sufficient history.
- When items can be taken **at most once**, putting capacity outer and items inner on a single array can accidentally reuse an item.
- When weights can be 0, self-dependencies `dp[c]` on `dp[c]` break progression along c and must be handled outside this formula.

In Section 11's program, the **capacity-outer, items-inner** order is used both to compute the optimum and to **reliably reconstruct** copy counts per type.

## 7. Two Easily Confused Concepts: "At Most" vs. "Exact Fill"

### At-Most Capacity

The constraint is `totalWeight <= C`. The empty solution achieving 0 always exists. We may **leave capacity unused** if no suitable item fits or if adding more reduces total profit.

Example with items `(4,8)` and `(6,11)`, C=7:

```text
Pick one item of weight 6, profit 11; 1 unit unused.
No way to form exactly 7 using weights 4 and 6.

Optimal at-most-7 value = 11.
```

### Exact Fill

The constraint is `totalWeight == C`. We cannot assume every c has a solution. We must represent **unreachable states** explicitly rather than treating them as a normal value of 0.

One formulation:

```text
E[0] = 0
E[c] = unreachable, for all c > 0 initially

For c = 1..C:
  For each type i with weight[i] <= c and E[c-weight[i]] reachable:
     E[c] = max(E[c], E[c-weight[i]] + value[i])
```

Because every weight is >0, only smaller indices are read. A reachable state can even have a **negative** profit if every way to fill c exactly requires picking items with negative profit.

**Example:**

```text
Items A=(4,8), B=(6,11)

Exact fill C=7: impossible to solve 4*x+6*y=7 (x,y>=0).
Exact fill C=8: take 2 A's, profit 16.
At most    C=7: take 1 B, profit 11, 1 unused.
```

Using a separate `boolean reachable[c]` array alongside `long best[c]` clearly separates **unreachable** from **reachable with 0 or negative profit**. If a sentinel such as `Long.MIN_VALUE` is used instead, you must avoid adding to the sentinel to prevent overflow.

### "At Most" and "Exact Fill" Cannot Blindly Share Base Cases

- `A[c]` at most: defaults to 0 because all items can be skipped.
- `E[c]` exact fill: only `E[0]=0`; all c>0 default to **unreachable**.

Initializing `E[c]=0` for all c causes a program either to return 0 at an unfillable capacity, or to return the value of a partial fill for a problem requiring full utilization.

## 8. Counting Coin Change: Loop Order Changes the **Meaning of the Answer**

Suppose we have **distinct, positive denominations** `coins=[1,2,3]` and target `S=4`, with unlimited supply of each denomination.

This is a **counting** problem, not a max-value problem. Because the same amount can be formed in multiple ways, we must clarify whether **coin selection order is distinguished**.

### 8.1. Counting Combinations — Order Ignored

With denominations 1,2,3, the combinations forming 4 are:

```text
1 + 1 + 1 + 1
1 + 1 + 2
2 + 2
1 + 3

Total: 4 combinations.
```

Sequences `1+3` and `3+1` count as the **same combination** because they use the same multiset of denominations.

1D update recurrence:

```java
long[] ways = new long[target + 1];
ways[0] = 1;           // One way to make sum 0: pick nothing

for (int coin : coins) {
    for (int sum = coin; sum <= target; sum++) {
        ways[sum] += ways[sum - coin];
    }
}
```

**Item/coin outer, ascending sum inner**. Invariant after processing denomination i: `ways[s]` is the number of combinations summing to s **using only denominations 0..i**, with unlimited copies of each. Each combination is counted **exactly once** according to its denomination counts, regardless of listing order.

Merely changing the inner loop to **descending** implicitly restricts each denomination to **at most one copy**, turning the problem into **0/1 combination counting**.

### 8.2. Counting Ordered Sequences — Order Distinguished

When `1+3` and `3+1` count as **two distinct ways**, we are counting **ordered sequences** summing to S.

Recurrence:

```text
P[0] = 1
P[s] = sum(P[s-coin]) over all coin <= s
       (s = 1..S)
```

Choose the **last coin** in the sequence as some denomination `coin`. Append it to a sequence summing to s−coin; distinct sequences are partitioned by their last coin so there is no double-counting.

Corresponding code:

```java
long[] ways = new long[target + 1];
ways[0] = 1;

for (int sum = 1; sum <= target; sum++) {
    for (int coin : coins) {
        if (coin <= sum) {
            ways[sum] += ways[sum - coin];
        }
    }
}
```

**Sum outer, coin inner**. With coins [1,2,3], S=4:

```text
P[0] = 1
P[1] = P[0] = 1
P[2] = P[1] + P[0] = 2
P[3] = P[2] + P[1] + P[0] = 4
P[4] = P[3] + P[2] + P[1] = 7

Result: 7 ordered sequences, different from 4 combinations.
```

**Input note:** Denominations must be **distinct** if each denomination represents a choice identified by its value. Passing `[1,1,2]` without deduplication treats the two 1s as "two different types" even if the problem treats them as the same denomination, inflating the count. The demo code rejects duplicates to keep semantics unambiguous.

**The sum=0 case:** There is always **1** way—**choosing no coins**—whether counting combinations or sequences. If a problem requires picking at least one coin, the convention differs and the definition must be adjusted.

### 8.3. Loop Order Quick-Reference Table

| Two-Loop Structure | Typical meaning when DP & base cases match |
| --- | --- |
| Item outer, **ascending** c | Unbounded knapsack; allows multiple copies of current item |
| Item outer, **descending** c | 0/1 knapsack; at most one copy of current item |
| Coin outer, **ascending** sum, add counts | Count **combinations** by denomination |
| Sum outer, coin inner, add counts | Count **ordered sequences / permutations** by denomination |
| c outer, item inner, take max | Unbounded max-value with positive weights, reconstructible via per-c choices |

These are **patterns for specific recurrences**, not a universal rule table for every DP problem. You must verify **what the state means**, which stage `dp[c]` represents, and what `+` or `max` is combining.

## 9. Correctness Proof for Unbounded Knapsack

### 9.1. Completeness and Validity of Choices

Any feasible solution for the at-most capacity problem is either **empty** or contains some item type i. Removing one copy of i yields a valid solution of weight at most `c-weight[i]`. Thus the original solution's total profit cannot exceed `value[i]+A[c-weight[i]]`. If a solution does not use all of capacity c (with integer weights), it is already covered by `A[c-1]`.

Conversely, each branch of the recurrence:

- `A[c-1]` corresponds to an item multiset of weight ≤c−1≤c.
- `value[i]+A[c-weight[i]]` corresponds to a multiset using c−w units or less, plus one copy of i of weight w, totaling ≤c.

Every branch produces a valid solution, and every optimal solution is covered by at least one branch. Taking `max` is correct.

### 9.2. Induction on Capacity

**Base case c=0:** Because all item weights are positive, no item fits in capacity 0; the empty choice yields value 0, so A[0]=0.

**Inductive step:** Assume `A[t]` is correct for all t<c. Every branch at capacity c uses only `A[c-1]` or `A[c-weight[i]]`, all of which have indices strictly less than c. By the inductive hypothesis, they provide optimal continuations. As argued in 9.1, the recurrence covers all possible forms of an optimal solution and produces no invalid ones. Hence A[c] is correct.

Correctness for **unlimited copies** follows from the fact that `A[c-weight[i]]` may already include arbitrarily many copies of i; adding one more i violates no quantity limit.

### 9.3. Why Does the Loop Terminate?

With weights w>0, each item taken during traceback reduces the remaining capacity from c to c−w<c. When no new item is selected, c decreases by 1. This is a **strictly decreasing** nonnegative integer reaching 0.

If weight-0 items were allowed while still recording a "pick this item" choice, c would not decrease after picking it and reconstruction could loop forever. That is why `weight>0` is both mathematically meaningful and an algorithmic progress condition.

### 9.4. Invariant of In-Place Item-by-Item Updates

Suppose before considering type i, `dp[c]` is optimal over previously processed types. As c increases:

- Lower indices have already been updated during the same pass i.
- `dp[c-w_i]` includes plans using any number of copies of i.
- Adding one copy of i generates all plans containing at least one copy of i.
- The old `dp[c]` retains all plans using no additional copies of i.

Therefore after pass i, every `dp[c]` is optimal for the processed types, and the final result is correct. The **ascending** order intentionally enables valid "reuse of item i", rather than being an overwrite bug.

## 10. Complexity Analysis and Applicability

Let m be the number of item types and C be the nonnegative integer capacity.

| Technique | Time | Primary Space |
| --- | --- | --- |
| Unbounded max-value, 1D item-first | **O(mC)** | **O(C)** |
| Unbounded max-value, capacity-first + traceback | **O(mC)** | O(C+m) for DP, choice, and count arrays |
| 0/1 max-value, 1D item-first descending | **O(mC)** | **O(C)** |
| Exact fill using reachable[] and best[] | **O(mC)** | **O(C)** |
| Coin combinations, coin-first | **O(mS)** | **O(S)** |
| Ordered coin sequences, amount-first | **O(mS)** | **O(S)** |

These bounds assume O(1) array indexing, integer addition, and comparison. Total time also includes O(m) input validation and O(C/S) array initialization.

### This Is a Pseudo-Polynomial Algorithm

The O(mC) complexity depends on the **numeric value** C, not just the binary encoding length of C. For example, C=10⁹ requires one billion cells even though representing C takes only about 30 bits. Thus this is **pseudo-polynomial time**, not polynomial in the bit-length of the input in general.

If C is huge, consider scaling units down, using sparse state structures if few states are reachable, reformulating constraints, or applying another suitable optimization technique. Do not allocate an array of size `C+1` simply because m is small.

### O(C) Space Does Not Imply O(1) Total Space

The `dp` and `choice` arrays have length C+1, so O(C). The per-item quantity array has length m, so O(m). If a **list of individual item copies** were returned instead of a frequency array, the output size could be O(C/minWeight). The sample code returns counts per type to remain compact and avoid repeating an item millions of times in the output.

### Overflow and Value Ranges

- The maximum copy count of an item with weight≥1 never exceeds C, yet total value can exceed `int`; use `long` for profits.
- Coin-change **counts** can grow huge, even exceeding `long`; use `BigInteger` or modulo arithmetic as specified.
- The Java example uses `Math.addExact(long,long)` to **fail loudly on `long` overflow** instead of silently producing wrong numbers. It does not make overly large results fit into `long`; choose a wider representation if needed.
- `Integer.MAX_VALUE` is not a safe array size; `capacity+1` overflows `int` right at the boundary. The code rejects it, though smaller capacities can still trigger `OutOfMemoryError` on a JVM.

## 11. Complete Java 17+ Program

The program demonstrates five distinct computations:

1. `bestAtMost`: unbounded max profit, **capacity outer**, storing choices to **reconstruct per-type counts**.
2. `bestUnboundedItemFirst`: same objective, **item outer, ascending capacity**; used to cross-check the optimal value.
3. `bestZeroOne`: 0/1 knapsack, **item outer, descending capacity**.
4. `bestExactFill`: max profit with **weight strictly equal to C**, returning `OptionalLong.empty()` if unreachable.
5. `countCombinations` and `countOrderedSequences`: distinguishing **combinations** from **ordered coin sequences**.

All items have positive integer weights. The code never mutates input arrays. During reconstruction in `bestAtMost`, if at capacity c no item improves upon c−1, `choice[c]` remains −1 and c decrements by one. If choosing item i strictly improved the value, c decreases by weight[i] and i's count increments; because cells below c are finalized and never modified later in capacity-first order, traceback recovers a valid DP solution. Ties keep the existing choice (without overwriting `choice`), making stdout reproducible.

Save as **`UnboundedKnapsackUpdateOrder.java`**:

```java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Objects;
import java.util.OptionalLong;
import java.util.Set;

public class UnboundedKnapsackUpdateOrder {
    record Item(int weight, long value) {
        Item {
            if (weight <= 0) {
                throw new IllegalArgumentException(
                        "weight must be positive");
            }
        }
    }

    record Solution(long maximumValue,
                    int usedWeight,
                    int[] quantities) {}

    private static void checkItems(Item[] items, int capacity) {
        Objects.requireNonNull(items, "items must not be null");
        if (capacity < 0) {
            throw new IllegalArgumentException(
                    "capacity must be nonnegative");
        }
        if (capacity == Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "capacity too large for dense DP");
        }
        for (Item item : items) {
            Objects.requireNonNull(item, "item must not be null");
        }
    }

    // Unbounded, total weight <= capacity.
    // Capacity outer: safe traceback via choice[c].
    static Solution bestAtMost(Item[] items, int capacity) {
        checkItems(items, capacity);
        long[] dp = new long[capacity + 1];
        int[] choice = new int[capacity + 1];
        Arrays.fill(choice, -1);

        for (int c = 1; c <= capacity; c++) {
            dp[c] = dp[c - 1]; // Allow leaving capacity unused
            for (int i = 0; i < items.length; i++) {
                Item item = items[i];
                if (item.weight() <= c) {
                    long candidate = Math.addExact(
                            dp[c - item.weight()], item.value());
                    if (candidate > dp[c]) {
                        dp[c] = candidate;
                        choice[c] = i;
                    }
                }
            }
        }

        int[] quantities = new int[items.length];
        int usedWeight = 0;
        int c = capacity;

        while (c > 0) {
            int i = choice[c];
            if (i < 0) {
                c--; // No need to fill this unit of c
            } else {
                quantities[i]++;
                usedWeight += items[i].weight();
                c -= items[i].weight();
            }
        }
        return new Solution(dp[capacity], usedWeight, quantities);
    }

    // Unbounded: item outer, ASCENDING capacity.
    static long bestUnboundedItemFirst(Item[] items, int capacity) {
        checkItems(items, capacity);
        long[] dp = new long[capacity + 1];
        for (Item item : items) {
            for (int c = item.weight(); c <= capacity; c++) {
                long candidate = Math.addExact(
                        dp[c - item.weight()], item.value());
                if (candidate > dp[c]) {
                    dp[c] = candidate;
                }
            }
        }
        return dp[capacity];
    }

    // 0/1: item outer, DESCENDING capacity.
    static long bestZeroOne(Item[] items, int capacity) {
        checkItems(items, capacity);
        long[] dp = new long[capacity + 1];
        for (Item item : items) {
            for (int c = capacity; c >= item.weight(); c--) {
                long candidate = Math.addExact(
                        dp[c - item.weight()], item.value());
                if (candidate > dp[c]) {
                    dp[c] = candidate;
                }
            }
        }
        return dp[capacity];
    }

    // Unbounded: total weight MUST equal capacity.
    static OptionalLong bestExactFill(Item[] items, int capacity) {
        checkItems(items, capacity);
        long[] best = new long[capacity + 1];
        boolean[] reachable = new boolean[capacity + 1];
        reachable[0] = true;

        for (int c = 1; c <= capacity; c++) {
            for (Item item : items) {
                int w = item.weight();
                if (w <= c && reachable[c - w]) {
                    long candidate = Math.addExact(
                            best[c - w], item.value());
                    if (!reachable[c] || candidate > best[c]) {
                        reachable[c] = true;
                        best[c] = candidate;
                    }
                }
            }
        }
        return reachable[capacity]
                ? OptionalLong.of(best[capacity])
                : OptionalLong.empty();
    }

    private static void checkCoins(int[] coins, int target) {
        Objects.requireNonNull(coins, "coins must not be null");
        if (target < 0) {
            throw new IllegalArgumentException(
                    "target must be nonnegative");
        }
        if (target == Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "target too large for dense DP");
        }

        Set<Integer> seen = new HashSet<>();
        for (int coin : coins) {
            if (coin <= 0) {
                throw new IllegalArgumentException(
                        "coin must be positive");
            }
            if (!seen.add(coin)) {
                throw new IllegalArgumentException(
                        "duplicate denomination: " + coin);
            }
        }
    }

    // Count COMBINATIONS: coin order ignored.
    static long countCombinations(int[] coins, int target) {
        checkCoins(coins, target);
        long[] ways = new long[target + 1];
        ways[0] = 1;

        for (int coin : coins) {
            for (int sum = coin; sum <= target; sum++) {
                ways[sum] = Math.addExact(
                        ways[sum], ways[sum - coin]);
            }
        }
        return ways[target];
    }

    // Count ORDERED SEQUENCES: 1+3 differs from 3+1.
    static long countOrderedSequences(int[] coins, int target) {
        checkCoins(coins, target);
        long[] ways = new long[target + 1];
        ways[0] = 1;

        for (int sum = 1; sum <= target; sum++) {
            for (int coin : coins) {
                if (coin <= sum) {
                    ways[sum] = Math.addExact(
                            ways[sum], ways[sum - coin]);
                }
            }
        }
        return ways[target];
    }

    private static String exactString(OptionalLong result) {
        return result.isPresent()
                ? Long.toString(result.getAsLong())
                : "impossible";
    }

    private static void show(
            String label, Item[] items, int capacity) {
        Solution answer = bestAtMost(items, capacity);
        System.out.println(label
                + ": value=" + answer.maximumValue()
                + ", used=" + answer.usedWeight()
                + ", counts=" + Arrays.toString(answer.quantities()));
    }

    public static void main(String[] args) {
        Item[] main = {new Item(2, 3), new Item(3, 4)};
        Item[] alternate = {new Item(4, 8), new Item(6, 11)};
        Item[] negative = {new Item(2, -2), new Item(3, -1)};

        show("Main C7", main, 7);
        show("Main C6", main, 6);
        show("Small C1", main, 1);
        System.out.println("Item-first C7: "
                + bestUnboundedItemFirst(main, 7));
        System.out.println("Zero-one C7: "
                + bestZeroOne(main, 7));

        show("At-most C7", alternate, 7);
        System.out.println("Exact C7: "
                + exactString(bestExactFill(alternate, 7)));
        System.out.println("Exact C8: "
                + exactString(bestExactFill(alternate, 8)));

        show("Negative at-most C5", negative, 5);
        System.out.println("Negative exact C5: "
                + exactString(bestExactFill(negative, 5)));

        int[] coins = {1, 2, 3};
        System.out.println("Combinations sum4: "
                + countCombinations(coins, 4));
        System.out.println("Ordered sum4: "
                + countOrderedSequences(coins, 4));
        System.out.println("Combinations sum0: "
                + countCombinations(coins, 0));
        System.out.println("Impossible sum5: "
                + countCombinations(new int[]{2, 4}, 5));

        show("No items C0", new Item[0], 0);

        try {
            new Item(0, 5);
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid item: " + ex.getMessage());
        }

        try {
            countCombinations(new int[]{1, 1, 2}, 3);
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid coins: " + ex.getMessage());
        }
    }
}
```

Compile and run with JDK 17+:

```bash
javac UnboundedKnapsackUpdateOrder.java
java UnboundedKnapsackUpdateOrder
```

**Exact stdout:**

```text
Main C7: value=10, used=7, counts=[2, 1]
Main C6: value=9, used=6, counts=[3, 0]
Small C1: value=0, used=0, counts=[0, 0]
Item-first C7: 10
Zero-one C7: 7
At-most C7: value=11, used=6, counts=[0, 1]
Exact C7: impossible
Exact C8: 16
Negative at-most C5: value=0, used=0, counts=[0, 0]
Negative exact C5: -3
Combinations sum4: 4
Ordered sum4: 7
Combinations sum0: 1
Impossible sum5: 0
No items C0: value=0, used=0, counts=[]
Invalid item: weight must be positive
Invalid coins: duplicate denomination: 1
```

### Explaining the Tests

- **Main C7:** Two A's and one B cost exactly 7, yielding profit 10. Both capacity-first and ascending item-first return 10.
- **Main C6:** Three A's have weight 6, profit 9; two B's yield only 8, so three A's win.
- **Small C1:** No item weighs ≤1; the at-most variant may pick empty.
- **Zero-one C7:** Only one A and one B are available, total value 7, illustrating the contrast with unbounded.
- **At-most C7:** Pick the weight-6 item of profit 11, leaving 1 unused; no exact-fill solution for 7 exists from weights 4 and 6.
- **Exact C8:** Two items of weight 4, value 8 each make exact weight 8 and profit 16.
- **Negative at-most:** Items with negative profit reduce total profit, so empty achieves 0. **Negative exact:** Reaching exact weight 5 requires one item of weight 2 and one of weight 3, total profit **−3**; never use 0 as a sentinel for unreachable.
- **Combinations/Ordered:** Same denominations [1,2,3] and sum 4 yield 4 combinations versus 7 ordered sequences; these are **two different counting problems**, not two algorithms for the same answer.
- **Combinations sum0:** One empty selection sums to 0; **Impossible sum5:** Denominations 2 and 4 cannot form odd sum 5.
- **No items C0:** Empty selection is valid for at-most with capacity 0.
- **Invalid item/coins:** The code actively rejects weight 0 and duplicate denominations, avoiding infinite optima or ambiguous counting semantics.

### Why Doesn't Capacity-First Traceback Break Due to Later Updates?

In `bestAtMost`, we compute `dp[c]` in order `c=1..C`. Once we move past capacity c, **no subsequent update ever alters `dp[c]` or `choice[c]`**, because later iterations only write to larger indices. If the decision at c is picking item i, `dp[c]` came from `dp[c-weight[i]]+value[i]`, where `c-weight[i]<c` was already finalized. Thus the chain `choice[c] -> choice[c-weight[i]]` corresponds to an actual solution achieving the DP value. If "carry" from `dp[c-1]` was chosen, decrement c by 1 and continue. Both transitions strictly decrease capacity, guaranteeing termination.

In the **item-first** form, the optimal value is still correct; however, a simple `choice[c]` array is not always sufficient for traceback if predecessor cells can be updated across **different item-type stages**. When reconstruction is needed with item-first, you must design consistent stage/parent metadata, or use capacity-first as shown in the example. Never bolt naive traceback onto a multi-stage DP array without proving each decision's provenance.

## 12. Edge Cases to Check

| Case | Requirement to Ensure |
| --- | --- |
| `C=0` | Both at-most and exact fill have empty solution with value 0 (when weights>0) |
| Empty item list, C>0 | At-most achieves 0; exact fill is unreachable |
| Item heavier than C | Must not access negative `c−w`; skip item at capacities where it doesn't fit |
| All profits negative | At-most picks empty (0); exact fill may still be forced to pick and yield a negative result |
| Item weight=0, value>0 | With unlimited copies, maximum is **unbounded above** |
| Item weight=0, value≤0 | Can be skipped in at-most; sample code **rejects** to guarantee progress |
| Item weight<0 | Invalid in a nonnegative resource consumption model |
| Item weight=1 | Can repeat up to C copies; verify time/memory cost |
| Two types with identical weight/value | Still two independent types if defined by input; does not change max value |
| Duplicate denominations in **counting** | Must distinguish types by ID or deduplicate; sample rejects to avoid overcounting |
| Huge total number of ways | Use `BigInteger` or modulo; `long` has limits |
| Exact fill unreachable | Return unreachable status (e.g., `OptionalLong.empty`), **do not arbitrarily return 0** |
| Extremely large C | DP is O(mC), space O(C); may be infeasible |
| Huge total value | `Math.addExact` detects `long` overflow |
| Wanting fewest items among tied optima | Needs secondary tie-break/DP, cannot be inferred from `max(value)` |

### Counts and Order Are Not Equivalent

The output `quantities=[2,1]` states we take two A's and one B. It **does not record** the order in which items were placed into the knapsack, because total value depends only on the **multiset**. If a problem states "item A may only be taken before B" or "two copies of A cannot be taken consecutively", the state must include sequence constraints. That is no longer standard unbounded knapsack.

## 13. Resource Variants and How to Choose States

### 13.1. Multiple Resource Dimensions

If each item consumes both weight and time, the state can be `dp[weight][time]`, or higher-dimensional. Ensure every transition reduces at least one resource to avoid cyclic dependencies, and estimate state count as the **product of bounds**. Using this lesson's 1D technique for a two-resource constraint loses feasibility information.

### 13.2. Bounded Item Quantities

If each type may be taken at most `k_i` times, the ascending unbounded update allows taking **more than `k_i` times**, which is wrong. Appropriate strategies include DP with a state variable tracking quantity used, binary splitting counts into groups of 1,2,4,... for 0/1 knapsack, or monotone-queue optimization across residue classes when appropriate.

**Binary splitting note:** Create bundled items with total weight/value multiplied by the copy count, then process each bundle as **0/1 with descending capacity**. Never process the bundles in ascending order, as that breaks the quantity bound.

### 13.3. Minimizing Item Count to Reach an Exact Sum

In the minimum-coin-change problem, the state is typically `minCoins[s]`:

```text
minCoins[0] = 0
minCoins[s] = min(1 + minCoins[s-coin])
              over coin<=s whose prior state is reachable
```

Unreachable amounts must remain marked **unreachable**. This is a **min** problem, distinct from `max(value)` or **counting ways**. Update order may use ascending sum with coin inner, provided each denomination has unlimited supply and transitions depend only on smaller sums.

### 13.4. Ordered Coin Change When Identical-Value Coins Differ?

If the same denomination carries **distinct labels/types** and the problem distinguishes labels, `[1a,1b]` may count as two different choices from `[1b,1a]` or `[1a,1a]` even though both have value 1. One must clarify whether "one way" means a sequence of labels, a combination of labels, or a multiset of denominations. The right counter depends on the **definition of counted objects**, not just two-loop syntax.

### 13.5. Non-Additive Profits

If taking two copies of the same type reduces the second copy's profit (*diminishing returns*), `value[i] + dp[c-weight[i]]` no longer models the problem. You may need to include copy counts per type or a history-dependent profit function. Standard unbounded knapsack assumes **each copy contributes the same `value[i]`** and total profit is linear.

## 14. Common Pitfalls

1. **Scanning capacity descending when unbounded is needed.** That solves 0/1 because an item cannot be reused in the same pass.
2. **Scanning ascending when 0/1 is needed.** An item can be taken multiple times in one pass; e.g., A=(2,3), C=6 yields 9 instead of 3.
3. **Not specifying whether `dp[c]` is at-most or exact fill.** Initializations and objectives differ.
4. **Initializing exact fill to 0 for all c.** Turns unreachable capacities into bogus valid solutions.
5. **Allowing weight=0 with positive value.** The max value is unbounded, and traceback may not reduce capacity.
6. **Accessing `dp[c-weight]` when c<weight.** Only update when the item fits in the capacity.
7. **Using the same loop order for all counting problems.** Coin outer counts combinations; sum outer counts ordered sequences, under proper assumptions.
8. **Forgetting `ways[0]=1`.** If left at 0, all way-counting additions from the base state produce 0.
9. **Accidentally counting duplicate coin `1` entries in input as two distinct denominations.** Deduplicate or model distinct labels explicitly.
10. **Assuming distinct sequences are distinct combinations.** `1+3` and `3+1` are the same combination.
11. **Using `int` for large way counts.** Overflows very quickly; even `long` is insufficient for large n/target.
12. **Mishandling negative profits.** With at-most, skipping gives 0; with exact fill, the optimal value can be negative, so never use 0 as a reachable default.
13. **Mixing item-prefix states with capacity-only traceback.** Using item-first choices for capacity traceback without stage metadata creates inconsistent histories.
14. **Forgetting unreachable states during exact-fill traceback.** The demo code returns an optional value instead of emitting a choice sequence for unreachable cases.
15. **Using 0/1 descending updates with other graph/counting rules without proof.** You must know which stage each source DP cell belongs to.
16. **Assuming "`max` and `sum` behave identically under loop reordering."** Maximizing over multisets ignores order, whereas counting ways can strongly depend on order.
17. **Not validating negative capacity.** Nonnegative C is part of the definition; allocating `C+1` with negative C is nonsensical.
18. **Ignoring pseudo-polynomial complexity.** O(mC) can explode when C is encoded concisely yet numerically huge.
19. **Ignoring a requirement to pick at least one item.** If non-empty is required, the at-most base case 0 and empty choice become invalid; adjust the DP accordingly.
20. **Forgetting multiple copies come from the same type.** Do not mistake m input types as a limit of m total items in unbounded knapsack.
21. **Overwriting memory/state before understanding dependencies.** Scan direction protects stage invariants, not merely syntax habits.
22. **Wrong numeric type when summing profits.** Total values can exceed `int`; use `long` and guard against overflow.
23. **Equating the optimal value with a unique optimal plan.** Multiple count vectors can achieve the same value; tie-breaking decides which one is returned.
24. **Confusing "no way to make change" with "0 ways to make 0".** Sum 0 has one empty way, whereas an unreachable sum has 0 ways.
25. **Trying to speed up with greedy without proof.** Picking highest value/weight ratio is not always optimal for integer unbounded knapsack due to leftover capacity and discreteness; DP solves the exact integer problem in C.

## 15. Exercises with Answers

**Exercise 1.** Only item A=(w=2,v=3), capacity 6. How do unbounded knapsack and 0/1 knapsack optima differ?

**Answer:** Unbounded: take 3 A's, total weight 6, value 9. 0/1: take at most 1 A, value 3. In 1D item-first DP, scan c ascending for unbounded and descending for 0/1.

**Exercise 2.** Items A=(2,3), B=(3,4), C=7. Compute A[0..7] for the at-most problem.

**Answer:** `[0,0,3,4,6,7,9,10]`. Capacity 7 achieves 10 via two A's and one B.

**Exercise 3.** Why can item-first unbounded DP with ascending c take multiple copies of A in one pass?

**Answer:** At c=4, `dp[2]` already holds one A from step c=2 of A's pass; adding A creates two copies. At c=6, reading `dp[4]` produces three A's.

**Exercise 4.** With items (4,8), (6,11) and capacity 7, what are the at-most and exact-fill results?

**Answer:** At-most gives 11 by taking the weight-6 item with 1 unused. Exact fill is **unreachable** because any sum of 4s and 6s is even and cannot equal 7.

**Exercise 5.** If forced to form exactly 5 using items (2,−2) and (3,−1), what is the optimal value? What if at most 5 is allowed?

**Answer:** Exact fill must take one of each, total profit −3. At-most can pick empty and achieve 0, beating any negative-profit combination.

**Exercise 6.** With denominations [1,2,3] and sum 4, how many **combinations** and how many **ordered sequences** exist?

**Answer:** **4** combinations: 1+1+1+1, 1+1+2, 2+2, 1+3. **7** ordered sequences, since orderings like 1+3 and 3+1 are counted separately.

**Exercise 7.** Why must `ways[0]` equal 1 in way-counting problems?

**Answer:** Because there is one unique way to form sum 0: **pick no coins**. It serves as the seed state to build positive sums; setting it to 0 would prevent any counts from accumulating.

**Exercise 8.** What happens if ascending sum is replaced with descending sum inside `for coin : coins` for combination counting?

**Answer:** The source `ways[sum-coin]` has not yet been updated by the current coin, so each coin can be used at most once in the pass. That counts **0/1** combinations instead of unbounded coin combinations.

**Exercise 9.** An item type has weight=0, value=5 with unlimited copies. Is the at-most optimal value finite?

**Answer:** No. One can take k copies at zero capacity cost to obtain 5k, growing unboundedly with k. Any finite returned number is wrong unless the problem constraints change.

**Exercise 10.** How many cells does the 1D DP table need when C=1000? What is the complexity for m types?

**Answer:** The array needs C+1=1001 cells (plus a `choice` array if reconstructing); time is O(mC), space is O(C) for values or O(C+m) when returning per-type counts. For large C, this is pseudo-polynomial.

**Exercise 11.** Why is `Math.addExact` sensible in the Java example, and does it guarantee the right result if values exceed `long`?

**Answer:** `Math.addExact` detects overflow and throws `ArithmeticException` instead of silently returning a corrupted number. It **does not** represent results exceeding `long`; computing exact results in that regime requires `BigInteger` or an appropriate numeric type.

**Exercise 12.** When only the optimal value of unbounded at-most knapsack is required, must we keep a `choice` array for traceback?

**Answer:** No. A single O(C) `dp` array suffices. Keep `choice`/`parent` only when an explicit solution is requested, and ensure decisions correspond accurately to staged DP data.

**Exercise 13.** If a problem counts ways to reach a sum with `coins=[1,1,2]` and treats both 1s as the **same type**, can you pass the raw array into the coin-first loop?

**Answer:** No. Two occurrences of denomination 1 cause the algorithm to count as if there were two distinct types of 1, overcounting combinations. Deduplicate denominations first, or model item identities explicitly if coins are distinguishable.

**Exercise 14.** A problem requires taking **exactly one copy of each item**, neither fewer nor more. Can unbounded knapsack be used?

**Answer:** No. Copy counts are fixed (each type exactly once), leaving no unlimited choice; you must check constraints/sums directly or build a model matching the actual requirement. Ascending updates would produce plans repeating items illegally.

## Takeaways

**Unbounded knapsack** allows repeating each item type arbitrarily many times, with **positive integer** weights and total weight at most C (or equal to C if specified). In item-by-item 1D DP, **scanning capacity ascending** enables reusing the current item; **scanning descending** belongs to **0/1**. When capacity is the outer loop, smaller-capacity states `dp[c-w]` are already finalized and support stable reconstruction. Always distinguish **at-most** (empty allowed, base value 0) from **exact fill** (positive capacities may be unreachable). In **coin counting**, coin-outer/sum-ascending counts **combinations**, whereas sum-outer/coin-inner counts **ordered sequences**; both use `ways[0]=1`. Understanding **state semantics, dependencies, and update order** always matters more than memorizing loop syntax.
