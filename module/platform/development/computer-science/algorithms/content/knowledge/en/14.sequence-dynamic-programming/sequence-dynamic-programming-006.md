# Longest Palindromic Subsequence

> **Topic:** Computer Science Algorithms → Sequence Dynamic Programming.  
> **Goal:** Distinguish *subsequence* from palindromic *substring*; design interval DP `dp[i][j]`, prove transitions, compute length and reconstruct an answer, optimize memory when only length is needed, handle empty/Unicode inputs, and recognize related problems. Examples use Java 17+.

## 1. Exact Problem Definition

Given a symbol sequence `s` of length `n`, find a **longest palindromic subsequence** (abbreviated **LPS**).

- A **subsequence** is formed by choosing a subset of positions in the original sequence, **preserving relative order**. Chosen positions **do not need to be contiguous**.
- **Palindromic** means reading left-to-right and right-to-left yields the exact same symbol sequence. For example, `"abba"`, `"aba"`, `"x"`, and the empty sequence are all palindromic.
- **Longest** means maximizing the number of chosen symbols. If multiple subsequences share the optimal length, problems usually allow returning **any one answer**; requiring the lexicographically smallest result or listing all answers requires separate specifications.

The problem has two common output forms:

1. Return only the LPS **length**.
2. Return **a palindromic subsequence** achieving that length, sometimes also with its list of original positions.

Example:

```text
s = "bbbab"
0-based indices: 0 1 2 3 4
Characters:      b b b a b

Choose indices:  0, 1, 2, 4
Subsequence:     b  b  b  b  → "bbbb"
LPS length:      4
```

There cannot be a subsequence of length 5 because the whole string `"bbbab"` is not a palindrome. Since we found a palindromic subsequence of length 4, the optimal length is 4.

### 1.1. Distinguishing from longest palindromic substring

A **substring** must consist of **contiguous symbols**. For `"bbbab"`:

- LPS is `"bbbb"` (indices `0,1,2,4`), length **4**.
- Longest contiguous palindromic substring is `"bbb"` (indices `0..2`), length **3**.

Therefore you cannot take **expand-around-center** or Manacher's algorithm meant for *substrings* and claim it solves LPS. LPS is **interval DP with the option to skip symbols**, not a contiguous-string problem.

| Input | One LPS | LPS length | One longest palindromic substring |
|---|---|---:|---|
| `"bbbab"` | `"bbbb"` | 4 | `"bbb"` (3) |
| `"cbbd"` | `"bb"` | 2 | `"bb"` (2) |
| `"character"` | `"carac"` | 5 | `"ara"` (3) |
| `"agbdba"` | `"abdba"` | 5 | `"bdb"` (3) |
| `"racecar"` | `"racecar"` | 7 | `"racecar"` (7) |
| `"abc"` | Any symbol like `"a"` | 1 | A single symbol of length 1 |
| `""` | `""` | 0 | `""` |

A single-symbol sequence like `"a"` is always a palindrome, so for **non-empty** input, LPS has length **at least 1**. For empty input, LPS length is **0**.

### 1.2. What is counted as one "symbol"?

In formulas, `n` is the number of **elements in the sequence being optimized**. If the sequence holds integers, elements are integers; if it is a string, you must clarify what "character" means.

In Java:

- `String.length()` counts **UTF-16 code units**.
- `charAt(i)` reads one **UTF-16 unit**; a character outside the Basic Multilingual Plane like `"😀"` is stored as a **surrogate pair**, i.e., two `char`s.
- `String.codePoints().toArray()` gives an array of **Unicode code points**. The main Java examples use this array, so LPS length is measured in **code points**, never splitting a surrogate pair.
- A user-perceived **grapheme cluster** can still span multiple code points, e.g., a base letter plus combining marks. If a problem requires palindromic check by *grapheme* or linguistic semantics, segment clusters and normalize appropriately before running DP.

For plain ASCII data, all these counts agree. When comparing Unicode, state clearly whether matching is case-sensitive and whether `NFC`/`NFD` normalization applies. The algorithm compares **element values as represented in the input**, without performing language-specific collation automatically.

## 2. State Design: Interval Dynamic Programming

Over symbol array `a[0..n-1]`, define:

> `dp[i][j]` is the **length of the longest palindromic subsequence lying completely inside the inclusive interval** `a[i..j]`.

This optimizes **over an index interval**, hence it is called **interval DP**.

What remains is deriving `dp[i][j]` from **shorter** intervals. Examine the two symbols at both ends:

- `a[i]` at the left end.
- `a[j]` at the right end.

We deal with three kinds of states:

1. **Empty interval** `i>j`: value **0**.
2. **Single-element interval** `i==j`: value **1**.
3. **Interval with at least two elements** `i<j`: examine equality/inequality at both ends.

We do not always allocate table cells for empty intervals; the formula can handle that case directly with 0.

### 2.1. Transition when both ends match

If `a[i] == a[j]` and `i<j`, we can place the two equal symbols at the **two ends of a palindrome**, then pick an LPS of the middle interval.

Formula:

`dp[i][j] = 2 + dp[i+1][j-1]`.

If `j=i+1`, the inner interval is empty so `dp[i+1][j-1]=0`; the result is **2**. This covers two adjacent equal symbols like `"bb"`.

**Example:**

```text
a[i..j] = "abca"
Ends: a ... a (equal)
Middle: "bc" → LPS length 1
Attach both ends: "aba" or "aca" → LPS length 3.
```

Subtle point: why can we **always** pair both ends when they match, instead of also taking `max` with dropping one end? Section 4 proves this. The rule above is not merely a heuristic.

### 2.2. Transition when both ends differ

