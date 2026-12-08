# Longest Common Subsequence and Reconstruction

## 1. Problem Statement

The **Longest Common Subsequence (LCS)** of two sequences A and B is a sequence that appears in both A and B in the **same relative order**, though the selected elements **do not need to be contiguous**. The basic goal is to find the **maximum length** of a common subsequence; an important variant asks to **reconstruct** and output the specific subsequence along with the chosen element positions.

For a sequence A, C is a **subsequence** if there exist strictly increasing indices \(0\le i_0<i_1<\cdots<i_{L-1}<|A|\) such that `C[t]=A[i_t]` for all t. To be a common subsequence, C must also have a valid increasing index sequence in B. The corresponding indices in the two sequences **do not have to be equal**.

Example:

~~~text
A = ABCBDAB
B = BDCABA

First LCS: BCBA
  Positions in A: [1, 2, 3, 5]
  Positions in B: [0, 2, 4, 5]

Second LCS: BDAB
  Positions in A: [3, 4, 5, 6]
  Positions in B: [0, 1, 3, 4]

Optimal length: 4.
~~~

Both subsequences BCBA and BDAB have length 4 and are valid. Hence **the optimal length is unique**, but **the LCS content may not be unique**. A problem asking for any one LCS differs from one asking for all LCSs or the lexicographically smallest LCS.

### Distinguishing subsequence from substring

A **substring (contiguous segment)** requires elements to stand adjacent to each other; a subsequence allows skipping elements in between. For A="ABCDE", B="ACE":
- The LCS is "ACE" of length 3, choosing A[0], A[2], A[4].
- "ACE" is not a substring of A because B and D sit between them in A.
- Longest common substring is a **different problem** with a different recurrence (when characters differ, the length ending at the current position is reset to 0).

The LCS dynamic programming formulation works on **strings, number arrays, word lists, or tokens**, as long as element equality is defined consistently.

## 2. Why Use Dynamic Programming?

Trying all subsequences of A can inspect up to \(2^{|A|}\) index sets, then check whether each exists in B. For long inputs, brute force is unsuitable.

LCS has two properties exploited by **dynamic programming (DP)**:
- **Optimal substructure:** the LCS length of two prefixes can be computed from the optimal LCS lengths of shorter prefixes. We prove the recurrence covers the choices of an optimal solution.
- **Overlapping subproblems:** if the two last characters differ, a recursive solution tries dropping the last character of A or of B. Those branches can repeatedly reach the exact same pair of prefixes. Storing results by index pair avoids recomputing them.

The DP result is not only a faster way to compute the length: **the length table also holds the information needed to trace back and reconstruct an LCS**.

Suppose A has m elements and B has n elements. There are \((m+1)(n+1)\) prefix states. For each state, the formula needs only O(1) comparisons/lookups of already-known values, so we can compute the table in O(mn) time.

## 3. State Definition: Two Prefixes

Let:

\[
dp[i][j]=\text{length of the LCS of }A[0..i)\text{ and }B[0..j).
\]

The notation `[0..i)` denotes the half-open interval containing elements at indices 0 through i−1. This means:
- i is the **prefix length of A**, not the index of the last element.
- j is the **prefix length of B**.
- If i,j>0, the two last elements under consideration are A[i−1] and B[j−1].
- Valid table indices: \(0\le i\le m\), \(0\le j\le n\).

### Base cases

If either prefix is empty, there can be no non-empty common subsequence:

\[
dp[0][j]=0,\qquad dp[i][0]=0.
\]

Therefore the table must have dimensions **(m+1)×(n+1)**, not just m×n.

### When the two last elements are equal

If \(A[i-1]=B[j-1]\):

\[
\boxed{dp[i][j]=dp[i-1][j-1]+1.}
\]

We can take an LCS of the two shorter prefixes and **append the common last element**. To see that the formula is optimal, note that there always exists an optimal LCS that uses the matching last elements as its final matched pair; the part before that pair cannot exceed dp[i−1][j−1].

**Be careful:** do not claim that **every** LCS of the two prefixes must use the last pair of characters. When multiple solutions exist, one optimal LCS might use other positions; the formula only needs the existence of **one** optimal solution containing this matched pair.

