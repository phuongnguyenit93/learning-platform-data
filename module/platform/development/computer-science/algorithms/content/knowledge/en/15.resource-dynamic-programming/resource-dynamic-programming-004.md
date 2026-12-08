# Minimum Coin Change

## Learning Objectives

The **minimum coin change** problem is defined as: making an exact target amount using the **fewest total coins**, rather than using the fewest distinct denominations or coins of equal denomination. It is a classic **resource-based dynamic programming** problem: each chosen coin consumes part of the remaining amount and incurs a "cost" of one coin use.

After this lesson, you will be able to:

1. Specify the **minimum coin change** problem precisely: target amount, list of denominations, unlimited vs. bounded coin supply, and convention for impossible targets.
2. Recognize why the **greedy largest-coin-first** algorithm is not always optimal; construct counterexamples yourself and understand when special coin systems permit greedy.
3. Formulate the DP state `dp[s]` for the **minimum number of coins to make exact sum s**, and prove it using **optimal substructure** and induction on the amount.
4. Implement **bottom-up DP in `O(mA)`** for `m` denominations and target amount `A`, including **reconstructing an optimal change plan**.
5. Distinguish **unlimited supply per denomination** from **bounded coin counts**; know when to iterate amount ascending vs. descending.
6. Handle edge cases: `A=0`, no coins, duplicate denominations, nonpositive denominations, unreachable targets, overflow, and very large amounts.
7. Distinguish **minimum coins** from **counting ways to make change**, **minimum distinct denominations**, and other fee/resource variants.
8. Write and test a runnable **Java 17+** program with clear output and a greedy counterexample test case.

## 1. Problem Model: What Does "Minimum Coins" Mean?

Given a list of positive integer denominations:

\[
D=[d_1,d_2,\ldots,d_m],\qquad d_i>0,
\]

and a nonnegative integer target amount `A`.

In the basic version, we have an **unlimited supply** of each denomination. Let `x_i` be how many times denomination `d_i` is used. We require:

\[
\sum_{i=1}^{m}x_i d_i=A,\qquad x_i\in\mathbb{Z}_{\ge0},
\]

and want to **minimize**:

\[
\boxed{\sum_{i=1}^{m}x_i}.
\]

Each coin used contributes **1** to the objective function, regardless of whether its face value is large or small.

**Example:** with `D=[1,3,4]`, `A=6`:

- `4+1+1=6`, uses **3 coins**.
- `3+3=6`, uses **2 coins**.
- `1+1+1+1+1+1=6`, uses **6 coins**.

The optimal answer is **2 coins**, with selection `[3,3]`.

### 1.1. Conditions to Specify Clearly

| Component | Basic Version Contract |
| --- | --- |
| Objective | Form **exact** amount `A` |
| Denominations | **Positive** integers; no 0 or negative values |
| Coin supply | **Unlimited** coins per type, unless specified otherwise |
| Objective function | Minimum total **number of coins** used |
| Answer when impossible | Return `-1` or a documented "no solution" state |
| Target amount 0 | Use **0 coins**, empty selection |
| Duplicate denominations | In the unlimited version, does not change optimal coin count |
| Coin selection order | Does not affect optimal coin count; specify separately if output order matters |

**Do not confuse "minimum total coins" with "fewest distinct denominations".** With `D=[1,3,4]` and `A=6`, a plan using only one denomination is `1+1+1+1+1+1`; it uses **one denomination** but **six coins**. This lesson optimizes **total coin count**, so `3+3` wins.

### 1.2. Similar-Sounding but Different Problem Formulations

- **Min coins, unlimited:** fewest coins, using each denomination arbitrarily many times.
- **Min coins, bounded:** each denomination has only a fixed stock of coins.
- **Count combinations:** count tuples `(x_1,\ldots,x_m)` summing to `A`, rather than minimizing coin count.
- **Count ordered sequences:** count coin-selection sequences, where `[1,3]` and `[3,1]` may count as two ways.
- **Minimum distinct denominations:** minimize the number of **distinct coin types** used, not total coins.
- **Minimum fee:** each coin or transaction has its own fee; minimizing total fee can differ from minimizing coin count.

To design the right DP, first write down the **decision variables** and **objective function**.

## 2. Why Can Greedy Largest-Coin-First Fail?

A familiar idea is:

> Always pick the largest denomination not exceeding the remaining amount, and repeat until the amount reaches zero.

This is easy to understand and works for **some special coin systems**. However, it is **not correct for arbitrary denomination lists**.

### 2.1. Important Counterexample

```text
Denominations: [1, 3, 4]
Amount:        6
```

Greedy:

```text
Start with 6 remaining
Pick 4 -> 2 remaining
Pick 1 -> 1 remaining
Pick 1 -> 0 remaining

Greedy plan: [4, 1, 1]
Total: 3 coins
```

Yet:

```text
3 + 3 = 6
Optimal plan: [3, 3]
Total: 2 coins
```

A choice that looks best **at the moment** (taking the largest coin 4) leaves a remainder of 2 that cannot be formed compactly. Two coins of value 3 do better.

### 2.2. Greedy Can Even Report "Impossible" When a Solution Exists

Consider:

```text
Denominations: [3, 4]
Amount:        6
```

Greedy picks 4 first, leaving 2; with no 1 or 2 coin, it **gets stuck**. Yet `3+3=6` exists using 2 coins.

Thus on arbitrary coin systems, greedy can not only **use more coins** but also **miss valid solutions completely**.

### 2.3. When Can Greedy Be Correct?

There exist **canonical coin systems** for which the greedy rule is always optimal for every makeable amount. One example is powers of 2:

```text
[1, 2, 4, 8, 16, ...]
```

With powers-of-2 coins, if a solution contains **two coins of denomination `2^j`** while `2^{j+1}` exists, replacing those two coins with one larger coin keeps the sum unchanged while **reducing the coin count**. An exchange argument of this kind justifies the greedy rule for such special systems.

However:

- Having a denomination-1 coin **does not mean** greedy is always optimal: `[1,3,4]` is a counterexample.
- Coins that "look like real-world currency" are **not enough** to prove greedy works.
- Unless the problem **guarantees** a special structure, use DP or an algorithm with an appropriate proof.

**Design lesson:** a greedy choice needs a **greedy-choice property** proved specifically for the coin system, whereas DP constructs the optimal solution over all valid choices.

## 3. Dynamic Programming State for Minimum Coins

Define:

\[
dp[s]=\text{minimum number of coins needed to form exact amount }s.
\]

If amount `s` cannot be formed, let:

\[
dp[s]=+\infty.
\]

With unlimited coin supply:

\[
dp[0]=0.
\]

For `s>0`:

\[
\boxed{
dp[s]=1+\min_{\substack{d\in D\\d\le s\\dp[s-d]<+\infty}}dp[s-d]
}
\]

If no denomination yields a reachable predecessor state, `dp[s]=+\infty`.

This can be understood via choosing the **last coin**: suppose an optimal way to make s uses a last coin of denomination d. Removing that coin leaves a valid plan for `s-d` that must itself be optimal; otherwise, replacing that remainder with a better plan would reduce the total coin count, contradicting optimality.

Therefore, it suffices to try **every denomination d that can serve as the last coin**.

### 3.1. Base Case and Output

- `dp[0]=0` because making amount 0 requires zero coins.
- For `s>0` with no valid transition, keep `dp[s]=INF`.
- The answer for `A` is `dp[A]` if finite; if still `INF`, return `-1`.

In particular, if `D=[]`:

- For `A=0`: answer is 0.
- For `A>0`: no solution, return -1.

Never assume `dp[s]` is always finite if denomination 1 is absent.

### 3.2. Why Must Denominations Be Positive?

The condition `d>0` guarantees `s-d<s`. When computing `dp[s]`, all dependent states have already been computed at **smaller amounts**.

If denomination 0 were allowed, picking it makes no progress toward the target while increasing coin count; if negative denominations were allowed, dependencies could jump to larger amounts and break the `0..A` computation order.

Hence this DP **requires all denominations to be positive integers**. If a domain includes refunds or negative transactions, that is a different model requiring separate bounds/algorithms.

## 4. Bottom-Up Dynamic Programming

We compute `dp[0],dp[1],\ldots,dp[A]` in ascending order of amount.

```text
MIN_COINS_UNLIMITED(denominations, A):
    require: A >= 0; every d in denominations is > 0

    create dp[0..A], initialized to INF
    dp[0] = 0

    for sum from 1 to A:
        for each coin in denominations:
            if coin <= sum and dp[sum-coin] != INF:
                dp[sum] = min(
                    dp[sum],
                    dp[sum-coin] + 1
                )

    if dp[A] == INF:
        return -1

    return dp[A]
```

**Core idea:** at amount `sum`, try placing each `coin` at the end of the solution. Because `coin>0`, the smaller subproblem `sum-coin` is already solved. Pick the minimum coin count among valid candidates.

### 4.1. State-by-State Example for [1,3,4], A=6

| Amount s | Best ways considered | `dp[s]` |
| ---: | --- | ---: |
| 0 | No coins | 0 |
| 1 | `1` | 1 |
| 2 | `1+1` | 2 |
| 3 | `3` | 1 |
| 4 | `4` | 1 |
| 5 | `4+1` | 2 |
| 6 | `3+3` | **2** |

Resulting array:

```text
s:     0  1  2  3  4  5  6
dp[s]: 0  1  2  1  1  2  2
```

At `s=6`:

- If last coin is 1: `dp[5]+1=2+1=3`.
- If last coin is 3: `dp[3]+1=1+1=2`.
- If last coin is 4: `dp[2]+1=2+1=3`.

Thus `dp[6]=2`. The greedy counterexample is solved accurately by DP because the algorithm **compares all last-coin choices**, rather than locking into the largest coin upfront.

### 4.2. Unreachable States

With denominations `[4,6]` and target `A=8`:

```text
dp[0] = 0
dp[1],dp[2],dp[3] = INF
dp[4] = 1    (4)
dp[5] = INF
dp[6] = 1    (6)
dp[7] = INF
dp[8] = 2    (4+4)
```

If the target is `2` or `7`, no solution exists. Never conclude the coin count is 0 or 1 just because a loop found no update; **0 is only the answer for amount 0**.

## 5. Proving DP Computes the Optimal Coin Count

### 5.1. Invariant by Amount

Before computing `dp[s]`, every `dp[t]` for `0≤t<s` already equals the minimum number of coins to make exact amount t, or `INF` if t is unreachable.

**Initialization:** `dp[0]=0` is correct since picking no coins is the only way to make 0 with minimal coins.

**Maintenance:** consider amount `s>0`.

- Every valid solution for s must have at least one last coin d in D.
- Removing that last coin leaves a valid solution for `s-d`, with `s-d<s` since d is positive.
- By the inductive hypothesis, the minimum coins for the remainder is `dp[s-d]`.
- Thus any solution ending in d uses at least `dp[s-d]+1` coins; if the remainder state is reachable, we can explicitly build a solution with that exact count.
- Taking the min over all d suffices to cover every possible last coin.

If no `dp[s-d]` is finite, s cannot be formed; keeping `INF` is correct.

