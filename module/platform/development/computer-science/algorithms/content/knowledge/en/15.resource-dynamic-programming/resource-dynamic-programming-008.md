# Capacity-Indexed State vs. Value-Indexed State

## 1. Two State Axes in Resource-Based Dynamic Programming

When applying **dynamic programming (DP)**, the same optimization problem can be modeled using **different state choices**. For the 0/1 knapsack problem, two perspectives are especially useful:

- **Capacity-indexed DP:** given weight limit c, what is the **maximum value** of a valid item subset?
- **Value-indexed DP:** to achieve **exact value v**, what is the **minimum weight** that must be carried?

These two questions are not identical, yet both solve the same objective: **maximizing total value while keeping total weight at most W**. Swapping the state axis is not merely renaming an array; it changes **cell meaning, optimization operator, initialization, answer extraction, and reconstruction**.

Choosing the axis usually aims to minimize state count: when W is small, capacity-indexed DP is favorable; when W is huge while the sum of item values is small, value-indexed DP is often far more efficient.

## 2. The 0/1 Knapsack Problem and Data Contract

There are n items, indexed 0 to n−1. Item i has:
- Positive integer weight \(w_i>0\).
- Nonnegative integer value \(v_i\ge0\).
- **At most one** copy can be selected.

The knapsack has integer capacity \(W\ge0\). Find an index subset S such that:

\[
\sum_{i\in S}w_i\le W
\]

maximizing:

\[
\operatorname{value}(S)=\sum_{i\in S}v_i.
\]

The empty set is always valid, with value 0 and weight 0. The input may contain zero items. When multiple subsets share the same optimal value, a problem may accept any of them or impose a secondary criterion; you must clarify that when designing reconstruction.

**Running example:**

| Item index | Weight | Value |
|---|---:|---:|
| 0 | 2 | 3 |
| 1 | 3 | 4 |
| 2 | 4 | 5 |
| 3 | 5 | 8 |

With W=8, selecting items **1 and 3** gives weight 3+5=8 and value 4+8=12. This is the **optimal value**; both DP axes must return 12.

**Scope:** the formulas and Java code below apply to **0/1 knapsack**. For unbounded items, negative weights, negative values, or multiple resource constraints, redesign the contract and state rather than copying formulas verbatim.

## 3. Capacity-Indexed DP: Maximizing Value Under a Resource Bound

### 3.1. State Definition

Define:

\[
C[i][c]=\text{maximum value from the first i items, with total weight AT MOST c}.
\]

Domain \(0\le i\le n,\;0\le c\le W\).

The phrase "**at most c**" is crucial: a subset weighing 6 is valid in state c=8. Never confuse C[i][c] with the max value of a subset **weighing exactly c**, which requires different base cases and unreachable markers.

### 3.2. Initialization

With no items, the best value is 0 regardless of capacity:

\[
C[0][c]=0.
\]

Because all item weights are positive, capacity 0 cannot hold any item:

\[
C[i][0]=0.
\]

Java's default zero-initialization of `long[][]` handles this cleanly, provided the state semantics remain **at most capacity**.

### 3.3. Recurrence Relation

Consider the i-th item (using 1-based indexing in the recurrence), with weight w_i and value v_i. Every valid subset falls into exactly one of two cases:

1. **Skip item i:** use the first i−1 items, max value \(C[i-1][c]\).
2. **Take item i:** valid only when \(w_i\le c\); the remainder solves for the first i−1 items and capacity \(c-w_i\), giving value \(v_i+C[i-1][c-w_i]\).

Hence:

\[
C[i][c]=
\begin{cases}
C[i-1][c],&w_i>c,\\
\max\bigl(C[i-1][c],\,v_i+C[i-1][c-w_i]\bigr),&w_i\le c.
\end{cases}
\]

Answer:

\[
\boxed{C[n][W]}.
\]

Both branches must read **row i−1**. If the take branch read C[i][c−w_i], item i could be taken a second time, violating 0/1.

### 3.4. Proof of Optimal Substructure