### When the two last elements differ

If \(A[i-1]\ne B[j-1]\), a common subsequence cannot use **both** last characters as the same matched element. An optimal solution must discard the last character of at least one side:

\[
\boxed{dp[i][j]=\max(dp[i-1][j],dp[i][j-1]).}
\]

One branch corresponds to dropping A[i−1], and the other to dropping B[j−1]. Taking the max covers whichever choice preserves a longer subsequence.

**Complete recurrence:**

\[
dp[i][j]=
\begin{cases}
0,&i=0\text{ or }j=0,\\
dp[i-1][j-1]+1,&A[i-1]=B[j-1],\\
\max(dp[i-1][j],dp[i][j-1]),&A[i-1]\ne B[j-1].
\end{cases}
\]

### Proof by induction

Induct on the sum of prefix lengths i+j. When i=0 or j=0, the base answer 0 is correct.

Assume states with smaller total length than i+j are correct:
- If the last elements are equal, an optimal solution can choose the final matching pair; the prefix before it is a common subsequence of the two prefixes with that pair removed. By the inductive hypothesis, the best value for that prefix is dp[i−1][j−1]. Appending the common character yields dp[i−1][j−1]+1.
- If they differ, at least one last character must be excluded. All valid solutions fall into **one of the two** classes considered in dp[i−1][j] or dp[i][j−1]. Using the optima of those two subproblems and taking max suffices.

Hence the formula returns the exact LCS length for all i,j.

## 4. Filling the Table Top-Down, Left-to-Right

A **bottom-up tabulation** procedure:
1. Create table `dp` with m+1 rows and n+1 columns, initially all 0.
2. For i=1..m, iterate j=1..n.
3. Compute dp[i][j] from dp[i−1][j−1], dp[i−1][j], or dp[i][j−1].
4. After filling everything, **dp[m][n]** is the LCS length of the entire A and B.

Loop invariant: before computing dp[i][j], the cells **above, to the left, and top-left diagonally** already hold their exact values. With this traversal order, every reference in the formula is ready.

Example A="ABCBDAB", B="BDCABA" produces this table:

| A \\ B | ∅ | B | D | C | A | B | A |
|---|---:|---:|---:|---:|---:|---:|---:|
| ∅ | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| A | 0 | 0 | 0 | 0 | 1 | 1 | 1 |
| B | 0 | 1 | 1 | 1 | 1 | 2 | 2 |
| C | 0 | 1 | 1 | 2 | 2 | 2 | 2 |
| B | 0 | 1 | 1 | 2 | 2 | 3 | 3 |
| D | 0 | 1 | 2 | 2 | 2 | 3 | 3 |
| A | 0 | 1 | 2 | 2 | 3 | 3 | 4 |
| B | 0 | 1 | 2 | 2 | 3 | 4 | 4 |

How to read some cells:
- dp[1][4]=1 because the corresponding last elements A and A match, so it equals dp[0][3]+1.
- dp[3][3]=2 since C=C, taking dp[2][2]+1=2.
- dp[6][6]=4 because A=A, taking dp[5][5]+1=4.
- dp[7][6]=4 because B differs from A, taking max(dp[6][6],dp[7][5])=max(4,4).

**Do not confuse the table with the raw data:** row/column labels A, B, C,... correspond to elements at **positions i−1, j−1**, while the number inside each cell is the LCS length of the **entire two prefixes** up to that position.

## 5. Reconstruction: From Length Back to the LCS Sequence

If only length is needed, dp[m][n] suffices. If the **content** of the LCS is requested, walk backwards through the table:

**Start at (i,j)=(m,n).** While i>0 and j>0:
1. **A[i−1] == B[j−1]:** accept the common element A[i−1] into a temporary list; record position pair (i−1,j−1); move **diagonally up-left** to (i−1,j−1).
2. **Different elements and dp[i−1][j] > dp[i][j−1]:** move **UP**, decrementing i.
3. **Different elements and dp[i−1][j] < dp[i][j−1]:** move **LEFT**, decrementing j.
4. **Different elements and both cells equal:** both UP and LEFT can lead to an optimal LCS. Pick a deterministic tie-breaking rule, for example **prefer UP**.