Hence after step s, `dp[s]` is exact. Induction up to `s=A` gives the optimal answer.

### 5.2. Termination

There are exactly `A` positive-amount iterations, each scanning finitely many `m` coin types. Index `s` increases to `A` and stops; `d>0` ensures the recurrence never points back to the same state or future states.

### 5.3. Why Don't We Need to Enumerate Coin Orders?

The problem minimizes **total coin count**, regardless of selection order. Plans `[3,1,3]` and `[1,3,3]` have the same sum, same coin count, and are equivalent for the objective. Looking at the last coin does not mean every permutation must be enumerated; it only needs the optimal value of the remainder.

If a problem counts **ordered sequences**, permutation counting matters. That is a different objective, not the min recurrence here.

## 6. Reconstructing an Optimal Change Plan

If the problem only asks for the **number of coins**, `dp` alone suffices. If the **actual coins used** are needed, store:

```text
lastCoin[s] = a denomination c chosen as the last coin
              when dp[s] achieves its best value
```

Whenever a candidate reduces `dp[s]`:

```text
dp[s] = dp[s-c] + 1
lastCoin[s] = c
```

After computing the table:

```text
if dp[A] == INF:
    no solution
else:
    remaining = A
    chosen = []

    while remaining > 0:
        c = lastCoin[remaining]
        append c to chosen
        remaining -= c

    return chosen
```

### 6.1. Reconstruction Invariant

Whenever `lastCoin[s]=c`, we have:

\[
dp[s]=dp[s-c]+1,
\]

with `c>0`. Starting from `s=A`, each step subtracts a positive denomination, so `remaining` decreases strictly and cannot loop infinitely.

The resulting array has length equal to `dp[A]`, and the sum of its coins equals A because the final step terminates at `remaining=0`.

### 6.2. Example

With `D=[1,3,4]`, `A=6`:

```text
dp[6] = 2
lastCoin[6] = 3

remaining 6 -> pick 3 -> 3 remaining
remaining 3 -> pick 3 -> 0 remaining

chosen = [3, 3]
```

When **multiple optimal plans** exist, the tie-breaking behavior when updating `lastCoin` determines which plan is reconstructed. For example, if the denomination loop has a fixed order and updates only on **strictly fewer** coins (`candidate < dp[s]`), the first winning plan is preserved.

**Do not assume this automatically yields the lexicographically smallest plan, the most large coins, or stability with respect to input order.** Any such secondary requirement needs its own comparison rule and proof.

## 7. Complexity Analysis

Let:

- `A` be the target amount.
- `m` be the number of denominations in the input.
- Every denomination be a positive integer.

Each amount from 1 to A checks m coins:

\[
T(A,m)=O(A\cdot m).
\]

The `dp` array has `A+1` cells, so space complexity is:

\[
S(A)=O(A).
\]

Adding `lastCoin` for reconstruction keeps space at `O(A)`. Backtracking k coins takes `O(k)` time and `O(k)` output space; since every coin is at least 1, for A>0 we have `k≤A`.

### 7.1. Why Is It Called Pseudo-Polynomial?

Suppose `A=1,000,000,000`. It takes only about 30 bits to represent in binary, yet direct DP requires **one billion states**. Time `O(mA)` is polynomial in the **numeric value A**, not polynomial in the **number of bits representing A**.

Therefore the algorithm is **pseudo-polynomial**, not strongly polynomial in binary input size.

Practical consequences:

- Easy to apply when A is modest and m is moderate.
- Consumes excessive RAM/time when A is huge, even with very few denominations.
- When A is huge with special coin structure, explore other algorithms/transformations instead of allocating an array of size A+1.

### 7.2. When There Are Many Denominations

In the unlimited variant, **duplicate denominations can be removed** because repeating a value changes neither the solution set nor the optimal coin count. Denominations `d>A` can also be discarded for a fixed target A because they cannot appear in a solution summing to A.

Sorting denominations is not required for DP correctness; it mainly helps with deduplication, minor pruning, or fixing tie-breaking order.

### 7.3. Reducing the Problem via Greatest Common Divisor

Let `g=gcd(d_1,\ldots,d_m)`. Every sum formable from the coins is divisible by g. Thus if `A` is not divisible by g, **no solution exists**.

For instance, `D=[4,6]` has `g=2`. Odd target 7 cannot be made.

If `g` divides A, we can divide **all denominations and A** by g without changing the optimal coin count. Example:

```text
D = [4,6], A = 8
g = 2
Reduced problem: D' = [2,3], A' = 4
Solution: [2,2] in reduced units
Corresponding: [4,4] in original units
```

**However, `g|A` is only a necessary condition, not sufficient.** With `D=[4,6]`, `A=2` is divisible by g=2 yet 2 cannot be formed. Never return "solvable" based solely on a gcd check.

When there are no denominations, dividing all coins is undefined; handle `A=0` or no-solution directly.

## 8. Distinguishing "Unlimited" from "Bounded Coin Count"

This is a critical distinction in resource DP problems.

### 8.1. Unlimited (*Unbounded Coin Change*)

Each denomination can be used arbitrarily many times. Recurrence:

\[
dp[s]=\min_{d\le s}(dp[s-d]+1).
\]

When scanning `s` ascending, `dp[s-d]` may **already have used denomination d**, so adding another d is valid.

With `D=[1,3,4]`, `A=6`, picking `3+3` is valid because two coins of value 3 are allowed.

### 8.2. Bounded (*Bounded Coin Change*)

Suppose each coin type `d_i` has only `count_i` coins. Then we must add the constraint:

\[
0\le x_i\le count_i.
\]

Example:

```text
Denominations: [1, 3, 4]
Counts:        [2, 1, 1]
Amount:        6
```

In the unlimited version, `3+3` using 2 coins is optimal. But if only **one 3-coin** is available, that plan is **invalid**. Given the available stock, the best solution is:

```text
4 + 1 + 1 = 6
3 coins
```

The **bounded coin** problem shares the "minimum coins" objective yet has a **different feasible domain**. You cannot run the unbounded solver and check coin counts afterward expecting to stay optimal in general.

### 8.3. Bounded DP Using Separate Physical Coins

A straightforward approach treats **each physical coin** as a 0/1 item: each coin can be picked **at most once**.

For each coin of value c, update amounts in **descending** order:

```text
for each physical coin c:
    for sum from A down to c:
        if dp[sum-c] is reachable:
            dp[sum] = min(dp[sum], dp[sum-c]+1)
```

**Why descending?** If `sum` were updated ascending while processing one coin, a state newly created by that coin could immediately be reused for `sum+c`, counting a single physical coin **multiple times**. Descending order forces each coin to participate **at most once** per pass.

With `N=\sum_i count_i` physical coins, this takes `O(AN)` time and `O(A)` space when only the minimum coin count is needed.

### 8.4. Formulation by Denomination Type

Another formulation making the cap explicit is:

\[
dp[i][s]
=\text{minimum coins to make s using only types }1..i.
\]

For type i with denomination `d_i` and quantity `count_i`:

\[
dp[i][s]
=\min_{\substack{0\le t\le count_i\\td_i\le s}}
\left(dp[i-1][s-td_i]+t\right).
\]

This recurrence checks every valid copy count t of type i. It makes reconstruction easy by storing the chosen t at each state, though it can require more time/space than 1D DP.

**Warning on 1D traceback for bounded DP:** saving a simple `lastCoin[s]` array during descending 0/1 updates lets parent states be overwritten in subsequent passes. Backtracking parents without **stage** metadata can produce invalid plans (e.g., reusing a single coin). To reconstruct bounded solutions safely, use staged tables, immutable snapshots/pointers, or a traceback scheme with a separate proof.

### 8.5. Optimizing Large Coin Counts: Binary Splitting

If a denomination has many coins, iterating over each physical coin can be too slow. We can split `count_i` into bundles of sizes `1,2,4,\ldots` plus a remainder bundle, each representing a **0/1 choice**:

- A bundle of q coins of denomination d has **total value q·d**.
- If that bundle is selected, its **coin-count cost is q**, not 1.
- Scan amounts descending for each bundle, just like 0/1 knapsack.

Each type produces `O(log(count_i+1))` bundles, reducing runtime from `O(A\sum_i count_i)` to roughly `O(A\sum_i\log(count_i+1))` when implemented properly, excluding bundle construction overhead. Use a wide enough numeric type for `q·d` and skip bundles exceeding target A.

**Do not make this mistake:** grouping q coins into one bundle does not mean counting the bundle as **1 coin**. In the objective function, the bundle contributes **q coins**.

## 9. Java 17+: Complete Program

The program below is saved in **`MinCoinsDemo.java`**. It demonstrates:

- Greedy to exhibit the counterexample, **without claiming greedy is generally optimal**.
- Unlimited DP with a `dp` array and reconstruction of an optimal coin list.
- Bounded DP by processing each physical coin in 0/1 fashion.
- Unreachable amounts, amount 0, and empty denomination lists.
- Input validation preventing zero/negative coins and invalid amounts.

