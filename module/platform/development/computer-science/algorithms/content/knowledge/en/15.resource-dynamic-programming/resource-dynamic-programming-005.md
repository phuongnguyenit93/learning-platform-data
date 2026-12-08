# Counting Combinations vs. Ordered Coin Sequences

In the **coin change** problem, the exact same set of denominations and target sum can give rise to **two completely different counting problems**:

1. **Counting combinations:** Only **how many coins of each denomination are taken** matters, regardless of selection order. `1+2` and `2+1` count as **one** combination.
2. **Counting ordered sequences:** Every **sequence of denomination choices** is a distinct way. `1+2` and `2+1` count as **two** ways.

Both typically use dynamic programming (DP), yet the **state definition, case partitioning, and loop order** must match the counting semantics. Swapping two `for` loops—a seemingly minor change—can completely alter the answer while the program still compiles and runs cleanly.

This lesson belongs to **Resource-Based Dynamic Programming**. We progress from exact specifications to recurrences, invariants, table traces, **unlimited** and **bounded** coin versions, handling duplicate denominations, overflow, independent testing, and a runnable Java 17+ program.

## 1. First, Clarify What "One Way" Means

Suppose denominations are **1, 2** and we want target sum **3**, with unlimited uses of each denomination.

**If order does not matter:**

```text
1 + 1 + 1
1 + 2

=> 2 combinations.
```

**If order matters:**

```text
1 + 1 + 1
1 + 2
2 + 1

=> 3 ordered sequences.
```

The result sets do not differ in **total value**, but in **which objects are considered distinct**. Never pick one interpretation merely because a problem says "number of ways"; check whether it states "order does not matter", "all orderings", "arrangements", "action sequences", or gives an example clarifying the rule.

### With Denominations [1, 2, 5] and Target 5

The **combinations** are:

```text
1+1+1+1+1
1+1+1+2
1+2+2
5
```

So there are **4 combinations**.

Counting **ordered sequences**:

- Five 1-coins: **1** sequence.
- Three 1-coins and one 2-coin: **4** positions for the 2-coin.
- One 1-coin and two 2-coins: **3** positions for the 1-coin.
- One 5-coin: **1** sequence.

Total: **1+4+3+1=9** ordered sequences.

This example will be computed as **4** and **9** by the Java program in Section 10. Both numbers are right because they solve **two different specifications**.

### Three Additional Axes to Distinguish

| Question | Example / Meaning | Decision to Lock Down |
| --- | --- | --- |
| Does selection order matter? | `1+2` vs. `2+1` | Combination vs. ordered sequence |
| How many times can a coin be used? | Only two 2-coins left, or unlimited? | Unlimited, bounded stock, or once per physical coin |
| Are two coins of equal value distinct? | Two physical 1-coins labeled A, B | By **denomination** vs. by **physical coin/object** |

These three axes are **independent**. Counting "combinations" with bounded stock per denomination differs from unlimited denominations. Counting subsets of physical coins differs from counting **frequency vectors** over denominations.

## 2. Standard Specification: Unlimited Denominations, Each Value One Type

In Sections 3–6, we use this contract:

- Denomination list `coins=[c_1,c_2,...,c_k]`, with **`c_i>0`**.
- Each `c_i` represents a **distinct denomination type**; if input contains `[1,2,2,5]`, the program normalizes it to `[1,2,5]` to avoid double-counting.
- Each denomination can be picked an **unlimited number of times**.
- Target sum `A≥0` is an integer.
- Return the **exact number of ways**, so the Java program uses `BigInteger` instead of `int`/`long` which may overflow.
- Input data is not mutated; a copy of denominations may be sorted during computation.

A **combination** is a nonnegative integer vector:

```text
(x_1, x_2, ..., x_k)

x_i >= 0
x_1*c_1 + x_2*c_2 + ... + x_k*c_k = A
```

Each valid vector is counted **once**. The listing order of denominations inside the vector is merely a convention, not selection order.

An **ordered sequence** is a finite sequence `(d_1,d_2,...,d_r)`, where each `d_j` is a denomination and:

```text
d_1 + d_2 + ... + d_r = A
```

Two sequences with the same counts per denomination but **different orders** are two distinct outcomes.

**For `A=0`, both problems have exactly 1 way:** **choosing nothing**, called the *empty combination* or *empty sequence*. If there are no denominations (`coins=[]`), the number of ways for positive sums is **0**, while sum 0 still has **1** way. This convention underpins all DP formulas below.

## 3. Counting Combinations via 2D DP: Understand the Formula First

Let `C(i,t)` be the number of combinations summing to `t` when **using only the first `i` denominations** from the distinct denomination list `c_1..c_i`, each available infinitely.

### Base Cases

```text
C(0, 0) = 1
C(0, t) = 0, for t > 0
C(i, 0) = 1, for all i >= 0
C(i, t) = 0, for t < 0
```

With no denomination types, sum 0 has one empty combination and positive sums have none. With denominations and target 0, the empty combination remains the sole way since every `c_i` is positive.

### Transition Recurrence

Consider the `i`-th denomination `c=c_i`. Every combination summing to `t` belongs to **exactly one** of two disjoint groups:

- **Using zero coins of type `c`:** there are `C(i−1,t)` combinations.
- **Using at least one coin of type `c`:** remove **one** `c`-coin; the remainder is a combination summing to `t−c` still allowed to use types `1..i`, giving `C(i,t−c)` combinations.