Stop when i=0 or j=0. Elements were collected in reverse order from end to start, so **reverse** the recorded lists to get the LCS in reading order.

Pseudocode:

~~~text
i = m
j = n
reverseChars = []
reversePairs = []

while i > 0 and j > 0:
    if A[i - 1] == B[j - 1]:
        reverseChars.add(A[i - 1])
        reversePairs.add((i - 1, j - 1))
        i--
        j--
    else if dp[i - 1][j] >= dp[i][j - 1]:
        i--              // UP on tie
    else:
        j--              // LEFT if left is larger

reverse(reverseChars)
reverse(reversePairs)
return reverseChars, reversePairs
~~~

**This is not an independent greedy algorithm:** the UP/LEFT decisions rely on the **precomputed optimal value table**. Without the table or equivalent information, intuitively choosing which element to drop can lose the longest LCS.

### Concrete trace for A="ABCBDAB" and B="BDCABA"

Applying UP preference on ties:

| Starting cell (i,j) | Two last elements | Action |
|---|---|---|
| (7,6) | B and A differ | dp[6][6]=4, dp[7][5]=4 → tie, go UP to (6,6) |
| (6,6) | A and A match | Take A at (5,5), go diagonally to (5,5) |
| (5,5) | D and B differ | dp[4][5]=3 > dp[5][4]=2, go UP |
| (4,5) | B and B match | Take B at (3,4), go diagonally |
| (3,4) | C and A differ | dp[3][3]=2 > dp[2][4]=1, go LEFT |
| (3,3) | C and C match | Take C at (2,2), go diagonally |
| (2,2) | B and D differ | dp[2][1]=1 > dp[1][2]=0, go LEFT |
| (2,1) | B and B match | Take B at (1,0), go diagonally to column 0 |

The path collects characters in reverse order: **A, B, C, B**. Reversing yields **BCBA**; the corresponding positions are:

~~~text
LCS: BCBA
Positions in A: [1, 2, 3, 5]
Positions in B: [0, 2, 4, 5]
Index pairs: [(1,0), (2,2), (3,4), (5,5)]
~~~

If using the **prefer LEFT on tie** rule, a different path returns **BDAB**, with positions (3,0), (4,1), (5,3), (6,4). Both have optimal length 4.

### Reconstruction invariant

When at state (i,j), the already-recorded result in reverse forms a **suffix of an optimal LCS** for the original two strings; the remaining part to find has length dp[i][j] and lies within the two prefixes A[0..i), B[0..j).

- If the last two elements match, the recurrence allows taking the final matched pair and moving to dp[i−1][j−1], reducing the remaining length to find by exactly one.
- If they differ, moving to a cell **with the same optimal length** preserves the achievable length.
- On a tie, both subcells have the optimal value, so picking either remains valid.

Each step decreases i+j by at least one, so the loop terminates. Upon reaching row or column 0, dp=0 so nothing remains to select. The number of matched pairs accepted is exactly dp[m][n]; indices strictly decrease during tracing, so after reversing they **strictly increase** in both sequences. The result is a common subsequence of optimal length.

## 6. Multiple LCSs: Tie-Breaking Is Not Lexicographic Ordering

The `dp` table only stores **optimal lengths** and does not uniquely determine the recovered string. When the last two elements differ and dp[i−1][j]==dp[i][j−1], both directions preserve optimal length.

- **Preferring UP** on every tie yields a deterministic output for the same input, often different from LEFT.
- **Preferring LEFT** also produces a valid LCS.
- **Lexicographically smallest LCS** is an additional requirement; an arbitrary UP/LEFT tie rule **does not guarantee** the lexicographically smallest string. An algorithm that selects among optimal solutions by lexicographic order is needed.
- **Enumerating all LCSs:** multiple DP paths can generate the same string when the input has repeated characters. Deduplication is necessary; the number of distinct LCS strings can be huge, so enumerating all of them cannot be claimed to run in O(mn).

When a problem asks only for **one** longest common subsequence, program A printing BCBA and program B printing BDAB is not a bug. Correctness must be evaluated by **optimal length, subsequence validity, and position validity**.

