# Interleaving Two Strings to Form a Target String

**Interleaving strings** is the problem of deciding whether a target string can be formed by taking characters sequentially from two source strings while **preserving the relative order of characters within each source string**. At each step, we pick the **next character** from either the first source or the second source; we may not reverse order within a source, skip a character, or reuse an already-taken character.

This is a classic example of **sequence dynamic programming**: the choice at a position can be ambiguous when both strings contain matching characters. Greedily taking the first matching character from one source can lead to a dead end even when another sequence of choices succeeds. Dynamic programming remembers how many characters of each source have been consumed, avoiding recomputing duplicate branches.

**Learning objectives:** state the interleaving condition precisely; define state `dp[i][j]`, base cases, and transitions; explain table-filling order and prove correctness; implement a 2D version to trace one interleaving and a 1D version to save memory; distinguish existence checking from counting ways; handle empty cases, repeated characters, Unicode data, and memory limits; run a Java 17+ example with verified output.

## 1. Exact Problem Definition

Given three strings `s1`, `s2`, and `target`. Let `m=s1.length()` and `n=s2.length()`. Can we form `target` as a sequence consisting of all `m` characters in order from `s1` and all `n` characters in order from `s2`?

An equivalent formulation uses two pointers:

- Initially `i=0` on `s1`, `j=0` on `s2`; no characters formed yet.
- To form the next character, take `s1[i]` and increment `i`, or take `s2[j]` and increment `j`, provided the chosen source still has remaining characters.
- The chosen character must match the next character of `target`.
- Succeed when **all of `target`** is formed and simultaneously `i=m`, `j=n`.

The length condition is:

**`target.length() = m + n`.**

This is a **necessary but insufficient condition**. Having the right length does not mean the order or characters match. In Java, check using wide addition such as `(long)m+n` when needed to avoid integer overflow in the length-sum expression.

### Valid example

`s1="ab"`, `s2="cd"`, `target="acbd"`.

We can build `target` in order:

| Step | Character taken | Source | Used from `s1` | Used from `s2` |
|---:|---|---|---:|---:|
| 1 | a | s1 | 1 | 0 |
| 2 | c | s2 | 1 | 1 |
| 3 | b | s1 | 2 | 1 |
| 4 | d | s2 | 2 | 2 |

The source-choice string is **`ABAB`** (`A` denotes `s1`, `B` denotes `s2`). Characters of `s1` remain `a` then `b`; those of `s2` remain `c` then `d`. Thus the answer is **true**.

### Invalid example

`s1="ab"`, `s2="cd"`, `target="adbc"`.

The three strings have the right total length and **the same counts of each character**, yet `target` requires `d` before `c`. In `s2`, `c` must precede `d`, so **no valid interleaving exists**. The answer is **false**.

This shows that checking character frequency tables or sorting the characters of the three strings can only rule out some invalid cases, **never prove ordering**.

### Distinguishing from similarly named problems

- **Interleaving:** uses every character of each source exactly once while preserving order within each source.
- **Subsequence:** allows skipping characters in a sequence while keeping the order of the remaining characters.
- **Substring:** contiguous character slice, no skipping in between.
- **Anagram:** same multiset of characters without preserving order within each source.
- **Shuffle/interleave allowing internal reordering:** if permuting within each source is allowed, that is a different problem.

Even the condition "both `s1` and `s2` are subsequences of `target`" is insufficient, because the two subsequences might share a single position in `target`. For example, `s1="a"`, `s2="a"`, `target="ab"`: individually each source is a subsequence of `target`, yet `target` only has one `'a'` and cannot supply **both** sources.

## 2. Why Can Greedy Fail?

When the next character of **both sources** matches the next character of `target`, there are two options. One option may succeed while the other fails a few steps later. Picking one option and **never backtracking** can falsely report `false`.

Example:

`s1="ab"`, `s2="ac"`, `target="acab"`.

- Initially both `s1[0]` and `s2[0]` equal `'a'`.
- If we greedily take `'a'` from **`s1`**, the remaining state has `s1="b"`, `s2="ac"`, and remaining target `"cab"`. The next required character is `'c'`, yet neither head `s1='b'` nor `s2='a'` matches ⇒ dead end.
- If we take `'a'` from **`s2`**, then `'c'` from `s2`, then `'a'`, `'b'` from `s1`, we form `acab`.

Thus one valid choice sequence is **`BBAA`**. The heuristic "always take `s1` when `s1` matches" is wrong, even though each individual step picked a matching character.

**Conclusion:** both branches must be explored when both are feasible, or enough state must be stored to know whether a branch can lead to a solution. Using DP handles overlapping states without an exponential recursion tree.