Consider an optimal solution for state (i,c):
- If it **skips** item i while the preceding items are not optimal for C[i−1][c], replacing them with a better subset stays feasible and increases total value—contradicting optimality.
- If it **takes** item i, removing item i leaves a subset weighing at most c−w_i. If that remainder is not optimal for C[i−1][c−w_i], replacing it with an optimal remainder and re-adding item i produces a strictly better valid solution—also a contradiction.

These two cases cover every selectable subset, so taking `max` is valid. Base cases hold; by induction on i, the entire table C is exact.

### 3.5. Illustrative Table for W=8

| After considering | c=0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 items | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Item 0: (2,3) | 0 | 0 | 3 | 3 | 3 | 3 | 3 | 3 | 3 |
| Item 1: (3,4) | 0 | 0 | 3 | 4 | 4 | 7 | 7 | 7 | 7 |
| Item 2: (4,5) | 0 | 0 | 3 | 4 | 5 | 7 | 8 | 9 | 9 |
| Item 3: (5,8) | 0 | 0 | 3 | 4 | 5 | 8 | 8 | 11 | **12** |

For example, C[4][8]=max(C[3][8],8+C[3][3])=max(9,8+4)=12.

**Reconstruction:** walk from (i=n,c=W) back to row 0. If C[i][c] equals C[i−1][c], item i−1 can be skipped; otherwise, taking it is required to preserve the optimal value—record item i−1 and decrease c by its weight. Continue to i−1. Afterward, reverse the list of chosen indices. Preferring to **skip on ties** is a valid tie-breaking rule.

## 4. Value-Indexed DP: Minimizing Weight for an Exact Value

### 4.1. Swapping the Question and Index Axis

Let the sum of all item values be:

\[
V=\sum_{i=0}^{n-1}v_i.
\]

With nonnegative integer values, any subset's total value lies in 0..V. Define:

\[
M[i][v]=\text{MINIMUM weight required to achieve EXACT total value v using the first i items}.
\]

If exact value v cannot be achieved, set M[i][v]=**INF** (infinity/unreachable).

**Core differences:**
- C asks for **max value** with resource usage **at most c**.
- M asks for **min weight** to hit **exact v**.

Changing "exact v" to "at least v" changes state semantics and requires re-proving the recurrence; never mix the two definitions.

### 4.2. Initialization: INF Is Essential

With zero items, only value 0 is reachable:

\[
M[0][0]=0,\qquad
M[0][v>0]=INF.
\]

Do not zero-initialize the whole row like capacity DP! Setting M[0][5]=0 would pretend value 5 is achievable at weight 0 without taking any items.

INF strictly denotes **unreachable state**. In code, always **check that the source state is not INF before adding weight** to prevent overflow.

### 4.3. Recurrence Relation

At item i (1-based in the formula), consider two cases:

- **Skip:** the best weight for exact v using the first i−1 items is M[i−1][v].
- **Take:** if v≥v_i and M[i−1][v−v_i] is reachable, the weight is \(w_i+M[i-1][v-v_i]\).

Since this table minimizes **weight**, the recurrence is:

\[
M[i][v]=\min\Bigl(
 M[i-1][v],\;
 M[i-1][v-v_i]+w_i
\Bigr),
\]

where the take branch is treated as INF if v<v_i or M[i−1][v−v_i]=INF.

Note both branches read **i−1**, since each item can be taken at most once. Every cell stores minimum weight for **exact total value v**, not maximum value.

### 4.4. From M Back to the Capacity Target W

Value v is achievable within capacity W **if and only if**:

\[
M[n][v]\le W.
\]

Hence the original answer is:

\[
\boxed{v^*=\max\{v\in[0,V]\mid M[n][v]\le W\}}.
\]

We can scan v down from V to 0 and take the first value satisfying the condition. Since v=0 is always reachable via the empty set, the search always succeeds.

**Never return M[n][V]**: that cell is the **minimum weight to achieve the sum of all item values**, not the optimal value under W. It can easily exceed W.

### 4.5. Proof of Correctness

Every subset of the first i items achieving exact value v belongs to one of two groups:
1. Skips item i: weight is at least M[i−1][v].
2. Takes item i: removing item i leaves exact value v−v_i from the first i−1 items; that remainder must be as light as possible, otherwise replacing it with a lighter subset preserves value v and reduces total weight.

