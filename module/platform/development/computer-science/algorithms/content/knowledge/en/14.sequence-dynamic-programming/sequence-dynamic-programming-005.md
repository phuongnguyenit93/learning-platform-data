# Longest Common Substring vs. Subsequence

## 1. Two Problems with Similar Names but Very Different Requirements

Given two strings (or two sequences) `A` and `B`, there are two concepts to distinguish clearly:

- **Longest Common Substring** (often abbreviated **LCSubstring**): find a segment of **contiguous** elements appearing intact, in exact order, in both sequences.
- **Longest Common Subsequence** (abbreviated **LCS**): find a sequence preserving **relative order**, while **allowing skipping** some elements in between in either sequence.

The word **"contiguous"** is the decisive point. Every common substring is a common subsequence, but not every common subsequence is a substring.

Example:

```text
A = "abcde"
B = "ace"

Common substrings:
  "a", "c", "e" (all length 1)
  "ac" is NOT a substring of A or B in the contiguous sense.

Common subsequence:
  "ace" of length 3
  because in A we can take a, skip b, take c, skip d, take e.

LCSubstring answer: length 1, e.g. "a".
LCS answer:         length 3, "ace".
```

The two problems may produce the same result on some inputs, yet their **dynamic programming recurrences and how the answer is extracted differ**. Confusing the formulas can let a program pass simple examples while failing on inputs with intervening characters.

In Vietnamese, **"đoạn con"** usually emphasizes contiguity, while **"dãy con"** (*subsequence*) allows skipping elements. In English, *substring* applies to character strings; for arrays, the corresponding term is typically *subarray* or *contiguous segment*. When reading a problem, prioritize the **concrete definition** over the English/Vietnamese label alone.

## 2. Exact Definitions and Conditions

Consider two sequences `A` and `B` of lengths `m` and `n`.

### 2.1. Contiguous substring

A substring of `A` consists of elements `A[l], A[l+1], \ldots, A[r-1]` with `0 \le l \le r \le m`, often written as the half-open index interval `[l,r)`. Its length is `r-l`.

A sequence `X` is a **common substring** if there exist starting positions `p` in `A` and `q` in `B` such that:

\[
A[p+t]=B[q+t]\quad\text{for all }0\le t<|X|.
\]

That is, once matching starts, **no characters may be skipped in between**. LCSubstring finds `X` maximizing `|X|`.

Example:

```text
A = "ababc"
B = "babca"

A[1..5) = "babc"
B[0..4) = "babc"

Longest common substring = "babc", length 4.
```

The answer may not be unique. If the problem asks only for the **length**, return an integer. If it asks for **a specific substring**, decide how to handle multiple longest substrings (for example, choosing the earliest occurrence in `A`, then earliest in `B`).

### 2.2. Subsequence (not necessarily contiguous)

A subsequence of `A` is formed by choosing **strictly increasing** indices:

\[
0\le i_1<i_2<\cdots<i_k<m,
\]

and taking `A[i_1], A[i_2],\ldots,A[i_k]`. Chosen indices do not need to be adjacent.

Example:

```text
A = "abcde"
Choose indices 0, 2, 4 -> "ace" (subsequence).
Yet "ace" is not a contiguous substring of A.
```

**LCS** finds a common subsequence of maximum length. The result does not have to be a contiguous segment in either input sequence.

### 2.3. Quick comparison table

| Criterion | Longest Common Substring (LCSubstring) | Longest Common Subsequence (LCS) |
|---|---|---|
| Must be contiguous? | **Yes**, in both sequences | **No** |
| Must preserve order? | Yes | Yes |
| Can skip characters in between? | **No** | **Yes** |
| Example `A="abcde", B="ace"` | `"a"`, `"c"`, or `"e"`, length `1` | `"ace"`, length `3` |
| Typical DP state | Length of **common suffix** of two prefixes | Length of **best common subsequence** of two prefixes |
| When last characters differ | **Reset to `0`** | **Take max from top or left** |
| Length answer | **Max over all DP cells** | **`dp[m][n]`** |
| Can reconstruct a solution? | Yes, from the max cell and ending positions | Yes, from the DP table and diagonal/up/left choices |

Both problems are commonly taught using `O(mn)` DP, yet their **state transition formulas cannot be swapped**.

## 3. Why Does "Contiguous" Change the DP Formula?

To understand the difference, consider **two prefixes**:

- `A[0..i)`: first `i` elements of `A`.
- `B[0..j)`: first `j` elements of `B`.

Indices `i,j` in the DP table are **prefix lengths**, ranging from `0` to `m`/`n`. The last characters of non-empty prefixes are `A[i-1]` and `B[j-1]`.

In LCSubstring, we can extend a matching segment only when the **two last characters are equal**. If they differ, a common segment ending **right at those two positions** cannot have positive length; it must be reset to `0`.

