# Greedy Coin Change and Counterexamples on Coin Systems

**Minimum coin change** is the problem of finding the **fewest coins** that sum to an exact target amount from a denomination system. A natural approach to think of is **greedy**: take the coin with the largest value that still fits within the remaining amount, and repeat. However, the coin with the largest value **is not always a choice that appears in an optimal solution**.

The key example: with denomination system **{1, 3, 4}** and amount **6**, greedy takes `4+1+1` (3 coins), whereas `3+3` uses only **2 coins**. This is a counterexample proving greedy **is not always correct** for arbitrary coin systems.

This lesson analyzes the specification, how greedy works, proves when it is correct, how to find counterexamples, and **dynamic programming** to cross-check optimal solutions. The Java 17+ example compiles and runs with deterministic output.

## 1. Problem Specification

Given a system of distinct positive integer denominations `D={d1,d2,...,dm}` and a non-negative integer amount `A`. In the basic variant:

- Each denomination may be used an **unlimited number of times (unbounded)**.
- We must form the **exact sum A**, neither underpaying nor overpaying.
- The goal is to **minimize the total number of coins**; the order in which coins are picked does not affect the solution's value.
- If there is no way to form total A, the result is **no solution**.
- For `A=0`, the empty solution (0 coins) is optimal.

Written as integer optimization: find non-negative integers `x1,...,xm` minimizing `x1+...+xm`, subject to `d1*x1+...+dm*xm=A`.

**Distinction:** minimizing "coin count" differs from minimizing "number of distinct denominations used," "transaction fee," or "counting the number of ways to make change." If the quantity of each denomination is limited, the problem becomes **bounded coin change** and requires tracking inventory constraints.

If a denomination **1** exists, every non-negative integer amount can be represented. Yet that only guarantees **existence of a solution**, not that greedy finds the **fewest coins**.

## 2. The Greedy Coin Change Algorithm

Sort denominations from largest to smallest. For each denomination `d`, take as many `d`-coins as the remaining amount allows. Let `remaining` be the unpaid remainder:

```text
take = floor(remaining / d)
remaining = remaining - take * d
```

At termination, if `remaining=0`, the selected list is a **valid way to make change**. If `remaining>0`, **the greedy selection specifically failed**; the original problem might still have a solution.

```text
ALGORITHM GREEDY_CHANGE(D, A)
    REQUIRE every denomination is a positive distinct integer
    REQUIRE A >= 0
    SORT D BY descending denomination

    remaining <- A
    chosen <- empty list

    FOR EACH denomination d IN D DO
        take <- FLOOR(remaining / d)
        APPEND d TO chosen EXACTLY take TIMES
        remaining <- remaining - take * d
    END FOR

    IF remaining = 0 THEN RETURN chosen
    ELSE RETURN NONE
END ALGORITHM
```

**Invariant:** `sum(chosen)+remaining=A` and `remaining>=0`. Since `take*d<=remaining`, every update preserves the invariant. When `remaining=0`, the sum of chosen coins equals A.

This invariant **only proves validity**, not **coin-count optimality**. That is where a greedy-choice argument is still required.

### Example: Changing 63 with {1, 5, 10, 25}

| Denomination | Amount before step | Coins taken | Remaining |
| ---: | ---: | ---: | ---: |
| 25 | 63 | 2 | 13 |
| 10 | 13 | 1 | 3 |
| 5 | 3 | 0 | 3 |
| 1 | 3 | 3 | 0 |

Result `[25,25,10,1,1,1]`: total amount 63, using **6 coins**. For this amount, the result is also optimal. However, **one successful example does not prove greedy succeeds for all amounts on that system**, much less for all coin systems.

## 3. First Counterexample: {1, 3, 4} and Amount 6

```text
D = {1, 3, 4}, A = 6

Greedy:
6 -> take 4, 2 remaining
2 -> take 1, 1 remaining
1 -> take 1, 0 remaining
Result: 4 + 1 + 1 = 6, uses 3 coins.

Optimal:
6 = 3 + 3, uses 2 coins.
```

The two-coin solution is genuinely **optimal** because there is no denomination 6 to pay with 1 coin. Picking 4 up front forces paying the remainder 2 with two 1-coins, whereas picking 3 allows finishing with one 3-coin.

