# Multiple Resources and Dimensionality Growth

> **Topic:** Computer Science Algorithms → Resource-Based Dynamic Programming.  
> **Goal:** Learn how to design dynamic programming (*DP*) when each choice simultaneously consumes **multiple resources** such as money, time, weight, volume, or counts of `0`/`1` symbols. Understand why state dimensionality grows, how to write 0/1 and unbounded transitions, base cases and unreachable states, memory-compression scan directions, `O(n∏(B_j+1))` cost, solution reconstruction, and the limits of sparse/Pareto optimizations. Examples use Java 17+.

## 1. How Do Single-Constraint and Multi-Constraint Problems Differ?

In **single-resource 0/1 knapsack**, each item has:

- Weight `w[i]`.
- Value `value[i]`.
- Capacity `W`.

We usually define:

`dp[c]` = maximum total value achievable from processed items while **not exceeding** capacity `c`.

With multiple resources, an item can simultaneously consume **weight**, **volume**, and **time**. For example, suppose total weight is capped at `6` and total volume at `5`:

| Item | Weight | Volume | Value |
|---|---:|---:|---:|
| A | 3 | 2 | 6 |
| B | 2 | 3 | 7 |
| C | 4 | 1 | 8 |
| D | 1 | 2 | 5 |

Goal: pick a **subset of items**, each **at most once**, such that:

`Σ weight[i] <= 6` and `Σ volume[i] <= 5`,

while **maximizing** `Σ value[i]`.

Choosing B and C consumes weight `2+4=6`, volume `3+1=4`, and yields total value `7+8=15`: this is optimal for the example.

**Never add two capacities into one:** a light yet bulky item can violate volume, whereas a heavy yet compact item can violate weight. Both `weight <= W` and `volume <= V` must hold **simultaneously**.

### 1.1. Why Is 1D `dp[c]` No Longer Sufficient?

Suppose `dp[c]` tracked only the best value for a given weight budget. Two plans with the same remaining weight yet **different used volumes** have different feasibility for subsequent items. Merging them into one state risks discarding a plan that leads to the true optimum later.

Therefore, the state must record **all resource information** that affects future choices:

`dp[m][v]` = maximum value under weight limit `m` **and** volume limit `v` after considering a fixed set of items.

This has **two resource dimensions**, excluding the "number of items considered" dimension if we fold item layers into a single table.

### 1.2. Keeping Dimensionality Terminology Clear

Both ways of speaking are accurate if distinguished properly:

- `dp[i][m][v]` is a **3D table**: item-count index `i` plus **2 resource dimensions**.
- Compressing dimension `i` leaves `dp[m][v]`: a **2D table** still modeling **2 resources**.

Saying "a two-resource problem must use a three-dimensional table" is **not entirely true**: a 3D table is easier to prove and trace, while a 2D table suffices when updated in the right direction.

## 2. General Model with d Resources

Given `n` objects. Each object `i` has:

- Value or profit `p_i`.
- Nonnegative consumption vector `r_i = (r_i1,r_i2,...,r_id)`.
- Nonnegative budget vector `B = (B_1,B_2,...,B_d)`.

In the **0/1** variant, choices satisfy `x_i ∈ {0,1}`. The optimization problem:

`maximize Σ p_i x_i`

subject to **each resource**:

`Σ r_ij x_i <= B_j`, for all `j=1..d`.

A **budget state** is a point in the Cartesian product:

`(c_1,c_2,...,c_d)` with `0 <= c_j <= B_j`.

The number of possible budget tuples is:

`S = (B_1+1)(B_2+1)...(B_d+1) = ∏_(j=1)^d (B_j+1)`.

If every budget equals `B`, then `S=(B+1)^d`. This is the **curse of dimensionality** in DP: adding another constraint adds another axis to the state space.

Example when **every budget equals 100**:

| Resources d | Number of budget states |
|---:|---:|
| 1 | `101` |
| 2 | `101² = 10,201` |
| 3 | `101³ = 1,030,301` |
| 4 | `101⁴ = 104,060,401` |

If each cell stores an 8-byte `long`, the **raw values alone** of the 4D table in the last row exceed **832 MB**, before Java array headers, object references, buffers, GC overhead, and inputs. Keeping dimension `i` multiplies that by roughly `n+1`.

**Key takeaway:** extra dimensions barely complicate **per-transition time** in simple models; they cause **the number of states to grow as the product of budgets**. The algorithm is **pseudo-polynomial** in budget values; if budgets are binary-encoded, cell counts can be huge compared to input bit-length.

## 3. Designing Transitions for Two-Resource 0/1 Knapsack

We process the `n` items sequentially and start with the full table for reasoning.

Definition:

> `F[i][m][v]` is the **maximum value** using only the first `i` items, each at most once, with total weight **at most m** and total volume **at most v**.

This defines **two "at-most" bounds**, not exact usage of m and v.

### 3.1. Base Cases

When no items have been considered (`i=0`), the empty subset is valid:

`F[0][m][v] = 0` for all `0<=m<=W`, `0<=v<=V`.

Because skipping all items is allowed and profits are assumed nonnegative, the empty solution with value 0 is always feasible. Never initialize row `i=0` to `−∞` in the **at-most budget** variant.

### 3.2. Two Decisions for Item i

Let item i have weight `w`, volume `t`, and value `p`.

1. **Skip item i**: optimal value is `F[i−1][m][v]`.
2. **Take item i** if **both** `w<=m` **and** `t<=v`: value is `F[i−1][m−w][v−t]+p`.

Combining them:

```text
F[i][m][v] = F[i-1][m][v]

if m >= w[i] AND v >= volume[i]:
    F[i][m][v] = max(
        F[i][m][v],
        F[i-1][m-w[i]][v-volume[i]] + p[i]
    )
```

**Why must both branches read layer `i−1`?** Each item can be used only once. The predecessor when "taking item i" must be a solution **excluding item i**; reading from layer i in a way that allows reuse turns it into unbounded knapsack.

### 3.3. Example Transition

Consider item C `(w=4,v=1,p=8)` at budget `(m=6,v=5)`.

