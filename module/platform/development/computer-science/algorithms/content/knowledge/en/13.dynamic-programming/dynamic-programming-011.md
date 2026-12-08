# Dimension Reduction in Storage and Conditions for Preserving Data

**Dynamic programming space optimization** (dimension reduction) is the technique of replacing a multi-row or multi-layer state table with one or a few reused rows/layers. For example, replacing a 2D table `dp[i][c]` representing the solution after considering `i` items at capacity `c` with a 1D array `dp[c]`.

This idea often lowers **auxiliary space from `O(n·C)` to `O(C)`**, yet **it is not always valid**. When writing a new value into a cell, you can accidentally **overwrite a previous-layer value** that another state still needs to read. Hence update order—**ascending, descending, or using temporary variables**—is part of the correctness proof, not merely an optimization trick.

This lesson belongs to the **Dynamic Programming** topic and focuses on four foundational examples: **0/1 knapsack**, **unbounded knapsack**, **grid path counting**, and **longest common subsequence (LCS)**. Each example reveals whether a state depends on the **previous row**, **current row**, or **previous diagonal**, determining safe storage and scan direction.

## 1. Nature of a Dynamic Programming Table

Dynamic programming stores solutions to **subproblems** to avoid recomputing them. With two parameters, we often write `F(i,j)`, where:

- `i`: items or characters considered, or current row.
- `j`: capacity, sum, grid column, or prefix length of the second string.
- `F(i,j)`: optimal value, way count, or feasibility for those two parameters.

A direct implementation allocates:

```text
dp[0..n][0..C]
```

storing every row. Yet if `F(i,j)` **reads only row `i-1`**, then once row `i` finishes, older rows are no longer needed to **compute the final scalar value**. We can then use:

- **Two rows (rolling rows):** `previous[j]`, `current[j]`, swapping roles after each row.
- **One row (in-place rolling array):** one array `dp[j]` holding both new and old values, updated in an order that prevents misreads.

**The decisive question is not "can I drop dimension `i`?", but rather: after updating `dp[j]`, will subsequent steps still need the old value of that cell?**

### Dependency Diagrams

Consider a recurrence reading only the previous row:

```text
F(i,j) <- F(i-1,j) and F(i-1,j-w)
```

If we update `j` **from large to small** with `w>0`, then `j-w<j`, so `dp[j-w]` **has not yet been written in pass `i`**; it still holds `F(i-1,j-w)`. Scanning small to large lets `dp[j-w]` belong to the new row, altering the formula's meaning.

Another recurrence:

```text
F(i,j) <- F(i-1,j) and F(i,j-w)
```

instead **needs the already-updated cell from the same row**. With `w>0`, scanning `j` **from small to large** supplies the true `F(i,j-w)`.

Thus two visually similar recurrences demand **opposite** scan directions.

## 2. Preconditions Before Reducing Memory

Any space-compressed design must fully answer:

1. **State definition:** what does `dp[i][j]` mean? After compression, which layer does `dp[j]` hold at **each moment**?
2. **Dependencies:** does the formula read `dp[i-1][j]`, `dp[i][j-1]`, `dp[i-1][j-1]`, multiple prior layers, or a wider range?
3. **Write direction:** after updating `dp[j]`, do remaining uncomputed cells still need the **old value** of `dp[j]`?
4. **Boundaries/initialization:** are row `i=0`, capacity `j=0`, sum `0`, empty strings, or blocked cells initialized accurately?
5. **Single-use vs. multi-use semantics:** should updates allow **reusing an element within the same pass**?
6. **Required output:** is only the **optimal value** needed, or must **chosen decisions be reconstructed**? Retaining a table or auxiliary metadata for traceback may be necessary.
7. **Time and arithmetic:** does operation count stay intact, and do data types prevent overflow?

If a state depends on `i-2` in addition to `i-1`, one row may not suffice; **two or three layers** may be required. If dependencies lack a safe in-place update order, retain extra buffers or redesign. Space compression **cannot** blindly turn every 2D DP into 1D.

## 3. 0/1 Knapsack: Mandatory Descending Capacity Scan