In LCS, differing last characters do not force us to erase all earlier progress. We are allowed to **drop the last character of either sequence** and keep a common subsequence found earlier. Hence, the state can inherit from the cell **above or to the left**.

That is the fundamental reason why the two transitions differ despite sharing the same two loops.

## 4. Dynamic Programming for Longest Common Substring (LCSubstring)

### 4.1. State definition

Let `suffix[i][j]` be:

> **The length of the longest common substring ending right at** `A[i-1]` and `B[j-1]`, i.e., the length of the **longest common suffix** of the two prefixes `A[0..i)` and `B[0..j)`.

This is a **common suffix**, not "the length of the longest common substring anywhere in the two prefixes".

**Base states:** if at least one prefix is empty, there is no non-empty common suffix:

\[
suffix[0][j]=0,\quad suffix[i][0]=0.
\]

**Transition recurrence:**

\[
suffix[i][j]=
\begin{cases}
suffix[i-1][j-1]+1,& A[i-1]=B[j-1],\\
0,& A[i-1]\ne B[j-1].
\end{cases}
\]

And the answer is:

\[
L_{\text{substring}}=\max_{\substack{0\le i\le m\\0\le j\le n}}suffix[i][j].
\]

**Remember:** do not return just `suffix[m][n]`, because the best common substring may end **in the middle** of the two strings, not necessarily at their last characters.

### 4.2. Why must mismatches reset to 0?

Suppose `A[i-1] != B[j-1]`. No common segment of length at least `1` can simultaneously end at these two differing characters. Even if a long common segment occurred earlier, it is **no longer a common suffix of the current prefixes**, because the last characters differ. Therefore the state is **forced to be `0`**.

If the last characters match, we can append one character onto the longest common suffix of the two prior prefixes: `suffix[i-1][j-1]+1`. Only the **top-left diagonal** cell is needed because both strings advance by one character.

### 4.3. Small DP table example

For `A="abc"` and `B="ac"`:

| `suffix[i][j]` | empty | a | c |
|---|---:|---:|---:|
| empty | 0 | 0 | 0 |
| a | 0 | 1 | 0 |
| b | 0 | 0 | 0 |
| c | 0 | 0 | 1 |

The longest common substring length equals **max over all cells = 1**. There are two optimal answers `"a"` and `"c"`.

Notice `suffix[3][2]=1` is only the length of the **common suffix ending at the two last characters**. Here it happens to equal the max, which is not always true. For `A="abcX"` and `B="abcY"`, the max is `3` (segment `"abc"`) while `suffix[4][4]=0` because `X!=Y`.

### 4.4. Reconstructing a common substring

Whenever `suffix[i][j]` exceeds the current best length `bestLen`, record:

- `bestLen=suffix[i][j]`.
- `endA=i`: **exclusive ending** position of the segment in `A`.
- `endB=j`: **exclusive ending** position of the segment in `B`.

At the end:

```text
startA = endA - bestLen
startB = endB - bestLen
Substring of A = A[startA .. endA)
Substring of B = B[startB .. endB)
```

If `bestLen=0`, the two strings **have no common elements**; return the empty string `""` and you may use `-1` as the starting position by convention to signify **no non-empty occurrence**.

If multiple segments share the maximum length, a deterministic choice is **updating only when `currentLen > bestLen`**, scanning `i` then `j` ascending. Under this scan, the kept segment has the **earliest starting position in `A`**; if tied there, the earliest in `B`. This is an **implementation tie-breaking choice**, not a mandatory part of the LCSubstring definition.

### 4.5. Optimizing memory to two rows

Each cell `suffix[i][j]` only uses `suffix[i-1][j-1]` from the **previous row**. Thus we do not need the full matrix to recover a common substring:

```text
prev[j] = value at row i-1
curr[j] = value at row i

for i = 1..m:
    curr[0] = 0
    for j = 1..n:
        if A[i-1] == B[j-1]:
            curr[j] = prev[j-1] + 1
            update bestLen/endA/endB if greater
        else:
            curr[j] = 0
    swap prev and curr
```

There are `m×n` comparisons, so time is `O(mn)`; the DP table part uses only `O(n)` memory. To use `O(min(m,n))` for the table, swap the roles of the two strings so the `j` dimension is the shorter string; when returning **positions in the two original strings**, remember to map the coordinates back after swapping.

**Single-row trap:** if you update `dp[j]` left-to-right and immediately read `dp[j-1]`, you may read the **current row's** value instead of the **previous row's** diagonal. For instance, `A="a", B="aa"` has LCSubstring length `1`; a buggy single-row loop can chain along the row and output `2`. With one row you must deliberately preserve the **old diagonal value** or iterate in an appropriate direction. Two rows are usually easier to explain and test.

## 5. Dynamic Programming for Longest Common Subsequence (LCS)

### 5.1. State definition

Let `dp[i][j]` be:

> **The length of the longest common subsequence** of the two prefixes `A[0..i)` and `B[0..j)`.

Unlike LCSubstring, this state considers **all subsequences** within the two prefixes, without requiring them to end at `A[i-1]` and `B[j-1]`.

**Base cases:**

\[
dp[0][j]=0,\qquad dp[i][0]=0.
\]

**Transition recurrence:**

\[
dp[i][j]=
\begin{cases}
dp[i-1][j-1]+1,& A[i-1]=B[j-1],\\
\max(dp[i-1][j],dp[i][j-1]),& A[i-1]\ne B[j-1].
\end{cases}
\]

**Length answer:**

\[
L_{\text{subsequence}}=dp[m][n].
\]

No need to take the max over the whole table: `dp[m][n]` already represents **both full strings**, and allowing character skips guarantees it is no smaller than any prefix state.

### 5.2. Why take max on mismatch?

When `A[i-1] != B[j-1]`, a common subsequence **cannot** use **both differing last characters** as the same final character of the subsequence. At least one last character must be dropped:

- Drop `A[i-1]` → solution lies in `dp[i-1][j]`.
- Drop `B[j-1]` → solution lies in `dp[i][j-1]`.

Choose the longer option. Do not reset to `0`, because we can still keep a common subsequence from **earlier positions**.

When the two last characters match, there exists an optimal solution using that final character in both strings: append it after an LCS of the two prior prefixes, achieving length `dp[i-1][j-1]+1`.

### 5.3. Direct comparison on a small table

Again with `A="abc"` and `B="ac"`:

| `dp[i][j]` | empty | a | c |
|---|---:|---:|---:|
| empty | 0 | 0 | 0 |
| a | 0 | 1 | 1 |
| b | 0 | 1 | 1 |
| c | 0 | 1 | 2 |

The LCS answer is `dp[3][2]=2`, sequence `"ac"`. The letters `a` and `c` are **not adjacent** in `A` because `b` sits between them, so `"ac"` is not a common substring.

The same data yields two different results:

```text
A = "abc"
B = "ac"

LCSubstring = 1, e.g. "a".
LCS         = 2, "ac".
```

### 5.4. Reconstructing a common subsequence

To **reconstruct** the LCS rather than only computing its length, a straightforward way is keeping the full `dp` table. Start at `(i,j)=(m,n)`:

1. If `A[i-1]==B[j-1]`, that character can belong to an LCS. Record it at the **front** of the result, then decrement both `i,j`.
2. If they differ and `dp[i-1][j] >= dp[i][j-1]`, decrement `i` (drop the last character of `A`).
3. If they differ and `dp[i-1][j] < dp[i][j-1]`, decrement `j` (drop the last character of `B`).
4. Stop when `i==0` or `j==0`.

Because traceback moves **from end to start**, we can fill characters into a result array from **right to left** to avoid reversing the whole string.

When both directions share the same optimal length, moving up or left can both be valid, yet may produce **two different LCSs**. The tie-breaking rule in the Java example is **prefer moving up** on ties; there is **no promise** of returning the lexicographically smallest common subsequence.

### 5.5. Memory can be reduced if only length is needed

If only `dp[m][n]` is needed, the current row depends only on the previous row and the cell to the left on the current row. We can maintain `prev` and `curr` of length `n+1`:

```text
for i = 1..m:
    curr[0] = 0
    for j = 1..n:
        if A[i-1] == B[j-1]:
            curr[j] = prev[j-1] + 1
        else:
            curr[j] = max(prev[j], curr[j-1])
    swap(prev, curr)

return prev[n]
```

If roles are swapped so the inner dimension is the shorter string, DP uses only `O(min(m,n))` memory. However, **the full table is no longer available for direct traceback**. Building an LCS in linear memory can use techniques like **Hirschberg's**, based on divide-and-conquer and DP rows; that is an extension, not what the full-traceback version below does.

## 6. Complete Java 17+: Computing and Tracing Both Concepts

The program below intentionally uses **completely distinct method names**:

- `longestCommonSubstring`: returns **one contiguous common substring**, its length, and its starting positions in both strings.
- `longestCommonSubsequence`: returns **one common subsequence** of maximum length, allowing character skips.
- `longestCommonSubsequenceLength`: returns only the **LCS length** using two-row memory.

**Matching unit:** the code uses `String.codePoints().toArray()`, matching by **Unicode code point**, not UTF-16 `char` units. For instance, emoji `😀` is **one code point** though it occupies **two `char`s** in Java. Positions `startInFirst`/`startInSecond` in the result are **0-based code point indices**; if UTF-16 indices are needed for `String.substring`, convert with `offsetByCodePoints`. Combining characters forming a grapheme (e.g., letter plus combining mark) can still consist of **multiple code points**; the program does **not** automatically normalize Unicode or merge graphemes.

Save under exact filename **`CommonSequenceDemo.java`**, compiled with UTF-8:

```java
import java.util.Arrays;
import java.util.Objects;

public final class CommonSequenceDemo {
    private CommonSequenceDemo() {
    }

    public record CommonSubstring(
            String text,
            int length,
            int startInFirst,
            int startInSecond) {
        public CommonSubstring {
            Objects.requireNonNull(text, "text");
        }
    }

    // LONGEST COMMON SUBSTRING: characters must be contiguous.
    // Returned positions are CODE POINT indices, not UTF-16 chars.
    public static CommonSubstring longestCommonSubstring(
            String first, String second) {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(second, "second");

        int[] a = first.codePoints().toArray();
        int[] b = second.codePoints().toArray();

        int[] prev = new int[b.length + 1];
        int[] curr = new int[b.length + 1];

        int bestLen = 0;
        int bestEndA = -1;
        int bestEndB = -1;

        for (int i = 1; i <= a.length; i++) {
            Arrays.fill(curr, 0);
            for (int j = 1; j <= b.length; j++) {
                if (a[i - 1] == b[j - 1]) {
                    curr[j] = prev[j - 1] + 1;

                    if (curr[j] > bestLen) {
                        bestLen = curr[j];
                        bestEndA = i;
                        bestEndB = j;
                    }
                }
                // On mismatch: curr[j] is already 0.
            }
            int[] temp = prev;
            prev = curr;
            curr = temp;
        }

        if (bestLen == 0) {
            return new CommonSubstring("", 0, -1, -1);
        }

        int startA = bestEndA - bestLen;
        int startB = bestEndB - bestLen;

        // Build from code points to avoid splitting a surrogate pair.
        String text = new String(a, startA, bestLen);
        return new CommonSubstring(text, bestLen, startA, startB);
    }

    // LONGEST COMMON SUBSEQUENCE: characters in between may be skipped.
    // Stores full table so an LCS can be reconstructed.
    public static String longestCommonSubsequence(
            String first, String second) {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(second, "second");

        int[] a = first.codePoints().toArray();
        int[] b = second.codePoints().toArray();
        int[][] dp = new int[a.length + 1][b.length + 1];

        for (int i = 1; i <= a.length; i++) {
            for (int j = 1; j <= b.length; j++) {
                if (a[i - 1] == b[j - 1]) {
                    dp[i][j] = dp[i - 1][j - 1] + 1;
                } else {
                    dp[i][j] = Math.max(
                        dp[i - 1][j], dp[i][j - 1]
                    );
                }
            }
        }

        int i = a.length;
        int j = b.length;
        int pos = dp[i][j];
        int[] answer = new int[pos];

        while (i > 0 && j > 0) {
            if (a[i - 1] == b[j - 1]) {
                answer[--pos] = a[i - 1];
                i--;
                j--;
            } else if (dp[i - 1][j] >= dp[i][j - 1]) {
                i--; // Prefer moving up on tie.
            } else {
                j--;
            }
        }

        return new String(answer, 0, answer.length);
    }

    // Computes only LCS length without building the string.
    // Optimizes inner dimension along the shorter string.
    public static int longestCommonSubsequenceLength(
            String first, String second) {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(second, "second");

        int[] a = first.codePoints().toArray();
        int[] b = second.codePoints().toArray();

        if (b.length > a.length) {
            int[] temp = a;
            a = b;
            b = temp;
        }

        int[] prev = new int[b.length + 1];
        int[] curr = new int[b.length + 1];

        for (int i = 1; i <= a.length; i++) {
            curr[0] = 0;
            for (int j = 1; j <= b.length; j++) {
                if (a[i - 1] == b[j - 1]) {
                    curr[j] = prev[j - 1] + 1;
                } else {
                    curr[j] = Math.max(prev[j], curr[j - 1]);
                }
            }
            int[] temp = prev;
            prev = curr;
            curr = temp;
        }

        return prev[b.length];
    }

    private static void showSubstring(
            String label, CommonSubstring match) {
        System.out.println(label + ": \"" + match.text()
            + "\" length=" + match.length()
            + " startA=" + match.startInFirst()
            + " startB=" + match.startInSecond());
    }

    public static void main(String[] args) {
        String a = "abcde";
        String b = "ace";

        showSubstring(
            "Contrast substring",
            longestCommonSubstring(a, b)
        );
        System.out.println("Contrast subsequence: \""
            + longestCommonSubsequence(a, b)
            + "\" length="
            + longestCommonSubsequenceLength(a, b));

        String x = "ababc";
        String y = "babca";
        showSubstring(
            "Overlap substring",
            longestCommonSubstring(x, y)
        );
        System.out.println("Overlap subsequence: \""
            + longestCommonSubsequence(x, y)
            + "\" length="
            + longestCommonSubsequenceLength(x, y));

        showSubstring(
            "Tie substring",
            longestCommonSubstring("abcXYZ", "XYZabc")
        );
        showSubstring(
            "No match",
            longestCommonSubstring("xyz", "abc")
        );
        System.out.println("No match subsequence: \""
            + longestCommonSubsequence("xyz", "abc")
            + "\"");

        showSubstring(
            "Repeated substring",
            longestCommonSubstring("aaaa", "aa")
        );

        showSubstring(
            "Unicode substring",
            longestCommonSubstring("a😀b", "😀b")
        );
        System.out.println("Unicode subsequence length: "
            + longestCommonSubsequenceLength("a😀b", "😀b"));

        System.out.println("Empty substring length: "
            + longestCommonSubstring("", "hello").length());
        System.out.println("Empty subsequence length: "
            + longestCommonSubsequenceLength("", "hello"));
    }
}
```