- Skip C: optimal value from A,B is **13** (take A+B, weight 5, volume 5).
- Take C: remaining budget is `(2,4)`. From A,B, picking B `(2,3,7)` gives value 7, totaling `7+8=15`.

Thus `F[3][6][5] = max(13,15)=15`. Item D afterward does not improve the answer since every subset including D under these budgets achieves at most 15.

### 3.4. When Is a Take Transition Invalid?

If `w>m` **or** `t>v`, the item cannot be taken. Never check only `w<=m` before indexing `F[i-1][m-w][v-t]`: the volume index could go negative.

Even if an item **consumes zero of one resource**, e.g. `w=0,t=2`, keep both checks. In 0/1, an item consuming `(0,0)` can still be taken **once** if profit is positive; in **unbounded** knapsack, a `(0,0)` positive-profit type causes an **infinite** optimum.

## 4. Compressing the Item Layer: 2D DP and Two Reverse Loops

If only the **optimal value** is needed, keeping all layers `i` is unnecessary. Maintain:

`dp[m][v]` = optimum using items **processed prior to the current pass**, within budget `(m,v)`.

For each item:

```text
for m = W downTo weight:
    for v = V downTo volume:
        dp[m][v] = max(dp[m][v],
                       dp[m-weight][v-volume] + value)
```

**Why must BOTH dimensions scan DESCENDING?**

If `weight>0`, predecessor `(m-weight, v-volume)` has a **smaller** `m` index and will be visited **later** in the descending m loop; it still holds prior-item values.

If `weight=0` while `volume>0`, the predecessor lies in the **same row m** with a smaller `v` and will be visited **later** in the descending v loop; it still has not used the new item.

If both consumptions are 0 in a **0/1** problem, each cell updates once when processing that item; it still cannot self-loop infinitely merely because `dp[m][v]` appears on both sides. Code adding profits must still guard against numeric overflow.

The core invariant remains: **every transition of the current item reads a state not yet improved by the current item**, except the `(0,0)` case where one self-update corresponds to taking the item once.

Reversing both loops to **ascending** generally allows **reusing** items within the same pass, implementing a different **unbounded** variant.

## 5. Java 17: Two-Resource 0/1 Knapsack with a 2D Table

Save as **TwoResourceKnapsackDemo.java**:

```java
import java.util.Objects;

public class TwoResourceKnapsackDemo {
    record Item(String id, int mass, int volume, long value) {}

    static long bestValue(Item[] items, int maxMass, int maxVolume) {
        Objects.requireNonNull(items, "items");
        if (maxMass < 0 || maxVolume < 0) {
            throw new IllegalArgumentException("Negative budget");
        }

        long[][] dp = new long[maxMass + 1][maxVolume + 1];

        for (Item item : items) {
            Objects.requireNonNull(item, "item");
            if (item.mass() < 0 || item.volume() < 0
                    || item.value() < 0) {
                throw new IllegalArgumentException("Invalid item");
            }

            for (int m = maxMass; m >= item.mass(); m--) {
                for (int v = maxVolume; v >= item.volume(); v--) {
                    long take = dp[m - item.mass()][v - item.volume()]
                            + item.value();
                    dp[m][v] = Math.max(dp[m][v], take);
                }
            }
        }
        return dp[maxMass][maxVolume];
    }

    public static void main(String[] args) {
        Item[] items = {
            new Item("A", 3, 2, 6),
            new Item("B", 2, 3, 7),
            new Item("C", 4, 1, 8),
            new Item("D", 1, 2, 5)
        };

        System.out.println("Best value: " + bestValue(items, 6, 5));
        System.out.println("No items: "
                + bestValue(new Item[0], 6, 5));
        System.out.println("Zero budgets: "
                + bestValue(items, 0, 0));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 TwoResourceKnapsackDemo.java
java TwoResourceKnapsackDemo
```

Stdout:

```text
Best value: 15
No items: 0
Zero budgets: 0
```

Items B+C achieve value `15`, mass `6`, volume `4`, satisfying **both** limits. Input `items` is unmodified.

**Cost:** `n` items, `(W+1)(V+1)` budget cells, each updated at most once per pass. Time **`O(n(W+1)(V+1))`**, space **`O((W+1)(V+1))`** `long` values. When W,V are at least 1, this is often written `O(nWV)` and `O(WV)`; writing `+1` stays accurate when a budget is 0.

**Demo limits:** `long[][]` can still be too large to allocate; `maxMass+1` or `maxVolume+1` should also be bounded in production APIs to avoid `int` overflow. Total values are assumed to fit in `long`; huge inputs require overflow checks or wider numeric types.

**State stability:** the table uses `Math.max` without storing chosen item IDs. When multiple subsets tie for the optimal value, the numeric result is deterministic yet lacks info to emit a concrete item list.

## 6. Proof of Correctness for Multi-Resource 0/1 DP

Prove from the full table `F[i][m][v]` by induction on i.

**Base case:** for i=0, with no items, the empty subset is the only plan, value 0. `F[0][m][v]=0` is exact.

**Inductive step:** assume every value in layer `i-1` is optimal. Consider any feasible solution from the first i items:

- If it **excludes item i**, it is a valid solution for state `F[i-1][m][v]`, so it cannot beat that state's optimum.
- If it **includes item i**, budgets must accommodate that item, and the remaining items come solely from the first `i-1` items with budgets `m-w`, `v-t`. Their value cannot exceed `F[i-1][m-w][v-t]`, so the total cannot exceed the "take" branch.
- Both branches **cover all solutions**, and each branch constructs a **feasible** solution from a proven optimal substate. Taking `max` gives the global optimum.

By induction, `F[n][W][V]` is the optimal value of the problem.

**Why is 2D compression valid?** After item i's pass finishes, `dp[m][v]` equals layer `F[i][m][v]`. Thanks to descending loops, predecessors in the take branch still hold layer `F[i-1]` values as required by the recurrence. Thus compression preserves transition semantics.

**Emphasis:** saying "each cell takes max so it's optimal" is not a proof. You must prove **every optimal solution** lies in either the take or skip branch, and transitions neither exceed budgets nor reuse items.

## 7. 0/1 vs. Unbounded: Changing the Scan Direction

If **multiple copies of each item type** may be taken, we are solving **multi-resource unbounded knapsack**.