If `a[i] != a[j]`, no palindromic subsequence can simultaneously **pick `a[i]` as its left end** and **pick `a[j]` as its right end**: those two symbols are unequal.

Therefore every valid palindromic subsequence must **skip at least one of the two ends**:

- Skip `a[i]` ⇒ lies in interval `a[i+1..j]`.
- Skip `a[j]` ⇒ lies in interval `a[i..j-1]`.

Take the larger length:

`dp[i][j] = max(dp[i+1][j], dp[i][j-1])`.

Thus the complete recurrence is:

```text
LPS(i, j) =
    0                              if i > j
    1                              if i == j
    2 + LPS(i+1, j-1)              if i < j and a[i] == a[j]
    max(LPS(i+1,j), LPS(i,j-1))    if i < j and a[i] != a[j]
```

### 2.3. Where is the final answer?

If `n=0`, the answer is **0** and you must not access `dp[0][-1]`.

If `n>0`, the entire sequence is interval `a[0..n-1]`, so:

`LPS length = dp[0][n-1]`.

When asked to return an actual subsequence, use this table to **reconstruct** from `(0,n-1)` or store choices alongside.

## 3. Computation Order: Smaller Intervals First, Larger Intervals Later

All three states in the transitions are shorter than the current interval:

- `(i+1, j-1)`: shorter by 2.
- `(i+1, j)`: shorter by 1.
- `(i, j-1)`: shorter by 1.

Hence we can compute in **increasing order of interval length**.

### 3.1. Method A: iterate by length

```text
for i = 0..n-1:
    dp[i][i] = 1

for len = 2..n:
    for i = 0..n-len:
        j = i + len - 1
        if a[i] == a[j]:
            inside = (len == 2) ? 0 : dp[i+1][j-1]
            dp[i][j] = inside + 2
        else:
            dp[i][j] = max(dp[i+1][j], dp[i][j-1])
```

This directly expresses "shorter intervals are solved first".

### 3.2. Method B: iterate `i` descending, `j` ascending

```text
for i = n-1 downto 0:
    dp[i][i] = 1
    for j = i+1..n-1:
        if a[i] == a[j]:
            dp[i][j] = 2 + (i+1 <= j-1 ? dp[i+1][j-1] : 0)
        else:
            dp[i][j] = max(dp[i+1][j], dp[i][j-1])
```

When computing `(i,j)`:

- Row `i+1` is already computed because `i` decreases.
- Cell `(i,j-1)` is already computed because `j` increases along row `i`.
- Diagonal `(i+1,j-1)` is also ready, if the inner interval is non-empty.

This is the order used in the 2D Java example of this lesson.

**Common bug:** iterating `i` from 0 up to n-1 and `j` from i+1 up to n-1 means `dp[i+1][j]` has **not** been computed yet, while a Java `int` array defaults to 0; the code runs and silently produces wrong results.

## 4. Proving Optimality of the Transitions

It is not enough that a formula "looks plausible". We need to prove that for **every** interval, the formula returns the optimal length.

### 4.1. Base cases

An empty interval contains no symbols, so LPS length is 0.

A single-symbol interval has that symbol itself as a palindrome, so LPS length is 1.

### 4.2. Differing ends: exhaustive exclusion

If `a[i] != a[j]`, a palindromic subsequence picking **both ends as first/last** would have unequal start and end symbols, contradicting the definition of a palindrome.

Therefore every palindromic subsequence of the interval must lie **within at least one** of the two intervals `(i+1,j)` or `(i,j-1)`. Taking `max` of the two sub-optima misses no candidate, and every sub-candidate is a valid subsequence of the larger interval.

Thus:

`LPS(i,j)=max(LPS(i+1,j),LPS(i,j-1))`.

### 4.3. Matching ends: proving pairing both is optimal

Suppose `a[i] == a[j]`, `i<j`, and let `M=LPS(i+1,j-1)`.

**Lower bound:** take an optimal palindrome of the inner interval of length M, attach `a[i]` on the left and `a[j]` on the right. Since both symbols match, the result remains a palindrome and is a subsequence of the larger interval, with length `M+2`. Hence `LPS(i,j) >= M+2`.

**Upper bound:** take any palindromic subsequence of the larger interval, of length `L`.

- If `L<=1`, clearly `L<=M+2`.
- If `L>=2`, drop the **first and last chosen symbols** from that palindrome; the remaining part is still a palindrome of length `L-2`.
- Because the two dropped symbols were the **two extreme chosen positions**, all remaining positions lie **strictly inside `(i+1..j-1)`**, regardless of whether the original sequence actually picked `i` or `j`.
- By definition of M as optimal for the inner interval, `L-2<=M`, so `L<=M+2`.

Thus every candidate has length at most M+2, and we constructed one of length M+2. Conclusion:

`LPS(i,j)=M+2`.

This argument explains **why the matching-ends case does not need to check skipping one end**.

### 4.4. Induction on interval length

Assume all intervals shorter than `len` have accurate values. For an interval of length `len`:

- If both ends match, the formula in Section 4.3 is right using the already-known inner optimum.
- If both ends differ, the formula in Section 4.2 is right using the already-known optima of the two shorter-by-one intervals.

Hence the current interval is computed accurately. Starting from empty and single-element intervals, induction up to length n proves `dp[0][n-1]` is the optimal length.

The algorithm terminates because there are finitely many `O(n²)` cells, each executing `O(1)` basic operations on symbols represented as integers.

## 5. Reconstructing a Longest Palindromic Subsequence

If the problem asks for the **actual string**, not only the length, start from the full interval `(i=0,j=n-1)` and follow the decisions that determined `dp[i][j]`.

Set:

- `length = dp[0][n-1]`.
- A result array of exactly `length` elements.
- Two write pointers `left=0` and `right=length-1`.