**Problem:** given `n` items, each item `i` having positive integer weight `w_i` and nonnegative value `v_i`. Each item can be selected **at most once**. With nonnegative integer capacity `C`, find the maximum total value whose total weight does not exceed `C`.

Define `F(i,c)` as the optimal value using only **the first `i` items** with capacity `c`. With zero items or capacity `0` (all item weights positive), value is `0`.

Recurrence:

```text
F(0,c) = 0                 for all c in [0,C]

F(i,c) =
    F(i-1,c)               if w_i > c
    max(
        F(i-1,c),
        v_i + F(i-1,c-w_i)
    )                       if w_i <= c
```

The two options are **skipping item `i`** or **taking item `i` exactly once**. Both depend on row `i-1`; specifically when taking item `i`, remaining capacity must be solved using **items before `i`**, never reusing item `i` itself.

### Compressing 2D to 1D

Initialize `dp[0..C]=0`. For each item `(w_i,v_i)`, scan **`c=C,C-1,...,w_i`**:

```text
ALGORITHM ZERO_ONE_KNAPSACK_1D(items, C)
    dp[0..C] <- 0

    FOR EACH item (weight, value) IN items DO
        FOR c FROM C DOWNTO weight DO
            dp[c] <- MAX(dp[c], value + dp[c-weight])
        END FOR
    END FOR

    RETURN dp[C]
END ALGORITHM
```

**Key invariant:** before processing item `i`, `dp[c]=F(i-1,c)` for all `c`. During the descending scan, when updating `dp[c]`:

- `dp[c]` is still `F(i-1,c)`, because only indices **greater than `c`** have been updated.
- `dp[c-w_i]` is still `F(i-1,c-w_i)`, because `w_i>0` gives `c-w_i<c`, meaning that cell **has not yet been updated**.
- Setting `dp[c]=max(...)` therefore equals `F(i,c)`.

Once all `c` finish, the array holds `F(i,c)`. Induction on `i` proves the final array correct without retaining the entire table.

### Counterexample for Ascending Scan

Suppose there is **one item** `(weight=3,value=5)` and capacity `C=6`.

In 0/1 knapsack, this item can be taken once, so the optimum is **5**, not 10.

Scanning **upward**:

```text
initial: dp[0..6] = [0,0,0,0,0,0,0]

c=3: dp[3] = max(0, 5 + dp[0]) = 5
c=4: dp[4] = 5
c=5: dp[5] = 5
c=6: dp[6] = max(0, 5 + dp[3]) = 10   // WRONG FOR 0/1!
```

At `c=6`, `dp[3]` was already updated during **the current item's pass**, using the item a **second time**. Scanning upward accidentally alters the semantics to allow **repeating the same item**.

**Right direction for 0/1: descending.** This is a semantic constraint, not a speed hack.

## 4. Tracing 0/1 Knapsack with Multiple Items

Three items:

| Item | Weight | Value |
| --- | ---: | ---: |
| A | 2 | 4 |
| B | 3 | 5 |
| C | 4 | 7 |

Capacity `C=6`. 1D array `dp[c]` for `c` from 0 to 6:

```text
Initial:          [0,0,0,0,0,0,0]
After item A(2,4):[0,0,4,4,4,4,4]
After item B(3,5):[0,0,4,5,5,9,9]
After item C(4,7):[0,0,4,5,7,9,11]
```

Answer `dp[6]=11`, choosing A and C: total weight `2+4=6`, total value `4+7=11`.

Two copies of A cannot be picked in 0/1 knapsack even though their weights fit. This test catches wrong scan direction: if code returns 12 (three copies of A), it allows item reuse and **is no longer solving 0/1**.

### Complexity and Limits

- 2D table: **`O(n·C)`** time and **`O(n·C)`** space.
- 1D array: **`O(n·C)`** time and **`O(C)`** space.
- Compression does not reduce the number of logical `(i,c)` states evaluated; it only avoids storing obsolete rows.
- This remains **pseudo-polynomial**, because `C` is a **numeric value**, not the bit length encoding `C`.

If `w_i>0` and `v_i=0`, the update remains right. Zero or negative weights require revisiting the spec and loop bounds; the sample program **rejects non-positive weights** to preserve invariants and avoid edge anomalies.