**Algorithmic significance:** greedy made a **locally valid** choice, yet that choice eliminated the best solution to the global problem.

With the same coin system and `A=8`, greedy picks `4+4` (2 coins) and **is optimal**. This shows a **non-canonical** system still has amounts where greedy returns the optimal answer. Refuting "always optimal" takes only **one counterexample**; proving "always optimal" requires an argument valid for **all amounts in the problem domain**.

## 4. Second Counterexample: A Solution Exists Yet Greedy Reports Failure

Consider `D={4,6}`, `A=8`:

```text
Greedy:
    Take 6, 2 remaining.
    No denomination <= 2 remains.
    Returns NONE.

Correct change:
    4 + 4 = 8, uses 2 coins.
```

Because there is no 1-coin, greedy can **get stuck on a remainder**. Yet the problem still has a solution. Returning `NONE` from greedy **is insufficient** to conclude the coin system cannot represent the given amount.

With the same system and `A=5`, there truly is **no solution**: every coin is even, so an odd sum 5 is impossible. Having `gcd(D)` divide A is a **necessary** condition. Yet it is **not a sufficient condition** for non-negative sums: `gcd(4,6)=2` divides 2, yet amount 2 cannot be formed using coins 4 and 6.

**Three cases must be kept separate:** greedy finds the true optimum; greedy yields a suboptimal solution or gets stuck despite a solution existing; and the problem is genuinely infeasible.

## 5. When Is a Coin System Called Canonical?

A coin system is **canonical** for minimum coin change when picking the largest denomination fitting within the remainder **always** leads to the minimum number of coins for every amount in the domain on which the system is defined.

- `{1,3,4}` is non-canonical because of amount 6.
- `{1,2,4,8}` belongs to a class of canonical systems with a clean proof.
- Having denominations sorted ascending or containing a 1-coin is **insufficient** to conclude a system is canonical.

### Proof for Power Systems

Let `b` be an integer at least 2 and consider `D={1,b,b²,...,b^k}`. Each denomination has unlimited supply.

**Exchange argument:** if a solution contains at least `b` coins of denomination `b^i` with `i<k`, we can replace those `b` coins with **one coin `b^(i+1)`** without changing the total amount:

```text
b copies of b^i = 1 copy of b^(i+1)
Number of coins decreases by b - 1 > 0.
```

Hence in an optimal solution, for every denomination **smaller than the largest denomination**, the count of coins must lie in `0..b-1`; if more were used, an exchange would reduce the coin count.

Those counts are precisely the **digits in the base-b representation** of the amount, so they are uniquely determined by the remainder after subtracting the largest coins. The greedy algorithm also takes as many `b^k` coins as possible, then takes the digits of the remainder at lower powers. It matches the canonical form of every optimal solution, so **greedy is optimal for all A≥0** on this system.

Example `b=2`, `D={1,2,4,8}`, `A=14`: binary representation `1110` gives `14=8+4+2`, i.e., **3 coins**.

**Do not generalize carelessly.** This proof relies strictly on each successive denomination being **b times** the previous one. It does not automatically prove canonicity for `{1,5,10,25}` or arbitrary coin systems.

## 6. Greedy-Choice Property vs. Optimal Substructure

Two properties are commonly used when proving algorithm optimality:

1. **Optimal substructure:** if an optimal solution for amount A chooses coin d, the remaining coins must form an optimal change for A-d. If the remainder were suboptimal, replacing it with a better plan would reduce total coin count.
2. **Greedy-choice property:** there exists an optimal solution whose **first choice** is the **largest available coin not exceeding the remaining amount**.

The first property holds for unbounded coin change in general; the second property **does not hold** for every system.

With `D={1,3,4}, A=6`, the remainder after taking 4 is 2. Optimal change for remainder 2 is `1+1`, yet the total coin count of `4+(1+1)` is still **3**, more than `3+3` (2 coins). Thus, even though the remainder was solved optimally, the **first coin choice was wrong**.

When designing a greedy algorithm, one must prove any optimal solution can be **exchanged** into one using the greedy choice **without increasing cost**. For power systems, swapping `b` small coins for one larger coin achieves this. For arbitrary systems, no analogous swap may exist.

