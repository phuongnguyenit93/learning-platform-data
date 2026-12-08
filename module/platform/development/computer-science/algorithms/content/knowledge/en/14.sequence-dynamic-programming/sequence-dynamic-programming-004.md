# Edit Distance Between Two Strings

**Edit distance** measures the minimum cost to transform one string into another using specified edit operations. In its most common form, **Levenshtein distance**, there are three operations each costing **1** per application:

- **Insert:** add a character to the current string.
- **Delete:** remove a character from the current string.
- **Substitute/Replace:** change one character into another character.

Keeping an identical character costs **0**. The answer is the **minimum total cost**, not the count of differing characters at the same positions, nor is it necessarily a unique sequence of operations.

This lesson belongs to **Sequence Dynamic Programming**. We will design states over **two prefixes**, derive the DP recurrence, prove correctness, reconstruct an optimal edit script, reduce memory to two rows, handle Java/Unicode edge cases, and build a **standalone Java 17+ program** with exhaustive testing on small inputs.

## 1. Precisely Defining the Operations and Objective

Given two strings `source` and `target` of lengths `m` and `n` respectively (in an agreed "character" unit), compute the minimum number of insertions, deletions, or substitutions needed to turn `source` into `target`, each costing one unit.

Classic example:

```text
source = kitten
target = sitting

kitten  -- replace k with s --> sitten
sitten  -- replace e with i --> sittin
sittin  -- insert g at end  --> sitting

Total: 3 operations.
```

The result `3` is optimal, not just one valid way to do it. The proof in Section 4 explains why the DP recurrence does not miss a better script.

| String pair | Levenshtein distance | Reason |
| --- | ---: | --- |
| `"cat"` → `"cut"` | `1` | Replace `a` with `u` |
| `"abc"` → `"abc"` | `0` | No edits needed |
| `""` → `"abc"` | `3` | Insert three characters |
| `"abc"` → `""` | `3` | Delete three characters |
| `"flaw"` → `"lawn"` | `2` | Delete `f`, insert `n` |
| `"kitten"` → `"sitting"` | `3` | Two substitutions, one insertion |
| `"ab"` → `"ba"` | `2` | Two substitutions, or one deletion and one insertion |

**Important:** In standard Levenshtein, **swapping two adjacent characters is not an available operation**. That is why `"ab"` → `"ba"` takes `2` operations. A variant allowing *transposition* at cost 1 can yield a different answer; distinguish this when reading problem statements.

### Assumptions used throughout

1. Each insert, delete, and substitute has cost **1**, and keeping an equal character costs **0**.
2. Transformations apply to an ordered sequence of symbols; in Java, the main example uses **Unicode code points**, not assuming `String.length()` equals user-perceived character count.
3. Return only the **minimum value** unless asked to reconstruct the operations.
4. Input strings may be empty, contain Vietnamese diacritics, or non-BMP characters; Java `null` is invalid in the example API.
5. Finding all optimal scripts is not required; there can be **multiple edit scripts with the same cost**.

## 2. Why Position-by-Position Comparison or Greedy Fails

A flawed idea is counting differing positions and adding the length difference:

```text
source = abcde
target = bcde
```

Simply **deleting the leading `a`** gives the true cost **1**. Comparing characters by index as equal-length arrays mismatches the first four pairs because the entire content shifted by one position. One insertion/deletion shifts all subsequent positions; thus **Hamming distance** suits a different problem, typically two strings of **equal length** allowing only substitutions.

Similarly, a greedy choice such as "whenever the current two characters differ, always substitute" can miss a better insert/delete solution. When two prefixes mismatch, there are **three directions** to consider. Dynamic programming accurately compares total costs across all directions without recomputing countless subproblems.

A natural way to think: looking at the **last characters** of two prefixes, the final edit belongs to one of three categories (delete, insert, substitute/keep). That is why the problem has **optimal substructure**.

## 3. State Definition Over Two Prefixes

Let:

- `A` be the source string of `m` character units.
- `B` be the target string of `n` character units.
- `A[0..i)` be the **first `i` characters** of source.
- `B[0..j)` be the **first `j` characters** of target.

Define:

```text
dp[i][j] = minimum number of edits to transform
           A[0..i) into B[0..j)

0 <= i <= m
0 <= j <= n
```

Each cell is indexed by **two prefix lengths**, since the answer depends on both the source prefix considered and the target prefix to produce. Storing only `i` or only `j` cannot distinguish the subproblems.

### Base cases

When one prefix is empty:

```text
dp[0][0] = 0
dp[i][0] = i      // delete i characters
dp[0][j] = j      // insert j characters
```

Explanation:

- Transforming an empty string into a `j`-character string requires **j insertions**; no option uses fewer edits because each insertion adds at most one character.
- Transforming an `i`-character string into empty requires **i deletions**.
- Two empty strings take zero operations.

This is why the table has size **`(m+1)×(n+1)`**, including the row and column representing empty prefixes.

### State transition formula