Use **JDK 17 or later**, save the source file in UTF-8 encoding, then compile and run:

```bash
javac -encoding UTF-8 CommonSequenceDemo.java
java CommonSequenceDemo
```

**Standard output:**

```text
Contrast substring: "a" length=1 startA=0 startB=0
Contrast subsequence: "ace" length=3
Overlap substring: "babc" length=4 startA=1 startB=0
Overlap subsequence: "babc" length=4
Tie substring: "abc" length=3 startA=0 startB=3
No match: "" length=0 startA=-1 startB=-1
No match subsequence: ""
Repeated substring: "aa" length=2 startA=0 startB=0
Unicode substring: "😀b" length=2 startA=1 startB=0
Unicode subsequence length: 2
Empty substring length: 0
Empty subsequence length: 0
```

### Reading the output according to contract

- For `"abcde"` and `"ace"`, the longest common substring has only **1 code point**, whereas the LCS uses `a,c,e` and has length **3**.
- For `"ababc"` and `"babca"`, `"babc"` appears contiguously in both sequences, so it is also an LCS of length **4**.
- `"abcXYZ"` and `"XYZabc"` have both `"abc"` and `"XYZ"` as common substrings of length `3`. Under the **update only when strictly greater** rule, the program keeps `"abc"` because it appears earlier in the first string.
- With no common characters, both LCSubstring and LCS have length `0`. For LCSubstring, `-1` is the convention indicating **no non-empty occurrence**, not a valid index.
- `"aaaa"` and `"aa"` contain multiple matching position pairs; one longest LCSubstring solution is `"aa"`, ending right at the first two characters per the tie rule.
- `"a😀b"` has **3 code points** though `String.length()` in Java returns **4 UTF-16 units**. The segment `"😀b"` has length **2 code points**, starting at code point index `1` in the first string.
- Empty inputs are valid base cases: there are no non-empty common substrings or subsequences.

## 7. Why Are Both Formulas Correct? Proof by Induction

### 7.1. Proving the common substring DP

We prove `suffix[i][j]` equals the length of the longest common suffix of `A[0..i)` and `B[0..j)`.

**Base case:** if `i=0` or `j=0`, at least one prefix is empty, so there is no non-empty common suffix. Value `0` is correct.

**Inductive step:**

- If `A[i-1] != B[j-1]`, there cannot be a non-empty common suffix ending at both positions, so the result must be `0`.
- If `A[i-1] == B[j-1]`, removing the common last character from any non-empty common suffix leaves a common suffix of the two shorter prefixes. Conversely, any common suffix of the two shorter prefixes can be extended by appending the common last character. Therefore the maximum length equals `suffix[i-1][j-1]+1`.

Every common substring `X` is a common suffix of **the pair of prefixes ending at the two occurrences of `X`**. Hence taking **max over the whole table** finds the largest common substring length, and the ending positions recorded at the max cell identify a concrete solution.

### 7.2. Proving the common subsequence DP

We prove `dp[i][j]` equals the LCS length of the two prefixes.

**Base case:** an empty prefix has only the empty common subsequence, so maximum length is `0`.

**Inductive step:**

- If the two last characters are equal, we can select them as the last element of a common subsequence and append them to an LCS of the two prior prefixes, achieving `dp[i-1][j-1]+1`. No better choice drops both last characters, because when they match, an optimal choice can be adjusted to use the matching last characters without losing count.
- If the two last characters differ, a common subsequence cannot end with **both** differing last characters; therefore at least one of them is omitted. Every optimal solution belongs to one of the two subproblems `dp[i-1][j]` or `dp[i][j-1]`. Taking `max` gives the right answer.

By induction, `dp[m][n]` is the LCS length of the two complete sequences.

**Corollary:** every common substring is a common subsequence, so we always have:

\[
0\le L_{\text{substring}}\le L_{\text{subsequence}}\le \min(m,n).
\]

When the data has many **non-contiguous** common characters, the gap in the second inequality can be large.

## 8. Complexity and Memory Usage