Taking the min of both groups yields the minimum weight to reach v. Base cases hold, so induction on i proves M is exact. Since value v is achievable under W iff its minimum weight is at most W:

\[
\boxed{C[n][W]=\max\{v\mid M[n][v]\le W\}}.
\]

Both axes produce the **same final optimal value**, even though their tables store different quantities.

### 4.6. Reconstruction on the Value Axis

First find v*. Start at (i=n, v=v*):
- If M[i][v]==M[i−1][v], item i−1 can be skipped while maintaining minimum weight.
- Otherwise, taking item i−1 achieved the state's optimal weight; record item i−1 and update v←v−v_{i−1}.
- Decrement i at each step; v must reach 0 when i=0. Reverse the recorded indices to output in ascending order.

Unlike capacity DP, reconstruction here **decreases remaining required value**, not remaining capacity. When multiple subsets share the same optimal value but differ in weight, axis M reconstructs a subset of **minimum weight** achieving v*, whereas axis C only guarantees maximum value within W.

## 5. Example M States for the Same Data

With w=[2,3,4,5], v=[3,4,5,8], W=8, V=20, selected entries of row M[4][v] are:

| Exact value v | Example subset | M[4][v] | Fits W=8? |
|---|---|---:|---|
| 0 | {} | 0 | Yes |
| 1 | None | INF | No |
| 3 | {0} | 2 | Yes |
| 4 | {1} | 3 | Yes |
| 5 | {2} | 4 | Yes |
| 7 | {0,1} | 5 | Yes |
| 8 | {3} | 5 | Yes |
| 9 | {1,2} | 7 | Yes |
| 11 | {0,3} | 7 | Yes |
| 12 | {1,3} | 8 | **Yes — optimal** |
| 13 | {2,3} | 9 | No |
| 17 | {1,2,3} | 12 | No |
| 20 | {0,1,2,3} | 14 | No |

These are **representative states**, not the entire row. M[4][17]=12 because value 4+5+8=17 uses items 1,2,3 weighing 3+4+5=12. Subset {0,1,3} only has value 3+4+8=15—do **not** mistake it for 17.

Scanning down from v=20 for the first value satisfying M[4][v]≤8 finds **12**. C[4][8] also equals 12.

### Why Not Keep All Subsets Achieving the Same Value?

For a fixed value v, if subset A weighs 6 and subset B weighs 9, then A is always at least as advantageous as B when weight is the only remaining constraint. Thus keeping only the **minimum weight** per v suffices; this is dominance pruning in this model.

If another constraint exists—such as item count, color, or per-group limit—keeping only minimum weight may be **insufficient**. The state must then carry the extra constraint info; never apply this model outside its stated assumptions.

## 6. Comparing State Counts and Criteria for Choosing an Axis

Given n items, capacity W, and total value V=Σv_i. For **two-dimensional tables**:

| Axis | Second dimension | Cell content | Time | Table space |
|---|---|---|---|---|
| Capacity | c=0..W | Max value with weight ≤c | O(nW) | O(nW) |
| Total value | v=0..V | Min weight for exact v | O(nV) | O(nV) |

In our running example:
- Capacity: (n+1)(W+1)=5×9=**45 cells**.
- Value: (n+1)(V+1)=5×21=**105 cells**.

Here the capacity axis is smaller.

An opposite example:
- Weights [400,600,700].
- Values [5,6,7].
- W=1000; V=18.

Capacity axis uses (3+1)(1000+1)=**4004 cells**; value axis uses (3+1)(18+1)=**76 cells**. The value axis is dramatically smaller. The optimal answer picks items [0,1], weight 1000, value 5+6=**11**.

**Selection rules:**
1. If **W is moderate**, usually choose capacity DP for simplicity and directness.
2. If **W is huge while total V is small**, choose value DP so columns scale with V+1 instead of W+1.
3. If an item list is needed, account for **reconstruction space** too; do not look only at 1D array length.
4. If both W and V are huge, both axes may be too expensive; consider meet-in-the-middle for small n, Pareto states, approximation algorithms, or problem-specific structure.