The two groups are disjoint and cover all combinations:

```text
C(i,t) = C(i-1,t) + C(i,t-c)    if t >= c
C(i,t) = C(i-1,t)               if t < c
```

**Why is the second term `C(i,t−c)`, not `C(i−1,t−c)`?** Because denomination `c` can be used **multiple times**. After removing one `c`-coin, the remainder may still contain more `c`-coins.

Replacing that term with `C(i−1,t−c)` restricts each type to at most once, turning it into a **0/1** problem rather than unlimited coin change.

### Reducing to a One-Dimensional Array

We can maintain `ways[t]` as a single DP row. Initially:

```text
ways[0] = 1
ways[t] = 0, for t > 0
```

Then process **each denomination in the outer loop**, and sum `t` **ascending** in the inner loop:

```java
// Core idea: coins contains positive, distinct denominations.
for (int coin : coins) {
    for (int t = coin; t <= amount; t++) {
        ways[t] = ways[t].add(ways[t - coin]);
    }
}
```

This snippet is not a standalone program: `ways` must be initialized with `BigInteger.ZERO` and `ways[0]=BigInteger.ONE`. Complete Java code is in Section 10.

**Explaining ascending order:** During the pass for denomination `coin`, cell `ways[t−coin]` already incorporates **any quantity of that coin**. Thus `ways[t]` adds precisely those combinations containing at least one copy of the current coin, including multi-copy combinations.

More importantly, because the outer loop advances to the next denomination **only after finishing the current type**, each count vector is built in a **canonical type order**. It cannot be double-counted when coins within the same vector are listed in different orders.

## 4. Combination Trace: Denominations [1,2,5], Target 5

Initialize `ways` with 6 cells, only `ways[0]=1`:

```text
No types yet:         [1, 0, 0, 0, 0, 0]

After coin 1:         [1, 1, 1, 1, 1, 1]

After coin 2:         [1, 1, 2, 2, 3, 3]

After coin 5:         [1, 1, 2, 2, 3, 4]
```

Interpreting each row:

- With **only 1-coins**, each sum `t` has 1 combination: taking `t` coins of value 1.
- Adding **type 2**, sum 4 has 3 combinations: `1+1+1+1`, `1+1+2`, `2+2`.
- Adding **type 5**, sum 5 gains one new combination using a 5-coin: `5`, increasing from 3 to **4**.

At every stage after processing the `i`-th type:

> **Invariant:** `ways[t]` equals the number of combinations summing to `t` using only the processed denomination types; each count vector is counted exactly once.

This is not just a loop-order trick—it is the reason the algorithm is correct.

## 5. Counting Ordered Sequences: Changing the Case Split

Now we want to count **ordered sequences**. Let `P(t)` be the number of denomination sequences summing to `t`, with each denomination available infinitely.

### Base Cases

```text
P(0) = 1       // Empty sequence
P(t) = 0       // When t < 0
```

For `t>0`, partition **by the last coin** in the sequence. If the last coin has denomination `c`, the prefix is any valid sequence summing to `t−c`. Groups with different last coins are **disjoint**:

```text
P(t) = sum(P(t-c)) over all c in coins with c <= t
```

Unlike the combination formula, the state only needs `t`, because appending **one last coin** creates a new ordered sequence. At each sum, we must try **all denominations that could appear last**.

### Corresponding Loops

```java
// Core idea: coins is a list of positive, distinct denominations.
ways[0] = BigInteger.ONE;

for (int t = 1; t <= amount; t++) {
    for (int coin : coins) {
        if (coin <= t) {
            ways[t] = ways[t].add(ways[t - coin]);
        }
    }
}
```

This snippet is also an **illustrative core**; `ways` must be fully initialized. The key ordering is:

- **Outer loop: sum `t` from small to large.**
- **Inner loop: try every denomination as the final step.**

When computing `P(t)`, every `P(t−c)` is already finalized at a smaller sum since `c>0`. Thus there are no circular dependencies and no duplicate sequence counts: the last coin identifies the group uniquely, and the prefix identifies a shorter sequence.

### Ordered Sequence Trace for [1,2,5]

```text
P(0) = 1
P(1) = P(0)                         = 1
P(2) = P(1) + P(0)                  = 2
P(3) = P(2) + P(1)                  = 3
P(4) = P(3) + P(2)                  = 5
P(5) = P(4) + P(3) + P(0)           = 9

Array P: [1, 1, 2, 3, 5, 9]
```

For `t=3`, the three sequences are `[1,1,1]`, `[1,2]`, and `[2,1]`. The last two share the same combination but are distinguished by order.

**Note:** Simply swapping the loops in the combination algorithm to sum outer, coin inner **changes the problem being solved**. You cannot call that an "optimization" merely because both use a `ways[]` array.

## 6. Direct Comparison of the Two 1D DP Patterns