Let `m`, `n` be the **number of elements** in the two sequences; in the program above, this is the **number of Unicode code points**, not necessarily equal to `String.length()`.

| Task | Time | DP table memory | Notes |
|---|---|---|---|
| LCSubstring with two rows as coded | `O(mn)` | `O(n)` | Inner dimension is `B`; track max length and ending positions |
| LCSubstring optimized on shorter dim | `O(mn)` | `O(min(m,n))` | Swap string roles and map positions back |
| LCS length-only, two rows as coded | `O(mn)` | `O(min(m,n))` | Does not directly reconstruct LCS from final two rows |
| LCS building one sequence via full table | `O(mn)` | `O(mn)` | Traceback adds at most `O(m+n)` steps |
| Brute force all substrings of one string | Up to `O(m²n)` or more depending on check | Implementation-dependent | Easy for tiny inputs, hard to scale |
| Enumerating all subsequences | Exponential | Output-count-dependent | Unsuitable for large inputs |

When using `String.codePoints().toArray()`, the program also allocates **two `O(m+n)` code point arrays**, and creating the result string uses memory proportional to result length. Therefore:

- `longestCommonSubstring` uses roughly **`O(m+n)` auxiliary memory** total in this implementation (two code point arrays and two DP rows of length `n`).
- `longestCommonSubsequenceLength` also uses **`O(m+n)`** total due to the two code point arrays, even though **the DP table alone** is optimized to `O(min(m,n))`.
- `longestCommonSubsequence` uses **`O(mn+m+n)`**, dominated by the DP matrix when both sequences are long.

In time, converting strings to code point arrays takes `O(m+n)`; filling the table takes `O(mn)`. Total is `O(m+n+mn)`, commonly written **`O(mn)` for `m,n\ge 1`**. None of the three functions above can run out of the box on two strings millions of code points long using an `m×n` table while staying cheap in time/memory.

### When inputs are very large

If **LCSubstring** is needed on huge data, specialized structures such as **suffix automaton**, **suffix array**, **suffix tree**, or **rolling hash** search can help, each with different trade-offs. For example, a suffix automaton can support finding LCSubstring in linear time in total length under suitable implementation and lookup assumptions; rolling hash requires handling collision risk if exact certainty is required.

For **LCS**, even when only length is needed, basic DP still takes `O(mn)` time; two-row optimization reduces **memory** only, not the number of state pairs evaluated. Algorithms tailored to input properties or small edit counts may perform better in certain applications, though not by changing a single line of the recurrence.

## 9. Distinguishing Contiguity, Occurrences, and Tie-Breaking

### 9.1. "Longest" means length, not occurrence count

The strings `"aaaa"` and `"aa"` have one **longest common substring content** `"aa"`, yet multiple **occurrence position pairs** of that content. If a problem asks to **count matching position pairs** or **list all longest common substrings**, that is extra work. `longestCommonSubstring` returns **one** substring content and one position pair per the tie rule.

Similarly, LCS can have many **distinct subsequences** of optimal length; the traceback function returns **one** sequence, without automatically listing or counting all LCSs.

### 9.2. Decoding positions and length

In LCSubstring, `startInFirst` and `startInSecond` are **0-based code point indices**. Either start index plus `length` pinpoints a common segment. For Java strings containing non-BMP characters, do **not** pass these code point indices straight into `String.substring(int,int)` because `substring` uses **UTF-16 `char`** indices.

If you want to extract the slice using `substring`, convert as follows:

```java
// Illustrative usage; assumes match.length() > 0.
int fromUtf16 = first.offsetByCodePoints(
    0, match.startInFirst()
);
int toUtf16 = first.offsetByCodePoints(
    fromUtf16, match.length()
);
String segment = first.substring(fromUtf16, toUtf16);
```

This snippet **is not a standalone Java program**: `first` and `match` are variables produced by the complete program above. This approach avoids splitting the two `char`s forming a non-BMP character.

### 9.3. Unicode, normalization, and character representation

Java `String` stores **UTF-16 code units**. Using `codePoints()` matches accurately by Unicode code point, without automatically treating visually identical strings as equal.

For example, an accented letter can be represented as:

- A precomposed code point.
- A base letter followed by a **combining mark**, spanning multiple code points.

Two visually identical strings can have different code point sequences, so the algorithm's output still reflects the **actual representation**. If the problem considers both representations equivalent, apply **Unicode normalization** (e.g., NFC) per contract before running DP. If matching by **grapheme cluster** (user-perceived character), split strings into graphemes rather than code points alone.

### 9.4. Case sensitivity and whitespace

The algorithms here are **case-sensitive** and sensitive to spaces, Vietnamese diacritics, and every other code point. `"A"` and `"a"` are not equal. If case-insensitivity or whitespace removal is required, normalize per business rules **before matching**, noting that returned positions may no longer map directly to the original string after length-changing transforms.

## 10. Applications: Choosing the Right Concept for the Requirements