**Should we store a direction array?** You can record DIAG/UP/LEFT at each cell while filling `dp`, then trace via the direction array; this is intuitive but adds O(mn) memory if storing one direction for every cell. If you already keep the length table and both source sequences, you can infer the direction directly as in the pseudocode without a separate direction array.

## 7. Complete Java 17+: Returning the Sequence and Match Positions

The program below:
1. Converts a `String` into an **array of Unicode code points** so an emoji outside the BMP counts as one element instead of two UTF-16 `char`s.
2. Computes the `dp` table using the LCS recurrence.
3. Reconstructs using **two tie rules** to show multiple optimal solutions.
4. Returns the **length, subsequence, and 0-based code-point index pairs**.
5. Tests no-common-element cases, empty strings, identical strings, and Unicode.

Save as **LcsTracebackDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class LcsTracebackDemo {
    private LcsTracebackDemo() {
    }

    enum TieChoice {
        UP, LEFT
    }

    record Position(int aIndex, int bIndex) {
        @Override
        public String toString() {
            return "(" + aIndex + "," + bIndex + ")";
        }
    }

    record Result(int length, String subsequence,
                  List<Position> positions) {
    }

    public static Result lcs(String first, String second,
                             TieChoice tieChoice) {
        if (first == null || second == null || tieChoice == null) {
            throw new IllegalArgumentException("Null input");
        }

        int[] a = first.codePoints().toArray();
        int[] b = second.codePoints().toArray();
        int m = a.length;
        int n = b.length;

        // dp[i][j] is the LCS length of a[0..i) and b[0..j).
        int[][] dp = new int[m + 1][n + 1];
        for (int i = 1; i <= m; i++) {
            for (int j = 1; j <= n; j++) {
                if (a[i - 1] == b[j - 1]) {
                    dp[i][j] = dp[i - 1][j - 1] + 1;
                } else {
                    dp[i][j] = Math.max(dp[i - 1][j],
                                        dp[i][j - 1]);
                }
            }
        }

        List<Integer> reversedCodePoints = new ArrayList<>();
        List<Position> reversedPositions = new ArrayList<>();
        int i = m;
        int j = n;

        while (i > 0 && j > 0) {
            if (a[i - 1] == b[j - 1]) {
                reversedCodePoints.add(a[i - 1]);
                reversedPositions.add(new Position(i - 1, j - 1));
                i--;
                j--;
            } else if (dp[i - 1][j] > dp[i][j - 1]
                    || (dp[i - 1][j] == dp[i][j - 1]
                        && tieChoice == TieChoice.UP)) {
                i--;
            } else {
                j--;
            }
        }

        // Traceback walks from end to start, so reverse the order.
        Collections.reverse(reversedCodePoints);
        Collections.reverse(reversedPositions);

        StringBuilder sequence = new StringBuilder();
        for (int codePoint : reversedCodePoints) {
            sequence.appendCodePoint(codePoint);
        }

        return new Result(
                dp[m][n],
                sequence.toString(),
                List.copyOf(reversedPositions)
        );
    }

    public static void main(String[] args) {
        String a = "ABCBDAB";
        String b = "BDCABA";

        Result up = lcs(a, b, TieChoice.UP);
        Result left = lcs(a, b, TieChoice.LEFT);
        System.out.println("Length: " + up.length());
        System.out.println("Tie UP: " + up.subsequence()
                + " " + up.positions());
        System.out.println("Tie LEFT: " + left.subsequence()
                + " " + left.positions());

        Result unicode = lcs("A😀B", "😀XB", TieChoice.UP);
        System.out.println("Unicode: " + unicode.subsequence()
                + " (code points=" + unicode.length() + ")");

        Result disjoint = lcs("ABC", "XYZ", TieChoice.UP);
        System.out.println("Disjoint length: " + disjoint.length());
        System.out.println("Empty length: "
                + lcs("", "ABC", TieChoice.UP).length());
        System.out.println("Identical: "
                + lcs("ABC", "ABC", TieChoice.UP).subsequence());
    }
}
~~~