We can still use `dp[m][v]` for at-most budgets. For each **item type** consuming `(w,t)` with value `p`:

```text
for m = w upTo W:
    for v = t upTo V:
        dp[m][v] = max(dp[m][v],
                       dp[m-w][v-t] + p)
```

**Ascending** loops allow predecessors to already include **the current item type**, enabling additional copies.

If `w=0,t>0`, the predecessor has the same m and smaller v, already updated since v ascends. If `w>0,t=0`, the predecessor has smaller m, updated in an earlier m iteration. If `w=t=0` and `p>0`, infinitely many copies can be taken for free ⇒ **no finite optimum exists**; the Java example below rejects such items.

**Example:**

```text
Capacity: mass=6, volume=4
Type A: mass=2, volume=1, value=4
Type B: mass=3, volume=2, value=7

0/1: take A+B → mass 5, volume 3, value 11.
Unbounded: take B+B → mass 6, volume 4, value 14.
```

Two copies of B are forbidden in 0/1; if 0/1 code returns 14, the update direction is wrong or a predecessor was updated by the current item.

### 7.1. Java 17: Comparing Both Modes

Save as **TwoResourceUsageModesDemo.java**:

```java
import java.util.Objects;

public class TwoResourceUsageModesDemo {
    record Item(int mass, int volume, long value) {}

    static long best(Item[] items, int massBudget, int volumeBudget,
                     boolean unbounded) {
        Objects.requireNonNull(items, "items");
        if (massBudget < 0 || volumeBudget < 0) {
            throw new IllegalArgumentException("Negative budget");
        }

        long[][] dp = new long[massBudget + 1][volumeBudget + 1];

        for (Item item : items) {
            Objects.requireNonNull(item, "item");
            if (item.mass() < 0 || item.volume() < 0
                    || item.value() < 0
                    || (item.mass() == 0 && item.volume() == 0)) {
                throw new IllegalArgumentException("Invalid item");
            }

            if (unbounded) {
                // Ascending scan: allows taking more of the same type.
                for (int m = item.mass(); m <= massBudget; m++) {
                    for (int v = item.volume(); v <= volumeBudget; v++) {
                        dp[m][v] = Math.max(dp[m][v],
                            dp[m - item.mass()][v - item.volume()]
                            + item.value());
                    }
                }
            } else {
                // Descending scan: each item taken at most once.
                for (int m = massBudget; m >= item.mass(); m--) {
                    for (int v = volumeBudget; v >= item.volume(); v--) {
                        dp[m][v] = Math.max(dp[m][v],
                            dp[m - item.mass()][v - item.volume()]
                            + item.value());
                    }
                }
            }
        }
        return dp[massBudget][volumeBudget];
    }

    public static void main(String[] args) {
        Item[] items = {
            new Item(2, 1, 4),
            new Item(3, 2, 7)
        };

        System.out.println("0/1: " + best(items, 6, 4, false));
        System.out.println("Unbounded: " + best(items, 6, 4, true));
        System.out.println("Empty input: "
                + best(new Item[0], 6, 4, true));
    }
}
```

Run:

```bash
javac -encoding UTF-8 TwoResourceUsageModesDemo.java
java TwoResourceUsageModesDemo
```

Stdout:

```text
0/1: 11
Unbounded: 14
Empty input: 0
```

In both modes, the table has two budget dimensions; **the dimensionality does not change**—what changes is **item-type reuse semantics** and **update direction**.

**Cost:** with `n` item types and budgets W,V, both modes run in `O(n(W+1)(V+1))` time and `O((W+1)(V+1))` space. Never conclude unbounded has a finite optimum when a zero-cost, positive-profit item type exists.

## 8. When You Need to Know Which Items Were Chosen: Keep Dimension i

A compressed 2D table is great for **values**, yet overwriting across item layers discards predecessor history. You cannot always backtrack from `dp[W][V]` by guessing the last item.

An easily proved way to **reconstruct** is keeping:

`F[i][m][v]` for `i=0..n`.

After filling the table, walk backward `i=n..1`:

- If `F[i][m][v] == F[i-1][m][v]`, **skipping item i** is an optimal choice (even if taking it ties in value).
- If `F[i][m][v] > F[i-1][m][v]`, "taking item i" strictly improved the value: record item i and reduce `(m,v)` by its consumption.

Using `>` prefers **skipping on ties**. This yields a deterministic plan in item order, though not necessarily lexicographically smallest by ID or fewest items on value ties.

### 8.1. Java 17: 3D Table and Reconstruction