For `i>0` and `j>0`, examine the two last characters `A[i−1]` and `B[j−1]`.

If they are equal, we can keep them as is:

```text
dp[i][j] = dp[i-1][j-1]          if A[i-1] == B[j-1]
```

If they differ, take the minimum of the three possibilities:

```text
dp[i][j] = 1 + min(
    dp[i-1][j],       // delete the last character of prefix A
    dp[i][j-1],       // insert the last character of prefix B
    dp[i-1][j-1]      // substitute the last character of A with B's
)
```

We can write this uniformly using **substitution cost** `cost=(A[i−1]==B[j−1] ? 0 : 1)`:

```text
dp[i][j] = min(
    dp[i-1][j]   + 1,      // DELETE
    dp[i][j-1]   + 1,      // INSERT
    dp[i-1][j-1] + cost    // KEEP / SUBSTITUTE
)
```

The unified formula is especially convenient in implementation because it handles equality and inequality together without splitting branches. For two equal characters, taking the diagonal at cost 0 is always optimal; there is no need to pay a cost when keeping.

## 4. Proof of Correctness of the DP Formula

**Proposition:** `dp[i][j]` equals the exact minimum Levenshtein cost to transform prefix `A[0..i)` into `B[0..j)`.

**Base case:** If `i=0`, the only way to form `j` target characters from an empty string is via insertions, so the cost is at least `j` and achievable in `j` steps. If `j=0`, deleting `i` characters takes at least `i` and is achievable. Thus boundary values are correct.

**Inductive step:** Assume all states with smaller index sum than `i+j` are already computed correctly. An optimal edit script can be normalized by aligning the final characters, falling into three ending cases:

1. The last source character is **deleted**: prior to that edit, `A[0..i−1)` must be transformed into `B[0..j)`, costing at least `dp[i−1][j]`, plus one deletion.
2. The last target character is **inserted**: prior to that, `A[0..i)` must be transformed into `B[0..j−1)`, costing at least `dp[i][j−1]`, plus one insertion.
3. The two last characters are **paired**: kept if equal, substituted if different, after transforming `A[0..i−1)` into `B[0..j−1)`, costing `dp[i−1][j−1]+cost`.

Each case yields a valid script achieving its candidate cost; conversely, every optimal script can be represented as a valid path on the prefix grid using these three step types. Taking the **min** of the candidates can therefore be neither greater than the true optimum nor smaller than a valid script. The two values are equal.

**Computation order:** Every cell `(i,j)` depends only on the cell above `(i−1,j)`, to the left `(i,j−1)`, and top-left diagonally `(i−1,j−1)`. Iterating `i` ascending from `1..m` and within each row `j` ascending from `1..n` ensures all needed cells are already solved. The final result is **`dp[m][n]`**.

**Termination:** There are finitely many `(m+1)(n+1)` cells, each solved once in two finite loops. There are no cyclic dependencies because each step to a subcell decreases `i+j`.

### Shortest-path perspective on a grid

Treat each cell `(i,j)` as a vertex. From `(i−1,j)` to `(i,j)` is delete, from `(i,j−1)` to `(i,j)` is insert, and from `(i−1,j−1)` to `(i,j)` is keep/substitute with weight 0 or 1. Every edge increases indices, forming a **directed acyclic graph (DAG)**. `dp[i][j]` is simply the shortest-path length from `(0,0)` to `(i,j)`. This is a general view of why DP takes the min of three predecessors.

## 5. Table-Filling Example: "cat" → "cut"

Set `A="cat"` (source) and `B="cut"` (target). The table has 4 rows and 4 columns since each has length 3.

| Source prefix \ Target | `""` | `"c"` | `"cu"` | `"cut"` |
| --- | ---: | ---: | ---: | ---: |
| `""` | 0 | 1 | 2 | 3 |
| `"c"` | 1 | 0 | 1 | 2 |
| `"ca"` | 2 | 1 | 1 | 2 |
| `"cat"` | 3 | 2 | 2 | **1** |

Interpretation:

- `dp[1][1]=0` because both prefixes contain only `c`.
- `dp[2][2]=1` because `"ca"` → `"cu"` only needs replacing `a` with `u`.
- `dp[3][3]=1` because the trailing `t` can be kept after turning `"ca"` into `"cu"`.

Optimal edit path:

```text
cat  -- replace a with u --> cut
```

The table shows the minimum number in the final cell, yet a **number table** alone does not spell out the sequence of operations. To build the edit operations, we need to **trace backwards** from `(m,n)` through the predecessors that produced the optimal value, then reverse the step order.

### Example where insert/delete shifts alignment

For `"abcde"` → `"bcde"`:

- Deleting the first `a` lets the remaining four characters stay unchanged.
- The distance is 1, not 4 or 5.
- An algorithm comparing only at equal indices misses this "shift" transformation.

This is why DP is especially well suited when **alignment** between two sequences is required.

## 6. Full-Table Implementation

Java idea for two symbol arrays `a[]`, `b[]`:

```java
int m = a.length, n = b.length;
int[][] dp = new int[m + 1][n + 1];

for (int i = 0; i <= m; i++) dp[i][0] = i;
for (int j = 0; j <= n; j++) dp[0][j] = j;

for (int i = 1; i <= m; i++) {
    for (int j = 1; j <= n; j++) {
        int cost = a[i - 1] == b[j - 1] ? 0 : 1;
        dp[i][j] = Math.min(
            dp[i - 1][j] + 1,
            Math.min(
                dp[i][j - 1] + 1,
                dp[i - 1][j - 1] + cost));
    }
}

int distance = dp[m][n];
```

*This is the DP core over pre-declared symbol arrays, not a standalone program. The full Java program is in Section 11.*

With `m` and `n` as the symbol counts of the two strings:

- **Time:** `Θ(mn)` for the whole table when `m,n≥1`; including empty-string cases, `O((m+1)(n+1))`.
- **Table memory:** `Θ((m+1)(n+1))` integer cells; often abbreviated `O(mn)` when both lengths are positive.
- **Reconstruction:** Keeping the full table allows reconstructing an optimal path in **`O(m+n)` steps**, since each step decreases `i`, `j`, or both.
- **No input mutation:** Java strings are immutable; DP allocates a new table. Converting inputs to code point arrays also uses its own memory.

If the problem only needs a single number and `m,n` can be large, allocating the whole table may be unnecessary. Consider the **two-row** version in the next section.

## 7. Memory Optimization with Two Rows (Rolling Array)

To compute `dp[i][j]`, we only need:

- Previous row: `dp[i−1][j]` and `dp[i−1][j−1]`.
- Left cell of the **current row**: `dp[i][j−1]`.

Thus only two one-dimensional arrays are needed:

```text
previous[j] = dp[i-1][j]
current[j]  = dp[i][j]

current[0] = i

current[j] = min(
    previous[j] + 1,                    // delete
    current[j-1] + 1,                   // insert
    previous[j-1] + (a[i-1] != b[j-1])  // keep/substitute
)
```

After each row, swap **references** `previous` and `current` instead of copying elements one by one. In the next row, `current[0]` and every `current[j]` will be overwritten from left to right, so there is no need for `Arrays.fill` on the whole array each iteration.

### Choosing the shorter dimension for columns

Levenshtein distance is **symmetric** when insert and delete both cost 1:

```text
distance(A,B) = distance(B,A)
```

An edit script turning `A` into `B` can be inverted (insert ↔ delete; substitute ↔ substitute) with the same cost. Consequently, if one string is longer, we put the longer string along rows and the **shorter string along columns**, so the two DP arrays have length only `min(m,n)+1`:

- **Auxiliary memory for the DP table part:** `O(min(m,n))`.
- **Time:** still `Θ(mn)` if both are non-empty, since one cell is still computed for each symbol pair.
- **Limitation:** only the final number remains; there is no longer enough information to trace back an optimal script simply as with the full table.

**Trade-off:** If *both* the distance and the edit sequence are needed, keeping the `O(mn)` table is usually the clearest choice. Techniques like **Hirschberg's** use divide-and-conquer to build an alignment in linear space, but are more complex to implement and require clearly defining the edits/tie-breaking criteria.

### An easily overlooked detail about Java and Unicode

If the implementation converts both `String`s into two `int[]` arrays via `codePoints().toArray()`, those two arrays themselves take **`O(m+n)` memory**, even when the rolling table uses only `O(min(m,n))`. Therefore:

- Stating "the two DP rows take `O(min(m,n))`" is **true for the table structure**.
- Stating "the whole Java method uses `O(min(m,n))` memory" is **false for an implementation allocating two code point arrays**.
- Total auxiliary memory of the sample rolling Java method is **`O(m+n)`** from storing the two symbol arrays, plus `O(min(m,n))` for the rows; the full table uses an additional `O(mn)`.

This distinction is especially important when analyzing real memory usage rather than just quoting the abstract DP recurrence.

## 8. Reconstructing an Edit Sequence

If you need instructions on how to turn one string into the other, not just a number, use the full table and start at `(m,n)`.

At each cell:

1. If the two last characters match **and** `dp[i][j]=dp[i−1][j−1]`, record **KEEP** and decrement both `i,j`.
2. If the current cell can come from diagonal `dp[i−1][j−1]+1`, record **SUBSTITUTE** and decrement both.
3. If it can come from above `dp[i−1][j]+1`, record **DELETE** and decrement `i`.
4. If it can come from the left `dp[i][j−1]+1`, record **INSERT** and decrement `j`.

Because some cells have multiple predecessors achieving the minimum, we need a **tie-breaking rule**. The Java program chooses the priority order **KEEP → SUBSTITUTE → DELETE → INSERT**. This is a policy determining **one** optimal script, without claiming it is the unique optimal script.

Since we walk from the last cell to the first cell, steps are collected in **reverse order**; call `Collections.reverse(steps)` before presenting the edit sequence from source to target.