**Do not confuse V with the max value of a single item:** V is the **sum of all item values**. Many items with small individual values can still produce a large V.

### Why Is It Called Pseudo-Polynomial?

O(nW) and O(nV) are **pseudo-polynomial** time. In binary, W takes O(log W) bits to encode yet capacity DP can iterate O(W) times per item. Similarly, total value V can be huge relative to the bit-length of individual v_i.

Never claim these algorithms are polynomial in **binary input size** for all inputs. Still, when either W or V is small under the input constraints, they are very practical.

## 7. Compressing to One Dimension: Must Scan Descending

Both axes have transitions reading only the **previous row i−1**. When only the final optimal value is needed, a single 1D array works, yet scan direction is the easiest place to make a bug.

### 7.1. Compressing the Capacity Axis

Initialize best[c]=0 for 0≤c≤W, then for each item (w,v):

~~~text
for c = W down to w:
    best[c] = max(best[c], best[c-w] + v)
~~~

**Why descending?** When updating best[c], index c−w<c has not yet been touched in the descending loop for the current item. Hence best[c−w] still represents items **before** the current one, preventing double-use.

Ascending counterexample: one item (w=2,v=3), W=4. After writing best[2]=3, ascending to c=4 computes best[4]=best[2]+3=6, using one item twice. The right 0/1 answer is 3.

### 7.2. Compressing the Value Axis

Initialize minWeight[0]=0, minWeight[v>0]=INF. For each item (w, value):

~~~text
for v = V down to value:
    if minWeight[v - value] != INF:
        minWeight[v] = min(
            minWeight[v],
            minWeight[v - value] + w
        )
~~~

Again scan **descending** to avoid reusing the current item. If value=0 and w>0, taking the item adds weight with zero value gain, so the take branch cannot improve minWeight[v] and skipping is natural.

Never add to INF during a transition. If `Long.MAX_VALUE` represents INF, `Long.MAX_VALUE+w` overflows negative in Java without an explicit check.

### 7.3. Table Compression Loses Reconstruction Data Directly

A 1D array continuously **overwrites** values from earlier layers i. Once only the final array remains, you cannot compare row i with row i−1 to recover chosen items.

To output items, you must either:
- Keep the 2D table for clear traceback; or
- Store per-layer decisions/provenance using a sound design; or
- Accept recomputing certain states during reconstruction.

**Do not claim "O(W) memory with direct reconstruction"** merely because the value table was compressed. O(W) or O(V) covers **DP values**, excluding auxiliary data required to reconstruct items.

## 8. Standalone Java 17+: Implementing Both Axes

The program below implements **both 2D tables** to demonstrate exact transitions and reconstruction. It returns:
- Optimal value.
- Total weight of the reconstructed item subset.
- Chosen item indices (0-based, ascending).

On ties, the code prefers **skipping later items** when earlier items achieve the same target. `long` stores accumulated values and optimal weights, checked against overflow with `Math.addExact`. The demo still assumes table dimensions fit in RAM.