## 3. Two-Prefix DP State Design

Define:

**`dp[i][j] = true` if `target[0..i+j)` can be formed by interleaving `s1[0..i)` and `s2[0..j)`.**

Here `[l,r)` is a half-open index interval: inclusive of `l`, exclusive of `r`. Indices `i` and `j` track the **number of characters taken** from each source, not the last character's index.

- `0≤i≤m`.
- `0≤j≤n`.
- Total characters formed from both sources is `i+j`.
- Next character to match has index `i+j` in `target`.
- The **last** character of the `target` prefix of length `i+j` (when `i+j>0`) has index **`i+j−1`**.

### Base states

**`dp[0][0]=true`**, because two empty strings form the empty target prefix. This base case is critical: setting it to `false` prevents subsequent states from ever becoming `true`.

The first row `dp[0][j]` can only take from `s2`, since no characters of `s1` are used:

`dp[0][j] = dp[0][j−1] && (s2[j−1] == target[j−1])`.

The first column `dp[i][0]` can only take from `s1`:

`dp[i][0] = dp[i−1][0] && (s1[i−1] == target[i−1])`.

You can use a single general recurrence guarded by `i>0`, `j>0` to fill boundary rows and columns automatically; separate loops are not strictly required.

### State transition formula

For `i+j>0`, the last character of the target prefix under consideration is:

`wanted = target[i+j−1]`.

There are two ways this last character could have been produced:

1. **Taken from `s1`:** requires `i>0`, `s1[i−1]==wanted`, and the remaining prefix achievable from `(i−1,j)`, i.e., `dp[i−1][j]=true`.
2. **Taken from `s2`:** requires `j>0`, `s2[j−1]==wanted`, and the remainder achievable from `(i,j−1)`, i.e., `dp[i][j−1]=true`.

Formula:

**`dp[i][j] = (i>0 && dp[i−1][j] && s1[i−1]==wanted) || (j>0 && dp[i][j−1] && s2[j−1]==wanted)`.**

Both branches are joined by **OR** because the problem only asks whether **at least one way exists**. If both are true, the result is still `true`; the boolean table does not need to distinguish them.

**Final answer:** `dp[m][n]`. Return `dp[m][n]` only after verifying `target` has length `m+n`. If the lengths differ, return `false` before allocating the table.

## 4. Bottom-Up Table-Filling Order

`dp[i][j]` depends only on:

- `dp[i−1][j]` in the **row above**, when `i>0`.
- `dp[i][j−1]` in the **column to the left**, when `j>0`.

Therefore iterating **`i` ascending from `0` to `m`**, and inside it **`j` ascending from `0` to `n`**, is a valid topological order of the dependency graph. When computing `(i,j)`, both the cell above and the cell to the left are already computed. Skip `(0,0)` since it is the base case.

Pseudocode:

~~~text
if length(target) != length(s1) + length(s2):
    return false

create dp[0..m][0..n] initially false
dp[0][0] = true

for i from 0 to m:
    for j from 0 to n:
        if i == 0 and j == 0:
            continue
        wanted = target[i + j - 1]
        fromA = (i > 0) AND dp[i - 1][j] AND s1[i - 1] == wanted
        fromB = (j > 0) AND dp[i][j - 1] AND s2[j - 1] == wanted
        dp[i][j] = fromA OR fromB

return dp[m][n]
~~~

Note **short-circuiting**: when `i=0`, do not access `s1[i−1]` or `dp[i−1][j]`; when `j=0`, do not access `s2[j−1]`. In Java, `&&` evaluates left-to-right and stops upon a false operand, so checking `i>0` or `j>0` first prevents negative-index access.

## 5. Filling the Table on a Small Example

Revisit:

- `s1="ab"`, `m=2`.
- `s2="cd"`, `n=2`.
- `target="acbd"`, length 4.

The `dp[i][j]` table has 3 rows and 3 columns:

| Taken from `s1` / `s2` | j=0 | j=1 | j=2 |
|---|---|---|---|
| i=0 | T | F | F |
| i=1 | T | T | F |
| i=2 | F | T | T |

where `T=true`, `F=false`.

Step-by-step explanation:

- `dp[0][0]=T`: two empty prefixes form the empty prefix.
- `dp[0][1]=F`: using only `s2`, the first character is `'c'`, yet `target` begins with `'a'`.
- `dp[1][0]=T`: taking `'a'` from `s1` forms target prefix `"a"`.
- `dp[1][1]=T`: from `dp[1][0]=T`, taking `'c'` from `s2` forms prefix `"ac"`.
- `dp[2][0]=F`: using only `s1`, prefix `"ab"` does not equal target prefix `"ac"`.
- `dp[2][1]=T`: from `dp[1][1]=T`, taking `'b'` from `s1` forms `"acb"`.
- `dp[2][2]=T`: from `dp[2][1]=T`, taking `'d'` from `s2` forms `"acbd"`.