## 5. Unbounded Knapsack: Ascending Capacity Scan

**Unbounded knapsack** also has weights and values, yet **each item type can be picked any number of times**. Define `U(i,c)` as the optimum using the first `i` item types with capacity `c`.

Recurrence when `w_i<=c`:

```text
U(i,c) = max(
    U(i-1,c),                // Skip type i
    v_i + U(i,c-w_i)         // Pick type i, may pick type i again
)
```

Critical difference: the substate after taking item `i` is **`U(i,c-w_i)` in row `i` itself**, not the prior row! Hence in 1D, when processing item type `i`, scan **`c=w_i,w_i+1,...,C` upward**:

```text
ALGORITHM UNBOUNDED_KNAPSACK_1D(items, C)
    dp[0..C] <- 0

    FOR EACH item type (weight, value) IN items DO
        FOR c FROM weight TO C DO
            dp[c] <- MAX(dp[c], value + dp[c-weight])
        END FOR
    END FOR

    RETURN dp[C]
END ALGORITHM
```

**Invariant:** just before pass `i`, `dp[c]=U(i-1,c)`. When scanning upward, `dp[c]` still holds the **previous row**, while `dp[c-weight]` already holds the **current row** since `weight>0`. Thus the update matches the unbounded recurrence exactly.

Using a descending loop as in 0/1 **blocks type `i` from reusing itself in the same pass**, returning wrong answers.

For types A, B, C from Section 4 with `C=6`, unbounded knapsack can take **three copies of A**:

`2+2+2=6`, total value `4+4+4=12`.

Hence the answer is **12**, higher than 0/1's **11**. Changing only **the scan order** changes **the problem being solved**.

| Property | 0/1 Knapsack | Unbounded Knapsack |
| --- | --- | --- |
| Per item/type | Chosen at most once | Chosen unlimited times |
| Source when picking item `i` | `F(i-1,c-w_i)` | `U(i,c-w_i)` |
| 1D `c` scan | **Descending** | **Ascending** |
| Result for `A=(2,4), B=(3,5), C=(4,7), C=6` | 11 | 12 |
| Time / Space | `O(nC)` / `O(C)` | `O(nC)` / `O(C)` |

**Note:** `C` in the complexity line denotes **capacity**, whereas A/B/C are item labels. Do not confuse the two meanings of `C`.

## 6. 0/1 Subset Sum: The Same Descending Principle

The **subset sum** problem asks whether **a subset** exists, each element used at most once, summing to exact `target`.

For **positive** integers, define `possible[i][s]`: can some elements among the first `i` sum to exact `s`? Formula:

```text
possible[i][s] =
    possible[i-1][s]
    OR (s >= x_i AND possible[i-1][s-x_i])
```

Base row `possible[0][0]=true`, with `s>0` set to `false`.

Compressed to `boolean[] dp`, we must scan **`s` from `target` down to `x_i`**:

```text
ALGORITHM SUBSET_SUM_01(numbers, target)
    dp[0] <- true
    dp[1..target] <- false

    FOR EACH positive number x IN numbers DO
        FOR s FROM target DOWNTO x DO
            dp[s] <- dp[s] OR dp[s-x]
        END FOR
    END FOR

    RETURN dp[target]
END ALGORITHM
```

**Counterexample for ascending scan:** array `[3,5]`, target `6`. No subset sums to `6`: achievable sums are `0,3,5,8`. Yet scanning **upward** on `3` sets `dp[3]=true` and then sets `dp[6]=true` from `dp[3]`: the algorithm **used 3 twice**. Descending scan returns **`false`** accurately.

Conversely, for target `8`, `3+5=8` is valid; descending DP returns **`true`**. For `target=0`, the empty subset is a solution, returning `true`.

Do not apply this `0..target` scan unchanged to **negative** numbers: achievable sums can go negative, requiring shifted indices, reachable-sum sets, or another structure.

## 7. Grid Path Counting: Why Scan Left-to-Right?

Consider an `R`-row, `C`-column grid with all cells open. Starting at top-left `(0,0)` and moving **down** or **right** each step, count paths to bottom-right `(R-1,C-1)`.

Let `G(r,c)` be the number of ways to reach `(r,c)`. Formula:

```text
G(0,0) = 1

G(r,c) = G(r-1,c) + G(r,c-1)
         (contribute 0 for out-of-bounds directions)
```

The full table takes `O(RC)` cells. While processing row `r`, we need only **the cell above** `G(r-1,c)` and **the cell to the left in the current row** `G(r,c-1)`. Thus one row suffices:

```text
ways[0..C-1] <- 0
ways[0] <- 1

FOR r FROM 0 TO R-1 DO
    FOR c FROM 1 TO C-1 DO
        ways[c] <- ways[c] + ways[c-1]
    END FOR
END FOR

RETURN ways[C-1]
```

Updating **left-to-right**:

- `ways[c]` is unmodified in row `r`, holding **the value above** `G(r-1,c)`.
- `ways[c-1]` was already updated in row `r`, holding **the value to the left** `G(r,c-1)`.

This executes the recurrence accurately. Scanning right-to-left leaves `ways[c-1]` in the **previous** row, producing wrong results.

Example **`3×4`** grid:

```text
Initial:      [1,0,0,0]
After row 0:  [1,1,1,1]
After row 1:  [1,2,3,4]
After row 2:  [1,3,6,10]

Paths: 10
```

Counting paths this way takes **`O(R·C)`** time and **`O(C)`** space instead of `O(R·C)`. When `R` or `C` equals `0`, there is no valid start/destination; the sample returns **`0`**. An obstacle-free grid with one row or one column has **`1` path**.

**Arithmetic note:** path counts grow fast. The Java program uses `long` and `Math.addExact` to catch overflow past `long`; when exact counts for large grids are required, use `BigInteger` or modular arithmetic per specification.

### What If the Grid Has Obstacles?

When `(r,c)` is blocked, set `ways[c]=0` **immediately during the current row** before computing later cells. Otherwise old path counts from the previous row in that cell could leak past the obstacle. Left-to-right scanning still works for remaining cells, provided start/end blocks and row-start initialization are handled consistently.

This illustrates **"read the right layer, write at the right time"**: besides scan direction, special states must be cleared before stale values get reused.

## 8. LCS: One Row Is Not Enough Without Saving the Old Diagonal

The **LCS (longest common subsequence)** of two strings is the longest sequence of characters appearing in the same relative order in both strings, **not necessarily contiguous**. LCS differs from **longest common substring**, which requires contiguous characters.

Given string `a` of length `m` and `b` of length `n`. Define `L(i,j)` as the LCS length between **the first `i` chars of `a`** and **the first `j` chars of `b`**:

```text
L(0,j) = 0
L(i,0) = 0

If a[i-1] == b[j-1]:
    L(i,j) = L(i-1,j-1) + 1
Else:
    L(i,j) = max(L(i-1,j), L(i,j-1))
```

Each cell may need **three dependencies**:

| Dependency | Meaning |
| --- | --- |
| `L(i-1,j)` | Cell **above**, from the previous row. |
| `L(i,j-1)` | Cell **to the left**, from the current row. |
| `L(i-1,j-1)` | **Top-left diagonal**, from the previous row. |

When updating `dp[j]` left-to-right, right before writing `dp[j]`:

- `dp[j]` still holds **top** `L(i-1,j)`.
- `dp[j-1]` already holds **left** `L(i,j-1)`.
- Yet **the old `dp[j-1]`**, i.e. diagonal `L(i-1,j-1)`, has already been overwritten.

Hence we keep a temporary variable `diagonal` holding the old diagonal value; `oldUp` saves `dp[j]` before it gets overwritten so it becomes `diagonal` for the next column.

```text
ALGORITHM LCS_LENGTH_ONE_ROW(a, b)
    dp[0..LENGTH(b)] <- 0

    FOR i FROM 1 TO LENGTH(a) DO
        diagonal <- 0

        FOR j FROM 1 TO LENGTH(b) DO
            oldUp <- dp[j]       // L(i-1,j)

            IF a[i-1] = b[j-1] THEN
                dp[j] <- diagonal + 1
            ELSE
                dp[j] <- MAX(dp[j], dp[j-1])
            END IF

            diagonal <- oldUp     // L(i-1,j) becomes diagonal for column j+1
        END FOR
    END FOR

    RETURN dp[LENGTH(b)]
END ALGORITHM
```