Example for `"kitten"` → `"sitting"`:

```text
SUB(k->s)
KEEP(i)
KEEP(t)
KEEP(t)
SUB(e->i)
KEEP(n)
INS(g)
```

There are 7 alignment steps, of which **4 KEEP** cost 0, and **2 SUB** and **1 INS** cost 1 each. Total cost = **3**.

### Self-verifying the reconstruction

For each step:

- **KEEP:** consumes one source character, produces the same target character.
- **SUB:** consumes one source character, produces a different target character.
- **DEL:** consumes one source character, produces no target character.
- **INS:** consumes no source character, produces one target character.

Concatenating the **consumed** characters must reconstruct `source` exactly; concatenating the **produced** characters must reconstruct `target` exactly. Counting steps other than KEEP must equal `dp[m][n]`.

That is a stronger check than merely seeing a result string that "looks right". It catches bugs such as missing an INSERT, reversing step order, or confusing DELETE with SUBSTITUTE.

**Note on edit positions:** The step sequence is interpreted as a **left-to-right alignment**, not a list of operations with fixed indices in the original string. If an API requires edit coordinates at each step, indices shift after INSERT/DELETE and must be tracked relative to the **current** string state.

## 9. Unicode, Vietnamese Diacritics, and the Meaning of "One Character"

In Java, the term "character" has more than one counting convention:

| Unit | Java example | Meaning |
| --- | --- | --- |
| **UTF-16 code unit** | `s.length()`, `charAt` | Each `char` is 16 bits; non-BMP characters typically take **two** code units (surrogate pair) |
| **Unicode code point** | `s.codePoints()` | One Unicode code value; non-BMP emojis usually count as **one** code point |
| **Grapheme cluster (user-perceived character)** | Requires text segmentation algorithm | Can span multiple code points, e.g., letter + combining mark, or ZWJ-joined emoji |

Examples:

```text
"😀" is one Unicode code point, yet has String.length() == 2
(in UTF-16 code units).

"e" + U+0301 (combining acute accent) usually displays like "é"
(U+00E9), yet the two strings have different code points.
```

A DP algorithm over `char[]` can count differently from DP over `int[] codePoints`, especially when inserting/deleting emojis. If a spec says "length is the number of code points", an implementation using `String.length()` can be wrong.

The Java program here uses `codePoints().toArray()`. When comparing two strings with **different Unicode representations that are canonically equivalent**, agree on preprocessing, such as:

```java
String normalized =
    java.text.Normalizer.normalize(
        original, java.text.Normalizer.Form.NFC);
```

*This is an illustrative snippet; the variable `original` must be declared beforehand.*

For `"e\u0301"` and `"\u00E9"`, the distance by code point **before normalization** is `2`, whereas after normalizing both to `NFC` it is **0**. This is not a DP bug: **the inputs after preprocessing transformation are different**. Depending on the application, you may want to preserve code point differences or treat them as equivalent.

**NFC is not a grapheme segmentation algorithm.** A multi-code-point emoji or a letter with multiple combining marks can still be one grapheme cluster. If distance is defined per visible character, perform proper grapheme segmentation before running DP. You must also decide whether to distinguish letter case, diacritics, whitespace, and punctuation; any `lowercase` or normalization step **changes the definition of distance**.

### Regarding Vietnamese text

A Vietnamese letter can be precomposed or consist of a base letter plus combining marks. For matching people's names, multi-source input, or fuzzy search, a workflow might be:

1. Unicode-normalize both strings to the same form if the contract allows.
2. Decide whether to lowercase using an appropriate `Locale`.
3. Decide whether to compare by code point or grapheme cluster.
4. Only then compute edit distance.

Do not automatically strip Vietnamese accents if the problem must distinguish `ma`, `má`, `mà`. Stripping accents can help fuzzy search in some applications, but it is not the default semantics of Levenshtein.

## 10. Properties, Variants, and Algorithm Selection

### Three key properties

With non-negative unit costs over the same symbol type:

- **Non-negativity and identity of indiscernibles:** `d(A,B)≥0`; `d(A,A)=0`. Under the given operations, `d(A,B)=0` means the two symbol sequences are equal.
- **Symmetry:** `d(A,B)=d(B,A)` since every insert/delete/substitute can be reversed at the same cost.
- **Triangle inequality:** `d(A,C)≤d(A,B)+d(B,C)` because concatenating a script from A to B with a script from B to C gives a valid script from A to C.

A **very cheap lower bound** is:

```text
distance(A,B) >= abs(m - n)
```

Because only insert/delete change length, and each changes it by at most one unit. If you only need to know whether the distance is **at most k**, and `abs(m-n)>k`, you can return **false immediately** without building the table.

### You don't always need a full DP table