Save as **TwoResourceReconstructionDemo.java**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class TwoResourceReconstructionDemo {
    record Item(String id, int mass, int volume, long value) {}
    record Result(long value, List<String> chosenIds,
                  int usedMass, int usedVolume) {}

    static Result solve(Item[] items, int maxMass, int maxVolume) {
        Objects.requireNonNull(items, "items");
        if (maxMass < 0 || maxVolume < 0) {
            throw new IllegalArgumentException("Negative budget");
        }

        int n = items.length;
        long[][][] dp = new long[n + 1][maxMass + 1][maxVolume + 1];

        for (int i = 1; i <= n; i++) {
            Item item = Objects.requireNonNull(items[i - 1], "item");
            Objects.requireNonNull(item.id(), "id");

            if (item.mass() < 0 || item.volume() < 0
                    || item.value() < 0) {
                throw new IllegalArgumentException("Invalid item");
            }

            for (int m = 0; m <= maxMass; m++) {
                for (int v = 0; v <= maxVolume; v++) {
                    long best = dp[i - 1][m][v];
                    if (m >= item.mass() && v >= item.volume()) {
                        long take = dp[i - 1][m - item.mass()]
                                          [v - item.volume()]
                                + item.value();
                        best = Math.max(best, take);
                    }
                    dp[i][m][v] = best;
                }
            }
        }

        int m = maxMass, v = maxVolume;
        int usedMass = 0, usedVolume = 0;
        List<String> chosen = new ArrayList<>();

        for (int i = n; i >= 1; i--) {
            Item item = items[i - 1];
            if (dp[i][m][v] > dp[i - 1][m][v]) {
                chosen.add(item.id());
                m -= item.mass();
                v -= item.volume();
                usedMass += item.mass();
                usedVolume += item.volume();
            }
        }
        Collections.reverse(chosen);
        return new Result(dp[n][maxMass][maxVolume],
                chosen, usedMass, usedVolume);
    }

    public static void main(String[] args) {
        Item[] items = {
            new Item("A", 3, 2, 6),
            new Item("B", 2, 3, 7),
            new Item("C", 4, 1, 8),
            new Item("D", 1, 2, 5)
        };

        Result answer = solve(items, 6, 5);
        System.out.println("Best value: " + answer.value());
        System.out.println("Chosen IDs: " + answer.chosenIds());
        System.out.println("Used mass: " + answer.usedMass());
        System.out.println("Used volume: " + answer.usedVolume());
    }
}
```

Run:

```bash
javac -encoding UTF-8 TwoResourceReconstructionDemo.java
java TwoResourceReconstructionDemo
```

Stdout:

```text
Best value: 15
Chosen IDs: [B, C]
Used mass: 6
Used volume: 4
```

**Reconstruction invariant:** at layer i and current budget `(m,v)`, an optimal solution over items `1..i` exists with value `F[i][m][v]`. If both layers match in value, skipping item i remains optimal. If layer i exceeds layer i−1, every optimal solution must include item i; subtracting its resource consumption reaches a proven-optimal predecessor. Repeating down to layer 0 yields a feasible solution achieving the exact optimum.

**Cost:** time **`O(n(W+1)(V+1))`**, memory **`O((n+1)(W+1)(V+1))`** `long` values, plus output list. Dimension i multiplies memory by roughly n compared to Section 5's 2D version. When RAM is tight, one can store bit-packed decisions, recompute layers from checkpoints, use divide-and-conquer reconstruction, or switch structures—provided correctness is proved and extra costs are accounted for.

## 9. The Classic "Ones and Zeroes" Problem: Two Countable Resources

Given a list of **binary strings**, select as many strings as possible so that total `'0'` characters do not exceed M and total `'1'` characters do not exceed N. **Each string can be selected at most once**.

This is a two-resource 0/1 knapsack:

- Each string is an item.
- First resource weight = count of `'0'` characters.
- Second resource weight = count of `'1'` characters.
- Value of each string = **1**, because we maximize the number of chosen strings.

Define:

`dp[z][o]` = maximum strings selectable from those considered so far using at most `z` zeroes and `o` ones.

For a string with `cnt0`, `cnt1`:

`dp[z][o] = max(dp[z][o], dp[z-cnt0][o-cnt1]+1)`,

for `z>=cnt0`, `o>=cnt1`; **both dimensions scan descending** because each string can be picked only once.

Example:

```text
Strings: ["10", "0001", "111001", "1", "0"]
Budgets: 5 zeroes, 3 ones
Result: select at most 4 strings.
```

One selection achieving 4 is `"10"`, `"0001"`, `"1"`, `"0"`: total zeroes `1+3+0+1=5`, total ones `1+1+1+0=3`, fitting both budgets exactly.

### 9.1. Java 17: Counting Zeroes and Ones

Save as **BinaryStringsTwoBudgetsDemo.java**:

```java
import java.util.Objects;

public class BinaryStringsTwoBudgetsDemo {
    static int maxStrings(String[] strings, int maxZeros, int maxOnes) {
        Objects.requireNonNull(strings, "strings");
        if (maxZeros < 0 || maxOnes < 0) {
            throw new IllegalArgumentException("Negative budget");
        }

        int[][] dp = new int[maxZeros + 1][maxOnes + 1];

        for (String s : strings) {
            Objects.requireNonNull(s, "string");
            int zeros = 0;
            int ones = 0;

            for (int i = 0; i < s.length(); i++) {
                char c = s.charAt(i);
                if (c == '0') {
                    zeros++;
                } else if (c == '1') {
                    ones++;
                } else {
                    throw new IllegalArgumentException("Only 0 and 1");
                }
            }

            for (int z = maxZeros; z >= zeros; z--) {
                for (int o = maxOnes; o >= ones; o--) {
                    dp[z][o] = Math.max(
                            dp[z][o], dp[z - zeros][o - ones] + 1);
                }
            }
        }
        return dp[maxZeros][maxOnes];
    }

    public static void main(String[] args) {
        String[] example = {"10", "0001", "111001", "1", "0"};
        System.out.println("5 zeros, 3 ones: "
                + maxStrings(example, 5, 3));

        System.out.println("1 zero, 1 one: "
                + maxStrings(new String[]{"10", "0", "1"}, 1, 1));

        System.out.println("One empty string: "
                + maxStrings(new String[]{""}, 0, 0));
    }
}
```

Run:

```bash
javac -encoding UTF-8 BinaryStringsTwoBudgetsDemo.java
java BinaryStringsTwoBudgetsDemo
```

Stdout:

```text
5 zeros, 3 ones: 4
1 zero, 1 one: 2
One empty string: 1
```

**Why can the empty string still be selected?** `""` consumes `(0,0)` with value 1, yet it is a **0/1 item**, not an unlimited type. Each cell is updated **once for that string**, increasing by at most 1. If k **distinct** empty strings appear in the input, all k can be taken, matching the at-most-once-per-input-element rule.

**Cost:** if total characters across all s strings is L, counting takes `O(L)`; DP takes `O(s(M+1)(N+1))` time and `O((M+1)(N+1))` space. Writing just `O(sMN)` without L overlooks the character-counting pass over each string.

## 10. From Two Dimensions to Three and d Dimensions

Suppose each task requires:

- Money `costMoney`.
- Time `costTime`.
- Energy `costEnergy`.

With three budgets `(A,B,C)` and each task chosen at most once, the compressed table is:

`dp[a][b][c]` = maximum value from tasks considered so far, consuming at most `(a,b,c)`.

Transition for a task with vector `(x,y,z)` and profit p:

```text
for a = A downTo x:
    for b = B downTo y:
        for c = C downTo z:
            dp[a][b][c] = max(
                dp[a][b][c],
                dp[a-x][b-y][c-z] + p
            )