Process:

1. If `i==j`, write the middle symbol into `result[left]` and stop.
2. If `a[i]==a[j]` and `i<j`, write `a[i]` to the **left end** and `a[j]` to the **right end** of the result; increment `i`, decrement `j`.
3. If `a[i]!=a[j]`, compare `dp[i+1][j]` with `dp[i][j-1]`. Drop the side with the smaller optimal value; on ties, pick one side consistently.
4. Repeat until the interval is empty or only one symbol remains.

Because matched pairs are always written to **symmetric ends**, the final result reads identically forwards and backwards. Each symbol comes from increasing positions in the input, so it is a **valid subsequence**.

### 5.1. Do not confuse input indices with result symbol indices

Variables `i,j` index **into the input**; `left,right` index **into the output**. Those two pairs advance at different rates when symbols are skipped.

If using a fixed `result` array:

```text
input:           b b b a b
initial output:  _ _ _ _
pair outer b's:
                 b _ _ b
process middle:
                 b b b b
```

For odd-length LPS, the final step writes **one center symbol**, not a pair twice.

### 5.2. Ties between dropping left or right

When `a[i]!=a[j]` and `dp[i+1][j]==dp[i][j-1]`, both branches can lead to an optimal LPS. If only **one solution** is needed, fix a deterministic rule:

- On tie, **drop the left symbol** (`i++`).

This rule makes the code deterministic, yet **does not guarantee the lexicographically smallest LPS**. For lexicographically smallest, define symbol ordering and design a dedicated selection/reconstruction rule; you cannot simply switch `>=` to `>` and assume correctness.

## 6. Java 17: 2D DP and Reconstructing an LPS

Save as **LongestPalindromicSubsequenceDemo.java**:

```java
import java.util.Objects;

public class LongestPalindromicSubsequenceDemo {
    record Result(int length, String subsequence) {}

    static Result solve(String text) {
        Objects.requireNonNull(text, "text");

        // Each element is one Unicode code point.
        int[] a = text.codePoints().toArray();
        int n = a.length;
        if (n == 0) {
            return new Result(0, "");
        }

        int[][] dp = new int[n][n];

        // i descending, j ascending: smaller intervals are computed first.
        for (int i = n - 1; i >= 0; i--) {
            dp[i][i] = 1;
            for (int j = i + 1; j < n; j++) {
                if (a[i] == a[j]) {
                    int inside = (i + 1 < j) ? dp[i + 1][j - 1] : 0;
                    dp[i][j] = inside + 2;
                } else {
                    dp[i][j] = Math.max(dp[i + 1][j], dp[i][j - 1]);
                }
            }
        }

        int length = dp[0][n - 1];
        int[] result = new int[length];
        int left = 0, right = length - 1;
        int i = 0, j = n - 1;

        while (i <= j) {
            if (i == j) {
                result[left] = a[i];
                break;
            }

            if (a[i] == a[j]) {
                result[left++] = a[i];
                result[right--] = a[j];
                i++;
                j--;
            } else if (dp[i + 1][j] >= dp[i][j - 1]) {
                i++;   // Tie-break rule: drop left.
            } else {
                j--;
            }
        }

        return new Result(length, new String(result, 0, length));
    }

    public static void main(String[] args) {
        Result x = solve("bbbab");
        System.out.println("bbbab: " + x.subsequence()
                + " (length " + x.length() + ")");

        Result y = solve("character");
        System.out.println("character: " + y.subsequence()
                + " (length " + y.length() + ")");

        Result z = solve("cbbd");
        System.out.println("cbbd: " + z.subsequence()
                + " (length " + z.length() + ")");

        Result empty = solve("");
        System.out.println("empty: [" + empty.subsequence()
                + "] (length " + empty.length() + ")");

        // Test with a non-BMP code point.
        System.out.println("emoji code-point length: "
                + solve("\uD83D\uDE00a\uD83D\uDE00").length());
    }
}
```

Compile and run (Java 17 or later):

```bash
javac -encoding UTF-8 LongestPalindromicSubsequenceDemo.java
java LongestPalindromicSubsequenceDemo
```

Exact stdout:

```text
bbbab: bbbb (length 4)
character: carac (length 5)
cbbd: bb (length 2)
empty: [] (length 0)
emoji code-point length: 3
```

**Explanation:**

- `"bbbab"` picks the four `b`s, skipping `a`.
- `"character"` builds `"carac"`, symmetric around `r`.
- `"cbbd"` picks `"bb"`.
- Empty string returns `Result(0,"")`, avoiding negative DP array access.
- The Unicode sequence is written using `\uD83D\uDE00` escapes for an emoji in **Java source code**; Java treats it as a valid surrogate pair, and `codePoints()` groups it into **one** element for processing.

`new String(int[] codePoints, int offset, int count)` constructs the string from selected **code points**, without assuming each symbol takes one `char`. Thus the output will never split between two UTF-16 units of a non-BMP code point.

**Complexity:** there are `n(n+1)/2` non-empty intervals, each computed in `O(1)`. Time is **`O(n²)`**, DP memory **`O(n²)`**, plus `O(n)` for the code point array and output of length at most n. Reconstruction takes at most `O(n)` steps. `n` in this analysis is the **number of code points** in the string, not necessarily `text.length()`.

**Inputs and errors:** `text == null` is rejected via `Objects.requireNonNull`. If n is very large, allocating `int[n][n]` can exhaust memory; the compressed solution in Section 8 returns only **length**, so if the subsequence is required, another storage/reconstruction strategy may be needed.

## 7. Concrete Trace on `bbbab`

Assign indices `0..4`:

```text
         j=0 j=1 j=2 j=3 j=4
          b   b   b   a   b
i=0 b     1   2   3   3   4
i=1 b         1   2   2   3
i=2 b             1   1   3
i=3 a                 1   1
i=4 b                     1
```

Cells below the diagonal are unused and represent empty intervals when `i>j`. Reading a few cells:

- `dp[2][4]` corresponds to `"bab"`: both ends are `b`, so `2+dp[3][3]=3`.
- `dp[1][3]` corresponds to `"bba"`: ends `b` and `a` differ, take `max(dp[2][3]=1, dp[1][2]=2)=2`.
- `dp[0][4]` corresponds to `"bbbab"`: both ends are `b`, so `2+dp[1][3]=4`.

Tracing from `(0,4)`:

1. `b == b`: write pair `b...b`, move to `(1,3)`.
2. `b != a`: compare `dp[2][3]=1` with `dp[1][2]=2`; skip `a` at index 3, leaving `(1,2)`.
3. `b == b`: write pair `bb` in the middle, done.

Result is `"bbbb"`, length 4.

**Note:** the same optimal length may have multiple **chosen index tuples** or multiple **optimal symbol strings**. The table only stores lengths; it does not count ways or guarantee listing all LPSs.

## 8. Optimizing Memory Down to `O(n)` When Only Length Is Needed

The 2D table `dp[i][j]` is very clear but uses `O(n²)` memory. If the problem asks only for LPS **length**, we can use a single array `dp[j]` and one variable storing the diagonal.

Iterate `i` **descending** from `n-1` down to 0. Before updating row `i`:

- For `j>i`, `dp[j]` still holds the **previous row's** value `LPS(i+1,j)`.
- After updating `dp[j-1]` in the ascending `j` loop, `dp[j-1]` holds the **current row's** value `LPS(i,j-1)`.
- Variable `previousDiagonal` holds the **previous row, previous column** value `LPS(i+1,j-1)` before it was overwritten.

### 8.1. 1D formula and invariant

```text
for i = n-1 downto 0:
    dp[i] = 1
    previousDiagonal = 0  // Middle is empty when j=i+1.
    for j = i+1..n-1:
        old = dp[j]        // Value LPS(i+1,j).
        if a[i] == a[j]:
            dp[j] = previousDiagonal + 2
        else:
            dp[j] = max(dp[j], dp[j-1])
        previousDiagonal = old

answer = (n == 0) ? 0 : dp[n-1]
```

At iteration `j`:

| Variable | Meaning right before update |
|---|---|
| `dp[j]` | `LPS(i+1,j)` from the previous row |
| `dp[j-1]` | `LPS(i,j-1)` from the current row |
| `previousDiagonal` | `LPS(i+1,j-1)` from the previous row |
| `old` | Copy of `dp[j]` before overwriting, to serve as diagonal at step j+1 |

If you write `previousDiagonal = dp[j]` **after** updating without saving `old`, you mistakenly capture the **current row** instead of the previous row's diagonal, breaking the recurrence. This is a very common bug when compressing interval DP.

### 8.2. Java 17: computing length with a single array

Save as **LpsLengthOptimizedDemo.java**:

```java
import java.util.Objects;

public class LpsLengthOptimizedDemo {
    static int length(String text) {
        Objects.requireNonNull(text, "text");
        int[] a = text.codePoints().toArray();
        int n = a.length;
        if (n == 0) {
            return 0;
        }

        int[] dp = new int[n];

        for (int i = n - 1; i >= 0; i--) {
            dp[i] = 1;
            int previousDiagonal = 0;

            for (int j = i + 1; j < n; j++) {
                int old = dp[j];

                if (a[i] == a[j]) {
                    dp[j] = previousDiagonal + 2;
                } else {
                    dp[j] = Math.max(dp[j], dp[j - 1]);
                }

                previousDiagonal = old;
            }
        }
        return dp[n - 1];
    }

    public static void main(String[] args) {
        System.out.println("agbdba: " + length("agbdba"));
        System.out.println("abc: " + length("abc"));
        System.out.println("banana: " + length("banana"));
        System.out.println("empty: " + length(""));
        System.out.println("emoji code points: "
                + length("\uD83D\uDE00a\uD83D\uDE00"));
    }
}
```

Run:

```bash
javac -encoding UTF-8 LpsLengthOptimizedDemo.java
java LpsLengthOptimizedDemo
```

Stdout:

```text
agbdba: 5
abc: 1
banana: 5
empty: 0
emoji code points: 3
```

State cells drop to `n`; total updates remain `n(n-1)/2`, giving **`O(n²)` time**, **`O(n)` auxiliary memory** for `dp` and the code point array.

**Functional limit:** the 1D version returns **only the length**. It has overwritten most of the `dp[i][j]` values needed for the direct reconstruction in Section 5. If the problem asks to output the subsequence, you cannot take the final `dp[j]` and backtrack with the same reconstruction algorithm; you must keep enough decisions or use a different recovery technique.

## 9. Relationship Between LPS and LCS with the Reversed String

There is a famous identity:

`LPS(s) = LCS(s, reverse(s))` **in length**,

when `reverse(s)` reverses the **exact same symbol unit** being optimized. `LCS` is *longest common subsequence*.

### 9.1. Intuition

A palindromic subsequence of `s` reads the same backwards. Hence it is also a subsequence of `reverse(s)`. This shows:

`LPS(s) <= LCS(s, reverse(s))`.

From the DP relations of LPS and LCS when placing a string alongside its reverse, the two optimal lengths are equal. The LCS view is another option for computing the **length**, though it usually stores a 2D table over the two string copies, still taking `O(n²)` time in the standard implementation.

### 9.2. When to use this formula?

- When you already have a correct LCS function and only need the **LPS length**.
- When connecting two DP patterns: **interval DP** and **two-prefix DP**.
- When cross-checking **lengths** of two independent algorithms on small strings.