**Inner-loop invariant:** right before processing column `j` of row `i`, `dp[j]` is top, `dp[j-1]` is new left, and `diagonal` is old diagonal. This computes `L(i,j)` accurately, then promotes `oldUp` to the diagonal for the next column.

Example `a="ABCBDAB"`, `b="BDCABA"`: LCS length is **4**; valid LCSs include `"BCBA"` and `"BDAB"`. The program in Section 10 returns **4**, without reconstructing an explicit LCS string.

**Cost:** `O(m·n)` time, `O(n)` space along `b`'s length. When only **length** is needed, choosing the **shorter** string as the column axis achieves `O(min(m,n))` space; if **the LCS string itself** must be reconstructed, store extra info or use a more complex low-memory reconstruction method.

**Java example limitation:** `String.charAt` works on **UTF-16 units**, so the code below computes LCS over `char` units. This suits the ASCII strings in the example. If elements are defined as Unicode **code points** or **grapheme clusters**, redefine the unit of comparison before applying this code as-is.

## 9. Final Value vs. Solution Path

Compressing `dp[i][j]` down to `dp[j]` typically preserves enough info for the **final optimal value**. Yet a full table also supports **solution traceback**:

- In **0/1 knapsack**, listing exact chosen items commonly checks whether `F(i,c)` differs from `F(i-1,c)`, stepping backward in `i` and `c`. Once older rows are overwritten, direct traceback is no longer simple.
- In **LCS**, building the common subsequence normally compares top/left/diagonal cells across many rows.
- In **grid path counting**, one row suffices for the count; listing all paths or reconstructing a constrained path requires extra choice storage.

**Do not naively store a single `parent[c]` array assuming it reconstructs 0/1 solutions.** A `dp[c]` entry may have been set in an earlier pass while `parent[c-w]` gets overwritten in a later pass; following `parent` can mix layers and reuse an item twice. Proper traceback requires tracking **the pass/layer of each predecessor** or using a decision table/recomputation strategy.

Several options:

1. **Retain the full table** when traceback is needed and RAM allows.
2. **Store decisions** in a proven auxiliary structure, which may use less memory than the full table depending on the problem.
3. **Recompute DP segments during reconstruction**, trading time for space.
4. For LCS, **Hirschberg's algorithm** combines divide-and-conquer with row-wise DP to reconstruct an LCS in linear space along the shorter dimension, though with a different structure than returning length alone.

Memory reduction must never violate the problem's **output requirements**. If the prompt mandates printing chosen items or paths, returning only the optimal scalar leaves the task incomplete.

## 10. Complete Java 17+ Program

`RollingDpDemo.java` implements:

- **2D** and **1D** 0/1 knapsack, verifying identical outputs.
- **1D ascending** unbounded knapsack.
- **0/1 subset sum** with a **descending** boolean array.
- **Grid path counting** with a 1D array scanned **left-to-right**.
- **LCS** using one row and a `diagonal` variable for the old diagonal.

Code uses `long` for knapsack values and grid path counts; item values must be nonnegative and weights positive. Small sample cases do not overflow; grid path counting uses `Math.addExact` to signal overflow if encountered.