| Question | Unordered Combinations | Ordered Selection Sequences |
| --- | --- | --- |
| Counted object | Frequency vector over denominations | Sequence of denomination choices |
| Conceptual state | `C(i,t)`: using first `i` types | `P(t)`: all sequences summing to `t` |
| Outer loop in 1D DP | **Denominations** | **Sum from 1 to A** |
| Inner loop | **Sum ascending from coin to A** | **Every fitting denomination** |
| Why no miscounting? | Processes types in canonical order; ignores permutations | Partitions sequences by **last coin**; groups are disjoint |
| `coins=[1,2]`, `A=3` | **2** | **3** |
| `coins=[1,2,5]`, `A=5` | **4** | **9** |
| `A=0` case | **1** empty combination | **1** empty sequence |
| Addition count | `O(kA)` | `O(kA)` |
| Way-count array space | `O(A)` | `O(A)` |

Both have the same **asymptotic transition count**, yet produce different answers because their **semantics and invariants** differ.

### A Comparison Example Without a 1-Coin

With denominations `[2,3]`, sum `7`:

- Combinations: only `2+2+3`, so **1**.
- Ordered: `[2,2,3]`, `[2,3,2]`, `[3,2,2]`, so **3**.

With denominations `[2,4]`, sum `7`, both answers are **0**, since every formable sum is even. Never assume a result of 0 means DP states were left uncomputed.

## 7. Why Are the Algorithms Correct? Proof by Invariant

### 7.1. Combinations: Induction on Denominations

**Base case:** With zero coin types, `ways[0]=1` and positive sums have `0` ways. This matches the definition of combinations exactly.

**Inductive step:** Assume before processing type `c`, `ways[t]` holds the number of combinations using only earlier types. As `t` ascends from `c` to `A`, adding `ways[t−c]`:

- Combinations **not using** type `c` are already in the old `ways[t]`.
- Combinations **using at least one** `c`-coin correspond one-to-one with combinations summing to `t−c` using types including `c`.
- Because `t−c<t`, `ways[t−c]` was already updated during the **current `c` pass**, so it includes all multi-copy possibilities of `c`.
- The two groups are disjoint; no combination is missed or counted twice.

Thus after updating `ways[t]`, the count is exact for all processed types. After all types finish, `ways[A]` is the desired combination count.

### 7.2. Ordered Sequences: Induction on Sum

**Base case:** `ways[0]=1` for the empty sequence; negative sums have 0 sequences.

**Inductive step:** Assume `ways[t']` is exact for all `t'<t`. Any sequence summing to `t>0` has a **last denomination `c`**. Removing the last coin leaves a sequence summing to `t−c`, counted in `ways[t−c]`. Conversely, appending `c` to any sequence summing to `t−c` yields a valid sequence summing to `t`.

Sequences with different last coins are distinct; sequences with the same last coin differ if and only if their prefixes differ. Thus `Σ_c ways[t−c]` counts every sequence exactly once.

### 7.3. Why Do All Transitions Terminate?

Denominations are **positive**, so `t−c<t`. In ordered DP, states depend strictly on smaller sums. In 1D combinations, `t` increases and the read cell already holds its updated value. Both use finite loops over `k` and `A`.

If denomination **0** were allowed with unlimited uses, arbitrarily many 0-coins could be added to any valid plan, yielding **infinitely many ways** (under choice-count semantics). If negative denominations were allowed, dependencies could form cycles or infinite ways. Thus the demo code rejects any `c≤0` instead of silently returning meaningless counts under this specification.

## 8. Duplicates, Multiple Coin Types, and Bounded Stock

### 8.1. Should Duplicate Denominations Count as Two Types?

Suppose input is `[1,2,2,5]`. If both `2`s represent the same **denomination**, the list must be normalized to `[1,2,5]` before counting. Iterating over both `2` entries as two **separate types** in the unlimited problem treats the same 2-coin as having two different "colors", causing **overcounting** when only denominations are distinguished.

Example `coins=[1,1]`, `A=1`:

- If both entries denote **denomination 1**, both combinations and denomination-sequences have **1** way.
- If they denote **two distinct coin types labeled A and B**, there are **2** ways to pick a 1-coin; that is a **different problem** where type identity matters.

The Java program accepts an input **denomination list**, clones it, sorts ascending, and **removes duplicate denominations**; all unlimited methods run on the normalized list.

### 8.2. When Each Type Has Finite Stock

Suppose denomination `c_i` has at most `s_i` coins. For **unordered combinations**, the 2D state can be written as:

```text
B(i,t) = number of combinations summing to t using only the first i types,
         each type j using at most s_j coins.

B(0,0) = 1, B(0,t>0) = 0

B(i,t) = sum_{u=0..min(s_i, floor(t/c_i))}
           B(i-1, t-u*c_i)
```

We iterate over **all valid quantities `u`** of the current type without counting order. Two rows `previous` and `next` suffice because each type reads only the previous type's row. The direct three-loop implementation runs in time bounded by:

```text
O(A * sum_i (min(s_i, floor(A/c_i)) + 1))
```

where `A` is the target sum. Sliding-sum optimizations over residue classes can reduce this cost, though they need separate proof; never blindly apply the unlimited loop when stock limits exist.

Example `coins=[1,2]`, `stock=[2,1]`, `A=4`:

```text
1+1+2 = 4

=> exactly 1 valid combination.
```

We cannot pick `2+2` because only **one** 2-coin exists; we cannot pick four 1-coins because only two 1-coins exist.

### 8.3. When Each **Physical Coin** Can Be Used At Most Once (0/1)

For **individually identified coins**, a selection is a subset of physical objects. `ways[t]` is updated in **descending** order:

```java
// Each element of coins is a positive physical coin, used 0 or 1 time.
for (int coin : coins) {
    for (int t = amount; t >= coin; t--) {
        ways[t] = ways[t].add(ways[t - coin]);
    }
}
```

Because `t` decreases, `ways[t−coin]` **has not been updated by the current coin**, so a coin cannot be reused in the same pass. That enforces **0/1** semantics.

However, if two physical coins have the same face value, they remain **two distinct objects**. For coins `[1_A,1_B,2_C]` and sum `2`:

- Subset `{2_C}`;
- Subset `{1_A,1_B}`.

There are **2 subsets**, matching 0/1. If another separate `2_D` coin existed, `{2_D}` would be **another subset**, even though `{2_C}` and `{2_D}` share the same denomination frequency vector. Thus "counting subsets of physical coins" differs from "counting denomination combinations" when identical values appear.

### 8.4. When Both Stock Is Bounded and Order Matters

This is **counting ordered coin-selection sequences under quantity limits**. One-dimensional `P(t)=ΣP(t−c)` cannot be used directly because transitions depend on how many coins of each type were already used. A natural state is the **remaining stock vector** (or used-count vector per type); adding a coin updates that vector. The number of states can grow as `∏(s_i+1)` (before pruning unreachable states), requiring careful evaluation.

Some problems can be counted by choosing a valid frequency vector first and then counting its permutations:

```text
For vector (x_1,...,x_k) with sum r = sum(x_i),
distinct sequences by denomination =
r! / (x_1! * x_2! * ... * x_k!)
```

This is the *multinomial coefficient*. Summing this coefficient over all vectors meeting target `A` and stock limits gives the number of ordered sequences by **denomination**. Do not multiply by permutations if the problem asks only for **combinations**.

## 9. Large Results, Range Control, and Data-Type Choices

Way counts grow rapidly. Even for targets that feel modest, the number of **ordered sequences** can exceed `Integer.MAX_VALUE` or `Long.MAX_VALUE`.

Options:

- **`BigInteger`:** Returns exact counts, though additions are no longer constant-time bit operations and consume extra memory and CPU. This is the main program's choice.
- **Modulo `M`:** If a problem asks for "number of ways modulo `1_000_000_007`", store remainders and reduce modulo `M` at each step. The result is **not the full count**, just its residue modulo `M`. Never apply modulo if the user needs the exact count.
- **`long`:** Use only with a proof or constraint ensuring the answer fits. Never assume small coin-counting inputs are safe from overflow.
- **Capped / saturated counting:** If only "at least `K` ways" is needed, saturate updates with `min(K,ways)`, clearly noting exact counts above `K` are discarded.

### Selected Edge Cases

| Input | Combinations | Ordered Sequences |
| --- | ---: | ---: |
| `coins=[]`, `A=0` | 1 | 1 |
| `coins=[]`, `A=5` | 0 | 0 |
| `coins=[1]`, `A=5` | 1 | 1 |
| `coins=[5]`, `A=3` | 0 | 0 |
| `coins=[2,4]`, `A=7` | 0 | 0 |
| `coins=[1,2]`, `A=3` | 2 | 3 |
| `coins=[1,2,5]`, `A=5` | 4 | 9 |
| `coins=[1,2,2,5]`, `A=5`, **deduplicated** | 4 | 9 |
| `coins=[1,2,5]`, `A=0` | 1 | 1 |

**Quick GCD pruning:** If all positive denominations have `g=gcd(c_1,...,c_k)`, every formable sum is a multiple of `g`. Thus if `A%g!=0`, the count is guaranteed to be **0**. The converse **is not always true**: `A` being divisible by `g` does not guarantee a solution, e.g., `coins=[4,6]` has `g=2` yet sum `2` cannot be formed. This check can short-circuit impossible large-denomination cases, though it is not strictly needed in the demo code.

**Denominations larger than target:** A type `c>A` cannot contribute to forming `A` and can be skipped in DP; the unlimited loops handle this naturally via bounds/breaks. Having a large coin does not corrupt smaller sums.

**Negative target amount:** `A<0` lies outside this positive-coin model; the program fails explicitly instead of allocating a negative-sized array.

**Minimum coins vs. counting ways:** To **minimize coin count**, apply `min` across feasible choices. To **count ways**, apply `+` across disjoint case partitions. Replacing `+` with `min` or vice versa changes the problem completely, even though the table shapes look similar.

## 10. Java 17+ — Counting Formulas and Independent Verification

The program **CoinWaysDemo.java** provides four counting methods:

1. `countCombinations`: **unlimited** supply, **order ignored**; denomination outer, ascending sum inner.
2. `countOrdered`: **unlimited** supply, **order distinguished**; sum outer, denomination inner.
3. `countBoundedCombinations`: stock `stock[i]` per **distinct denomination**, order ignored; transitions iterate over chosen quantities per type.
4. `countPhysicalSubsetsOnce`: each array element is a **separate physical coin** used 0 or 1 time; descending sum loop.

All return `BigInteger` to prevent numeric overflow. Both unlimited methods **deduplicate denominations** because counted objects are combinations/sequences **by denomination**. The physical-coin method **does not deduplicate**, because equal-value objects remain distinct.

The code also includes two independent brute-force oracles for small inputs: **enumerating count vectors** for combinations and **enumerating sequences** for ordered ways, cross-checking every subset of `{1,2,3,4,5}` across targets `0..12`.