If you need to **reconstruct a palindromic subsequence**, interval DP works directly with matching outer ends and constructs **two symmetric halves**. Tracing LCS over `s` and `reverse(s)` uses different coordinate systems; do not carelessly equate indices in the reversed string with forward indices of the original string during reconstruction.

**Unicode:** `new StringBuilder(s).reverse()` handles surrogate pairs, yet does not automatically handle reversing linguistic **grapheme clusters**. If defining strictly by code point, reverse `s.codePoints().toArray()` and build the string from the reversed array; the exact same unit must be used in both algorithms.

## 10. From LPS to Minimum Deletions to Make a Palindrome

Related problem: **delete the fewest symbols so that the remaining sequence is a palindrome**. Each deletion removes one position without reordering kept symbols.

Any sequence left after deletions is a **subsequence** of the input. To minimize deletions, we must keep a **longest palindromic subsequence**.

Therefore:

`minimumDeletionsToPalindrome(s) = n - LPS(s)`.

**Proof:**

- Keeping an LPS of length L and deleting the other n−L positions produces a palindrome, so a solution using n−L deletions exists.
- Any way of deleting k positions to leave a palindrome keeps a palindromic subsequence of length n−k. Since L is the maximum length, `n−k<=L`, hence `k>=n−L`.
- The two bounds match, so the optimum is exactly n−L.

Examples:

```text
"bbbab": n=5, LPS=4 → minimum 1 deletion (delete a).
"character": n=9, LPS=5 → minimum 4 deletions.
"racecar": n=7, LPS=7 → no deletions needed.
```

The problem of **inserting the fewest symbols to form a palindrome** has the same optimal count `n-LPS(s)` under a model allowing arbitrary symbol insertions at any position with insertion cost 1. However, **reconstructing the insertions** differs from merely keeping an LPS; if the problem asks for the resulting string or edit positions, design a separate reconstruction.

### 10.1. Direct recurrence for minimum deletions

Let `del[i][j]` be the minimum deletions to turn `a[i..j]` into a palindrome.

```text
del[i][j] =
    0                                         if i >= j
    del[i+1][j-1]                             if a[i] == a[j]
    1 + min(del[i+1][j], del[i][j-1])         if a[i] != a[j]
```

The result `del[0][n-1]` equals `n - dp[0][n-1]`. This formula is also an interval DP, but with **different state semantics**: it counts deleted symbols rather than kept symbols.

**Do not use `n-LPS` for variants with different contracts:** if deletion costs vary by symbol, deletions are restricted to certain positions, or a different minimum length is required, a different DP is needed.

## 11. Contrast with Longest Palindromic Substring: Expand Around Center

To avoid mixing up problem names, here is a **correct implementation for substring**. It does not solve LPS, but makes a useful contrasting example.

For a string:

- Every contiguous palindrome has a **center** at a symbol (odd length) or between two symbols (even length).
- From each center, expand outward while the two symbols match.
- Track the longest contiguous segment seen.

### 11.1. Java 17: longest palindromic substring for contrast

Save as **PalindromicSubstringContrast.java**:

```java
import java.util.Objects;

public class PalindromicSubstringContrast {
    static String longestSubstring(String text) {
        Objects.requireNonNull(text, "text");
        int[] a = text.codePoints().toArray();

        int bestStart = 0;
        int bestLength = 0;

        for (int center = 0; center < a.length; center++) {
            // kind=0: odd center; kind=1: even center.
            for (int kind = 0; kind <= 1; kind++) {
                int left = center;
                int right = center + kind;

                while (left >= 0 && right < a.length
                        && a[left] == a[right]) {
                    int length = right - left + 1;
                    if (length > bestLength) {
                        bestLength = length;
                        bestStart = left;
                    }
                    left--;
                    right++;
                }
            }
        }

        return new String(a, bestStart, bestLength);
    }

    public static void main(String[] args) {
        System.out.println("bbbab substring: "
                + longestSubstring("bbbab"));
        System.out.println("character substring: "
                + longestSubstring("character"));
        System.out.println("cbbd substring: "
                + longestSubstring("cbbd"));
        System.out.println("empty substring: ["
                + longestSubstring("") + "]");
    }
}
```

Run:

```bash
javac -encoding UTF-8 PalindromicSubstringContrast.java
java PalindromicSubstringContrast
```

Stdout:

```text
bbbab substring: bbb
character substring: ara
cbbd substring: bb
empty substring: []
```

The expand-around-center approach takes **`O(n²)` time, `O(n)` memory** for the code point array created from the Java string (apart from that array, working variables take `O(1)`). This is a different problem: for LPS of `"bbbab"`, you cannot return `"bbb"` because skipping `a` achieves the longer `"bbbb"`.

## 12. LPS Is Not the Same as Counting LPSs

The `dp[i][j]` table above stores only the **optimal length**. It does not answer:

- How many **index tuples** form an optimal palindromic subsequence?
- How many **distinct symbol strings** are LPSs?
- What are those LPSs in lexicographic order?

These three questions can have different answers. Take `"aaaa"`:

- As a symbol string, the LPS is `"aaaa"`, unique at length 4.
- In a longer string with repeated symbols, **different index sets** can yield the exact same LPS string.
- Counting naively by adding counts from `dp[i+1][j]` and `dp[i][j-1]` easily **double-counts** solutions lying in the intersection `dp[i+1][j-1]`.

Counting **distinct LPSs** requires a different transition, typically handling duplicate symbols and outermost occurrence bounds. You cannot take the length recurrence, swap `max` for `+`, and expect the right count.