```java
import java.util.Objects;

public class RollingDpDemo {

    private static void validateItems(
            int[] weights, int[] values, int capacity) {
        Objects.requireNonNull(weights, "weights");
        Objects.requireNonNull(values, "values");
        if (capacity < 0 || weights.length != values.length) {
            throw new IllegalArgumentException(
                    "Capacity and item lengths must be valid");
        }
        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException(
                        "Weights positive, values nonnegative");
            }
        }
    }

    public static long zeroOneKnapsack2D(
            int[] weights, int[] values, int capacity) {
        validateItems(weights, values, capacity);
        int n = weights.length;
        long[][] dp = new long[n + 1][capacity + 1];

        for (int i = 1; i <= n; i++) {
            int weight = weights[i - 1];
            int value = values[i - 1];

            for (int c = 0; c <= capacity; c++) {
                long best = dp[i - 1][c];
                if (weight <= c) {
                    best = Math.max(best,
                            value + dp[i - 1][c - weight]);
                }
                dp[i][c] = best;
            }
        }
        return dp[n][capacity];
    }

    public static long zeroOneKnapsack1D(
            int[] weights, int[] values, int capacity) {
        validateItems(weights, values, capacity);
        long[] dp = new long[capacity + 1];

        for (int i = 0; i < weights.length; i++) {
            int weight = weights[i];
            int value = values[i];

            // 0/1: descending scan avoids reusing current item.
            for (int c = capacity; c >= weight; c--) {
                dp[c] = Math.max(dp[c], value + dp[c - weight]);
            }
        }
        return dp[capacity];
    }

    public static long unboundedKnapsack1D(
            int[] weights, int[] values, int capacity) {
        validateItems(weights, values, capacity);
        long[] dp = new long[capacity + 1];

        for (int i = 0; i < weights.length; i++) {
            int weight = weights[i];
            int value = values[i];

            // Unbounded: ascending scan allows reusing type i.
            for (int c = weight; c <= capacity; c++) {
                dp[c] = Math.max(dp[c], value + dp[c - weight]);
            }
        }
        return dp[capacity];
    }

    public static boolean subsetSum01(int[] numbers, int target) {
        Objects.requireNonNull(numbers, "numbers");
        if (target < 0) {
            throw new IllegalArgumentException("Negative target");
        }
        for (int number : numbers) {
            if (number <= 0) {
                throw new IllegalArgumentException(
                        "Only positive numbers supported");
            }
        }

        boolean[] possible = new boolean[target + 1];
        possible[0] = true;

        for (int number : numbers) {
            for (int s = target; s >= number; s--) {
                possible[s] |= possible[s - number];
            }
        }
        return possible[target];
    }

    public static long gridPaths1D(int rows, int cols) {
        if (rows < 0 || cols < 0) {
            throw new IllegalArgumentException("Negative grid size");
        }
        if (rows == 0 || cols == 0) {
            return 0;
        }

        long[] ways = new long[cols];
        ways[0] = 1;

        for (int row = 0; row < rows; row++) {
            // Old value at column c is the path count from the cell above.
            for (int col = 1; col < cols; col++) {
                ways[col] = Math.addExact(ways[col], ways[col - 1]);
            }
        }
        return ways[cols - 1];
    }

    public static int lcsLength1D(String a, String b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        int[] dp = new int[b.length() + 1];

        for (int i = 1; i <= a.length(); i++) {
            int diagonal = 0;
            for (int j = 1; j <= b.length(); j++) {
                int oldUp = dp[j];

                if (a.charAt(i - 1) == b.charAt(j - 1)) {
                    dp[j] = diagonal + 1;
                } else {
                    dp[j] = Math.max(dp[j], dp[j - 1]);
                }
                diagonal = oldUp;
            }
        }
        return dp[b.length()];
    }

    public static void main(String[] args) {
        int[] weights = {2, 3, 4};
        int[] values = {4, 5, 7};
        int capacity = 6;

        System.out.println("knapsack2D=" +
                zeroOneKnapsack2D(weights, values, capacity));
        System.out.println("knapsack1D=" +
                zeroOneKnapsack1D(weights, values, capacity));
        System.out.println("unbounded=" +
                unboundedKnapsack1D(weights, values, capacity));
        System.out.println("emptyItems=" +
                zeroOneKnapsack1D(new int[0], new int[0], 6));
        System.out.println("zeroCapacity=" +
                zeroOneKnapsack1D(weights, values, 0));

        int[] numbers = {3, 5};
        System.out.println("subset6=" + subsetSum01(numbers, 6));
        System.out.println("subset8=" + subsetSum01(numbers, 8));
        System.out.println("subset0=" + subsetSum01(numbers, 0));

        System.out.println("grid3x4=" + gridPaths1D(3, 4));
        System.out.println("grid1x5=" + gridPaths1D(1, 5));
        System.out.println("grid0x4=" + gridPaths1D(0, 4));

        System.out.println("lcsExample=" +
                lcsLength1D("ABCBDAB", "BDCABA"));
        System.out.println("lcsRepeat=" +
                lcsLength1D("AAAA", "AA"));
        System.out.println("lcsEmpty=" +
                lcsLength1D("", "ABC"));
    }
}
```