Save as **KnapsackStateAxesDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class KnapsackStateAxesDemo {
    private KnapsackStateAxesDemo() {
    }

    record Solution(long value, long weight, List<Integer> items) {
    }

    private static void validate(int[] weights, int[] values,
                                 int capacity) {
        if (weights == null || values == null
                || weights.length != values.length || capacity < 0) {
            throw new IllegalArgumentException("Invalid knapsack input");
        }
        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException("Invalid item at " + i);
            }
        }
    }

    public static Solution byCapacity(int[] weights, int[] values,
                                      int capacity) {
        validate(weights, values, capacity);
        if (capacity == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Capacity table too large");
        }

        int n = weights.length;
        long[][] best = new long[n + 1][capacity + 1];

        for (int i = 1; i <= n; i++) {
            for (int c = 0; c <= capacity; c++) {
                long skip = best[i - 1][c];
                long current = skip;
                if (weights[i - 1] <= c) {
                    long take = Math.addExact(
                            best[i - 1][c - weights[i - 1]],
                            (long) values[i - 1]);
                    current = Math.max(skip, take);
                }
                best[i][c] = current;
            }
        }

        List<Integer> picks = new ArrayList<>();
        long usedWeight = 0;
        int c = capacity;
        for (int i = n; i > 0; i--) {
            if (best[i][c] != best[i - 1][c]) {
                picks.add(i - 1);
                c -= weights[i - 1];
                usedWeight += weights[i - 1];
            }
        }

        Collections.reverse(picks);
        return new Solution(best[n][capacity], usedWeight,
                            List.copyOf(picks));
    }

    public static Solution byValue(int[] weights, int[] values,
                                   int capacity) {
        validate(weights, values, capacity);

        long sum = 0;
        for (int v : values) {
            sum = Math.addExact(sum, (long) v);
        }
        if (sum >= Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Value table too large");
        }

        int n = weights.length;
        int totalValue = (int) sum;
        long inf = Long.MAX_VALUE;
        long[][] minWeight = new long[n + 1][totalValue + 1];

        for (long[] row : minWeight) {
            Arrays.fill(row, inf);
        }
        minWeight[0][0] = 0L;

        for (int i = 1; i <= n; i++) {
            int weight = weights[i - 1];
            int value = values[i - 1];

            for (int v = 0; v <= totalValue; v++) {
                long current = minWeight[i - 1][v];

                if (v >= value
                        && minWeight[i - 1][v - value] != inf) {
                    long take = Math.addExact(
                            minWeight[i - 1][v - value],
                            (long) weight);
                    current = Math.min(current, take);
                }
                minWeight[i][v] = current;
            }
        }

        int bestValue = 0;
        for (int v = totalValue; v >= 0; v--) {
            if (minWeight[n][v] <= capacity) {
                bestValue = v;
                break;
            }
        }

        List<Integer> picks = new ArrayList<>();
        int remainingValue = bestValue;
        for (int i = n; i > 0; i--) {
            if (minWeight[i][remainingValue]
                    != minWeight[i - 1][remainingValue]) {
                picks.add(i - 1);
                remainingValue -= values[i - 1];
            }
        }

        Collections.reverse(picks);
        return new Solution(bestValue, minWeight[n][bestValue],
                            List.copyOf(picks));
    }

    private static void show(String label, Solution result) {
        System.out.println(label + ": value=" + result.value()
                + ", weight=" + result.weight()
                + ", items=" + result.items());
    }

    public static void main(String[] args) {
        int[] weights = {2, 3, 4, 5};
        int[] values = {3, 4, 5, 8};

        show("By capacity", byCapacity(weights, values, 8));
        show("By value", byValue(weights, values, 8));

        show("Large capacity", byValue(
                new int[] {400, 600, 700},
                new int[] {5, 6, 7},
                1000));

        show("Zero capacity", byValue(weights, values, 0));
        show("Tie, skip later item", byCapacity(
                new int[] {2, 2},
                new int[] {3, 3},
                2));

        show("Zero-value item", byValue(
                new int[] {1, 2},
                new int[] {0, 5},
                2));
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac -encoding UTF-8 KnapsackStateAxesDemo.java
java KnapsackStateAxesDemo
~~~

Stdout:

~~~text
By capacity: value=12, weight=8, items=[1, 3]
By value: value=12, weight=8, items=[1, 3]
Large capacity: value=11, weight=1000, items=[0, 1]
Zero capacity: value=0, weight=0, items=[]
Tie, skip later item: value=3, weight=2, items=[0]
Zero-value item: value=5, weight=2, items=[1]
~~~

### Explaining the Output

**By capacity** and **By value** both give value 12 from items 1 and 3. That is the unique optimal subset in this sample, so both reconstructions yield `[1,3]`.

**Large capacity** yields 11 with items `[0,1]`, total weight 1000. This illustrates choosing the value axis when V is much smaller than W.

**Zero capacity** can only pick the empty set since all items have positive weight.

**Tie, skip later item** has two identical items while capacity only allows one. Reconstruction skips the later item when the previous row matches, picking `[0]`.

**Zero-value item** has no reason to pick the weight-1 zero-value item in minimum-weight DP; only index 1 is taken, giving value 5 at weight 2.

### Code Details Worth Noting

- `validate` rejects null inputs, mismatched lengths, negative capacity, nonpositive weights, or negative values. Empty arrays are allowed.
- The capacity table's all-zero initialization **fits the at-most c state**. The value table uses `Arrays.fill(inf)` and sets only `M[0][0]=0`.
- `byValue` **never adds to INF**. It evaluates the take branch only when `M[i−1][v−value]` differs from `inf`.
- `Math.addExact` throws on `long` overflow instead of returning silently corrupted values.
- `byCapacity` reconstruction decrements `c` when taking an item, whereas `byValue` decrements `remainingValue`; both always decrement `i`.
- Lists are reversed into ascending index order and returned via `List.copyOf`.
- Total values too large for `int` array indexing are rejected. Still, even a table whose column count fits in `int` may **exceed available RAM**: this educational code does not guarantee allocation success for arbitrary sizes.

## 9. Invariants and Reconstruction Proofs

### Reconstructing C

At state `(i,c)`, we must build a subset of the first i items achieving **exact optimal value C[i][c]** using at most c weight.

- If `C[i][c]=C[i−1][c]`, skipping the last item preserves the same value, so decrementing i is safe.
- Otherwise, by the recurrence, taking the last item must achieve the optimal value. Record item i−1, subtract its weight from c, and decrement i.
- At i=0, only the empty set remains; reverse the collected items.

Item indices decrease strictly, so no item is taken twice; total weight never exceeds W, and total value equals C[n][W].

### Reconstructing M

First find the largest v* with `M[n][v*]≤W`. At state `(i,v)`, we must achieve **exact v** with minimum weight `M[i][v]` using the first i items.

- If `M[i][v]=M[i−1][v]`, skipping the last item still reaches v at minimum weight.
- Otherwise, taking is the optimal choice. Record the last item and subtract its value from v.
- When i=0, v must be 0 since `M[0][v>0]=INF`.

The final set has value v* and weight `M[n][v*]≤W`. Axis M also guarantees the recovered set has **minimum weight** among all subsets achieving value v*; axis C makes no secondary weight commitment among tied optimal subsets.

This explains why **two correct programs can print different item sets yet both be right** if they share the optimal value and satisfy all constraints.

## 10. Independent Testing and Edge Cases

A useful small-n check is **brute force** over all \(2^n\) subsets:
1. Compute each subset's total weight and value.
2. Discard subsets with weight >W.
3. Take the maximum value among valid subsets.
4. Compare with C[n][W] and the largest v having M[n][v]≤W.

Beyond comparing the **returned value**, validate the reconstructed item list: each index lies in `[0,n)`, no duplicates, total weight ≤W, and total value equals the optimum.

Cases to test:
- **n=0**, W=0 and W>0: value 0, empty list.
- **W=0** with positive-weight items: empty set only.
- **Single item fitting or not fitting**: taken or skipped accurately.
- **Item with v=0**: axis M avoids taking it when weight is positive.
- **Two items with identical weight/value**: multiple optimal sets exist, yet no item is repeated.
- **Large W, small V**: choose the value-indexed axis.
- **Small W, large V**: choose the capacity-indexed axis.
- **Unreachable exact values**: `M[i][v]` must be INF, never mistakenly zero-initialized.
- **Large numbers**: check addition overflow, allocation size, and pseudo-polynomial scaling.
- **Small random inputs**: compare both DPs against brute force to catch transition bugs.

Brute force runs in exponential time, so use it solely for **testing and verification** on small n, never as a substitute for DP on large inputs.

## 11. When Both W and V Are Too Large

Switching from capacity to value axis **does not** solve every input. When both W and V are huge, consider:
- **Meet-in-the-middle** when n is relatively small: split items into two halves, enumerate subsets in each half, and combine them.
- **Pareto frontier** of undominated weight–value states when practical inputs keep state counts small.
- **FPTAS / value-based approximation** for certain 0/1 knapsack variants: round or scale item values to shrink V, then run value-indexed DP; in exchange, the result carries a bounded approximation error per an approximation proof. Never claim it remains an **exact** solution after rounding.
- Branch-and-bound or exploiting special structure when extra constraints exist.

All such options must be analyzed against n, W, V, and solution-quality requirements; no single method is universally best.

## 12. Common Mistakes

1. **Confusing C[i][c] with "using exact c"** while initializing row 0 to 0. Here C tracks total weight **at most c**.
2. **Confusing M[i][v] with "reaching at least v".** The stated recurrence is for **exact v**.
3. **Initializing every cell of M to 0.** Unreachable positive values before any items must be INF.
4. **Adding to INF** unchecked, causing overflow and picking invalid branches.
5. **Returning M[n][V] as the answer.** That cell is the minimum weight to hit V, not the optimal value within W.
6. **Forgetting to scan for the largest v** with M[n][v]≤W.
7. **Reading row i instead of i−1 in the take branch**, accidentally permitting item reuse.
8. **Scanning ascending in 1D compression**, turning 0/1 into unbounded knapsack.
9. **Using max(v_i) as the column bound of M** instead of \(\sum_i v_i\).
10. **Comparing values while forgetting to check weights** during reconstruction.
11. **Assuming both axes must reconstruct the exact same subset.** Only the **optimal value** is guaranteed equal without a tie-breaking spec.
12. **Compressing to 1D yet expecting 2D-style reconstruction.** Previous rows have been overwritten.
13. **Skipping W=0, n=0, or v_i=0.** These test state and base-case definitions directly.
14. **Allowing out-of-contract weights or values** without updating recurrences and state domains.
15. **Treating O(nW), O(nV) as polynomial in bit-length** for arbitrary inputs.
16. **Ignoring RAM limits**, even when operation counts and index types fit theoretically.
17. **Rounding values for value DP and claiming exact results.** Approximation requires error analysis.
18. **Conflating value optimality with secondary weight optimality.** Axis C does not automatically break ties toward lighter weight.

## 13. Self-Check

**Question 1.** How do states C[i][c] and M[i][v] differ?

**Answer:** C stores the **maximum value** with total weight **at most c**. M stores the **minimum weight** to reach **exact value v**, or INF if unreachable.

**Question 2.** Why is C[0][5]=0 yet M[0][5]=INF?

**Answer:** With no items, the optimal value under capacity 5 is 0. Yet achieving **exact value 5** with zero items is impossible.

**Question 3.** How do we read the answer from table M?

**Answer:** Find the largest v with M[n][v]≤W. Never return weight M[n][V] as the optimal value.

**Question 4.** When W=1,000,000 and V=200, which table has fewer columns?

**Answer:** Value-indexed has V+1=201 columns, whereas capacity-indexed has W+1=1,000,001 columns. All else equal, value-indexed is far better in state count.

**Question 5.** Why must 1D DP loops go from high index down to low index in 0/1 knapsack?

**Answer:** So the take branch reads **the state from before the current item was processed**, preventing repeated use of that item.

**Question 6.** If both DPs return value 12 yet output different item sets, is there definitely a bug?

**Answer:** Not necessarily. If both sets are valid and achieve the optimal value 12, they may simply reflect different tie-breaks; asking for one optimal solution does not require uniqueness.

**Question 7.** What are the full-table complexities of both axes?

**Answer:** Capacity-indexed takes O(nW) time and O(nW) space; value-indexed takes O(nV) time and O(nV) space, where V is the sum of all item values. Both can be pseudo-polynomial.

**Question 8.** When should you consider another approach instead of swapping axes?

**Answer:** When both W and V are so large that neither table fits time or RAM limits; examine n and consider meet-in-the-middle, Pareto states, approximation, or domain structure.

**Takeaway:** For **0/1 knapsack**, capacity-indexed DP stores **max value under capacity c**, while value-indexed DP stores **min weight reaching exact value v** and scans for the largest v with weight at most W. Choose the axis with a **feasible arithmetic range**, preserve base cases, never add to INF, and **scan descending when compressing DP to one dimension**.