Likewise, the "**lexicographically smallest longest palindromic subsequence**" requires a proven selection/reconstruction policy; the arbitrary tie rule in Section 5 only guarantees **optimal length**.

## 13. Brute-Force Testing for Short Strings

For small length `n`, you can enumerate **all `2^n` subsequences** by index set:

1. Each bitmask from `0` to `2^n−1` represents a selection of positions.
2. Read the selected symbols in increasing index order.
3. Check if that sequence is a palindrome.
4. Keep the maximum length and compare against DP.

This oracle takes **`O(n·2^n)` time** in a direct check, so use it only on tiny tests. In return, it is almost completely independent of the DP formula, making it great for catching base-case, indexing, or loop bugs.

### 13.1. Java 17: brute-force test across all A/B/C strings up to length 6

Save as **LpsExhaustiveCheck.java**:

```java
public class LpsExhaustiveCheck {
    static int fastLength(String text) {
        char[] a = text.toCharArray(); // Test uses ASCII A,B,C only.
        int n = a.length;
        if (n == 0) {
            return 0;
        }

        int[][] dp = new int[n][n];
        for (int i = n - 1; i >= 0; i--) {
            dp[i][i] = 1;
            for (int j = i + 1; j < n; j++) {
                if (a[i] == a[j]) {
                    dp[i][j] = 2
                            + (i + 1 < j ? dp[i + 1][j - 1] : 0);
                } else {
                    dp[i][j] = Math.max(dp[i + 1][j], dp[i][j - 1]);
                }
            }
        }
        return dp[0][n - 1];
    }

    static int bruteForce(String text) {
        char[] a = text.toCharArray();
        int n = a.length;
        int best = 0;

        for (int mask = 0; mask < (1 << n); mask++) {
            char[] picked = new char[n];
            int size = 0;
            for (int i = 0; i < n; i++) {
                if ((mask & (1 << i)) != 0) {
                    picked[size++] = a[i];
                }
            }

            boolean palindrome = true;
            for (int l = 0, r = size - 1; l < r; l++, r--) {
                if (picked[l] != picked[r]) {
                    palindrome = false;
                    break;
                }
            }
            if (palindrome) {
                best = Math.max(best, size);
            }
        }
        return best;
    }

    public static void main(String[] args) {
        int checked = 0;

        // There are 3^n strings of length n over {A,B,C}.
        for (int n = 0; n <= 6; n++) {
            int combinations = 1;
            for (int i = 0; i < n; i++) {
                combinations *= 3;
            }

            for (int code = 0; code < combinations; code++) {
                int x = code;
                char[] letters = new char[n];
                for (int i = 0; i < n; i++) {
                    letters[i] = (char) ('A' + x % 3);
                    x /= 3;
                }

                String s = new String(letters);
                if (fastLength(s) != bruteForce(s)) {
                    throw new AssertionError("Mismatch for: " + s);
                }
                checked++;
            }
        }

        System.out.println("Checked cases: " + checked);
        System.out.println("All matched: true");
    }
}
```

Run:

```bash
javac -encoding UTF-8 LpsExhaustiveCheck.java
java LpsExhaustiveCheck
```

Stdout:

```text
Checked cases: 1093
All matched: true
```

The total number of tests is `3^0+3^1+...+3^6 = 1+3+9+27+81+243+729 = 1093`. Checking all very short strings does not replace the mathematical proof in Section 4, yet gives an **executable independent verification**.

**Oracle limit:** the method uses `(1 << n)` with `int`, so it only works for small n, up to 6 here. The test code uses ASCII `char`; it does not test full Unicode, whereas the main LPS code uses code points.

## 14. Optimizations and Algorithm Choices by Requirement

### 14.1. If n is small or medium and an actual LPS is needed

Prefer **2D DP**:

- Easy to prove and implement.
- Easy to print the table for debugging.
- Reconstructing one result takes only `O(n)` after filling the table.
- `O(n²)` memory can be the main limitation.

### 14.2. If only length is needed and RAM is tight

Use **1D DP**:

- `O(n²)` transitions like 2D.
- Only `O(n)` DP space, and `O(n)` total including the code point array.
- Cannot reconstruct via the 2D table because most data has been overwritten.

### 14.3. If an LCS library is already available

Take the LCS length of `s` and `reverse(s)` using the same symbol representation. This is another way to verify or implement it, though it does not automatically lower asymptotic complexity below `O(n²)` of standard DP.

### 14.4. If the problem actually asks for a contiguous segment

Switch to **longest palindromic substring**:

- Expand around center: `O(n²)` time.
- Manacher: can reach `O(n)` over a symbol array, if implemented with proper boundary handling.
- Neither algorithm answers the subsequence problem when arbitrary symbol skipping is allowed.

### 14.5. When n is very large

An `int[n][n]` table has `n²` cells, before Java per-row array overhead. For example, `n=10_000` needs about **100 million cells**, or **400 MB of raw `int` data** before array, JVM, and other overhead. You cannot assume `O(n²)` always fits in memory.

1D DP solves the **memory** problem, yet **time remains quadratic**; for very large n, methods must exploit additional string structure, alphabet, input bounds, or specialized speedups. Do not promise a general linear-time LPS solution just by compressing memory.

### 14.6. If original positions must be returned

You can record the indices each time two outer ends are selected during traceback, filling both ends of a positions array just like the symbol array. When the result has odd length, store the center index once. Ensure the returned indices are increasing when read; if the input uses Unicode code points, those indices are **code point indices**, not UTF-16 offsets in `String`.

## 15. Common Mistakes

### Mistake 1 — Confusing subsequence with substring

Using expand-around-center on `"bbbab"` returns `"bbb"` of length 3, whereas the true LPS has length 4. **Fix:** if the problem says *subsequence*, skipping positions is allowed and a subsequence DP state must be used.