```java
import java.util.Arrays;
import java.util.Objects;

public class MinCoinsDemo {

    record Change(int minCoins, int[] chosen, int[] table) {
    }

    private static void validate(int[] denoms, int amount) {
        Objects.requireNonNull(denoms, "denoms");

        if (amount < 0) {
            throw new IllegalArgumentException("negative amount");
        }

        // The array needs amount + 1 cells, and INF=amount+1.
        if (amount == Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "amount too large for array DP");
        }

        for (int coin : denoms) {
            if (coin <= 0) {
                throw new IllegalArgumentException(
                        "coin values must be positive");
            }
        }
    }

    // Greedy is NOT always optimal. For illustration only.
    static int greedyCount(int[] denoms, int amount) {
        validate(denoms, amount);

        int[] sorted = denoms.clone();
        Arrays.sort(sorted);

        int remaining = amount;
        int used = 0;

        for (int i = sorted.length - 1; i >= 0; i--) {
            int take = remaining / sorted[i];
            used += take;
            remaining -= take * sorted[i];
        }

        return remaining == 0 ? used : -1;
    }

    // Unlimited quantity of each denomination.
    static Change minUnlimited(int[] denoms, int amount) {
        validate(denoms, amount);

        int INF = amount + 1;
        int[] dp = new int[amount + 1];
        int[] lastCoin = new int[amount + 1];

        Arrays.fill(dp, INF);
        dp[0] = 0;

        for (int sum = 1; sum <= amount; sum++) {
            for (int coin : denoms) {
                if (coin <= sum && dp[sum - coin] != INF) {
                    int candidate = dp[sum - coin] + 1;

                    if (candidate < dp[sum]) {
                        dp[sum] = candidate;
                        lastCoin[sum] = coin;
                    }
                }
            }
        }

        if (dp[amount] == INF) {
            return new Change(-1, new int[0], dp);
        }

        int[] chosen = new int[dp[amount]];
        int remaining = amount;

        for (int i = 0; i < chosen.length; i++) {
            int coin = lastCoin[remaining];
            chosen[i] = coin;
            remaining -= coin;
        }

        return new Change(dp[amount], chosen, dp);
    }

    // Bounded quantities. Each physical coin may be used once.
    // Returns the minimum count, or -1 if exact change is impossible.
    static int minBounded(
            int[] denoms, int[] counts, int amount) {

        validate(denoms, amount);
        Objects.requireNonNull(counts, "counts");

        if (denoms.length != counts.length) {
            throw new IllegalArgumentException(
                    "denominations/counts length mismatch");
        }

        int INF = amount + 1;
        int[] dp = new int[amount + 1];
        Arrays.fill(dp, INF);
        dp[0] = 0;

        for (int type = 0; type < denoms.length; type++) {
            if (counts[type] < 0) {
                throw new IllegalArgumentException(
                        "negative coin count");
            }

            int coin = denoms[type];

            // No exact solution needs more than amount/coin
            // physical coins of this denomination.
            int usable = Math.min(
                    counts[type], amount / coin);

            for (int copy = 0; copy < usable; copy++) {
                // Descending to avoid reusing this same coin.
                for (int sum = amount; sum >= coin; sum--) {
                    if (dp[sum - coin] != INF) {
                        dp[sum] = Math.min(
                                dp[sum],
                                dp[sum - coin] + 1);
                    }
                }
            }
        }

        return dp[amount] == INF ? -1 : dp[amount];
    }

    public static void main(String[] args) {
        int[] denoms = {1, 3, 4};
        int amount = 6;

        Change optimal = minUnlimited(denoms, amount);

        System.out.println("Denominations: "
                + Arrays.toString(denoms));
        System.out.println("Target: " + amount);
        System.out.println("Greedy count: "
                + greedyCount(denoms, amount));
        System.out.println("DP minimum: "
                + optimal.minCoins());
        System.out.println("DP coins: "
                + Arrays.toString(optimal.chosen()));
        System.out.println("DP table 0..6: "
                + Arrays.toString(optimal.table()));

        System.out.println("Unlimited [4, 6], amount 2: "
                + minUnlimited(new int[]{4, 6}, 2).minCoins());
        System.out.println("Unlimited [4, 6], amount 8: "
                + minUnlimited(new int[]{4, 6}, 8).minCoins());

        int[] counts = {2, 1, 1};
        System.out.println("Bounded counts [2, 1, 1], amount 6: "
                + minBounded(denoms, counts, 6));
        System.out.println("Bounded counts [2, 1, 1], amount 7: "
                + minBounded(denoms, counts, 7));

        System.out.println("Zero target: "
                + minUnlimited(denoms, 0).minCoins());
        System.out.println("Empty denominations, target 5: "
                + minUnlimited(new int[0], 5).minCoins());
    }
}
```

Run with JDK 17 or newer:

```bash
javac MinCoinsDemo.java
java MinCoinsDemo
```

**Exact standard output:**

```text
Denominations: [1, 3, 4]
Target: 6
Greedy count: 3
DP minimum: 2
DP coins: [3, 3]
DP table 0..6: [0, 1, 2, 1, 1, 2, 2]
Unlimited [4, 6], amount 2: -1
Unlimited [4, 6], amount 8: 2
Bounded counts [2, 1, 1], amount 6: 3
Bounded counts [2, 1, 1], amount 7: 2
Zero target: 0
Empty denominations, target 5: -1
```

### 9.1. Explaining Key Design Choices

- `Change` is a Java `record` bundling the minimum coin count, a chosen coin list, and the illustrative DP table. Records are a standard feature in Java 17.
- `validate` rejects negative amounts, nonpositive denominations, and `null` arrays. An empty denomination array **is allowed** to represent having no coins.
- `amount == Integer.MAX_VALUE` is rejected because `amount+1` for array size or sentinel `INF=amount+1` cannot be safely represented in `int`. **Even for A smaller than this**, allocation can still fail due to RAM limits; that is an inherent resource limit of amount-indexed DP.
- `INF=amount+1` exceeds the coin count of any valid solution, because every coin is at least 1, so summing to A cannot require more than A coins.
- `dp[0]=0`, while unreached amounts keep `INF`.
- When `dp[sum-coin]==INF`, do not add 1 to that state; this guard is essential so an **unreachable** state never becomes a valid candidate.
- When `candidate<dp[sum]`, both `dp` and `lastCoin` are updated. On ties, the old choice is preserved; the iteration order of denominations can affect **which plan is output**, without affecting the **optimal coin count**.
- Afterward, `chosen` is built by backtracking `lastCoin`. Its elements need not be sorted ascending/descending because coin order is not constrained.
- `greedyCount` sorts a **clone** of the denominations ascending and iterates descending. It never mutates the caller's array, and **carries no optimality guarantee** for general coin systems.
- `minBounded` accepts per-type counts and processes at most `min(count, amount/coin)` coins, since more cannot fit in a nonnegative sum totaling A.
- For each **physical coin**, the amount loop goes **descending** so one coin cannot be used twice in the same pass. In `minUnlimited`, the amount loop goes ascending because denominations may be reused.
- Coins are counted by **each coin used**, not by distinct denomination count.

### 9.2. Guarantees and Limitations of the Example

The demo program works with `int` amounts and denominations. Floating-point numbers are never used for currency. In financial systems, represent money as integers in the **smallest unit** (e.g., cents) or use exact decimal types when fractional units exist, avoiding `double` rounding surprises.

When A is huge, allocating an `A+1` array may be infeasible. Rejecting `Integer.MAX_VALUE` only prevents **index overflow**; it does not replace checking actual system RAM limits.

The methods return `-1` when no solution exists, and `0` when `A=0`. That is an intentional contract, not a claim that an unreachable positive amount uses 0 coins.