### Complete Source Code

Save as **CoinWaysDemo.java**:

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Objects;

public class CoinWaysDemo {
    static void checkAmount(int amount) {
        if (amount < 0 || amount == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("invalid amount");
        }
    }

    // Each positive value represents a single denomination type.
    // Does not mutate input; a clone is sorted and deduplicated.
    static int[] distinctDenominations(int[] input) {
        Objects.requireNonNull(input, "input");
        int[] sorted = input.clone();
        Arrays.sort(sorted);
        int used = 0;

        for (int coin : sorted) {
            if (coin <= 0) {
                throw new IllegalArgumentException(
                    "denominations must be positive");
            }
            if (used == 0 || sorted[used - 1] != coin) {
                sorted[used++] = coin;
            }
        }
        return Arrays.copyOf(sorted, used);
    }

    static BigInteger[] initialWays(int amount) {
        BigInteger[] ways = new BigInteger[amount + 1];
        Arrays.fill(ways, BigInteger.ZERO);
        ways[0] = BigInteger.ONE;
        return ways;
    }

    // UNBOUNDED + order ignored.
    static BigInteger countCombinations(int[] input, int amount) {
        checkAmount(amount);
        int[] coins = distinctDenominations(input);
        BigInteger[] ways = initialWays(amount);

        for (int coin : coins) {
            for (int t = coin; t <= amount; t++) {
                ways[t] = ways[t].add(ways[t - coin]);
            }
        }
        return ways[amount];
    }

    // UNBOUNDED + selection order distinguished.
    static BigInteger countOrdered(int[] input, int amount) {
        checkAmount(amount);
        int[] coins = distinctDenominations(input);
        BigInteger[] ways = initialWays(amount);

        for (int t = 1; t <= amount; t++) {
            for (int coin : coins) {
                if (coin > t) {
                    break; // coins are sorted ascending.
                }
                ways[t] = ways[t].add(ways[t - coin]);
            }
        }
        return ways[amount];
    }

    // BOUNDED by denomination type. coins must be positive, distinct,
    // strictly increasing; stock[i] >= 0 is available stock of coins[i].
    static BigInteger countBoundedCombinations(
            int[] coins, int[] stock, int amount) {
        checkAmount(amount);
        Objects.requireNonNull(coins, "coins");
        Objects.requireNonNull(stock, "stock");
        if (coins.length != stock.length) {
            throw new IllegalArgumentException("lengths differ");
        }

        int previousCoin = 0;
        for (int i = 0; i < coins.length; i++) {
            if (coins[i] <= previousCoin || stock[i] < 0) {
                throw new IllegalArgumentException(
                    "coins must increase, stock must be nonnegative");
            }
            previousCoin = coins[i];
        }

        BigInteger[] ways = initialWays(amount);
        for (int i = 0; i < coins.length; i++) {
            BigInteger[] next = new BigInteger[amount + 1];
            Arrays.fill(next, BigInteger.ZERO);

            for (int t = 0; t <= amount; t++) {
                for (int taken = 0;
                        taken <= stock[i]
                        && (long) taken * coins[i] <= t;
                        taken++) {
                    int remainder = (int) (t - (long) taken * coins[i]);
                    next[t] = next[t].add(ways[remainder]);
                }
            }
            ways = next;
        }
        return ways[amount];
    }

    // Each element is a distinct physical coin, used at most once.
    // Equal-value coins remain distinct by input position.
    static BigInteger countPhysicalSubsetsOnce(
            int[] physicalCoins, int amount) {
        checkAmount(amount);
        Objects.requireNonNull(physicalCoins, "physicalCoins");
        BigInteger[] ways = initialWays(amount);

        for (int coin : physicalCoins) {
            if (coin <= 0) {
                throw new IllegalArgumentException(
                    "physical coin value must be positive");
            }
            for (int t = amount; t >= coin; t--) {
                ways[t] = ways[t].add(ways[t - coin]);
            }
        }
        return ways[amount];
    }

    // Independent oracle: enumerate all count vectors (unordered).
    // Only for distinct positive denominations and small targets.
    static long bruteCombinations(int[] coins, int index, int amount) {
        if (index == coins.length) {
            return amount == 0 ? 1L : 0L;
        }
        long result = 0L;
        for (int count = 0; (long) count * coins[index] <= amount;
                count++) {
            result += bruteCombinations(
                coins, index + 1, amount - count * coins[index]);
        }
        return result;
    }

    // Independent oracle: enumerate all denomination sequences.
    // Uncached; only for very small targets.
    static long bruteOrdered(int[] coins, int amount) {
        if (amount == 0) {
            return 1L;
        }
        long result = 0L;
        for (int coin : coins) {
            if (coin <= amount) {
                result += bruteOrdered(coins, amount - coin);
            }
        }
        return result;
    }