Compile and run:

```bash
javac RollingDpDemo.java
java RollingDpDemo
```

**Exact output:**

```text
knapsack2D=11
knapsack1D=11
unbounded=12
emptyItems=0
zeroCapacity=0
subset6=false
subset8=true
subset0=true
grid3x4=10
grid1x5=1
grid0x4=0
lcsExample=4
lcsRepeat=2
lcsEmpty=0
```

**Cross-check notes:**

- `knapsack2D` and `knapsack1D` both return **11**, confirming the 1D descending scan preserves 0/1 semantics on the test data.
- `unbounded=12` because `(2,4)` can be taken three times; 12 must not be considered valid for 0/1 knapsack.
- `emptyItems` and `zeroCapacity` are both 0 because no valid item can be picked in either case.
- `subset6=false` because `3+3` would wrongly reuse an element; `subset8=true` via `3+5`. `subset0=true` because the empty subset sums to 0.
- `grid3x4=10` matches three rows of prefix sums; a single-row grid has 1 way, while a zero-row grid has 0 ways.
- LCS of `"ABCBDAB"` and `"BDCABA"` has length 4; `"AAAA"` and `"AA"` have LCS length 2; an empty string yields LCS length 0.

None of the 1D methods mutate input arrays. Using a single row is a property of **intermediate states**, not because the problem itself is 1-dimensional.

## 11. Quick-Reference Table for Safe Scan Directions

| Problem | Dependencies to Preserve | 1D Scan Direction | Why |
| --- | --- | --- | --- |
| **0/1** knapsack | `F(i-1,c)`, `F(i-1,c-w)` | **`c` descending** | `dp[c-w]` remains on previous row, never reusing item `i`. |
| **0/1 subset sum** | `P(i-1,s)`, `P(i-1,s-x)` | **`s` descending** | Prevents reusing number `x` in the same pass. |
| **Unbounded** knapsack | `U(i-1,c)`, `U(i,c-w)` | **`c` ascending** | `dp[c-w]` is already on current row, permitting reuse of type `i`. |
| **Grid path counting** | `G(r-1,c)`, `G(r,c-1)` | **`c` ascending** | Reads old top cell and updated left cell. |
| **LCS** | Old top, new left, old diagonal | **`j` ascending**, saving `diagonal` | Old diagonal from previous row is overwritten unless saved separately. |

This table applies **to the stated recurrences and input domains**. If a problem changes to "at most `K` copies per item," "multi-directional moves," or "depends on two prior rows," re-derive scan direction from the dependency graph rather than copying blindly.

## 12. Common Pitfalls

1. **Scanning 0/1 knapsack upward** and accidentally taking an item multiple times.
2. **Scanning unbounded knapsack downward**, blocking reuse of the item type in the current pass.
3. **Not specifying what `dp[c]` means at each moment.** A cell can represent the old or new row mid-loop; never mix them.
4. **Skipping the `weight>0` check.** The `c-weight` index and progress proofs in these examples rely on this assumption.
5. **Forgetting `dp[0]=true` in subset sum.** The empty subset summing to 0 anchors every choice.
6. **Passing negative numbers to a `0..target` array subset sum** without shifting/adapting the index domain.
7. **Scanning grid paths right-to-left**, leaving `ways[c-1]` in the prior row.
8. **Not zeroing blocked grid cells in the current row**, letting old path counts leak past obstacles.
9. **Using `dp[j-1]` as the old diagonal in LCS** after it was already updated, giving wrong results.
10. **Forgetting `diagonal=oldUp` after each column**, corrupting the diagonal in the next iteration.
11. **Focusing only on optimal value when item lists/paths are required.** A single row may not suffice for reconstruction.
12. **Calling `O(C)` `O(1)` space.** `C` is an input parameter; reducing `O(nC)` to `O(C)` still scales with `C`.
13. **Ignoring numeric overflow.** Path counts or total values can exceed `int` or even `long`.
14. **Compressing to "one row" when dependencies reach `i-2`.** May require retaining multiple layers or redesigning.
15. **Confusing LCS with longest common substring.** LCS allows non-contiguous characters and uses a different recurrence.
16. **Assuming space compression always makes code faster.** Computed state count usually stays unchanged; the main gain is lower memory, sometimes at the expense of traceback.