## 10. Testing with Representative Input Groups

The following cases should be tested explicitly:

| Denominations | Target | Optimal Result (unlimited) | Explanation |
| --- | ---: | ---: | --- |
| `[1,3,4]` | 6 | 2 | `3+3`; greedy uses 3 coins |
| `[1]` | 7 | 7 | Seven 1-coins |
| `[2,5]` | 3 | -1 | Cannot make exact 3 |
| `[4,6]` | 8 | 2 | `4+4` |
| `[4,6]` | 2 | -1 | gcd divides target, yet impossible |
| `[5,10]` | 0 | 0 | Empty selection |
| `[]` | 0 | 0 | Zero coins needed |
| `[]` | 5 | -1 | No coins available |
| `[7,7,1]` | 14 | 2 | Two 7-coins; duplicates do not change optimum |
| `[9,6,5,1]` | 11 | 2 | `6+5` |
| `[1,4,6]` | 8 | 2 | `4+4` |
| `[1,3,4]` | 2 | 2 | `1+1` |
| `[2]` | 7 | -1 | Cannot form an odd sum |
| `[2,3]` | 7 | 3 | `2+2+3` |

### 10.1. Verifying a Reconstructed Plan

If a function returns `minCoins=k` and `chosen`:

1. If `k=-1`, it must report **no solution** without returning a bogus plan.
2. If `k≥0`, we must have `chosen.length==k`.
3. Every value in `chosen` must belong to the valid denomination list.
4. The sum of values in `chosen` must equal A; compute the sum in a wider type during tests to avoid `int` overflow.
5. In the bounded version, occurrences of each denomination must not exceed its available count.
6. The value k must be minimum among all valid plans, not merely any valid plan.

### 10.2. Brute-Force / BFS Oracle for Small Inputs

For small A and m, you can try all valid coin-count combinations or run BFS over amounts to verify DP outputs:

- Graph has vertices `0,1,\ldots,A`.
- For each denomination d and amount s, add edge `s→s+d` if `s+d≤A`.
- Every edge has **cost 1 coin**.
- The shortest path from 0 to A has edge count equal to the minimum coin count.

BFS on this graph returns the exact same optimal coin count because all edges have unit weight. This serves as an independent test oracle and a helpful perspective on the DP.

If coin counts are bounded, state `s` alone cannot represent the **remaining coins per type**; you must expand the state or use a bounded solver, never run unlimited BFS and call it bounded.

## 11. Viewing the Problem as Shortest Path

In the unlimited version:

- Each vertex represents an achieved amount `s`.
- Each edge represents adding one coin d, moving from `s` to `s+d`.
- Every edge has **length/cost 1**.
- The goal is the shortest path from 0 to A.

Since `d>0`, every edge goes from a smaller amount to a larger one. The graph has natural topological order `0,1,\ldots,A` and **no directed cycles**. Bottom-up DP is literally computing shortest paths over this topologically ordered DAG.

There are two equivalent perspectives:

\[
dp[s]=\min_{d\le s}(dp[s-d]+1)
\]

and:

\[
dp[s+d]=\min(dp[s+d],dp[s]+1).
\]

The first "looks at the last coin" and iterates over target `s`. The second "pushes forward by adding a coin" from an already reached state. Because all denominations are positive, processing `s` in ascending order ensures forward-only transitions.

**Important connection:** a DP problem can sometimes be viewed as a graph problem. However, this **does not mean** every coin-change variant reduces to BFS on a single variable `s`. Quantity caps, per-type fees, or ordering constraints can require richer states.

### 11.1. Is BFS Better Than DP?

When all edges cost 1, BFS finds the fewest steps on the state graph. With `A+1` states and at most `m` outgoing edges per state, the general bound is `O(mA)` time and `O(A)` space.

BFS can terminate early once A is reached at a small depth, and reconstructs easily via vertex parent pointers. Bottom-up DP offers a simple loop without a queue, well suited when computing answers for many amounts from 0 to A.

Neither is universally faster: the two implementations of the same model can differ in visited states and constant-factor overhead.

## 12. Distinguishing Minimum Coins from Counting Ways

A very common mistake in coin-change DP is replacing **min** with **adding counts** without rethinking state semantics.

### 12.1. Minimum Coins

Objective:

\[
\min\sum_i x_i.
\]

DP:

\[
dp[s]=\min_{d\le s}(dp[s-d]+1).
\]

The answer is **an integer representing the minimum number of coins**.

### 12.2. Counting Combinations (Order Ignored)

When asked how many ways unlimited denominations can sum to A, with `[1,3]` equivalent to `[3,1]`, one can use:

```text
ways[0] = 1

for each denomination coin:
    for sum from coin to A:
        ways[sum] += ways[sum-coin]
```

Here:

- `ways[s]` is a **count of ways**, not a coin count.
- **Addition** is used, not min.
- The outer loop is **denominations** and the inner loop is **ascending** amount, counting each combination in a canonical order while allowing repeated coins.
- If duplicate denominations in input represent the same type, deduplicate first; never process the same denomination twice and accidentally overcount combinations.

With `[1,3,4]`, `A=6`, "minimum coins" returns `2`; "counting combinations" returns a different count. The two problems have different state meanings and operators despite sharing target A.

### 12.3. Counting Ordered Sequences

If `[1,3]` and `[3,1]` count as two distinct sequences, the recurrence becomes:

```text
ways[0] = 1

for sum from 1 to A:
    for each coin with coin <= sum:
        ways[sum] += ways[sum-coin]
```

Loop order determines **counting semantics**. Never copy way-counting code into a min-coins problem while overlooking this distinction.

### 12.4. Overflow in Counting