```

This is **pseudocode** illustrating the transition structure, not a standalone Java program. Check nonnegative budgets, allocation limits, and overflow when summing values.

**Time:** `O(n(A+1)(B+1)(C+1))`.  
**Compressed space:** `O((A+1)(B+1)(C+1))`.  
**If keeping layer i:** space `O((n+1)(A+1)(B+1)(C+1))`.

With **d resources**, iterating over all budget vectors updates:

`O(n∏_(j=1)^d(B_j+1))` states/transitions,

assuming two take/skip choices per item and constant-time state access; reading or writing a d-dimensional vector itself costs `O(d)` if d is not treated as constant.

**Not every multi-attribute problem needs multi-dimensional DP.** Only add an axis if that attribute is needed to determine **future choices** or optimality. If one resource is a deterministic function of another, redundant axes can sometimes be eliminated—provided you prove merging does not conflate states with different futures.

## 11. Why Is It Called the Curse of Dimensionality?

Suppose there are `d` resources, each capped at `B`. A dense table has `(B+1)^d` cells. With fixed B=100:

```text
d=1:         101 cells
d=2:      10,201 cells
d=3:   1,030,301 cells
d=4: 104,060,401 cells
```

Adding one dimension from d to d+1 **multiplies** state count by `(B+1)`, rather than adding B.

State this accurately:

- With **fixed small d** and small budgets, multi-dimensional DP is still practical and effective.
- With **growing d**, or large budgets even at d=2, dense tables exhaust RAM and time.
- Complexity in **budget values** is pseudo-polynomial, not polynomial in binary encoding length when input bits are far smaller than numeric values.
- Asymmetric limits (`B1=5`, `B2=10^9`) still make the product huge; you cannot average budgets to estimate feasibility.

**Real-world example:** project scheduling with 8 resource caps (person-days, cost, CPU, RAM, I/O, headcount, risk, bandwidth). Turning all 8 into 8 discrete integer axes makes dense tabulation infeasible. At that point, re-examine which constraints are binding, leverage data properties, or switch algorithms instead of writing 8 nested `for` loops.

## 12. Sparse DP: Storing Only Reachable States

Instead of allocating every `(m,v)` budget cell, we can store only **resource vectors actually used** by subsets of processed items.

A sparse state maps:

`(usedMass, usedVolume) -> bestValue`.

Note the semantics differ from an **at-most** table:

- Key `(m,v)` means a subset uses **exact** `m` and `v` resource units.
- Stored value is the best profit among processed subsets with **that exact usage vector**.
- Absence of a vector from the map means **no subset reaches that vector yet**, not a default value of 0.

**Base case:** the map contains only `(0,0)->0` before any items.

For an item with vector `(w,t)` and value p:

1. **Skip item:** keep old states.
2. **Take item:** for each old state `(m,v)->score`, if `(m+w,v+t)` stays within budget, propose new state `(m+w,v+t)` with value `score+p`.
3. States with identical usage vectors merge via `max` value.

**Critical:** build `next` from a **snapshot of the old map** (or an equivalent mechanism) so each item is **taken at most once**. Mutating the same map in place and reading newly added states in the same pass accidentally turns it into unbounded knapsack.

### 12.1. Pruning Dominated States (*Pareto Dominance*)

Suppose two states after the same prefix of items are:

- A consumes `(m_A,v_A)` and achieves value `p_A`.
- B consumes `(m_B,v_B)` and achieves value `p_B`.

If:

`m_A <= m_B`, `v_A <= v_B` and `p_A >= p_B`

with **at least one strict inequality**, then A **dominates** B.

Because A uses **no more of any resource** and achieves **no less value**, any future suffix of items valid after B is also valid after A, yielding at least as much total value. Thus B can be discarded **without losing optimality**, provided A and B saw the **exact same input prefix** and future feasibility depends solely on resource vectors and additive value.

This motivates keeping the **Pareto frontier**: only states undominated by any other state.

**Validity conditions:** two-resource dominance as written holds when maximizing additive profit, resource consumptions are nonnegative, and future choices depend **only** on remaining budgets and remaining items. If there are ordering constraints, per-item deadlines, positional states, or multi-objective targets, dominance may require extra dimensions or become invalid.

### 12.2. Java 17: Sparse DP with Pareto Pruning

Save as **SparseParetoTwoResourcesDemo.java**:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class SparseParetoTwoResourcesDemo {
    record Item(int mass, int volume, long value) {}
    record State(int mass, int volume) {}
    record Result(long value, int frontierSize) {}

    static Map<State, Long> paretoPrune(Map<State, Long> states) {
        List<Map.Entry<State, Long>> all =
                new ArrayList<>(states.entrySet());
        Map<State, Long> kept = new HashMap<>();

        // Simple illustration: pairwise check, O(S^2).
        for (Map.Entry<State, Long> candidate : all) {
            State a = candidate.getKey();
            long valueA = candidate.getValue();
            boolean dominated = false;

            for (Map.Entry<State, Long> other : all) {
                State b = other.getKey();
                long valueB = other.getValue();

                boolean noMoreResources =
                        b.mass() <= a.mass() && b.volume() <= a.volume();
                boolean noLessValue = valueB >= valueA;
                boolean strictlyBetter =
                        b.mass() < a.mass()
                        || b.volume() < a.volume()
                        || valueB > valueA;

                if (noMoreResources && noLessValue && strictlyBetter) {
                    dominated = true;
                    break;
                }
            }
            if (!dominated) {
                kept.put(a, valueA);
            }
        }
        return kept;
    }

    static Result solve(Item[] items, int maxMass, int maxVolume) {
        Objects.requireNonNull(items, "items");
        if (maxMass < 0 || maxVolume < 0) {
            throw new IllegalArgumentException("Negative budget");
        }

        Map<State, Long> frontier = new HashMap<>();
        frontier.put(new State(0, 0), 0L);

        for (Item item : items) {
            Objects.requireNonNull(item, "item");
            if (item.mass() < 0 || item.volume() < 0
                    || item.value() < 0) {
                throw new IllegalArgumentException("Invalid item");
            }

            // Snapshot: never take the current item multiple times.
            Map<State, Long> next = new HashMap<>(frontier);

            for (Map.Entry<State, Long> entry : frontier.entrySet()) {
                State old = entry.getKey();
                long m = (long) old.mass() + item.mass();
                long v = (long) old.volume() + item.volume();

                if (m <= maxMass && v <= maxVolume) {
                    State target = new State((int) m, (int) v);
                    long candidate = entry.getValue() + item.value();
                    next.merge(target, candidate, Long::max);
                }
            }

            frontier = paretoPrune(next);
        }

        long best = 0L;
        for (long value : frontier.values()) {
            best = Math.max(best, value);
        }
        return new Result(best, frontier.size());
    }

    public static void main(String[] args) {
        Item[] items = {
            new Item(3, 2, 6),
            new Item(2, 3, 7),
            new Item(4, 1, 8),
            new Item(1, 2, 5)
        };

        Result result = solve(items, 6, 5);
        System.out.println("Sparse best: " + result.value());
        System.out.println("Pareto states: " + result.frontierSize());
    }
}
```