All remaining cells are `F`. Path to destination:

`(0,0) → (1,0) → (1,1) → (2,1) → (2,2)`.

Each step incrementing `i` corresponds to taking from **`A=s1`**, and each incrementing `j` corresponds to taking from **`B=s2`**, giving the source sequence `ABAB`.

Crucially, **we do not evaluate all `2⁴` choice strings separately**. Different paths reaching the same state `(i,j)` ask the exact same question ("can the target prefix of length `i+j` be formed?"), so storing a single boolean for that state suffices.

## 6. Proof of DP Correctness

Prove by increasing `i+j`, or by induction along the table-filling order. Assume `target` has `m+n` characters.

**Invariant:** after computing `dp[i][j]`, that cell is `true` **if and only if** the target prefix of length `i+j` is a valid interleaving of the two source prefixes of lengths `i` and `j`.

**Base case:** `dp[0][0]=true` is exact because both source prefixes are empty and the target prefix is empty. No other way exists.

**Inductive step:** for `i+j>0`, any valid interleaving of the two prefixes must take its last character from **`s1` or `s2`**. If from `s1`, then `i>0`, that character must equal `target[i+j−1]`, and the prior part must be a valid interleaving for `(i−1,j)`; by the inductive hypothesis, that holds iff `dp[i−1][j]` is true. Likewise for taking from `s2` and state `(i,j−1)`. The two cases exhaust all possibilities, so joining with OR is **necessary and sufficient**.

**Order preservation:** states `(i−1,j)` and `(i,j−1)` have smaller index sum than `i+j`, so they are already computed under the chosen traversal order. There are no future dependencies or cycles.

**Termination:** `dp[m][n]` is true if and only if all `m` characters of `s1` and `n` characters of `s2` can be used in full to build `target`, matching the problem requirement. If the sum of lengths differs, both strings cannot be exhausted to produce `target`, so returning `false` is exact.

This proof also explains why **you cannot try one branch and immediately return `false`** when it hits a dead end: a state's value is the OR over **all valid final branches**, not just one intuitive guess.

## 7. Time and Memory Analysis

The table has `(m+1)(n+1)` cells. Each cell checks at most two transitions, each performing a constant number of character comparisons and boolean reads.

- **Worst-case time:** `O((m+1)(n+1))`, commonly written **`O(mn)`** when `m,n` are positive and large.
- **Memory:** `Θ((m+1)(n+1))` for the `boolean[][]` table, besides the three input strings.
- **Case `m=0` or `n=0`:** the table has a single row or column, so work is proportional to the other string's length. That is why `(m+1)(n+1)` is more accurate than `mn` when empty strings may occur.
- **Length check:** checking `String` lengths in Java is `O(1)` (without scanning content), so mismatches return `false` immediately.
- **Many repeated characters:** still at most one boolean per pair `(i,j)`, so state count never blows up with the number of interleaving ways.

**Do not confuse theoretical memory formulas with Java byte counts:** `boolean[][]` involves many sub-arrays and object header overhead; actual RAM can exceed `(m+1)(n+1)` bytes. For very long source strings, a 2D table may exceed heap; the compressed version below reduces memory.

### Why avoid pure recursion when `m,n` are large?

Directly trying both sources at every step generates many branches, especially with repeated characters where multiple prefixes match. Distinct paths converge onto the exact same `(i,j)` state, re-solving subproblems repeatedly.

Caching results per `(i,j)` in **top-down memoization** also bounds solved states to `O((m+1)(n+1))`, yet uses a recursion stack up to depth `m+n`. Bottom-up uses explicit loops; while it may fill cells unneeded for the final answer, it carries no risk of stack overflow from recursion.

## 8. Compressing the 2D Table to 1D

For existence checking alone, the full table is unnecessary. `dp[i][j]` only reads:

- `dp[i−1][j]`: the cell in the previous row, **same column**.
- `dp[i][j−1]`: the already-computed cell in the current row, **left column**.

Use a 1D array `reachable[j]`. Iterate `i` ascending and within each `i` iterate `j` **ascending from left to right**.

When updating column `j` in row `i`:

- `reachable[j]` **before overwriting** holds `dp[i−1][j]`.
- `reachable[j−1]` **already updated** holds `dp[i][j−1]`.

Thus the 1D formula is:

`newReachable[j] = (oldReachable[j] && s1[i−1]==wanted) || (newReachable[j−1] && s2[j−1]==wanted)`.