The number of change combinations grows rapidly and can exceed `int` or `long`, whereas the minimum coin count for A with positive coins is always at most A when reachable. Counting problems often require modulo arithmetic or `BigInteger`; never apply min-coins types and sentinels blindly to counting problems.

## 13. Changing the Objective: Transaction Fees, Distinct Types, Weights

Suppose a coin of denomination d has a **fee** `cost(d)` different from 1. If the goal is **minimizing total fee**, the recurrence becomes:

\[
dp[s]=\min_{d\le s}
\left(dp[s-d]+cost(d)\right),
\]

under clear assumptions and fee rules (e.g., nonnegative fees and history-independent coin choices).

This is a **minimum cost** variant, not necessarily matching minimum coin count. If fees vary with usage count, previously used denominations, or transaction order, extra state information is needed.

If the goal is **fewest distinct denominations**, you cannot simply replace `+1` in `dp[s]` because adding a coin of type d has cost **0 or 1** depending on whether d already appeared earlier. In that case, you must model the set of used denominations or design a different algorithm based on the constraints.

If each coin can be used **at most once**, it is 0/1; if each type has a cap, it is bounded; if unlimited, it is unbounded. These three variants have different **feasible domains**, even though all can write the objective `min \sum_i x_i`.

## 14. Additional Optimizations When A Is Large

The `O(mA)` algorithm is a reliable starting point, though not always suitable when `A` is huge.

### 14.1. Removing Unnecessary Denominations

For fixed target A and positive denominations, coins `d>A` cannot be used and can be filtered out before DP. Deduplicating denominations in the unlimited version also leaves the optimum unchanged.

If output requires preserving per-type identities despite equal values, deduplicating can drop specific type choices; check output contracts before deduplicating.

### 14.2. GCD Scaling

If `g=gcd(D)` and `g|A`, replace denominations with `d/g` and target with `A/g`, shrinking the state table by a factor of g. If `g` does not divide A, report no solution immediately.

This is a safe optimization because dividing by a positive integer g preserves integer equations and coin counts.

### 14.3. Choosing Algorithms Based on Coin-System Structure

For systems proven **canonical**, greedy can be fast with minimal memory. For an arbitrary coin set without such a proof, use an algorithm that covers all valid combinations.

Under special constraints (few coin types, huge amounts, quantity limits, multiple queries, one large denomination relative to A), number-theoretic optimizations, residue-class states, min-plus methods, or specialized data structures may apply. Each requires problem-specific proof; there is no universal trick turning every input into `O(log A)`.

### 14.4. Multiple Queries for the Same D

If there are multiple amount queries `A_1,A_2,\ldots,A_q` with the **same denomination list**, compute DP once up to:

\[
A_{\max}=\max_i A_i,
\]

then answer each query via `dp[A_i]` in `O(1)` after preprocessing. Total cost is `O(mA_{\max}+q)` time and `O(A_{\max})` space.

Here preprocessing cost amortizes across queries. If denominations or quantity limits change between queries, the old DP table is no longer automatically valid.

## 15. Common Mistakes

1. **Applying greedy to arbitrary coin systems**; `[1,3,4]` with `A=6` is a counterexample.
2. **Confusing coin count with denomination count**; using one coin type does not imply using few coins.
3. **Initializing `dp[s]=0` for all s**; fails to distinguish unreachable states from amount 0.
4. **Forgetting `dp[0]=0`**, leaving all transitions without a valid base.
5. **Adding 1 to INF** without checking; with large sentinels this can overflow and create bogus solutions.
6. **Allowing 0 or negative denominations** in a 1D positive-amount DP, breaking dependency order.
7. **Forgetting coins can repeat** in the unlimited variant; do not treat each type as a single coin.
8. **Scanning amount ascending per physical coin in bounded DP**, allowing one coin to be reused multiple times.
9. **Using descending 0/1 loops per type in unlimited DP** while expecting unlimited reuse.
10. **Omitting `lastCoin` yet trying to reconstruct a plan** from `dp[A]` alone.
11. **Backtracking bounded DP solely from overwritable 1D parents**, yielding plans exceeding available coin counts.
12. **Assuming every amount is reachable** when denomination 1 is missing.
13. **Thinking `gcd(D)|A` is sufficient**; `D=[4,6],A=2` disproves it.
14. **Failing to distinguish A=0 from unreachable A>0**; answers are 0 in the first case and -1 in the second.
15. **Counting combinations instead of finding min** simply because both are called "coin change".
16. **Mixing up loop order in way-counting**, swapping combinations with permutations.
17. **Overlooking huge A**, causing DP arrays to exceed available RAM.
18. **Sorting input denominations while forgetting to keep counts paired** in bounded DP.
19. **Using floating-point numbers for exact minimum change**, inviting rounding errors in equality checks.
20. **Claiming a single reconstructed plan is "the unique optimal plan"** when multiple optimal plans with the same coin count may exist.

## 16. Coin Change Design Checklist

Before coding, answer:

1. Is the goal **fewest coins**, lowest total fee, fewest distinct denominations, or counting ways?
2. Must we form **exact** A, or is returning change/remainder allowed?
3. Is each denomination **unlimited** or capped by a specific stock count?
4. Are denominations positive integers and the target nonnegative?
5. Can duplicate denominations appear? If so, are duplicates equivalent or distinct identities?
6. Must output return **coin count**, **one plan**, or **all optimal plans**?
7. When multiple answers tie in coin count, is a specific tie-breaking order required?
8. When A cannot be formed, should the API return `-1`, `Optional`, an exception, or a status object?
9. How large are A and the query count? Is `O(A)` RAM available?
10. Does the coin system have a proven structure permitting greedy?
11. Do tests cover target 0, empty array, impossible targets, duplicates, coins > A, and bounded supplies?
12. If using 1D bounded DP, are the scan direction and reconstruction mechanism proved correct?