**LCSubstring (contiguous)** is suitable when you need to:

- Find an **intact text fragment** appearing in both documents.
- Detect **contiguously duplicated** regions across two streams or strings.
- Find a shared **contiguous DNA/RNA segment** in a simple symbol model.
- Match part of a code string or pattern where **inserting/skipping elements mid-segment is disallowed**.

**LCS (not necessarily contiguous)** is suitable when you need to:

- Compare two versions of a document or source file while preserving the **order** of shared components despite inserted/deleted lines in between.
- Identify shared segments in a simple **diff** tool; practical diff tools often add further optimizations/constraints.
- Compare two activity sequences, routes, or event logs with **skipped elements** while order must be preserved.
- Measure similarity by how many elements remain preserved under insertions/deletions in an appropriate edit model.

Do not infer from the word "common" that LCS is always what is needed. Phrasing like "two segments appearing **contiguously**" points to LCSubstring; phrasing like "allowed to **delete/skip some characters** while keeping order" points to LCS.

### Connection to insert/delete edit count

If you may only **delete** characters from `A` and **insert** characters to form `B`, at cost `1` per operation, the minimum number of operations is:

\[
m+n-2\cdot L_{\text{subsequence}}.
\]

Explanation: keep an LCS of length `L`, delete the `m-L` characters from `A` not in it, and insert the `n-L` characters to obtain `B`. The formula uses **LCS subsequence**, **not LCSubstring**. If **substitution** with its own cost or other edits are allowed, use an appropriate edit-distance model instead of applying the formula above blindly.

## 11. Common Mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Confusing `substring` with `subsequence` | Uses the wrong "contiguous" model | Clarify whether skipping middle elements is allowed |
| LCSubstring: using `max(top,left)` on mismatch | Executes the LCS formula, allowing character skips | Set **`0`** when last characters differ |
| LCS: resetting to `0` on mismatch | Destroys common subsequences already found in the prefix | Take **`max(dp[i-1][j],dp[i][j-1])`** |
| LCSubstring: returning `suffix[m][n]` | Misses the best common segment ending in the middle | Track **max across all cells** and ending positions |
| LCS: taking max without understanding prefix state | Hard to trace and error-prone | LCS length returns **`dp[m][n]`** |
| Omitting base row/column `0` | Out-of-bounds access, off-by-one on first character | Use table size `(m+1)×(n+1)` |
| Indexing character with `i` instead of `i-1` | Wrong comparisons or `IndexOutOfBoundsException` | `i` is prefix length; last character is `A[i-1]` |
| Single-row LCSubstring reading **already-updated** left value | Produces bogus lengths longer than the string | Use two rows or preserve old diagonal value |
| Forgetting to reset LCSubstring cell on mismatch | Carries old match length into a non-contiguous match | Assign `0` on every mismatch |
| Storing only length when a specific segment is requested | Lacks data to build the string | Save ending position when updating max |
| Tracing LCS using only the final two rows like the full table | Missing decision history | Store the matrix or use a memory-saving traceback algorithm |
| Believing LCS is always unique | Multiple results can share optimal length | Define a tie-break or accept any valid LCS |
| Using `String.length()` as code point count | Wrong length/positions for emojis and non-BMP chars | Distinguish UTF-16 from code points; use `codePoints()` when needed |
| Passing code point index directly into `substring` | Can slice wrongly or mid-surrogate pair | Use `offsetByCodePoints` |
| Not agreeing on normalization/case-diacritics | Visually identical strings compare unequal | Normalize according to contract |
| Allocating an `O(mn)` table for huge inputs without estimating RAM | Runs out of memory before finishing | Consider two rows, alternative algorithms, or problem bounds |

## 12. Testing Contiguity and Order Properly

A test suite should include cases that **distinguish the two algorithms**, not just identical strings:

1. **One empty string:** both LCSubstring and LCS have length `0`.
2. **No common characters:** return length `0` and empty string.
3. **Equal strings:** both lengths equal sequence length; LCSubstring must return the whole string.
4. **Interrupted common characters:** `A="abcde",B="ace"` → LCSubstring `1`, LCS `3`.
5. **Common segment in the middle:** `A="xxabcY",B="zzabcZ"` → LCSubstring `"abc"` length `3`, must not just read the last cell.
6. **Multiple optimal solutions:** `A="abcXYZ",B="XYZabc"` → two common segments of length `3`; check tie-breaking if deterministic output is required.
7. **Repeated copies:** `"aaaa"` and `"aa"` → LCSubstring `2`; do not mistake occurrence count for length.
8. **Reversed order:** `"ab"` and `"ba"` → no common sequence of length `2`, because order cannot reverse; both LCSubstring and LCS have length `1`.
9. **Non-BMP Unicode:** `"a😀b"` and `"😀b"` → common segment of length `2` **code points**, not `3` UTF-16 units.
10. **Case, combining marks, and normalization:** define exact comparison unit and equivalence contract.