Compile and run with JDK 17 or later in a UTF-8 source/terminal environment:

~~~bash
javac -encoding UTF-8 LcsTracebackDemo.java
java LcsTracebackDemo
~~~

Stdout (when the terminal supports Unicode):

~~~text
Length: 4
Tie UP: BCBA [(1,0), (2,2), (3,4), (5,5)]
Tie LEFT: BDAB [(3,0), (4,1), (5,3), (6,4)]
Unicode: 😀B (code points=2)
Disjoint length: 0
Empty length: 0
Identical: ABC
~~~

**Detailed explanation:**
- **dp** is an `(m+1)×(n+1)` array initialized to 0 by default. Both loops start at i=j=1, so no negative indices are accessed.
- On a match, we record the code point and `Position` pair, then move diagonally. Pairs are collected from back to front, hence `Collections.reverse` before printing.
- `Position.toString()` formats as "(i,j)" so Java prints the list cleanly for inspection.
- When UP and LEFT tie, the `TieChoice` parameter picks the direction; it **does not change** the length `dp[m][n]`.
- `String.codePoints()` lets an emoji 😀 be treated as a single sequence element. `StringBuilder.appendCodePoint()` reassembles Unicode properly from traced code points.
- Indices in `Position` are **code point indices**, not Java `String` UTF-16 offsets. You can use `String.offsetByCodePoints(0,index)` to convert to UTF-16 offsets when calling `substring`.
- Java `String` is immutable, so the function never mutates inputs. It checks for null and allows empty strings validly.
- The example assumes each code point is one element and does **not** group combining characters into graphemes. Unicode comparison rules should be defined per application requirements.

## 8. Complexity

Let m and n be the number of elements in the two sequences (in the Java program, the number of Unicode code points), and L be the LCS length.

| Step | Time | Auxiliary memory |
|---|---|---|
| Convert strings to code point arrays | O(m+n) | O(m+n) |
| Allocate and compute `dp` table | **O(mn)** | **O(mn)** |
| Traceback from (m,n) to row/column 0 | O(m+n) | O(L) for index pairs and collected elements |
| Reverse lists, build result string | O(L) | O(L) |
| Total demo program | **O(mn+m+n)** | **O(mn+m+n)** |

For m,n≥1, one usually summarizes time as **O(mn)** and memory as **O(mn)** for the full table. L never exceeds min(m,n). When one string is empty, cost may still include reading/converting the other string, so adding m+n expresses edge cases more accurately.

### Length-only with two rows

If only the LCS **length** is needed, row dp[i] depends only on row dp[i−1] and the cell to its left in the current row. You can keep **two rows** instead of the whole table and put the shorter string along the column dimension to reduce memory to O(min(m,n)). One row can also suffice if you save the old diagonal value separately.

**Do not assume two rows still allow using the full-table traceback loop unchanged:** old rows have been overwritten, so the values needed for the path from dp[m][n] back to dp[0][0] are no longer available.

### When reconstruction is needed under tight memory: Hirschberg

**Hirschberg's algorithm** combines two-row LCS computation with divide-and-conquer: split one string in half, compute forward/backward length rows to choose a suitable split point on the other string, then recursively reconstruct both sides. Implemented carefully, it recovers **one** LCS in O(mn) time using only **O(min(m,n)) working memory** for DP, excluding storing the input and output.

This is an advanced algorithm, not just replacing `int[][]` with two arrays while keeping the same `while` loop. When data fits in memory, the full table is clearer and less error-prone.

### Practical cost

A table for two strings of length 10,000 × 10,000 has over 100 million `int` cells; the raw integers alone take about **400 MB** (before array overhead and other memory regions). If m×n exceeds available RAM, consider Hirschberg or another algorithm suited to the data structure.

If the problem asks to find **all** LCSs, producing the output can be huge even though the length table finishes in O(mn). Do not assign O(mn) complexity to enumerating all solutions.

## 9. Cases Requiring Special Attention

### 9.1. Many duplicate characters and multiple solutions

With A="ABCBDAB", B="BDCABA", we saw two distinct LCSs both of length 4. In tests, accept multiple solutions when the problem does not mandate lexicographic order or a specific tie-breaking rule.