    static int exhaustiveCheck() {
        int cases = 0;

        // 2^5 = 32 subsets of denominations from {1,2,3,4,5}.
        for (int mask = 0; mask < 32; mask++) {
            int[] coins = new int[Integer.bitCount(mask)];
            int index = 0;
            for (int c = 1; c <= 5; c++) {
                if ((mask & (1 << (c - 1))) != 0) {
                    coins[index++] = c;
                }
            }

            // 13 targets: 0..12.
            for (int target = 0; target <= 12; target++) {
                BigInteger comb = countCombinations(coins, target);
                BigInteger ordered = countOrdered(coins, target);
                long expectedComb =
                    bruteCombinations(coins, 0, target);
                long expectedOrdered = bruteOrdered(coins, target);

                if (!comb.equals(BigInteger.valueOf(expectedComb))
                        || !ordered.equals(
                            BigInteger.valueOf(expectedOrdered))) {
                    throw new AssertionError(
                        "Mismatch coins=" + Arrays.toString(coins)
                        + " target=" + target);
                }
                cases++;
            }
        }
        return cases;
    }

    public static void main(String[] args) {
        int[] raw = {5, 1, 2, 2};
        int[] original = raw.clone();
        System.out.println("Raw coins: " + Arrays.toString(raw));
        System.out.println("Distinct types: "
                           + Arrays.toString(distinctDenominations(raw)));

        System.out.println("Target 5 combinations: "
                           + countCombinations(raw, 5));
        System.out.println("Target 5 ordered: "
                           + countOrdered(raw, 5));

        int[] coins = {1, 2, 5};
        for (int target = 0; target <= 5; target++) {
            System.out.println(
                "t=" + target
                + " comb=" + countCombinations(coins, target)
                + " ordered=" + countOrdered(coins, target));
        }

        int[] twoThree = {2, 3};
        System.out.println("Coins [2,3], target 7: "
                           + countCombinations(twoThree, 7)
                           + " combinations, "
                           + countOrdered(twoThree, 7)
                           + " ordered");
        System.out.println("Coins [2,4], target 7: "
                           + countCombinations(new int[]{2, 4}, 7)
                           + " combinations");

        System.out.println("Empty types, target 0: "
                           + countCombinations(new int[0], 0)
                           + " combinations, "
                           + countOrdered(new int[0], 0)
                           + " ordered");
        System.out.println("Empty types, target 3: "
                           + countCombinations(new int[0], 3)
                           + " combinations, "
                           + countOrdered(new int[0], 3)
                           + " ordered");

        System.out.println("Bounded [1x2,2x1], target 4: "
                           + countBoundedCombinations(
                               new int[]{1, 2}, new int[]{2, 1}, 4));
        System.out.println("Physical [1A,1B,2C], target 2: "
                           + countPhysicalSubsetsOnce(
                               new int[]{1, 1, 2}, 2));
        System.out.println("Input unchanged: "
                           + Arrays.equals(raw, original));
        System.out.println("Exhaustive: "
                           + exhaustiveCheck()
                           + " cases (32 sets x 13 targets) OK");
    }
}
```

Compile and run with **JDK 17+**:

```bash
javac -encoding UTF-8 CoinWaysDemo.java
java CoinWaysDemo
```

Expected stdout:

```text
Raw coins: [5, 1, 2, 2]
Distinct types: [1, 2, 5]
Target 5 combinations: 4
Target 5 ordered: 9
t=0 comb=1 ordered=1
t=1 comb=1 ordered=1
t=2 comb=2 ordered=2
t=3 comb=2 ordered=3
t=4 comb=3 ordered=5
t=5 comb=4 ordered=9
Coins [2,3], target 7: 1 combinations, 3 ordered
Coins [2,4], target 7: 0 combinations
Empty types, target 0: 1 combinations, 1 ordered
Empty types, target 3: 0 combinations, 0 ordered
Bounded [1x2,2x1], target 4: 1
Physical [1A,1B,2C], target 2: 2
Input unchanged: true
Exhaustive: 416 cases (32 sets x 13 targets) OK
```

### Detailed Analysis of the Java Methods

**`distinctDenominations`:** Uses `input.clone()` before sorting so caller data is untouched. Scans the sorted array, keeping one copy per positive value. Unbounded counting by denomination must not treat equal values as two independent types.

**`initialWays`:** Initializes positive sums to `BigInteger.ZERO` and sum 0 to `BigInteger.ONE`. Neither `null` nor `0` is used as an "uncomputed" sentinel: this is bottom-up tabulation where entries update cleanly in loop order.

**`countCombinations`:** Each type gets one outer iteration. Sum runs ascending from `coin` to `A`; hence **multiple copies of the same type** can join a combination without creating duplicates from reordering.

**`countOrdered`:** Sum runs from `1` to `A`. At each sum, it tries every denomination that can appear last; all `ways[t−coin]` are finalized since `coin>0`. Sorting lets the inner loop break early when `coin>t`.

**`countBoundedCombinations`:** Input denominations must be strictly increasing and stock nonnegative so each index is a distinct type. Each new row tries counts `taken` from `0` up to the cap while **reading only the previous row**, never exceeding stock. Two rows use `O(A)` `BigInteger` references excluding input arrays.

**`countPhysicalSubsetsOnce`:** For each physical coin, descending sums prevent reusing the coin just processed. Equal-value physical coins remain distinct objects, matching **object-subset** counting.

**`bruteCombinations` and `bruteOrdered`:** Independent small-input oracles: the first tries counts per type directly, the second generates every possible selection order. They never rely on DP outputs as ground truth. For testing only, the brute functions are unmemoized and grow rapidly with target size.

**`exhaustiveCheck`:** Iterates over all **32 subsets** (including empty) of `{1,2,3,4,5}` across **13 targets 0..12**, totaling **416 cases**. On each case, both DP methods are checked against both independent brute counters. This catches wrong loop directions and base-case bugs, though it does not replace a general invariant proof.

### Memory, Bit-Width, and True Complexity

With `k` distinct denominations and target `A`:

- Input normalization (clone + sort + deduplicate): **`O(k log k)` time**, **`O(k)` auxiliary space** for the clone, excluding any runtime sort stack on primitives.
- Unbounded combinations and ordered: **`O(kA)` BigInteger transitions/additions**, **`O(A+k)` reference slots** excluding input. With `BigInteger`, addition cost depends on operand bit-lengths and each result may allocate a new object.
- Bounded combinations with stock: additions bounded by **`O(A·Σ_i(min(s_i,⌊A/c_i⌋)+1))`** and two-row table space **`O(A)`**; `BigInteger` cost depends on answer magnitude.
- Physical subset 0/1: **`O(kA)` additions**, **`O(A)` table space**; duplicate-value coins remain distinct.
- Brute force suits only small cases. Enumerating all sequences takes time proportional to sequence count, which can grow exponentially.

**Do not confuse "`O(kA)`" with polynomial cost in binary input length:** If a huge `A` is encoded in a few dozen bits, an array of length `A+1` is still massive. This is **pseudo-polynomial** time in the target sum's numeric value, not polynomial in the target's bit-length.

When `A` is too large, reconsider memory usage—possibly via combinatorics, generating functions, transition matrices, or problem-specific algorithms matching the constraints. Never blindly allocate `BigInteger[A+1]` without checking RAM.

## 11. Connections to Other Resource DP Problems

**Subset/coin sum feasibility:** Only one boolean per sum is needed. Transitions use `OR` instead of adding counts. Bitsets can accelerate this, though the answer is only **yes/no**, not how many ways exist.

**Minimum coin count:** Uses `min` over coin counts; unreachable states require sentinel `INF`. The result does not map directly to combination or permutation counts. A sum may have many ways while only a few achieve the minimum coin count.

**0/1 Knapsack:** When each object can be picked at most once, many 1D DP implementations scan sum descending. When maximizing value, update with `max`; when counting subsets, update with `+`. Loop direction enforces the 0/1 constraint, while the combining operator separates optimization from counting.

**Distributing coins to people/groups:** If there are multiple recipients and each coin goes to a specific person, counted objects include the **assignment**, not just a denomination vector, requiring extra state and deciding whether recipients are distinguishable. Do not reuse the standard coin-change formula merely by renaming variables.

**Path counting:** If step lengths come from `coins`, the number of **ordered step sequences** reaching position `A` obeys `P(A)=ΣP(A−c)`. This is identical to ordered coin sequences. If only step-type counts matter without order, the problem changes.

**Integer partitions:** Allowing every denomination from `1` to `A` without order makes the number of ways to write `A` as a sum of positive integers the **integer partition function**. With order distinguished and all positive integer steps allowed, `A≥1` has **`2^(A−1)` sequences**: each of the `A−1` gaps between units can independently have a cut or not. These two growth rates differ dramatically despite both summing positive integers.

**Multiple sum queries on the same denomination list:** You can compute `ways[0..Amax]` once and answer multiple sum queries within that range, provided **denominations and counting rules stay fixed**. Adding, removing, or changing denominations invalidates the old DP table unless updated properly or rebuilt. A combination table built for a coin set cannot simply be relabeled as an ordered table.

## 12. Common Mistakes and Fixes

**1. Failing to clarify whether order matters.** The same coins and target can yield 4 or 9. Test a tiny example `[1,2], A=3` before choosing a formula.

**2. Swapping `for` loops without updating the interpretation.** Coin outer, sum ascending → **combinations**. Sum outer, coin inner → **ordered**. Never pick loop order arbitrarily.

**3. Using descending sums for unbounded coins.** Descending sums allow each type at most once per pass; if unlimited reuse is allowed, counts will be too small. For unbounded combinations, sums must go **ascending**.

**4. Using ascending sums for 0/1 physical coins.** The current coin can be reused immediately in the same pass, counting plans that violate the once-per-coin rule.

**5. Forgetting `ways[0]=1`.** Without the empty combination/sequence base case, additions usually yield 0 even when solutions clearly exist.

**6. Misinterpreting sum 0.** With positive denominations and choosing 0 coins allowed, sum 0 has **1 empty way**, not 0 ways. If at least one coin is mandatory, rewrite the contract, especially around zero or negative coins.

**7. Allowing 0 or negative denominations in unbounded counting.** That can create infinitely many ways or cyclic dependencies; the demo rejects them so the problem stays finite and transitions strictly decrease sums.

**8. Failing to deduplicate denominations.** `[1,1]` should not produce two types of 1 when counting solely by denomination. If they are two distinct physical objects, use an **object-identity** model instead of deduplicating.

**9. Using `int` and forgetting overflow.** Way counts grow fast; choose `BigInteger` or modulo per specification. A negative number from overflow is never a valid count.

**10. Equating combinations with physical coin subsets.** Two equal-value coins may be distinct objects in subset counting, yet are not distinct denominations in combination counting.

**11. Mishandling bounded stock.** With finite stock, never run the unbounded algorithm hoping counts stay within `s_i`. Use a `taken` count loop or an equivalent bounded strategy.

**12. Assuming `gcd=1` implies every positive sum is formable.** With `[4,7]`, `gcd=1` yet sums `1`, `2`, and `3` are impossible; gcd is only a necessary condition for reachable sums.

**13. Using the way-counting formula to find minimum coins.** Counting adds counts across disjoint cases; minimizing coins takes `min` with an impossible sentinel.

**14. Ignoring memory for large targets.** An array of length `A+1` may not fit on the heap, and large `BigInteger` instances consume extra memory. `O(A)` is still huge when `A` is large.

**15. Testing only arrays containing a 1-coin.** Without a 1-coin, many sums are unreachable; testing `[2,4],A=7` or empty arrays exposes base-case and unreachable-state bugs.

**16. Omitting configuration keys when caching.** If memoizing across calls with different coin sets, keying only on sum `t` is insufficient. The demo builds fresh tables per call to avoid stale semantic reuse.

## 13. Practice Exercises

**Exercise 1 — Combinations vs. order:** With `coins=[1,2,3]`, `A=4`, list all combinations and all ordered sequences. Compare (**4 combinations**, **7 sequences**) with the two DP recurrences.

**Exercise 2 — 1D tables:** Use `coins=[1,2,5]`, `A=5`. Write out the entire `ways[0..5]` array after each coin in the combination algorithm; then compute `P(0..5)` for ordered sequences. Explain why `ways[5]` equals 4 and 9 respectively.

**Exercise 3 — Swapping loops:** Trace both loop forms on `[1,2]`, `A=3` and state the two different invariants. Why doesn't the ordered algorithm double-count when trying last coins?

**Exercise 4 — Deduplicating denominations:** With `input=[1,1,2]` and `A=3`, compute counts by **distinct denomination**. Then suppose the two 1-coins have distinct labels and each object can be used at most once: is the set of ways the same?

**Exercise 5 — Bounded stock:** With `coins=[1,2]`, `stock=[2,1]`, `A=4`, build table `B(i,t)`; list valid count vectors and try changing `stock` to `[4,2]`. Compare with unbounded.

**Exercise 6 — Impossible sums:** For `[2,4]` and `A=7`, explain why both answers are 0. For `[4,6]`, `A=2`, explain why `A%gcd==0` still does not guarantee a way exists.

**Exercise 7 — Object-based 0/1:** With physical coins `[1_A,1_B,2_C]` and `A=2`, count subsets. Show the DP array after each coin when sum runs descending; why is ascending wrong?

**Exercise 8 — Proof:** Write the inductive proof for `C(i,t)=C(i−1,t)+C(i,t−c_i)`. State the two disjoint cases and the bijection from combinations containing at least one `c_i` to the subproblem.

**Exercise 9 — Large counts:** With `coins=[1,2,3,4,5]` and increasing `A`, compare `int`, `long`, `BigInteger`, and modulo `1_000_000_007`. Why is modulo unsuitable if the full exact count is required?

**Exercise 10 — Choosing the algorithm:** Problem A asks for "ways to make 10k using `[1,2,5]`, order ignored"; Problem B asks for "sequences of adding 1/2/5 to reach 10"; Problem C has finite stock per denomination; Problem D has distinct physical coins. Specify the state, loops, and meaning of one way for each.

**Exercise 11 — Additional edge cases:** Test empty denominations, sum 0, coins larger than sum, impossible sums, duplicate input, negative target, and zero or negative coins. Distinguish rejected inputs from valid inputs with 0 ways.

**Exercise 12 — Reconstructing ways:** This lesson's DP only counts ways without storing individual vectors or sequences. Design bounded-output backtracking and compare it with counting only. Why should you avoid trying to list all ways when counts are huge?

## 14. Pre-Submission Checklist

1. **What object is counted?** Denomination count vector, selection sequence, object subset, or another assignment?
2. **Does order matter?** Are `1+2` and `2+1` distinct? Does a tiny example confirm the expected count?
3. **Coin usage limits:** Unlimited, `s_i` per type, or at most once per physical object?
4. **Duplicate denominations:** Accidental duplicates to deduplicate, or labeled distinct types/objects?
5. **State and base cases:** Does sum 0 have one empty way? How are negative/unreachable targets handled?
6. **Loops:** Unbounded combinations → coin outer, sum ascending. Unbounded ordered → sum outer, coin inner. Physical 0/1 → object outer, sum descending.
7. **No double-counting / no omissions:** Combinations split by considered types; ordered splits by last coin; are the groups disjoint and exhaustive?
8. **Large values:** `BigInteger` or modulo? Have bit-width, RAM, and large-array allocation risks been checked?
9. **Input validation:** All coins positive? Target nonnegative? Reject negative stocks or `null` arrays?
10. **Appropriate optimizations:** For multiple queries on the same coins, precompute the table; if coins change, rebuild or update properly.
11. **Independent testing:** Use brute force counting combination vectors and enumerating ordered sequences on small coin sets/targets, rather than only comparing two DP variants with each other.

**Completion criteria:** You can explain with examples why **combinations** differ from **ordered sequences**, derive both counting formulas independently, pick the right loop direction for unbounded/0-1, handle duplicate denominations and target 0, write Java 17+ returning exact counts via `BigInteger`, and both prove and independently test that every valid way is counted once.