## 7. Dynamic Programming: Exact Solution for Arbitrary Coin Systems

Let `dp[s]` be the **minimum number of coins** to form exact sum s, or `UNREACHABLE` if no way exists.

`dp[0]=0`. For `s≥1`, any non-empty way to make s must use some last coin d. The remainder is `s-d`. Therefore:

```text
dp[s] = 1 + MIN(dp[s-d])
        over all denominations d <= s
        where dp[s-d] is reachable

If none is reachable:
    dp[s] = UNREACHABLE
```

Pseudocode:

```text
ALGORITHM OPTIMAL_CHANGE_DP(D, A)
    REQUIRE A >= 0 and every denomination > 0
    dp[0] <- 0
    dp[1..A] <- UNREACHABLE

    FOR s FROM 1 TO A DO
        FOR EACH coin d IN D DO
            IF d <= s AND dp[s-d] is reachable THEN
                candidate <- dp[s-d] + 1
                IF dp[s] is unreachable OR candidate < dp[s] THEN
                    dp[s] <- candidate
                    pick[s] <- d
                END IF
            END IF
        END FOR
    END FOR

    IF dp[A] is unreachable THEN
        RETURN NONE
    END IF

    Reconstruct a solution using pick from A down to 0.
    RETURN (dp[A], chosen denominations)
END ALGORITHM
```

### Why Is DP Optimal?

Prove by induction on s. For s=0, using 0 coins is right. Assume all states smaller than s are already optimal or accurately marked unreachable. Every non-empty way to form s has some last coin d; the remainder forms s-d. By the inductive hypothesis, at least `dp[s-d]` coins are needed for the remainder. Inspecting **all** valid denominations d and taking the minimum covers every possible last coin. Hence dp[s] is optimal; if no prior state is reachable, s has no solution.

With m denominations and target A, 1D DP takes **O(A·m) time** and **O(A) space** for states and reconstruction, plus the output coin list. This is **pseudo-polynomial time**: it depends on the **numeric value A**, not only the number of digits representing A. If A is very large, the dp array may not fit in RAM even though the algorithm is exact.

## 8. Comparison Across Important Cases

| Denominations | Target | Greedy | True optimum |
| --- | ---: | --- | --- |
| `{1,2,4,8}` | 14 | `8+4+2` = 3 coins | 3 coins; proved for power system. |
| `{1,3,4}` | 6 | `4+1+1` = 3 coins | `3+3` = 2 coins. |
| `{1,3,4}` | 8 | `4+4` = 2 coins | 2 coins. |
| `{4,6}` | 8 | Stuck at remainder 2, returns NONE | `4+4` = 2 coins. |
| `{4,6}` | 5 | Returns NONE | Genuinely infeasible. |
| `{1,5,10,25}` | 63 | `25+25+10+1+1+1` = 6 coins | 6 coins for this target. |
| Any valid system | 0 | Empty list | 0 coins. |

In problems requiring only the **number of coins**, greedy can compute the count of each type by integer division without emitting every coin individually. When denominations are already sorted, the calculation needs **O(m)** time and **O(1)** extra memory. If denominations must be sorted first, add O(m log m) time; if emitting K coins into a list, add **O(K)** time and output memory. Do not conflate the cost of counting per denomination with the cost of **printing or storing the entire solution**.

## 9. Java 17+: Running and Comparing Both Algorithms

The program implements separately:

- `greedy`: sorts denominations ascending on a copy, iterates backward from largest to smallest, picks the maximum count of the current coin; no backtracking.
- `optimalDP`: evaluates every denomination as the last coin for each sum s and reconstructs an optimal solution via the `pick` array.
- `Optional<Change>`: distinguishes having a solution from finding none. `Change` holds the coin count and the list of coins.

The code rejects zero or negative denominations, duplicates, an empty denomination array, and negative amounts. DP also rejects `amount=Integer.MAX_VALUE` because `amount+1` would overflow `int`. For other very large amounts, ensure sufficient RAM before allocating DP arrays.