When a character appears multiple times, **different traceback paths** can sometimes generate the same LCS string. If the task is to list all distinct LCSs, deduplication is required; merely traversing every DP branch does not ensure each string appears once.

### 9.2. Java indexing and Unicode

In Java, `String.charAt(index)` returns a **UTF-16 char** unit, not necessarily a complete Unicode character. 😀 typically takes two `char`s. Measuring LCS by `char` vs. by code point can yield two problems with **different definitions of length**.

Even a code point is not always equivalent to a **grapheme cluster** (a user-perceived character): combining marks or ZWJ-joined emojis can consist of multiple code points. If a product requires LCS by grapheme, segment strings into grapheme sequences first and define equality accordingly.

Unicode normalization may also be needed when two visually identical strings differ because one uses a precomposed character and the other uses a base character plus combining mark. Normalization policy is part of the **data contract**, not an automatic detail of the DP recurrence.

### 9.3. LCS for object sequences

If A and B are `List<Event>` or `List<Token>`, replace code point comparison with an appropriate element comparison (e.g., ID, token kind, or `Objects.equals`). **The equality check used when building the table must match the equality check used during traceback**, otherwise the recovered path might no longer be a common subsequence under the same definition.

When matched elements are equal by key but carry different payload data, decide whether the LCS result keeps the element from one source or only the key; the sample program prints matched characters with no extra payload.

### 9.4. Diff problems and version comparison

Index pairs from LCS can serve as a **backbone of shared elements** between two versions of a document or token stream. Segments outside the common subsequence suggest added/removed elements.

However, real diff tools often optimize specifically for minimal edits, change grouping, display layout, and very large inputs. An arbitrary LCS does not necessarily yield the most readable diff; tie-breaking can significantly affect how the output looks.

## 10. Common Implementation Mistakes

1. **Confusing LCS with longest common substring:** one preserves order only, the other requires contiguity.
2. **Indexing A[i], B[j] with dp[i][j]:** i,j are **prefix lengths**, so the last elements are A[i−1], B[j−1].
3. **Omitting row/column 0:** leads to negative index errors or wrong base cases.
4. **Setting dp[i][j]=0 when characters differ:** that is not the LCS recurrence; take max of UP/LEFT.
5. **Taking max(UP,LEFT) when characters match and skipping diagonal:** may work in some cases, yet the recurrence/traceback is no longer justified in the standard way; use diagonal +1 as stated.
6. **Tracing without checking character equality:** can record mismatched elements and produce an invalid string.
7. **Moving diagonally when characters differ because the diagonal cell is large:** does not guarantee the corresponding element exists in both sequences.
8. **Forgetting to reverse the result:** characters are collected from end to start, easily printing a reversed string.
9. **Not keeping index pairs or miscomputing indices:** the string might look right, yet reported positions fail to increase or match.
10. **Treating ties as bugs or claiming uniqueness:** multiple distinct LCSs are all valid if they achieve optimal length.
11. **Confusing UP/LEFT tie-breaking with lexicographic minimum:** no general guarantee holds.
12. **Compressing the table to two rows while still tracing back as before:** old row data has been overwritten.
13. **Forgetting empty inputs:** dp[0][n] and dp[m][0] are always 0; traceback must stop immediately.
14. **Comparing `char` when the spec expects full Unicode characters:** can split an emoji into two surrogates.
15. **Stating the whole program runs in O(m+n):** that is only the traceback path time; filling the table takes O(mn).
16. **Assuming enumerating all LCSs has the same cost as finding one LCS:** the number of solutions can be huge.
17. **Failing to keep equality checks consistent:** computing DP case-insensitively while tracing case-sensitively can yield wrong solutions.
18. **Not defining output expectations with multiple solutions:** specify whether any LCS is allowed or a specific tie-break is required.

## 11. Testing and Verifying the Traceback Path