### Mistake 2 — Setting base case `dp[i][i]=0`

A single symbol is a palindrome of length 1. **Fix:** `dp[i][i]=1`, empty intervals are 0.

### Mistake 3 — Using `2+dp[i+1][j]` when both ends match

The interval `i+1..j` still contains symbol `j`, so adding both ends can **reuse** position `j`. **Fix:** take the inner interval `i+1..j-1`.

### Mistake 4 — Accessing an empty inner cell for adjacent symbols

When `j=i+1`, `dp[i+1][j-1]` has start index greater than end index; Java arrays do not store empty lower-triangle semantics automatically. **Fix:** treat empty inner intervals as 0 via a conditional check.

### Mistake 5 — Traversing the table in the wrong direction

If `i` increases, `dp[i+1][j]` has not been computed yet; `int[][]` defaults to 0 so the bug can be subtle. **Fix:** iterate increasing interval length or `i` descending, `j` ascending.

### Mistake 6 — Forgetting the empty-string case

For `n=0`, accessing `dp[0][n-1]` hits a negative index. **Fix:** return length 0 and empty string before creating/accessing the table.

### Mistake 7 — Thinking differing ends require dropping both

If `a[i]!=a[j]`, we only need to **drop one** of the two ends, picking whichever side yields a longer LPS. Dropping both can lose the optimal solution.

### Mistake 8 — Using greedy instead of DP

For instance, greedily keeping the first matching outer pair without considering **both single-end-drop options** can miss the optimal sequence. When ends differ, compare the lengths of both subproblems.

### Mistake 9 — Tracing back without keeping the table or decisions

The 1D `dp[j]` array holds values overwritten during computation. It is insufficient for walking backwards via the 2D traceback method. **Fix:** use the full table or a proven reconstruction technique.

### Mistake 10 — Turning odd-length reconstruction into two center symbols

When `i==j`, there is only **one** symbol at the center. Writing to both ends duplicates the center and makes the answer longer than the true LPS.

### Mistake 11 — Assuming the optimal sequence is unique

In `"abca"`, `"aba"` and `"aca"` are both LPSs of length 3. Tests should not require one specific string if the problem asks for any LPS; check palindrome property, subsequence validity, and optimal length.

### Mistake 12 — Confusing code point indices with UTF-16

`charAt()` on an emoji can split a symbol into two surrogates. If counting code points, use `codePoints()` consistently for DP computation and output reconstruction.

### Mistake 13 — Counting ways using the same length table

`max` selects the optimal length, not the count of solutions. When counting LPSs, branches can share overlapping solutions; you cannot simply add without handling duplicates.

### Mistake 14 — Underestimating memory cost

`O(n²)` complexity does not guarantee fitting in RAM. In Java, `int[][]` also incurs per-row array overhead; large n can trigger `OutOfMemoryError`.

### Mistake 15 — Writing `dp[i][j]` for ends check while forgetting the two sub-intervals

When the two ends differ, the result is `max(dp[i+1][j],dp[i][j-1])`. Do not use `dp[i+1][j-1]` for both cases, as you can lose a needed symbol at one end.

### Mistake 16 — Confusing LPS length with deletion count

LPS length is the **number of kept symbols**; minimum deletions to form a palindrome is **`n-LPS`**, not LPS.

## 16. Essential Test Suite to Validate Solutions

| Input | LPS length | A valid result | What it tests |
|---|---|---|---|
| `""` | 0 | `""` | Empty string |
| `"a"` | 1 | `"a"` | Base diagonal |
| `"aa"` | 2 | `"aa"` | Matching ends, empty inner interval |
| `"ab"` | 1 | `"a"` or `"b"` | Differing ends |
| `"bbbab"` | 4 | `"bbbb"` | Skipping non-contiguous symbols allowed |
| `"cbbd"` | 2 | `"bb"` | Not both ends belong to the answer |
| `"character"` | 5 | `"carac"` | Matching ends after skips |
| `"agbdba"` | 5 | `"abdba"` | Odd-length palindrome |
| `"banana"` | 5 | `"anana"` | Palindrome inside sequence |
| `"racecar"` | 7 | `"racecar"` | Whole string already palindromic |
| `"aaaa"` | 4 | `"aaaa"` | Repeated symbols |
| `"abc"` | 1 | Any single symbol | Multiple optimal solutions |
| `"abca"` | 3 | `"aba"` or `"aca"` | Tie between two solutions |
| `"😀a😀"` | 3 code points | Full string | Surrogate pairs in Java |

An **automated oracle** should verify:

1. `result.length()` in the chosen symbol unit equals the DP length.
2. The result reads identically forwards and backwards.
3. The result is a **subsequence** of the input with increasing indices.
4. Length matches brute force on short strings.
5. The 2D and 1D versions return the **same length**.
6. Compared to longest palindromic substring, `LPS_length >= substring_length` always holds, not necessarily with equality.

When inspecting Java strings with Unicode, compare by **code point** rather than naively using `String.length()` or reversing individual `char`s without clarifying semantics.

## 17. Self-Practice Exercises and Solution Guide

### Exercise 1 — Write the formula

Given symbol sequence `a[0..n-1]`, let `dp[i][j]` be the LPS length in interval `i..j`. State all base and transition conditions.

**Answer:** empty (`i>j`) gives 0; single element (`i==j`) gives 1; matching ends give `2+dp[i+1][j-1]`; differing ends give `max(dp[i+1][j],dp[i][j-1])`, with empty inner interval treated as 0.

### Exercise 2 — Compute by hand

Compute the LPS length of `"cbbd"`.

**Answer:** `dp[0][3] = max(dp[1][3],dp[0][2])`; one interval contains `"bb"` of length 2, and no palindrome of length 3 exists. Result **2**.