| Need | Approach | Notes |
| --- | --- | --- |
| Two short strings, need distance number | Two-row DP | Easy to implement, `O(mn)` time |
| Also need an optimal edit script | Full-table DP + backtrack | `O(mn)` table memory; multiple scripts may be optimal |
| Only care if `distance≤k` for small `k` | DP in a band around the diagonal (*banded DP*) | Only cells with `abs(i−j)≤k` are needed for scripts of cost ≤ k; must handle boundaries/threshold clamping properly |
| Long strings, suitable alphabet/bitset | Bit-parallel optimized algorithms | Must understand assumptions, machine word size, and encoding; not automatically faster for all inputs |
| Many approximate queries | Indexing, lower-bound filtering, BK-tree when metric applies | Account for index build cost, updates, string lengths, and data distribution |
| Need alignment in linear memory | Divide-and-conquer like Hirschberg | More complex than full-table traceback |
| **Adjacent character swap** allowed | Damerau–Levenshtein variant | Must state exact variant and recurrence; do not take the 3-op DP and tweak arbitrarily |

In **banded DP** for threshold `k`, if the true distance is `≤k`, no optimal edit path can stray far from the diagonal `abs(i−j)>k` because the prefix length difference requires at least that many inserts/deletes. Exploring only the appropriate band can reduce work to order `O(k·max(m,n))` in some implementations (including boundary handling) when `k` is small; returning the **exact distance if it exceeds k** is not guaranteed from such a banded table.

### Two easily confused variants

**Damerau–Levenshtein:** Adds swapping two **adjacent** characters. For `"ab"` → `"ba"`, standard Levenshtein gives `2`, while a variant allowing unit-cost transposition can give `1`. There are multiple transposition models (such as restricted/OSA and unrestricted Damerau), so you must specify the algorithm and operation-combination rules rather than mixing formulas.

**Insert-and-delete-only distance:** If **SUBSTITUTE is disallowed**, the optimal cost with unit insert/delete is:

```text
distance_insert_delete(A,B) = m + n - 2 * LCS(A,B)
```

where `LCS` is the longest common subsequence length. This formula is **not generally valid** for Levenshtein with cost-1 SUBSTITUTE. For example, `"a"` → `"b"`: Levenshtein is `1` (substitute), whereas insert/delete-only distance is `2`.

### Weighted edits

If the problem specifies insertion cost `c_ins`, deletion cost `c_del`, and substitution cost `c_sub`, the recurrence becomes:

```text
dp[i][j] = min(
    dp[i-1][j] + c_del,
    dp[i][j-1] + c_ins,
    dp[i-1][j-1] + (A[i-1] == B[j-1] ? 0 : c_sub)
)
```

Also update boundaries `dp[i][0]=i*c_del` and `dp[0][j]=j*c_ins`. If `c_ins!=c_del`, the distance may **no longer be symmetric**. If substitution costs more than deleting then inserting, an optimal script may pick two operations instead of SUBSTITUTE. With negative costs or context-dependent costs, standard metric assumptions and the recurrence must be re-examined.

## 11. Java 17+ — Full Table, Two Rows, and Reconstruction

The **EditDistanceDemo.java** program below implements:

- `fullDistance`: full `dp` table returning `dp[m][n]`.
- `rollingDistance`: uses only two DP rows, choosing the shorter dimension as columns to reduce **table memory**, while still storing both strings' code point arrays.
- `trace`: returns an optimal `KEEP/SUB/DEL/INS` sequence; fixed priority `KEEP → SUB → DEL → INS` when multiple equally good paths exist.
- `verifyTrace`: reconstructs source/target symbols from the step sequence, verifying non-KEEP operation count equals the returned distance.
- `testAllSmallPairs`: generates all strings of length 0 to 4 over alphabet `{a,b,c}`, checks all **14,641 pairs** three ways, and verifies symmetry and traceback paths.

The unit is **Unicode code point**. For simplicity, printing a single code point uses `Character.toChars`; there is no mutation of the caller's immutable strings.

### Complete source code

Save in file **EditDistanceDemo.java**:

```java
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class EditDistanceDemo {
    record Step(String op, String from, String to) {
        @Override
        public String toString() {
            return switch (op) {
                case "KEEP" -> "KEEP(" + from + ")";
                case "SUB" -> "SUB(" + from + "->" + to + ")";
                case "DEL" -> "DEL(" + from + ")";
                case "INS" -> "INS(" + to + ")";
                default -> throw new AssertionError("unknown op");
            };
        }
    }

    record Trace(int distance, List<Step> steps) {}

    static int[] points(String s) {
        return Objects.requireNonNull(s, "string")
                      .codePoints().toArray();
    }

    static int[][] table(int[] a, int[] b) {
        int m = a.length;
        int n = b.length;
        int[][] dp = new int[m + 1][n + 1];

        for (int i = 0; i <= m; i++) {
            dp[i][0] = i;
        }
        for (int j = 0; j <= n; j++) {
            dp[0][j] = j;
        }

        for (int i = 1; i <= m; i++) {
            for (int j = 1; j <= n; j++) {
                int cost = a[i - 1] == b[j - 1] ? 0 : 1;
                dp[i][j] = Math.min(
                    dp[i - 1][j] + 1,
                    Math.min(
                        dp[i][j - 1] + 1,
                        dp[i - 1][j - 1] + cost));
            }
        }
        return dp;
    }

    static int fullDistance(String source, String target) {
        int[] a = points(source);
        int[] b = points(target);
        int[][] dp = table(a, b);
        return dp[a.length][b.length];
    }

    static int rollingDistance(String source, String target) {
        int[] a = points(source);
        int[] b = points(target);

        // Use the shorter string as the DP columns.
        // With equal insert/delete unit costs, distance is symmetric.
        if (b.length > a.length) {
            int[] swap = a;
            a = b;
            b = swap;
        }

        int[] previous = new int[b.length + 1];
        int[] current = new int[b.length + 1];
        for (int j = 0; j <= b.length; j++) {
            previous[j] = j;
        }

        for (int i = 1; i <= a.length; i++) {
            current[0] = i;
            for (int j = 1; j <= b.length; j++) {
                int cost = a[i - 1] == b[j - 1] ? 0 : 1;
                current[j] = Math.min(
                    previous[j] + 1,
                    Math.min(
                        current[j - 1] + 1,
                        previous[j - 1] + cost));
            }
            int[] swap = previous;
            previous = current;
            current = swap;
        }

        return previous[b.length];
    }

    static String symbol(int codePoint) {
        return new String(Character.toChars(codePoint));
    }

    static Trace trace(String source, String target) {
        int[] a = points(source);
        int[] b = points(target);
        int[][] dp = table(a, b);
        int i = a.length, j = b.length;

        List<Step> reversed = new ArrayList<>();
        while (i > 0 || j > 0) {
            // Priority 1: keep matching character.
            if (i > 0 && j > 0
                    && a[i - 1] == b[j - 1]
                    && dp[i][j] == dp[i - 1][j - 1]) {
                String x = symbol(a[i - 1]);
                reversed.add(new Step("KEEP", x, x));
                i--;
                j--;
            // Priority 2: substitute differing character.
            } else if (i > 0 && j > 0
                    && dp[i][j] == dp[i - 1][j - 1] + 1) {
                reversed.add(new Step(
                    "SUB", symbol(a[i - 1]), symbol(b[j - 1])));
                i--;
                j--;
            // Priority 3: delete source character.
            } else if (i > 0
                    && dp[i][j] == dp[i - 1][j] + 1) {
                reversed.add(new Step(
                    "DEL", symbol(a[i - 1]), ""));
                i--;
            // Priority 4: insert target character.
            } else if (j > 0
                    && dp[i][j] == dp[i][j - 1] + 1) {
                reversed.add(new Step(
                    "INS", "", symbol(b[j - 1])));
                j--;
            } else {
                throw new AssertionError("bad DP backtrace");
            }
        }

        Collections.reverse(reversed);
        return new Trace(dp[a.length][b.length], reversed);
    }

    static boolean verifyTrace(String source, String target,
                               Trace trace) {
        Objects.requireNonNull(trace, "trace");
        StringBuilder consumed = new StringBuilder();
        StringBuilder produced = new StringBuilder();
        int edits = 0;

        for (Step step : trace.steps()) {
            if (!step.op().equals("INS")) {
                consumed.append(step.from());
            }
            if (!step.op().equals("DEL")) {
                produced.append(step.to());
            }
            if (!step.op().equals("KEEP")) {
                edits++;
            }
        }

        return consumed.toString().equals(source)
            && produced.toString().equals(target)
            && edits == trace.distance();
    }

    static List<String> smallWords() {
        List<String> all = new ArrayList<>();
        all.add("");
        for (int length = 1; length <= 4; length++) {
            int variations = 1;
            for (int i = 0; i < length; i++) {
                variations *= 3;
            }
            for (int encoded = 0; encoded < variations; encoded++) {
                int code = encoded;
                StringBuilder word = new StringBuilder();
                for (int i = 0; i < length; i++) {
                    word.append((char) ('a' + code % 3));
                    code /= 3;
                }
                all.add(word.toString());
            }
        }
        return all;
    }

    static int testAllSmallPairs() {
        List<String> words = smallWords();
        int cases = 0;

        for (String source : words) {
            for (String target : words) {
                int full = fullDistance(source, target);
                int rolling = rollingDistance(source, target);
                int symmetric = rollingDistance(target, source);
                Trace script = trace(source, target);

                if (full != rolling
                        || full != symmetric
                        || script.distance() != full
                        || !verifyTrace(source, target, script)) {
                    throw new AssertionError(
                        "Mismatch: " + source + " -> " + target);
                }
                cases++;
            }
        }
        return cases;
    }

    public static void main(String[] args) {
        System.out.println("kitten -> sitting: "
                           + fullDistance("kitten", "sitting"));
        System.out.println("flaw -> lawn: "
                           + rollingDistance("flaw", "lawn"));
        System.out.println("ab -> ba: "
                           + rollingDistance("ab", "ba"));
        System.out.println("empty -> cat: "
                           + rollingDistance("", "cat"));

        Trace script = trace("kitten", "sitting");
        System.out.println("Trace: " + script.steps());
        System.out.println("Trace valid: "
                           + verifyTrace("kitten", "sitting", script));

        String decomposed = "e\u0301";
        String composed = "\u00E9";
        System.out.println("Accent raw: "
                           + rollingDistance(decomposed, composed));
        System.out.println("Accent NFC: "
                           + rollingDistance(
                               Normalizer.normalize(
                                   decomposed, Normalizer.Form.NFC),
                               Normalizer.normalize(
                                   composed, Normalizer.Form.NFC)));
        System.out.println("Emoji -> empty: "
                           + rollingDistance("😀", ""));

        System.out.println("Exhaustive: "
                           + testAllSmallPairs() + " pairs OK");
    }
}
```