Create file **`GreedyCoinChangeDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public class GreedyCoinChangeDemo {
    record Change(int count, List<Integer> coins) {}

    private static int[] normalized(int[] denominations) {
        Objects.requireNonNull(denominations, "denominations");
        if (denominations.length == 0) {
            throw new IllegalArgumentException("No denominations");
        }

        int[] sorted = denominations.clone();
        Arrays.sort(sorted);

        for (int i = 0; i < sorted.length; i++) {
            if (sorted[i] <= 0 ||
                    (i > 0 && sorted[i] == sorted[i - 1])) {
                throw new IllegalArgumentException(
                        "Denominations must be positive and distinct");
            }
        }
        return sorted;
    }

    public static Optional<Change> greedy(int[] denominations,
                                          int amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        int[] sorted = normalized(denominations);
        int remaining = amount;
        List<Integer> used = new ArrayList<>();

        for (int i = sorted.length - 1; i >= 0; i--) {
            int coin = sorted[i];
            int take = remaining / coin;
            for (int j = 0; j < take; j++) {
                used.add(coin);
            }
            remaining -= take * coin;
        }

        if (remaining != 0) {
            return Optional.empty();
        }
        return Optional.of(new Change(used.size(), List.copyOf(used)));
    }

    public static Optional<Change> optimalDP(int[] denominations,
                                             int amount) {
        if (amount < 0 || amount == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid amount for DP");
        }
        int[] sorted = normalized(denominations);
        int[] dp = new int[amount + 1];
        int[] pick = new int[amount + 1];
        Arrays.fill(dp, -1);
        dp[0] = 0;

        for (int sum = 1; sum <= amount; sum++) {
            for (int i = sorted.length - 1; i >= 0; i--) {
                int coin = sorted[i];
                if (coin > sum || dp[sum - coin] == -1) {
                    continue;
                }
                int candidate = dp[sum - coin] + 1;
                if (dp[sum] == -1 || candidate < dp[sum]) {
                    dp[sum] = candidate;
                    pick[sum] = coin;
                }
            }
        }

        if (dp[amount] == -1) {
            return Optional.empty();
        }

        List<Integer> used = new ArrayList<>();
        for (int remaining = amount; remaining > 0;
                remaining -= pick[remaining]) {
            used.add(pick[remaining]);
        }
        return Optional.of(new Change(dp[amount], List.copyOf(used)));
    }

    private static String show(Optional<Change> result) {
        if (result.isEmpty()) {
            return "none";
        }
        Change change = result.get();
        return change.count() + " " + change.coins();
    }

    public static void main(String[] args) {
        int[] powers = {1, 2, 4, 8};
        System.out.println("powersGreedy=" + show(greedy(powers, 14)));
        System.out.println("powersOptimal=" + show(optimalDP(powers, 14)));

        int[] noncanonical = {1, 3, 4};
        System.out.println("counterGreedy=" +
                show(greedy(noncanonical, 6)));
        System.out.println("counterOptimal=" +
                show(optimalDP(noncanonical, 6)));
        System.out.println("eightGreedy=" +
                show(greedy(noncanonical, 8)));
        System.out.println("eightOptimal=" +
                show(optimalDP(noncanonical, 8)));

        int[] withoutOne = {4, 6};
        System.out.println("gapGreedy=" +
                show(greedy(withoutOne, 8)));
        System.out.println("gapOptimal=" +
                show(optimalDP(withoutOne, 8)));
        System.out.println("impossibleGreedy=" +
                show(greedy(withoutOne, 5)));
        System.out.println("impossibleOptimal=" +
                show(optimalDP(withoutOne, 5)));

        int[] common = {1, 5, 10, 25};
        System.out.println("commonGreedy=" +
                show(greedy(common, 63)));
        System.out.println("commonOptimal=" +
                show(optimalDP(common, 63)));
        System.out.println("zeroGreedy=" +
                show(greedy(noncanonical, 0)));
        System.out.println("zeroOptimal=" +
                show(optimalDP(noncanonical, 0)));
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac GreedyCoinChangeDemo.java
java GreedyCoinChangeDemo
```

**Exact output:**

```text
powersGreedy=3 [8, 4, 2]
powersOptimal=3 [8, 4, 2]
counterGreedy=3 [4, 1, 1]
counterOptimal=2 [3, 3]
eightGreedy=2 [4, 4]
eightOptimal=2 [4, 4]
gapGreedy=none
gapOptimal=2 [4, 4]
impossibleGreedy=none
impossibleOptimal=none
commonGreedy=6 [25, 25, 10, 1, 1, 1]
commonOptimal=6 [25, 25, 10, 1, 1, 1]
zeroGreedy=0 []
zeroOptimal=0 []
```