### Exercise 3 — Non-contiguous subsequence

For `"bbbab"`, explain why LPS is 4 whereas longest palindromic substring is 3.

**Answer:** choosing indices `0,1,2,4` gives `"bbbb"` of length 4; these indices are non-contiguous by skipping `a` at index 3. Substring must be contiguous, so `"bbb"` is only length 3.

### Exercise 4 — Explain matching ends

If `a[i]==a[j]`, why can we use `2+dp[i+1][j-1]` without taking `max` with branches dropping one end?

**Answer:** pairing both ends onto an optimal inner palindrome gives a lower bound. For any palindrome of length L in the larger interval, dropping its outer two chosen symbols leaves a palindrome of length L−2 inside the inner interval; hence L cannot exceed `2+dp[i+1][j-1]`.

### Exercise 5 — States and loops

A student iterates `i=0,1,...,n-1` then `j=i+1,...,n-1`, with `dp[i][j]` depending on `dp[i+1][j]`. Why is this order wrong?

**Answer:** when computing row i, row i+1 has not been computed yet. You need `i` descending or iterating **increasing interval length**.

### Exercise 6 — Memory optimization

In 1D DP, what value does `previousDiagonal` hold and why must `old=dp[j]` be saved before updating?

**Answer:** `previousDiagonal` must hold `LPS(i+1,j-1)` from the previous row; after updating `dp[j]`, the old value `LPS(i+1,j)` is needed as the diagonal for step j+1. Without saving `old`, previous-row data gets overwritten.

### Exercise 7 — Length vs. concrete result

If the problem asks only for LPS length and RAM is tight, choose 2D or 1D? If asked to output one LPS, how should you choose?

**Answer:** length only: 1D DP with `O(n)` memory and `O(n²)` time. Outputting one LPS: 2D DP makes two-pointer reconstruction easy; under tight RAM, a different recovery technique is needed since you cannot directly walk backwards on the final 1D array.

### Exercise 8 — Delete to become palindrome

For `"character"`, at least how many symbols must be deleted to leave a palindrome?

**Answer:** n=9, LPS length 5 (`"carac"`), so **4** symbols must be deleted; keeping a length-5 LPS achieves that exact deletion count.

### Exercise 9 — Avoid double counting

Given `"abca"`, there are at least two distinct LPS strings `"aba"` and `"aca"`, both length 3. Why doesn't the `dp[i][j]` table alone give the count of distinct LPSs?

**Answer:** the table stores **maximum length**, and `max` discards counts; left/right drop branches can tie in length and solutions can share duplicate symbols, requiring a separate counting recurrence.

### Exercise 10 — Unicode

If an input consists of three **code points** `"😀a😀"`, why is `String.length()` in Java not 3 while DP using `codePoints()` returns LPS length 3?

**Answer:** a non-BMP emoji uses two UTF-16 units, so `String.length()` exceeds code point count. `codePoints()` combines each surrogate pair into one symbol; the code point sequence `[😀,a,😀]` is already a palindrome.

### Exercise 11 — When the requirement changes to contiguous palindrome

If the problem actually asks for the longest palindromic substring, can you keep `dp[i][j] = max(dp[i+1][j],dp[i][j-1])`?

**Answer:** no. That formula allows **skipping positions** and produces a non-contiguous subsequence. The substring problem can use expand-around-center, Manacher, or boolean DP `isPal[i][j]` testing whether the **entire contiguous interval** is a palindrome.

### Exercise 12 — Memory estimation

For n=10,000, how many cells does an `int[n][n]` table have and roughly how much memory does the raw `int` data consume?

**Answer:** `100,000,000` cells, 4 bytes per `int` ⇒ about **400 million bytes** (roughly 381 MiB), before array overhead, inputs, output, and JVM overhead. If only length is needed, consider 1D.

## 18. Checklist for "Palindromic Subsequence" Problems

1. **Subsequence or substring?** Can middle symbols be skipped? If yes, this is LPS.
2. **Need length, one solution, or all solutions?** These differ in storage and reconstruction.
3. **What is the symbol unit?** `char`, Unicode code point, grapheme, or numeric element?
4. **What does `dp[i][j]` mean?** Optimal length in the interval **inclusive of i and j**.
5. **Are base cases right?** Empty interval 0, single-element interval 1.
6. **Matching ends?** Pair both with the optimal inner interval.
7. **Differing ends?** Drop one of the two ends, take `max`.
8. **Is dependency order right?** Iterate length ascending, or `i` descending, `j` ascending.
9. **Is n=0 handled?** Avoid accessing `dp[0][-1]`.
10. **During reconstruction, are both ends written symmetrically?** Odd-length center writes only one symbol.
11. **Is tie-breaking clear?** Any optimal result differs from lexicographically smallest.
12. **Is `O(n²)` memory available?** If only length is needed, use `O(n)` memory.
13. **When compressing memory, is the old diagonal saved?** Never read an overwritten state.
14. **Are length and solution count distinguished?** Counting ways requires a separate DP.
15. **Tested on small examples/brute force?** Empty, single symbol, all equal, all distinct, matching ends, differing ends, Unicode.
16. **Is complexity tied to the right n?** `n` is the number of symbols under the chosen representation, not always UTF-16 unit count.

**Key Takeaway:** LPS is an **interval dynamic programming** problem with state `dp[i][j]`. When both ends match, pair them onto the LPS of the middle interval; when they differ, drop left or right and take the better branch. The recurrence is sound by exhaustive case split and the pairing argument. Computing the full table takes **`O(n²)` time and `O(n²)` memory**, reducible to **`O(n)` memory** when only length is required. Never confuse *subsequence* with contiguous palindromic *substring*.