Compile and run on **JDK 17+** using the exact filename/class name:

```bash
javac -encoding UTF-8 EditDistanceDemo.java
java EditDistanceDemo
```

Expected stdout:

```text
kitten -> sitting: 3
flaw -> lawn: 2
ab -> ba: 2
empty -> cat: 3
Trace: [SUB(k->s), KEEP(i), KEEP(t), KEEP(t), SUB(e->i), KEEP(n), INS(g)]
Trace valid: true
Accent raw: 2
Accent NFC: 0
Emoji -> empty: 1
Exhaustive: 14641 pairs OK
```

### Reading the output without over-extrapolating

- `"kitten"` → `"sitting"` has distance 3 using the three unit edits.
- `"ab"` → `"ba"` has distance 2 in **standard Levenshtein**. If a library returns 1, check whether it enables transposition.
- `trace` lists **KEEP** steps as well to reconstruct the alignment. Only SUB/DEL/INS cost 1, totaling 3.
- Original strings **are not modified**; every table, code point array, and step list is newly allocated data.
- `"e\u0301"` and `"\u00E9"` are processed by code point; Unicode normalization **NFC** makes the two canonically equivalent strings identical for this example.
- Distance `"😀"` → `""` equals **1** because the emoji is one code point; comparing directly by UTF-16 code unit length can give a different result.
- The word set has `1+3+9+27+81=121` strings, including the empty string. The test runs all **121×121=14,641 pairs**, checking that the full table matches the two-row version, symmetry holds, scripts have exact cost, and consumed/produced symbols faithfully reconstruct input/output. This is a useful test, though it **does not replace the DP proof** in Section 4.

**Implementation limits:** The DP table consumes memory proportional to the product of both lengths and may not fit in heap for very long strings. Two code point arrays also take linear memory. Data with very long strings needs size limits, maximum thresholds, or more suitable algorithms. Length/cost values use `int`, subject to numeric and Java array-size limits.

## 12. Common Mistakes When Solving Edit Distance

**1. Confusing with Hamming distance.** Counting differing characters at the same index mishandles position shifts after insert/delete. Hamming generally considers equal-length strings without insert/delete.

**2. Forgetting the empty-string cases.** Row `dp[0][j]=j` and column `dp[i][0]=i` must be filled completely before interior cells, including `dp[0][0]=0`.

**3. Wrong indexing.** `dp[i][j]` represents **prefix lengths** `i,j`; the corresponding last characters are `A[i−1]` and `B[j−1]`, not `A[i]` or `B[j]`.

**4. Computing in the wrong direction.** In two-row DP, `current[j−1]` must already be computed, so the `j` loop runs **left to right**. Reversing to right→left without changing storage strategy reads stale values.

**5. Mixing up insert/delete roles in descriptions.** `dp[i−1][j]+1` deletes a character from **source**; `dp[i][j−1]+1` inserts a character to build **target**. With uniform cost 1, swapping names may not break the numerical value, but it breaks reconstruction.

**6. Not reversing the operation list after backtracking.** Tracing from `dp[m][n]` back to `dp[0][0]` produces reverse chronological order; reverse it to apply start-to-finish.

**7. Assuming there is a unique optimal script.** Multiple predecessors can tie for the min. A tie-breaking rule merely picks one of the optimal scripts, not a universal "canonical script".

**8. Miscounting KEEP cost.** Matching characters move diagonally at cost 0; do not count every path step as a cost-1 edit.

**9. Claiming rolling DP uses `O(1)` or the whole program uses `O(min(m,n))`.** Two rows use linear memory in the shorter dimension; if two code point arrays are stored, total method memory remains linear in `m+n`.

**10. Using `String.length()` as true Unicode character count.** Java `length()` counts UTF-16 code units. A non-BMP code point can occupy two code units; a grapheme cluster is yet another concept.

**11. Not stating the normalization policy.** Visually identical strings can have different code points; decisions on NFC/case folding/diacritics must be specified in the contract before comparison.

**12. Adding transposition without changing the algorithm.** Standard Levenshtein has no transposition. If added, use the formula of the chosen variant and understand its constraints.