**Explanation of test runs:**

- `powers`: both algorithms return 3 coins; the power system has a general correctness proof.
- `counter`: greedy is suboptimal for `{1,3,4}` and 6; DP returns `3+3`.
- `eight`: the same non-canonical system, yet at target 8 greedy is still optimal.
- `gap`: greedy fails to find a solution because it took 6; DP still finds `4+4`.
- `impossible`: both return `none`; only DP's result proves infeasibility for the unbounded problem.
- `common`: both return 6 coins for amount 63; this single result does not replace a proof for all amounts.
- `zero`: returning 0 coins and an empty list is correct.

**Actual code costs:** `normalized` clones and sorts m denominations, using O(m) memory and O(m log m) time. `greedy` also needs O(K) to store K output coins. `optimalDP` uses two arrays of length A+1 and the solution list, needing O(A+K) memory; state transitions take O(A·m) time. Building the coin list in `main` is for illustration and should be skipped if an application only needs the count.

The original `denominations` array **is not reordered** because the function works on `clone()`. For `amount=0`, DP has only the base state, reconstruction skips looping, and returns 0 coins. The value `-1` is merely the **unreachable** sentinel in the dp table, not a valid coin count.

## 10. How to Test Whether a Coin System Is Canonical

To **find counterexamples**, use DP as the reference across many amounts in a finite range:

```text
ALGORITHM FIND_COUNTEREXAMPLE(D, LIMIT)
    FOR A FROM 0 TO LIMIT DO
        greedyResult <- GREEDY_CHANGE(D, A)
        optimalResult <- OPTIMAL_CHANGE_DP(D, A)

        IF optimalResult exists AND (
            greedyResult does not exist OR
            LENGTH(greedyResult) > LENGTH(optimalResult)
        ) THEN
            RETURN A
        END IF
    END FOR

    RETURN "No counterexample found up to LIMIT"
END ALGORITHM
```

**Keep the conclusion within scope:** if an amount is found where greedy uses more coins than DP (or greedy fails while DP succeeds), the system is **non-canonical**. If **no** counterexample is found in a finite range, we only know greedy agrees within the tested range; proving correctness for **all A** requires a theorem or a sufficiently strong characterization criterion.

A solid test suite should include amounts just before/after large denominations, cases needing multiple small coins, systems without a 1-coin, amount 0, and invalid denomination inputs.

## 11. Variants and Solution Choices

| Problem | Characteristics | Solution approach |
| --- | --- | --- |
| Minimum coins with unlimited supply | Each denomination usable any number of times | Greedy **only if proved for the system**, or O(A·m) DP. |
| Limited supply per denomination | Cannot exceed stocked coin counts | DP/search with bounded-supply state; do not apply unbounded DP directly. |
| Each coin usable at most once (0/1) | Each coin is a distinct individual object | 0/1 DP with descending capacity updates. |
| Count number of ways to make change | Maximize/count combinations instead of minimizing coins | DP summing counts rather than taking min. |
| Coins with fees or weights | Cost per coin need not equal 1 | Optimize **total cost**; picking largest denomination loses alignment with objective. |
| Amounts with decimal fractions | Floating-point errors can skew comparisons | Convert to integer smallest currency units or use exact decimal arithmetic. |

For huge targets, O(A) array DP can exhaust memory even when the answer is small. Then one must exploit special denomination structure, switch algorithms, or adjust problem limits. **Correctness of DP does not imply it is always resource-efficient.**

## 12. Common Mistakes