Handle row `i=0` and column `j=0` separately from interior cells.

~~~java
// Illustrative method; place inside a Java class.
static boolean canInterleave1D(String s1, String s2, String target) {
    if ((long) s1.length() + s2.length() != target.length()) {
        return false;
    }

    int m = s1.length(), n = s2.length();
    boolean[] reachable = new boolean[n + 1];
    reachable[0] = true;

    // Row 0: take only from s2.
    for (int j = 1; j <= n; j++) {
        reachable[j] = reachable[j - 1]
                && s2.charAt(j - 1) == target.charAt(j - 1);
    }

    for (int i = 1; i <= m; i++) {
        // Column 0: take only from s1.
        reachable[0] = reachable[0]
                && s1.charAt(i - 1) == target.charAt(i - 1);

        for (int j = 1; j <= n; j++) {
            char wanted = target.charAt(i + j - 1);
            boolean fromFirst = reachable[j]
                    && s1.charAt(i - 1) == wanted;
            boolean fromSecond = reachable[j - 1]
                    && s2.charAt(j - 1) == wanted;
            reachable[j] = fromFirst || fromSecond;
        }
    }
    return reachable[n];
}
~~~

It produces the exact same result as the 2D version under the same state definition. **Time `O((m+1)(n+1))`**, **memory `O(n+1)`**. Because existence checking is symmetric in the two sources, you can **swap `s1` and `s2`** so the column dimension is the shorter string, reducing memory to **`O(min(m,n)+1)`**. The standalone code in Section 11 performs this swap.

### Why must columns iterate left to right?

If iterating right to left, `reachable[j−1]` would still hold the **old row's value**, not `dp[i][j−1]` of the current row. The formula would then mix up state layers.

Counterexample for a 1D update iterating **`j` descending** with the formula above:

`s1="x"`, `s2="b"`, `target="ab"`.

There is no way to form the initial `'a'`, so the right answer is `false`. After initializing row 0, `reachable[0]=true` and `reachable[1]=false`. Updating `j=1` before `j=0` reads **row 0's `reachable[0]=true`**, turning the "take `'b'` from `s2`" branch `true` for `(1,1)`, even though at row `i=1`, column 0 should actually be `false`. Iterating **`j` ascending** computes column 0 first and avoids that bug.

**General rule:** when compressing a DP table, verify whether each read accesses the **old layer or new layer**. Loop direction is not cosmetic; it is part of the correctness proof.

## 9. Reconstructing a Valid Interleaving

If the problem asks not just for `true`/`false`, but also for **which source supplied each character**, the 2D table is very handy. Starting from `(m,n)` when `dp[m][n]=true`, trace back to `(0,0)`:

1. For `wanted=target[i+j−1]`, if `i>0`, `s1[i−1]==wanted`, and `dp[i−1][j]=true`, we can attribute the last character to `s1`. Record `'A'` and decrement `i`.
2. If branch A is not valid and `j>0`, `s2[j−1]==wanted`, and `dp[i][j−1]=true`, record `'B'` and decrement `j`.
3. Continue until `(0,0)`, then **reverse** the recorded A/B string.

Each backward step reduces `i+j` by 1. Because we always step to a **predecessor with `dp=true`**, the path preserves feasibility. After `m+n` steps, we reach the base state.

**When both branches are true:** either branch may be taken to recover **one** valid way. The sample code prefers A when tracing **backwards from the end**. The result is deterministic for a given input, yet **must not be claimed to be the lexicographically smallest A/B string in forward order**. To prefer A forward from the start while guaranteeing completion, compute reachability from each state to the end, then greedily follow that order.

For `s1="ab"`, `s2="cd"`, `target="acbd"`, traceback gives `ABAB`. For `s1="aa"`, `s2="aa"`, `target="aaaa"`, identical characters admit multiple valid ways. Preferring A during **backward traceback** in the program picks `BBAA`, not because `target` forces that unique A/B sequence.

**Memory trade-off:** for simple reconstruction, the 2D table uses `O(mn)` cells and a choice string of length `m+n`. In the 1D version storing only current-row booleans, prior-row predecessors are overwritten; you cannot casually walk backwards from a 1D array. You would need to store direction history, recompute parts of the table, or use a dedicated space-saving reconstruction technique.

## 10. Distinguishing Existence Checking from Counting Ways

The boolean problem asks whether **at least one way** forms `target`. An extension asks **how many A/B choice sequences** form `target`.

Define `ways[i][j]` as the number of ways to assign the first `i+j` positions of `target` to the first `i` characters of `s1` and the first `j` characters of `s2`. Base case:

`ways[0][0]=1` — there is one way for two empty prefixes to form the empty string.

For `i+j>0`:

**`ways[i][j] = (s1[i−1]==wanted ? ways[i−1][j] : 0) + (s2[j−1]==wanted ? ways[i][j−1] : 0)`**,

where each branch applies only when its source index is valid. This uses **addition**, not OR. If both branches are valid, both contribute counts.

### Duplicate characters and source-assignment vs. target-string distinction

Example `s1="aa"`, `s2="aa"`, `target="aaaa"`:

- Boolean result: **true**.
- The number of ways to choose 2 of the 4 target positions for `s1` is `C(4,2)=6`, so there are **6** valid **A/B source sequences**.
- Yet there is only **one specific target string** `"aaaa"`. Counting source assignments **is not the same** as counting distinct target strings.

If exact counts are needed for long strings, counts can grow huge; use `BigInteger` or a modulo per problem contract. Counting with `long` can overflow. With `BigInteger`, state count stays `O((m+1)(n+1))`, yet **addition cost** scales with bit length of the counts, so do not assume `O(1)` bit-time per operation.

**Do not turn boolean into counting by summing true/false and calling it the same problem.** Counting usually requires evaluating both branches even after one valid way is found, whereas for existence checking one true branch already suffices for the state.

## 11. Complete Java 17+: 2D Table, Traceback, 1D Compression, and Counting

The program below provides three main methods:

- `interleaveWithPath`: uses the 2D table, returning `possible` and an A/B choice string when solvable. Prefers branch A when tracing backwards.
- `canInterleaveCompact`: existence-only check using a 1D boolean array; swaps the two sources internally so the column dimension is shorter. Because it returns only a boolean, swapping does not affect the answer.
- `countAssignments`: counts source-assignment ways using `BigInteger`, preserving distinct ways when characters repeat.

**Contract:** none of the three strings may be null; if null, methods throw `IllegalArgumentException`. All character checks use `String.charAt` and `String.length`, i.e., **UTF-16 code units**. Empty strings are valid. When `target` length differs from the sum of source lengths, `false` or `0` is returned immediately.

Save file **`InterleavingStringsDemo.java`**:

~~~java
import java.math.BigInteger;
import java.util.Arrays;

public final class InterleavingStringsDemo {
    record Answer(boolean possible, String choices) {}

    private static void requireStrings(String a, String b, String target) {
        if (a == null || b == null || target == null) {
            throw new IllegalArgumentException("Null string");
        }
    }

    // 2D version: checks existence and returns an A/B source sequence.
    static Answer interleaveWithPath(
            String a, String b, String target) {
        requireStrings(a, b, target);
        int m = a.length();
        int n = b.length();
        if ((long) m + n != target.length()) {
            return new Answer(false, "");
        }

        boolean[][] dp = new boolean[m + 1][n + 1];
        dp[0][0] = true;

        for (int i = 0; i <= m; i++) {
            for (int j = 0; j <= n; j++) {
                if (i == 0 && j == 0) {
                    continue;
                }

                char wanted = target.charAt(i + j - 1);
                boolean fromA = i > 0
                        && dp[i - 1][j]
                        && a.charAt(i - 1) == wanted;
                boolean fromB = j > 0
                        && dp[i][j - 1]
                        && b.charAt(j - 1) == wanted;
                dp[i][j] = fromA || fromB;
            }
        }

        if (!dp[m][n]) {
            return new Answer(false, "");
        }

        StringBuilder reverseChoices = new StringBuilder();
        int i = m, j = n;
        while (i > 0 || j > 0) {
            char wanted = target.charAt(i + j - 1);
            if (i > 0 && dp[i - 1][j]
                    && a.charAt(i - 1) == wanted) {
                reverseChoices.append('A');
                i--;
            } else if (j > 0 && dp[i][j - 1]
                    && b.charAt(j - 1) == wanted) {
                reverseChoices.append('B');
                j--;
            } else {
                throw new AssertionError("Broken DP predecessor");
            }
        }
        return new Answer(true, reverseChoices.reverse().toString());
    }