Run:

```bash
javac -encoding UTF-8 SparseParetoTwoResourcesDemo.java
java SparseParetoTwoResourcesDemo
```

Stdout:

```text
Sparse best: 15
Pareto states: 9
```

For the four sample items, a dense table has `(6+1)(5+1)=42` budget cells. After processing and dominance pruning, the sparse version stores **9 undominated states** and still finds the exact optimum **15**. The count 9 is specific to this sample input, **not** a guaranteed bound on Pareto frontier size for arbitrary inputs.

**Complexity:** if `S_i` is the state count before pass i, generating candidates takes roughly `O(S_i)` expected map operations under good hashing. Our `paretoPrune` checks all pairs in **`O(S_i²)`** where S_i is that pass's candidate count. Total time for this illustrative pruning is roughly `O(Σ S_i²)`, which is **not automatically faster** than a dense table. With many dimensions or many incomparable states, the Pareto frontier can grow huge (even scaling with subset count).

**When to use it:** when budgets are large yet actual reachable/undominated states are **few**, sparse DP can save considerable memory. When budgets are small and d=2, dense tables are often much faster due to contiguous array access and zero HashMap/pruning overhead.

**Java pitfall:** `State` is an immutable `record`, making it safe as a `HashMap` key. Using a **mutable** object whose fields participate in `equals`/`hashCode` and mutating it after insertion breaks map lookup consistency. `long` values can still overflow on huge inputs; the sample assumes totals fit.

## 13. Dense Tables, Sparse Tables, and Pareto: How to Choose

| Approach | States | Cost / Strengths | Weaknesses |
|---|---|---|---|
| **Dense 2D** | All budgets `(m,v)` | Simple, fast when budgets small; `O(nWV)` | Memory grows as budget product |
| **Dense 3D over i,m,v** | All item layers and budgets | Easy reconstruction, clear proof | Memory multiplied by `n` |
| **Sparse exact-used** | Only reachable usage vectors | Avoids allocating unreachable cells | State count can grow large; HashMap overhead |
| **Sparse + Pareto** | Only undominated states | Prunes many useless vectors | Requires dominance proof; pruning can be costly |
| **Meet-in-the-middle** | Split items into two halves, list plans | Helpful when n modest, budgets huge | Roughly `O(2^(n/2))` states and multi-D merging |
| **Approximation / budget rounding** | Coarsen resource levels | Shrinks state count | Loses exactness or feasibility guarantees if rounded wrongly |

**No single approach always wins.** Choose based on item count, individual resource bounds, resource dimensionality, density of reachable states, reconstruction needs, and whether **exact or approximate** solutions are required.

### 13.1. A Subtle Trap in Pareto Dominance

Suppose A uses `(2,4)` for value 10 and B uses `(3,3)` for value 11. B uses **less volume** yet **more mass** than A; neither dominates the other. Never compare merely by resource sum `(m+v)`, because the two resource limits are **independent**.

If A uses `(2,2)` for 10 and B uses `(3,4)` for 9, A clearly dominates B. Given identical future items, B can never beat A.

When two states share the **exact same** resource vector, keep only the **highest** value at that vector. This exact state merging can be performed even before dominance pruning.

## 14. "At Most" vs. "Exact": Different Base Cases

This is an especially common DP design bug.

### 14.1. Both Budgets At Most Allowed Limits

With semantics:

`best[m][v] = max value using at most m and at most v`,

the empty set is always valid. With nonnegative profits, initializing:

`best[m][v] = 0` for all m,v

is valid before processing any items.

### 14.2. Must Use Both Resources Exactly

If a problem requires **total mass equal to m** and **total volume equal to v**, the state changes:

`exact[m][v] = optimal value of a subset consuming exact (m,v)`.

Base cases:

```text
exact[0][0] = 0
exact[m][v] = -INF   for all (m,v) != (0,0)
```

When taking an item, add its value only from **reachable** predecessors—never blindly add to `−INF`, which causes overflow or phantom solutions.

**Example:** a single item `(mass=2, volume=1, value=5)` with budgets `(3,3)`.

- **At-most** `(3,3)`: take the item, value 5.
- **Exact** `(3,3)`: **no solution exists**, even though `best[3][3]` equals 5.

The exact same array dimensions and loops solve **two different problems** depending on state definition, base cases, and answer extraction.

### 14.3. Minimizing Cost to Reach Targets

To achieve **minimum cost** while meeting multiple lower-bound requirements (e.g., fewest hires to cover at least A skill-1 points and B skill-2 points), DP typically uses **`min`** and marks unreachable states as **`+INF`**. When exceeding requirements is allowed, **capping/saturation** can be used:

`newA = min(A, oldA + contributedA)`,  
`newB = min(B, oldB + contributedB)`,

collapsing all excess levels into the satisfied target state. Yet saturation is valid only if all levels above target are **equivalent for future transitions and the objective**. Never use saturation for **upper-bound** budget problems: there, exceeding a budget must be **rejected**, not clamped to the limit.

## 15. Techniques to Shrink State Space

### 15.1. Eliminating Redundant Resources with Proof

If every item satisfies `volume[i]=2*mass[i]` with volume budget V, the volume constraint is strictly equivalent to:

`Σ mass[i] <= floor(V/2)`.

We can replace the pair `(W,V)` with a single limit:

`Σ mass[i] <= min(W, floor(V/2))`.

Then 1D DP solves it exactly. If items do **not share a fixed proportion**, combining constraints like this is invalid.

### 15.2. Clamping Budgets by Maximum Possible Consumption

In 0/1, no item is used twice. If total mass across all items is `T_mass` and total volume is `T_volume`, budgets beyond these totals enable no extra choices:

`effectiveW=min(W,T_mass)`,  
`effectiveV=min(V,T_volume)`.

This can shrink tables when W,V are large while item consumptions are small. Compute these sums in a wide type to prevent overflow.

### 15.3. Choosing State Axes / Representation

Some problems can index DP by **achieved value** instead of budgets, storing **minimum resource levels**. With multiple resources, a given value can have **multiple incomparable resource vectors**, so storing a single best vector does not always suffice. You may then need a **Pareto set** of vectors at each value level.

### 15.4. Controlled Precision Scaling

Budgets can be divided into coarser buckets or costs approximated to reduce state count, yet rounding up/down can cause:

- Valid plans to be rejected.
- Over-budget plans to be falsely accepted.
- Optimal values to shift.

Use this only when the problem **permits approximation**, and state the **error and feasibility guarantees** explicitly. Never alter resource encodings and claim the result remains exact.

### 15.5. Small n with Massive Budgets

When n is small, **`2^n` subset enumeration** or **meet-in-the-middle** can outperform budget-indexed DP. Meet-in-the-middle splits n items into two halves, lists roughly `2^(n/2)` vectors per half, and matches pairs within budgets; multi-resource merging requires appropriate search/filtering structures rather than assuming linear time in state count.

## 16. Edge Cases and Reliability in Java

### 16.1. Zero Budgets

If every item consumes positively in at least one resource and all budgets are 0, only the empty set is feasible, optimal value 0.

In 0/1, however, an item consuming `(0,0)` with positive value **can still be chosen** once, making the answer positive even at zero budgets. In unbounded, a `(0,0)` positive-profit type makes the optimum infinite and must be handled explicitly.

### 16.2. Negative Values

When **skipping any item** is allowed and we maximize value, negative-value items generally cannot help under nonnegative resource usage. The sample code requires nonnegative profits for a clean contract. If a problem requires **picking exactly k items** or **meeting at least some requirement**, negative profits may need consideration; all-zero initialization is not necessarily valid then.

### 16.3. Numeric Overflow

- Computing `maxMass+1`, `maxVolume+1` as `int` can overflow at `Integer.MAX_VALUE`.
- Total profit across many items can exceed `long`.
- Summed weights/volumes can overflow `int` before budget comparison.
- In sparse DP, sum resources in `long` first before casting back to `int` indices after verifying bounds.

The sample programs illustrate algorithms on small budgets and values. Production APIs need allocation caps and arithmetic/JVM-limit checks tailored to context.

### 16.4. Never Treat `HashMap` as Ordered

`HashMap` does not guarantee iteration order. Frontier size/contents are well-defined, yet if you need states printed in lexicographic budget order, sort keys or use an ordered structure. **Never** let algorithm correctness rely on `HashMap` iteration order.

### 16.5. Never Treat Absent Sparse States as 0

In exact-used sparse DP, the map initially holds only `(0,0)->0`. An absent `(3,4)` entry means no subset of processed items consumes **exactly** `(3,4)`. Using `getOrDefault(key,0)` and transitioning as if reachable fabricates invalid solutions.

### 16.6. Pareto Frontiers Are Not Always Small

With d resources, many plans trade off one resource for another so none dominates another. The Pareto frontier can grow huge, and `O(S²)` pairwise pruning can become slower than a dense table. Benchmark and estimate actual state counts on target inputs.

### 16.7. Enforce At-Most-Once Selection

Whether using 2D arrays, 3D arrays, or maps, **0/1** must ensure the "take" transition reads **states from before the current item**. Forward in-place loops or mutating maps while iterating them can reuse items.

## 17. Testing Methodology and Oracles

For small n, subset enumeration provides an independent 0/1 oracle:

```text
best = 0
for mask in [0, 2^n):
    usedMass = usedVolume = value = 0
    for each item i:
        if bit i of mask == 1:
            add resources and value of item i
    if usedMass <= W AND usedVolume <= V:
        best = max(best, value)
```

Runtime is `O(n·2^n)`, suitable for **small tests**, not large n. Compare outputs across:

- Exhaustive oracle.
- Dense 2D.
- Dense 3D with reconstruction.
- Sparse exact-used/Pareto.

Under the same inputs and contract, all four must report the **exact same optimal value**. When item lists are returned, verify: no duplicate item, every resource total within its cap, and total value equals the optimum.

### 17.1. Key Test Cases

| Input / Contract | Expected Result or Condition |
|---|---|
| No items, nonnegative budgets | Value 0 |
| Single item fitting both budgets | Taken if value nonnegative |
| Item fits weight yet **exceeds volume** | Cannot be taken |
| Item fits volume yet **exceeds weight** | Cannot be taken |
| Two items fitting budgets together | Both can be taken if optimal |
| Item `(0,0,p>0)` in 0/1 | Taken **once** |
| Type `(0,0,p>0)` in unbounded | Unbounded optimum |
| Two solutions tied in value | Needs tie-breaking policy for reconstruction |
| Same resource vector, different values | Sparse keeps only higher value |
| Two vectors trading off mass/volume | Must not discard either arbitrarily |
| **Exact** budget requirement | Needs unreachable base distinct from "at-most" |
| All budgets huge | Validate state dimensions before allocating |

### 17.2. Verifying the Lesson Dataset Directly

With A `(3,2,6)`, B `(2,3,7)`, C `(4,1,8)`, D `(1,2,5)`, W=6, V=5:

- Take B+C: `(mass=6,volume=4,value=15)`, feasible.
- Take A+B: `(5,5,13)`, worse.
- Take C+D: `(5,3,13)`, worse.
- Take A+C: `(7,3,14)`, **infeasible** since mass 7 exceeds W=6.
- Take B+D: `(3,5,12)`, feasible yet worse.