## 17. Self-Check Exercises

**Exercise 1 — Greedy counterexample.** Given denominations `[1,3,4]`, target 6. Trace greedy and DP; record coin counts, chosen coins, and explain why greedy fails.

**Exercise 2 — DP table.** With `D=[1,3,4]`, compute `dp[0],dp[1],\ldots,dp[7]`. At `s=6`, list all candidates from coins 1, 3, and 4.

**Exercise 3 — Unreachable targets.** With `D=[4,6]`, determine results for `A=2`, `A=7`, `A=8`. Which case does gcd rule out, and why is it not sufficient?

**Exercise 4 — Reconstruction.** Given `dp[6]=2`, `lastCoin[6]=3`, `lastCoin[3]=3`, reconstruct a plan. Why does the traceback loop terminate?

**Exercise 5 — Bounded vs. unlimited.** With denominations `[1,3,4]` and counts `[2,1,1]`, find the minimum coins for A=6 and A=7. Compare A=6 with the unlimited case.

**Exercise 6 — Scan direction.** Why must 0/1 DP scan amounts descending when processing a physical coin? What can go wrong if it scans ascending?

**Exercise 7 — Complexity.** With `m=20` denominations and `A=100000`, roughly how many `(sum,coin)` checks does basic DP perform? How many array cells are needed? Why is `O(mA)` called pseudo-polynomial?

**Exercise 8 — Different objective.** A problem asks for the number of order-independent ways to make A. Why can't we use `dp[s]=min(dp[s-c]+1)` to count? What loop order does combination counting use?

**Exercise 9 — GCD reduction.** Given `D=[6,10,14]` and `A=30`. Compute gcd, reduce denominations/amount, and give a valid change plan. Can gcd alone determine the optimal coin count?

**Exercise 10 — Multiple queries.** Given a fixed coin system and 10,000 amount queries at most 50,000. Do we need to recompute `dp` from scratch for each query? Describe the preprocessing strategy and complexity.

**Exercise 11 — Testing.** Design a randomized test for small positive denominations with A≤30 comparing DP against BFS on the amount graph. What extra checks are needed if the function returns the chosen coin list?

**Exercise 12 — Binary bundles.** With 13 coins of denomination 5 in bounded DP, counts can split into bundles 1, 2, 4, 6. What are the monetary value and coin-count cost of a 4-coin bundle? Why can't that bundle count as one coin?

### Suggested Answers

1. Greedy `4+1+1` needs 3 coins; DP `3+3` needs 2 coins. Picking the largest coin first leaves remainder 2 requiring two 1-coins.
2. `dp[0..7]=[0,1,2,1,1,2,2,2]`; at s=6, candidates are `dp[5]+1=3`, `dp[3]+1=2`, `dp[2]+1=3`.
3. A=2: -1; A=7: -1; A=8: 2 coins `4+4`. With gcd=2, odd A=7 is rejected immediately; A=2 is divisible by gcd yet still unreachable.
4. Pick 3 at s=6, then 3 at s=3, reaching 0 and yielding `[3,3]`. Each step subtracts a positive coin, strictly reducing the remaining amount.
5. Bounded A=6 needs 3 coins `4+1+1`; A=7 needs 2 coins `3+4`. Unlimited A=6 needs only 2 coins `3+3`, but bounded has only one 3-coin.
6. Descending scans prevent states just created at lower amounts from being reused within the **same coin's** pass; ascending can reuse one coin multiple times.
7. Roughly `mA=2,000,000` candidate checks; DP table has `A+1=100001` cells (plus reconstruction array if needed). A takes `O(log A)` bits to encode, while states scale linearly with the **numeric value A**.
8. The min recurrence finds a single optimal value, not solution counts. Combination counting uses `ways[0]=1`, **denominations in the outer loop**, **ascending amount in the inner loop**, and sums counts.
9. `gcd(6,10,14)=2`; reduced `D'=[3,5,7]`, `A'=15`. One plan `10+10+10=30` uses 3 coins (or `6+10+14=30`). gcd gives a necessary divisibility condition, not the optimal coin count.
10. Compute DP once up to `Amax=50000` in `O(mAmax)` preprocessing time and `O(Amax)` space; then answer each query in `O(1)`, totaling `O(q)` extra time.
11. Generate short positive denomination arrays and small targets, run DP and BFS on identical inputs; check matching coin counts and unreachable states. For reconstructed plans, verify length, total value, valid denominations, and per-type bounds if bounded.
12. A bundle of four 5-coins has **value 20** and **coin cost 4**. Counting the bundle's cost as 1 corrupts the objective function.

## Takeaways

With **positive integer** denominations and **unlimited coin supply**, the **minimum coin change** problem defines `dp[s]` as the **fewest coins needed to form exact amount s**. Initialize `dp[0]=0`, mark unreached amounts as `INF`, and apply:

\[
dp[s]=\min_{d\le s,\ dp[s-d]\ne INF}(dp[s-d]+1).
\]

Computing in ascending amount order takes `O(mA)` time and `O(A)` space; store `lastCoin` if a plan must be reconstructed. **Greedy is not generally valid**, as shown by `[1,3,4]` with A=6. When denominations have bounded counts, use bounded/0/1 DP with the appropriate update order. Always distinguish **minimum coins** from **counting ways**, handle A=0 and unreachable targets, validate positive denominations and RAM limits, and remember that DP over A is **pseudo-polynomial**.