    // 1D version: existence check only, O(min(m,n)+1) memory.
    static boolean canInterleaveCompact(
            String a, String b, String target) {
        requireStrings(a, b, target);
        if ((long) a.length() + b.length() != target.length()) {
            return false;
        }

        // Only returning boolean, so swapping sources preserves the answer.
        if (b.length() > a.length()) {
            String temporary = a;
            a = b;
            b = temporary;
        }

        int m = a.length();
        int n = b.length();
        boolean[] reachable = new boolean[n + 1];
        reachable[0] = true;

        // i=0: use only b.
        for (int j = 1; j <= n; j++) {
            reachable[j] = reachable[j - 1]
                    && b.charAt(j - 1) == target.charAt(j - 1);
        }

        for (int i = 1; i <= m; i++) {
            reachable[0] = reachable[0]
                    && a.charAt(i - 1) == target.charAt(i - 1);

            for (int j = 1; j <= n; j++) {
                char wanted = target.charAt(i + j - 1);
                boolean fromA = reachable[j]
                        && a.charAt(i - 1) == wanted;
                boolean fromB = reachable[j - 1]
                        && b.charAt(j - 1) == wanted;
                reachable[j] = fromA || fromB;
            }
        }
        return reachable[n];
    }

    // Counts ways of assigning target positions to source A/B.
    static BigInteger countAssignments(
            String a, String b, String target) {
        requireStrings(a, b, target);
        int m = a.length();
        int n = b.length();
        if ((long) m + n != target.length()) {
            return BigInteger.ZERO;
        }

        BigInteger[][] ways = new BigInteger[m + 1][n + 1];
        for (BigInteger[] eachRow : ways) {
            Arrays.fill(eachRow, BigInteger.ZERO);
        }
        ways[0][0] = BigInteger.ONE;

        for (int i = 0; i <= m; i++) {
            for (int j = 0; j <= n; j++) {
                if (i == 0 && j == 0) {
                    continue;
                }

                char wanted = target.charAt(i + j - 1);
                BigInteger total = BigInteger.ZERO;
                if (i > 0 && a.charAt(i - 1) == wanted) {
                    total = total.add(ways[i - 1][j]);
                }
                if (j > 0 && b.charAt(j - 1) == wanted) {
                    total = total.add(ways[i][j - 1]);
                }
                ways[i][j] = total;
            }
        }
        return ways[m][n];
    }

    private static void show(
            String label, String a, String b, String target) {
        Answer full = interleaveWithPath(a, b, target);
        boolean compact = canInterleaveCompact(a, b, target);
        if (full.possible() != compact) {
            throw new AssertionError("2D and 1D disagree");
        }

        String choices = full.possible() ? full.choices() : "-";
        System.out.printf(
                "%s: %s | choices=\"%s\" | compact=%s%n",
                label, full.possible(), choices, compact);
    }