**13. Claiming the LCS formula works for any edit distance.** `m+n−2·LCS` applies only to **unit insert/delete without substitution** or an equivalent cost model, not verbatim to Levenshtein with unit substitution.

**14. Not checking weighted-cost cases.** Changing an operation's cost requires changing both boundaries and transitions. Symmetry can vanish when insert and delete costs differ.

**15. Using full DP for arbitrarily long strings without estimating RAM.** `(m+1)(n+1)` `int` cells can be enormous. If only the distance number is needed, consider rolling; if only checking `distance≤k`, consider lower bounds and a suitable banded algorithm.

## 13. Exercises and Hints

**Exercise 1 — Fill the table by hand.** Fill `dp` for `"horse"` → `"ros"` with insert/delete/substitute cost 1. The right answer is **3**. Write at least one valid edit script and prove from the table that fewer cannot be used.

**Exercise 2 — Distinguish Hamming.** Compute Hamming distance (when applicable) and Levenshtein distance of `"abcde"` and `"bcdea"`. Why can't a single shift be represented by a single SUBSTITUTE?

**Exercise 3 — Multiple tracebacks.** Compute the distance `"ab"` → `"ba"`. State two optimal scripts of cost 2, e.g., two SUBSTITUTEs and one DELETE plus one INSERT. Different tie-break orders produce different scripts yet the same distance.

**Exercise 4 — Two-row memory.** Rewrite the formula using `previous` and `current`. Why is `current[j−1]` a cell of the **current** row while `previous[j]` is a cell of the **previous** row? Prove that after each iteration, the entire `previous[]` equals the newly computed DP row.

**Exercise 5 — Empty prefixes.** Explain why `d("", "abc")=3`, `d("abc","")=3`, and `d("","")=0`; check the code with `null` strings and choose an appropriate error contract.

**Exercise 6 — Unicode.** In Java, compare `"😀".length()` with `"😀".codePointCount(0,"😀".length())`. What difference do the two measurements make when computing the distance from an emoji to an empty string? Why isn't a code point synonymous with a grapheme cluster?

**Exercise 7 — Vietnamese normalization.** Create `"e\u0301"` and `"\u00E9"`, compute code-point distance before and after NFC. Explain why the result changes and which problems should not auto-normalize.

**Exercise 8 — Transposition.** Why does standard Levenshtein give `2` for `"ab"` → `"ba"`? If adjacent swaps cost 1, design an additional rule while noting that restricted and unrestricted variants differ.

**Exercise 9 — Weights.** Given `c_ins=2`, `c_del=2`, `c_sub=1`. Rewrite boundaries and transition; compute the distance `"a"` → `""`. Then set `c_ins=1`, `c_del=3` and check why symmetry can fail.

**Exercise 10 — Threshold k.** When checking only `d(A,B)≤2`, if the two strings differ in length by 5, do you need to compute DP? For very large `m≈n`, sketch the idea of computing only cells inside the band `abs(i−j)≤2`.

**Exercise 11 — Conversion testing.** Generate all strings over the small alphabet `{a,b}` of length ≤ 4; cross-check full table, two-row, and backtrack. Verify symmetry, distance to empty string, and total operation cost.

**Exercise 12 — Choosing variants.** A typing autocorrect system often sees adjacent-character swaps; a DNA-segment comparison system allows only insert/delete; a user-input Unicode string checker handles raw user text. For each system, what assumptions must be clarified before applying an edit distance formula?

## 14. Completion Checklist

1. **Are the operations right?** Does the problem use standard Levenshtein (INSERT, DELETE, SUBSTITUTE), Hamming, Damerau, or INSERT/DELETE only? What is each operation's cost?
2. **What is the symbol unit?** UTF-16 code unit, Unicode code point, grapheme, or token? Should it normalize first?
3. **Does the state hold enough information?** `dp[i][j]` must correspond to two prefixes; last characters are `A[i−1]` and `B[j−1]`.
4. **Are base cases accurate?** Do `dp[0][0]=0`, `dp[i][0]=i`, `dp[0][j]=j` follow unit costs?
5. **Is the transition complete?** Are all three options considered and is KEEP given cost 0 when the two characters match?
6. **Is computation order right?** Are top/left/diagonal cells already computed when needed, with no uninitialized reads?
7. **If a script is needed, is backtrack correct?** Follow only min-producing edges, have a tie-break, reverse steps, and verify consumed/produced?
8. **Is complexity clear?** `O(mn)` time, `O(mn)` full table or `O(min(m,n))` for two rows; include memory for converting strings to symbol arrays.
9. **Are edge inputs handled?** Empty strings, identical strings, large length differences, repeated characters, emojis, and different Unicode representations.
10. **Verified?** Compare full table with rolling, test optimal conversion scripts, cross-check small string pairs and distance properties?

**Completion criterion:** You can independently design the Levenshtein formula from two prefixes, prove correctness via optimal substructure, implement both full-table and two-row Java 17+, reconstruct a valid edit sequence of optimal total cost, and accurately distinguish Unicode units as well as edit distance variants before applying them.