| Case | A | B | Expected |
|---|---|---|---|
| One empty string | "" | "ABC" | L=0, empty sequence |
| Both empty | "" | "" | L=0 |
| Identical strings | "ABC" | "ABC" | L=3, "ABC" |
| No common elements | "ABC" | "XYZ" | L=0 |
| Non-contiguous subsequence | "ABCDE" | "ACE" | L=3, "ACE" |
| Multiple LCSs | "ABCBDAB" | "BDCABA" | L=4, "BCBA"/"BDAB" valid |
| Repeated characters | "AAAA" | "AA" | L=2, "AA" |
| Non-BMP code points | "A😀B" | "😀XB" | L=2 by code point, "😀B" |
| Reversed order | "ABC" | "CBA" | L=1, multiple choices |
| Different ties | "ABA" | "BAA" | L=2, could be "AA" or "BA" |

Do not compare output only against a single hardcoded string if the problem does not mandate tie-breaking: another traceback rule may return a different yet valid LCS.

**Verification checks for a program `Result`:**
1. Number of elements in `subsequence` equals L, under the chosen unit (code point or token).
2. Number of position pairs equals L.
3. Each pair `(i,j)` is within bounds of both source sequences; the `i` values strictly increase and the `j` values strictly increase.
4. Element at `A[i]` equals element at `B[j]` and equals the corresponding element of `subsequence`.
5. L equals the computed `dp[m][n]` or the result of an independent length-only algorithm.

For very small sequences, you can **cross-check with brute force**: iterate every subsequence of one sequence, check if it is a subsequence of the other, and take the maximum length; compare with DP. This brute force is only for testing because it can take exponential time.

When testing tie branches, run both UP and LEFT, verifying both yield the same optimal length and valid index pairs; getting two different recovered strings **is not itself a bug**.

## 12. Self-Check Exercises

**Question 1.** A="ABCDE", B="ACE". Why is "ACE" an LCS yet not a substring of A?

**Answer:** Positions A[0], A[2], A[4] increase in order but are not contiguous. A subsequence does not require contiguity, whereas a substring does.

**Question 2.** What does the state dp[i][j] mean?

**Answer:** The LCS length between the two prefixes **A[0..i)** and **B[0..j)**. The last two elements being compared are A[i−1], B[j−1].

**Question 3.** If A[i−1] differs from B[j−1], what is the correct formula?

**Answer:** dp[i][j]=max(dp[i−1][j],dp[i][j−1]). At least one of the two last elements must be dropped, so we check both optimal possibilities.

**Question 4.** Why must traceback reverse the list of selected characters?

**Answer:** The `while` loop walks from (m,n) back to (0,0), recording matched elements from the **end of the LCS to the start of the LCS**. Reversing restores the original reading order.

**Question 5.** With A="ABCBDAB" and B="BDCABA", if UP is preferred on ties, what does the program print?

**Answer:** BCBA, length 4; index pairs [(1,0),(2,2),(3,4),(5,5)]. Preferring LEFT can print BDAB, also length 4.

**Question 6.** Can you keep only two `dp` rows and still use the exact full-table traceback unchanged?

**Answer:** No. Previous rows are no longer stored. Reconstructing an LCS in low memory requires a strategy like Hirschberg or extra traceback info.

**Question 7.** Why is printing a string of length dp[m][n] insufficient to verify traceback?

**Answer:** The string must also be a **subsequence of both A and B**, with strictly increasing index pairs. Having the right length with invalid elements is still not an LCS.

**Question 8.** Is `String.codePoints()` strictly identical to user-perceived characters?

**Answer:** No. A grapheme cluster can contain multiple code points such as a base character plus combining marks. Define the element unit and normalization rules per requirements.

**Question 9.** If the problem asks for the lexicographically smallest LCS, is changing the tie rule from UP to LEFT sufficient?

**Answer:** There is no guarantee. You must design a lexicographic selection mechanism among optimal solutions, not simply pick a fixed direction whenever the DP table ties.

**Key Takeaway:** LCS is a **subsequence problem that preserves order without requiring contiguity**. The DP table stores **optimal lengths of two prefixes**; when last characters match use **diagonal +1**, when they differ use **max(up, left)**. To reconstruct an LCS, trace backwards from dp[m][n], accept matched pairs on equality, move to the optimal-preserving neighbor on mismatch, and **reverse the collected pairs**. Multiple distinct LCS strings can be equally optimal.