## 13. Self-Check Exercises with Answers

**Question 1.** One item has weight 3, value 5, 0/1 knapsack capacity 6. If 1D DP returns 10, what is the bug? **Answer:** the item was used twice, typically due to an ascending capacity scan. The right answer is 5.

**Question 2.** Given items `(2,4),(3,5),(4,7)` and capacity 6, what do 0/1 and unbounded return? **Answer:** 0/1 returns 11 (picking 2 and 4); unbounded returns 12 (three copies of weight 2).

**Question 3.** Why does descending scan preserve `F(i-1,c-w)` in 0/1 knapsack? **Answer:** for `w>0`, `c-w<c`. While scanning downward, every index below `c` **has not yet been written in pass `i`**, still holding the previous row.

**Question 4.** Given `[3,5]` and `target=6`, is 0/1 subset sum true or false? **Answer:** false; 3 cannot be taken twice. Ascending scan produces a false positive.

**Question 5.** For a 3-row, 4-column grid, why does 1D compression return 10? **Answer:** successive rows hold `[1,1,1,1]`, `[1,2,3,4]`, `[1,3,6,10]`, giving 10 ways at the last cell.

**Question 6.** In LCS, why are `dp[j]` and `dp[j-1]` without `diagonal` insufficient? **Answer:** `dp[j-1]` already holds the **new row's** left cell, whereas the matching-characters branch needs the **old row's diagonal cell**.

**Question 7.** If a 2D DP state `F(i,j)` reads `F(i-2,j)`, can we immediately use one row like 0/1 knapsack? **Answer:** not automatically. You must retain enough prior layers or prove/design another update scheme that never loses needed values.

**Question 8.** A 0/1 knapsack task requires not only optimal value but also the names of chosen items. Can you keep just `dp[c]` and naively link `parent[c]`? **Answer:** not safely. `parent` can mix states from different item passes; use a traceback table or track predecessors with explicit layer/pass info.

**Question 9.** What is the complexity of 1D 0/1 knapsack with `n` items and capacity `C`? **Answer:** `O(nC)` time, `O(C)` space, instead of `O(nC)` space for 2D.

**Question 10.** Why is `target=0` in subset sum `true`, even for an empty array? **Answer:** picking **zero elements** sums to 0; that is the base state.

**Question 11.** If a grid has no obstacles yet has 0 rows, what is the sensible interpretation? **Answer:** there is no start or destination cell, so the sample returns 0 without allocating column arrays.

**Question 12.** A grid path-counting task needs exact counts that exceed `long`. Can space compression fix this? **Answer:** no. That is a **numeric range** issue requiring `BigInteger` or another exact representation; row compression only addresses memory layout.

## 14. Checklist for Applying Compression to a New DP Problem

1. Clearly write the **state definition**, row/layer parameters, and processing order.
2. List **every dependency** of `dp[i][j]`: previous row, same row, diagonal, or multiple layers.
3. When compressing `dp[i][j]` to `dp[j]`, verify **which cells still hold previous-row values** when read.
4. Pick **scan direction**: 0/1 usually descends; element reuse / same-row reads usually ascend—always derived from the exact formula.
5. If an **old diagonal** is also needed, save it in a temporary variable before overwriting (e.g., LCS).
6. Handle **initialization and boundaries**: capacity 0, empty set, empty grid, empty string, unreachable states.
7. If **solution reconstruction** is needed, plan separate time/space for choice metadata.
8. Test a tiny counterexample to catch **illegal item reuse** or reading the wrong layer.
9. Cross-check the 1D version against 2D or brute force on small inputs across all states.
10. Analyze **time `O(states)`** and **space `O(retained layers × row width)`** separately; never call `O(C)` constant.

**Key takeaway:** DP dimension reduction is not merely "deleting index `i`" from the table. Every read must access the exact **state version** required by the recurrence. Proving that update order never destroys values still needed is what keeps compressed data correct.