    public static void main(String[] args) {
        show("Classic valid", "aabcc", "dbbca", "aadbbcbcac");
        show("Classic invalid", "aabcc", "dbbca", "aadbbbaccc");
        show("Alternating", "ab", "cd", "acbd");
        show("Order violated", "ab", "cd", "adbc");
        show("Repeated chars", "aa", "aa", "aaaa");
        show("Both empty", "", "", "");
        show("Second only", "", "abc", "abc");
        show("Length mismatch", "ab", "cd", "abc");

        System.out.println("Repeated chars assignments: "
                + countAssignments("aa", "aa", "aaaa"));
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac InterleavingStringsDemo.java
java InterleavingStringsDemo
~~~

**Standard output (exact lines and order):**

~~~text
Classic valid: true | choices="AABBBBAABA" | compact=true
Classic invalid: false | choices="-" | compact=false
Alternating: true | choices="ABAB" | compact=true
Order violated: false | choices="-" | compact=false
Repeated chars: true | choices="BBAA" | compact=true
Both empty: true | choices="" | compact=true
Second only: true | choices="BBB" | compact=true
Length mismatch: false | choices="-" | compact=false
Repeated chars assignments: 6
~~~

### Reading and verifying the output

- **Classic valid:** `s1="aabcc"`, `s2="dbbca"`, `target="aadbbcbcac"`. A valid interleaving exists with source choice string `AABBBBAABA`: uses all characters of each source in order to form `target` exactly.
- **Classic invalid:** `"aadbbbaccc"` cannot be formed from the same two sources while preserving each source's order; both checks return `false`.
- **Alternating:** `"ab"` and `"cd"` form `"acbd"` via `ABAB`.
- **Order violated:** `"adbc"` forces `'d'` of `s2` before `'c'`, breaking source order; result `false`.
- **Repeated chars:** both sources `"aa"` share identical characters. The 2D version returns a path `BBAA` due to preferring A during **backward traceback**. The 1D version simply returns `true`. The counting function gives 6 source assignments, not 6 distinct targets.
- **Both empty:** two empty sources form an empty target, with one empty source assignment; the `choices` string is also empty.
- **Second only:** with `s1` empty and `s2="abc"`, all three characters must come from source B, so `choices` is `BBB`.
- **Length mismatch:** 2+2 differs from 3, so both checks return `false` before allocating tables.

**Code complexity:** the 2D version uses `O((m+1)(n+1))` time and memory, plus `O(m+n)` for traceback and `choices`. The compact version uses the same time order and **`O(min(m,n)+1)`** memory. `countAssignments` also has `(m+1)(n+1)` states and memory holding big integers; total arithmetic cost depends on bit lengths of counts.

## 12. Important Edge Cases

| Case | `s1, s2, target` | Result | Explanation |
|---|---|---|---|
| Both sources empty, target empty | `"","", ""` | true | Base case `dp[0][0]` |
| One empty source | `"","abc","abc"` | true | Target must match the other source exactly |
| One empty source, differing target | `"","abc","acb"` | false | Order cannot be reversed |
| Length not equal to sum | `"ab","cd","abc"` | false | Does not exhaust both sources |
| Alternating interleaving | `"ab","cd","acbd"` | true | Choice `ABAB` |
| Right characters, wrong order | `"ab","cd","adbc"` | false | `'d'` precedes `'c'` in `s2` |
| Both sources match same char | `"aa","aa","aaaa"` | true | 6 source-assignment strings |
| Must pick right branch on tie | `"ab","ac","acab"` | true | `BBAA` valid; greedy A-first fails |
| Two single-char identical sources | `"a","a","aa"` | true | 2 source strings `AB` or `BA` |
| Insufficient copies of a char | `"a","a","ab"` | false | Missing a `'b'` or extra `'a'` mismatch |
| Source with repeated char | `"aaa","b","abaa"` | true | Pick `A, B, A, A` |
| Target is reverse of a source | `"abc","","cba"` | false | Cannot reverse a source |
| Digits or UTF-16 code units | `"12","34","1324"` | true | Algorithm is not limited to letters |
| Very long strings | Arbitrary large length | RAM-dependent | 2D table product size can be huge |

**Distinguishing necessary from sufficient conditions:** matching total length, matching global character frequencies, and each source being a subsequence of `target` can all rule out invalid inputs. Yet confirming a **non-overlapping** assignment preserving order in both sources requires an exact solver like DP or an equivalent method.

## 13. Independent Testing and Randomized Testing

A valuable testing strategy compares three approaches on short strings:

1. **Brute force:** from state `(i,j)`, try taking the next character from `s1` or `s2` if it matches, until both are exhausted. Do not memoize so the reference oracle has a different structure from tabulation; apply only to tiny strings because branches grow rapidly.
2. **2D DP:** run the standard recurrence and check `dp[m][n]`.
3. **1D DP:** verify boolean results with the compressed table, especially when `m=0`, `n=0`, or one source is longer than the other.

When the 2D version returns `choices`, **reconstruct `target`** from `choices` and two source pointers to verify:

- `choices` has exactly `m` `'A'`s and `n` `'B'`s.
- `'A'` characters read from `s1` in order; `'B'` characters read from `s2` in order.
- The resulting string matches `target` identically, with no missing or extra characters.

For small `n,m` (e.g., lengths 0..5), generate many strings over alphabet `{a,b}` to produce repeated characters and tied choices. Intentionally generate mismatched-length targets, targets with matching multisets but wrong order, and valid targets constructed by random A/B walks.

To verify **counting**, for short strings enumerate all A/B source strings with `m` `'A'`s and `n` `'B'`s, build their resulting target strings, count how many match `target`, and compare against `ways[m][n]`. For `"aa","aa","aaaa"` it must count 6.

**Never treat agreement between two DP versions as sole proof.** If both share the same formula bug, both can agree on the wrong answer. An independent reference test or inductive proof provides far stronger assurance.

## 14. Common Mistakes and How to Avoid Them

1. **Checking only length or character frequency:** matching character multisets does not ensure order within each source is preserved.
2. **Choosing greedily when both sources match:** trying the first source and discarding the second can fail falsely.
3. **Ambiguous DP state definition:** `i` and `j` are counts of consumed characters; the target prefix has length `i+j`, not `i` or `j` alone.
4. **Off-by-one target character index:** the last character of a prefix of length `i+j` is at `i+j−1`, not `i+j`.
5. **Negative-index reads on boundary row/column:** check `i>0` before reading `s1[i−1]`, `j>0` before reading `s2[j−1]`.
6. **Setting `dp[0][0]=false`:** breaks the foundation of all paths.
7. **Using AND instead of OR:** **one** valid branch suffices to prove existence.
8. **Ignoring when both branches match:** trying only one branch returns false wrongly if that branch hits a dead end.
9. **Compressing to 1D then iterating `j` descending:** `reachable[j−1]` holds the old row, breaking the invariant.
10. **Uncontrolled 1D overwrites:** reads from "above" and "left" must observe the proper row versions.
11. **Tracing back when `dp[m][n]=false`:** no path to the base exists; do not attempt to construct `choices`.
12. **Forgetting to reverse `choices` after backward traceback:** A/B strings recorded from last character to first must be reversed.
13. **Thinking preferring A during backward traceback is lexicographically optimal:** it does not guarantee lexicographically smallest forward order.
14. **Counting ways with OR:** OR gives existence only; counting requires summing both counts (and watching for big numbers).
15. **Confusing source-assignment counts with distinct target strings:** multiple A/B paths can produce the same target when characters repeat.
16. **Ignoring 2D table RAM:** for large `m,n`, cell count and Java array overhead can exceed limits.
17. **Not defining character units:** `charAt` operates on UTF-16 code units; if code points or graphemes are specified, operate on that representation.
18. **Swapping sources when original labels are still needed:** swapping A/B in the compact version is safe only because it returns a boolean; if returning labeled source paths, preserve or restore the source mapping.

## 15. Extensions Worth Understanding Properly

### 15.1. Finding a forward A-preferring path

The `dp[i][j]` table in this lesson represents feasibility **from the start to `(i,j)`**. Walking backwards from `(m,n)`, preferring A on ties does not mean picking A as early as possible from the front of `target`.

To select sources in lexicographic order with `A<B`, build `good[i][j]` representing whether the **remaining** target can be formed from suffixes `s1[i..m)` and `s2[j..n)`:

- `good[m][n]=true`.
- Iterate `i` from `m` down to `0`, `j` from `n` down to `0`.
- At `(i,j)`, try taking `s1[i]` if `i<m` and matching `target[i+j]`, transitioning to `good[i+1][j]`; or taking `s2[j]` if `j<n`, transitioning to `good[i][j+1]`.
- Pick a step only if the resulting state can still reach the end.

After computing this suffix table, start **from `(0,0)`** and prefer branch A whenever it still leads to the end; this builds the lexicographically smallest A/B string in forward order. Memory for the suffix table is `O(mn)` if stored in full.

### 15.2. Modulo counting and large numbers

If only counts modulo `M>0` are required, replace `BigInteger` with modular addition at each step, avoiding overflow prior to the modulo. If **exact** counts are required, use `BigInteger` or prove bounds fit in `long`. The maximum count when all characters match is `C(m+n,m)`, which grows rapidly.

### 15.3. Adding a third source string

With three sources each preserving internal order, the natural state is `dp[i][j][k]`. A state can be reached from three predecessors (decrementing one index and comparing the corresponding character), with target length `m+n+p`. State count reaches `(m+1)(n+1)(p+1)`, increasing cost sharply. This is a natural extension of the DP idea, though not always practical for many sources.

### 15.4. Adding weights or optimization

If each source selection has a cost and we want the minimum total cost among valid interleavings, replace booleans with an optimal cost value, using `INF` for unreachable states and `min` across both branches. Define **per-step cost**, state, and base condition carefully. Do not reuse the boolean recurrence for an optimization problem without updating the combine operator.

## 16. Problem-Solving Checklist

- Are any of the three strings null? Does `target` length equal the sum of source lengths?
- Must each source preserve its internal order and use **all** its characters exactly once?
- Is `dp[i][j]` defined as feasibility of **two prefixes** matching a target prefix of length `i+j`?
- Are `dp[0][0]` and boundary row/column initialized properly?
- Does each transition check `target` character at **`i+j−1`** and predecessor feasibility?
- When both sources match, are **both possibilities** kept via OR?
- Does the loop order compute the cell above and cell to the left before the current cell?
- In 1D compression, are you iterating **`j` ascending** and tracking old vs. new `reachable` values?
- If an A/B string is needed, are you keeping the table for traceback, verifying predecessors, and reversing the traced string?
- If counting ways, are you using addition and an appropriate numeric/modulo type?
- Have you tested both empty, one empty, length mismatch, repeated chars, tie cases, and wrong order?
- Does time/memory complexity state `(m+1)(n+1)` accurately, including when one source is empty?
- Are "characters" understood as UTF-16 code units, Unicode code points, or visible characters? Does the code match that definition?

**Conclusion:** the interleaving two strings problem is a DP over **two consumed-character counts**. Each state `(i,j)` considers only two ways of forming the **last character** from `s1` or `s2`; feasibility is the **OR** of valid predecessors. The 2D table makes proofs and traceback easy; the 1D version respects **old-row/new-row** dependencies to save memory; the counting version replaces OR with addition. The core of the solution is **preserving order in each source and never dropping a viable branch on ambiguous choices**.