Checking all 16 subsets confirms no feasible subset exceeds 15. A test checking only value 15 without verifying both constraints could miss a "forgot volume check" bug.

## 18. Practice Exercises with Answers

### Exercise 1 — Choosing Dimensions

A task has independent money and time costs, with two budgets W and T. Write the full 0/1 DP state and the compressed state after folding the task layer.

**Answer:** full `F[i][w][t]` = optimum from the first i tasks with money at most w and time at most t. Compressed `dp[w][t]` represents the current processed layer. Take/skip recurrence uses `F[i-1]`; after compression, scan both w and t descending.

### Exercise 2 — Fitting Only One Dimension

Item X has mass 2, volume 8, value 20. Limits W=3, V=7. Can X be chosen?

**Answer:** **No**. Although mass fits, volume 8 exceeds V=7. Every budget dimension must be satisfied.

### Exercise 3 — Two-Resource Optimum

For the four items A/B/C/D from Section 1 with W=6, V=5, which subset is optimal?

**Answer:** B and C, using `(6,4)` for value `15`. A+C violates weight, while A+B and C+D achieve only 13.

### Exercise 4 — Loop Direction

Each item can be chosen once; using compressed table `dp[m][v]`, what is the risk of scanning m,v ascending?

**Answer:** predecessors may already reflect **the current item**, permitting multiple copies of it. Scan **both dimensions descending** to preserve 0/1 semantics.

### Exercise 5 — Two Knapsack Modes

With A `(2,1,4)`, B `(3,2,7)` and budgets `(6,4)`, what are the 0/1 and unbounded optimal values?

**Answer:** 0/1 is `11` via A+B; unbounded is `14` via B+B.

### Exercise 6 — Multiplying State Counts

With 3 resources, each budgeted at 20, how many states does the compressed table have?

**Answer:** `(20+1)³ = 21³ = 9,261` cells. Keeping layer i for n items gives `(n+1)·9,261` cells.

### Exercise 7 — Binary String Counting

With `["10","0","1"]`, at most 1 zero and 1 one, what is the maximum number of strings selectable?

**Answer:** **2**: select `"0"` and `"1"`. Picking `"10"` exhausts both budgets for only 1 string.

### Exercise 8 — Base Cases

Why can maximizing profit under **at-most** budgets initialize all cells to 0, whereas requiring **exact** consumption of both budgets cannot?

**Answer:** for "at-most", empty selection is valid for any budget; for "exact", only `(0,0)` is reachable by the empty set. All other vectors start **unreachable** and require `−INF`/unreachable markers.

### Exercise 9 — Dominance

Two states from the same item prefix: A uses `(2,2)` for 10, B uses `(3,4)` for 9. Which state can be pruned?

**Answer:** prune **B**, because A uses no more of any resource and achieves higher value. Any future items valid after B are also valid after A.

### Exercise 10 — Never Compare Sums of Two Resources

A uses `(2,4)` for 10, B uses `(3,3)` for 11. Can we discard one merely because both resource sums equal 6?

**Answer:** **No**. B uses more mass yet less volume; the two trade off and can serve different roles for future items.

### Exercise 11 — Reconstruction

A compressed `dp[m][v]` table holds only optimal values. Why can't you recover an optimal subset simply by greedily picking items that fit and look valuable?

**Answer:** **pre-update layer info** was overwritten; `max` does not record which transition produced a cell. Keep `F[i][m][v]` or sufficient decision metadata to reconstruct.

### Exercise 12 — Curse of Dimensionality

With 4 budgets all equal to 100, how many cells does a dense `long` table have, and roughly how many bytes of raw data?

**Answer:** `101⁴=104,060,401` cells. At 8 bytes per `long` ⇒ **832,483,208 bytes**, before array overhead and extra copies.

## 19. Pre-Implementation Checklist for Multi-Resource DP

1. **Is the objective exact?** Maximize value, minimize steps, count ways, or test feasibility?
2. **What is each resource?** Weight, volume, time, money, zeroes, ones; keep units consistent.
3. **Is the constraint "at most", "at least", or "exact"?** Each demands different base cases and boundary handling.
4. **How many times can each item/type be used?** 0/1 or unbounded? This dictates predecessor layers and loop directions.
5. **Does the state capture all future-relevant info?** Are item counts, positions, deadlines, or conditional flags also needed?
6. **Are all resource dimensions necessary?** Drop a dimension only after proving it redundant or determined by others.
7. **Are all base cases defined?** Empty set, unreachable states, zero budgets, empty input.
8. **Do transitions check every budget?** Check not only mass, but also volume/time/all remaining caps.
9. **For 0/1, do predecessors truly come from the prior item layer?** Compressed tables must scan descending across resource axes.
10. **For unbounded, could any type consume 0 of every resource with positive profit?** If so, the optimum may be infinite.
11. **Did you calculate total state count as a product?** `S=∏(B_j+1)`, accounting for time, memory, and array/Map overhead.
12. **Is reconstruction required?** Full dense table, decision bits, or suitable parent storage.
13. **Is sparse/dominance valid for future choices?** Prune a state only if another uses no more of every resource, no less value, and shares the same remaining items.
14. **Are there overflow or OOM risks?** Check `B+1`, dimension products, total profit, and index casts.
15. **Did you test inputs distinguishing 0/1 from unbounded?** Use an item that could repeat to catch wrong loop orders.
16. **Did you cross-check small n with brute force?** Verify value, per-resource feasibility, and reconstructed items.
17. **Did you state complexity accurately?** Pseudo-polynomial in budgets, not "fast polynomial" under all encodings.
18. **Does the problem allow approximation?** If not, never round resources and claim exact results.

**Takeaway:** multiple resources form a **budget vector**, and each independent resource typically adds **one state dimension**. Two-resource 0/1 knapsack can be solved with descending `dp[m][v]` in `O(n(W+1)(V+1))` time and `O((W+1)(V+1))` space; keeping the item dimension simplifies reconstruction. With d resources, state count grows as the **product** of bounds, causing the **curse of dimensionality**. Sparse tables and Pareto pruning help when reachable states are few, yet never replace proving **semantics, correctness, base cases, and true cost**.