1. **"Taking the largest coin always uses the fewest coins."** False for `{1,3,4}`, A=6.
2. **"Having a 1-coin makes greedy always right."** A 1-coin only ensures A can always be represented.
3. **"Greedy returning NONE means no solution exists."** False for `{4,6}`, A=8.
4. **"If the sum matches, the solution is optimal."** Matching the sum proves validity, not minimum coin count.
5. **"Optimal substructure suffices for greedy."** You still need to prove the greedy choice is safe.
6. **Forgetting supply limits.** When denominations have finite stock, coins cannot be reused arbitrarily.
7. **Mishandling A=0.** The optimal solution is an empty list and 0 coins, not NONE.
8. **Accepting 0 or negative denominations.** Division by 0 breaks; negative values break remainder reduction.
9. **Using `double` for exact fractional currency.** Precision error can corrupt comparisons; convert to integer minor units when appropriate.
10. **Using `dp[s]=0` to mark unreachable.** 0 is the valid coin count for sum 0; use a dedicated sentinel.
11. **Forgetting `pick` when reconstructing the solution.** The minimum-count table alone does not record which coins were chosen without backtracking/storing choices.
12. **Reporting O(m) for code that also sorts denominations and emits K coins.** Include O(m log m) and O(K).
13. **Saying "tested up to 100 so the system is canonical."** Finite testing does not automatically prove all amounts.
14. **Confusing infeasibility with suboptimality.** Greedy can find a valid yet suboptimal solution, or get stuck despite another solution existing.

## 13. Exercises with Answers

**Exercise 1.** With `D={1,3,4}`, A=6, why does greedy fail? **Answer:** greedy picks `4+1+1` (3 coins), whereas `3+3` is 2 coins, and no 6-coin exists so 2 coins is optimal.

**Exercise 2.** With the same D and A=8, does greedy fail? **Answer:** no; `4+4` uses 2 coins, and no 8-coin exists so it is optimal.

**Exercise 3.** With `D={4,6}`, A=8, greedy reports NONE. Is concluding infeasibility correct? **Answer:** no; `4+4` works.

**Exercise 4.** With `D={1,7,10}`, A=14, compare greedy and optimal. **Answer:** greedy takes `10+1+1+1+1` (5 coins), optimal is `7+7` (2 coins).

**Exercise 5.** Why is `D={1,2,4,8}` always optimal with greedy? **Answer:** denominations are powers of 2; any pair of equal smaller coins can be exchanged for one larger coin to reduce coin count. The binary representation of the amount matches the optimal greedy coin count.

**Exercise 6.** For A=0, what is the optimal result? **Answer:** 0 coins; the empty list is **a valid solution**, not infeasible.

**Exercise 7.** If the gcd of denominations divides A, is a solution guaranteed to exist? **Answer:** no. `D={4,6}`, A=2 has gcd 2, yet 2 cannot be represented.

**Exercise 8.** Why does DP have recurrence `dp[s]=1+min dp[s-d]`? **Answer:** any non-empty solution for s uses one coin d; the remainder must form s-d. Checking every valid d and taking the minimum misses no optimal solution.

**Exercise 9.** If there is only **one 3-coin** in `{1,3,4}`, with unlimited others, is `3+3` valid? **Answer:** no; that is the bounded-supply variant, not unbounded coin change.

**Exercise 10.** Does matching greedy and DP for every A from 0 to 100 prove the system is canonical? **Answer:** no; it only confirms the tested range. A proof or sufficiency criterion for all A is still required.

## 14. Pre-Usage Checklist for Greedy Coin Change

1. Is the goal **fewest coins** or a different cost function?
2. Does each denomination have **unlimited supply** or bounded stock?
3. Must the sum **equal A exactly**, or are underpayment/change allowed?
4. Is there a 1-coin? If not, how do you distinguish **true infeasibility** from greedy getting stuck?
5. Has the **greedy-choice property** been proved for the system under study?
6. Have you tested counterexamples `{1,3,4}` with A=6 and `{4,6}` with A=8?
7. Can **DP** serve as an exact reference within a suitable range of A?
8. Did you account for O(m log m) to sort denominations, O(K) to emit coins, and O(A·m) for DP?
9. Have you checked A=0, invalid denominations, large amounts, arithmetic precision, and overflow?
10. When claiming "always optimal," **where is the proof for all inputs**, not just a few examples?

**Takeaway:** greedy coin change is a **local** strategy; it reaches the target sum if the final remainder is 0, yet it is optimal only on coin systems with the right structure. The counterexample `{1,3,4}` for amount 6 proves picking the largest coin is not always safe. Prove canonicity whenever possible, or use dynamic programming to compute and verify optimal solutions.