### Brute-force oracle testing for short strings

To verify a DP implementation independently, for short strings you can do it slowly:

- **LCSubstring:** enumerate every contiguous substring of `A` and check if it appears contiguously in `B`; take the maximum length.
- **LCS:** enumerate every subsequence of `A`, check if it appears in order (allowing skips) in `B`; take the maximum length. This can take up to `2^m` subsequences.

Compare the lengths of both slow methods against DP on random string pairs over a small alphabet (e.g., `a,b,c`) to frequently trigger duplicates, ties, and interrupted segments. For string-building versions, also verify:

- Returned string length equals DP length.
- LCSubstring is truly **contiguous** in both strings.
- LCS is truly a **subsequence** in order in both strings.
- Starting positions returned by LCSubstring point to the exact result content.

Testing catches implementation bugs, while **state definitions and inductive proofs** explain why the algorithms work for all valid inputs.

## 13. Self-Practice Exercises

**Exercise 1 — Definition.** Given `A="abcde"` and `B="ace"`. Find the LCSubstring and LCS lengths. Why is `"ace"` not an LCSubstring?

*Answer:* LCSubstring is **`1`**, LCS is **`3`**. In `A`, `a`, `c`, `e` are not adjacent.

**Exercise 2 — Formula.** For `A[i-1]!=B[j-1]`, write `suffix[i][j]` for common substring and `dp[i][j]` for common subsequence.

*Answer:* `suffix[i][j]=0`; whereas `dp[i][j]=max(dp[i-1][j],dp[i][j-1])`.

**Exercise 3 — Where is the max?** Given `A="abcX"` and `B="abcY"`. How long is LCSubstring? What is the common suffix value `suffix[4][4]`?

*Answer:* LCSubstring has length **`3`** (`"abc"`), while `suffix[4][4]=0` since `X!=Y`. Thus you must take the max over the entire LCSubstring table.

**Exercise 4 — Reconstruction.** If `suffix[7][9]=4` and that is the best value, in which half-open index intervals of the two sequences does the common substring lie?

*Answer:* in `A` it is `[7-4,7)=[3,7)`; in `B` it is `[9-4,9)=[5,9)`.

**Exercise 5 — Multiple answers.** Given `A="abcXYZ"`, `B="XYZabc"`. Name two common substrings both of length `3`. If scanning `i` then `j` ascending and updating only when strictly greater, which one is kept?

*Answer:* `"abc"` and `"XYZ"`. That rule keeps `"abc"` because it ends earlier in `A`.

**Exercise 6 — LCS and insert/delete.** If `A="abcde"`, `B="ace"`, and only unit-cost `1` character insertions or deletions are allowed, what is the minimum number of operations to turn `A` into `B`?

*Answer:* LCS has length `3`, so `5+3-2×3=2` operations; delete `b` and `d`. Do not use LCSubstring length `1` in the formula.

**Exercise 7 — Single-row DP.** Why is updating `curr[j]` for LCSubstring from `curr[j-1]` wrong? Give a short counterexample.

*Suggested answer:* the cell needed must be `prev[j-1]`. For `A="a",B="aa"`, updating left-to-right from the current row can falsely compute length `2` even though `A` only has length `1`.

**Exercise 8 — Unicode.** What is `String.length()` of `"a😀b"`? How many Unicode code points are there? If LCSubstring returns `startInFirst=1` by code point, can you directly pass `substring(1,3)` to extract `"😀b"`?

*Answer:* `String.length()=4` UTF-16 units, with **`3` code points**. Do not pass code point indices directly as UTF-16 indices; use `offsetByCodePoints` or reconstruct from the code point array.

**Exercise 9 — Extension.** Write a function returning only the LCSubstring length in `O(min(m,n))` memory, and another returning only the LCS length with two rows. Test both on empty strings, repeated strings, and many random pairs. For LCS requiring string reconstruction, explain why a simple two-row version lacks enough info for direct traceback.

## Key Takeaways

**Longest Common Substring (LCSubstring) requires contiguity; Longest Common Subsequence (LCS) requires only order.** They are two different problems:

- LCSubstring: `suffix[i][j]=suffix[i-1][j-1]+1` when last characters match, **and `0` on mismatch**; take **max over the whole table** and record ending positions.
- LCS: `dp[i][j]=dp[i-1][j-1]+1` on match, **and `max` of the two prefixes dropping one last character on mismatch**; length answer is at **`dp[m][n]`**.

Both basic recurrences take `O(mn)` time. LCSubstring reconstructs a concrete segment using **two DP rows** and ending positions; LCS reconstructs a concrete subsequence most easily with the **full DP table**, while length-only can optimize to two rows. When implementing in Java, clarify **UTF-16 chars, code points, tie-breaking rules, and contiguity requirements** before selecting the formula.
