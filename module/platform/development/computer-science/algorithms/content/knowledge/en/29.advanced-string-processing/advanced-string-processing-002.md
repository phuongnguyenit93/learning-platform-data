# Suffix Arrays and Lexicographic Order of Suffixes

A **suffix array** (abbreviated `SA`) is a permutation of the starting positions of a string, sorted so that the **corresponding suffixes are in ascending lexicographic order**. This structure turns problems that seemingly require comparing huge numbers of substrings into **sorting and searching over suffixes**. It commonly pairs with the **LCP array** (*longest common prefix*) and binary search to find patterns, analyze repeated segments, count distinct substrings, and support many advanced string processing tasks.

This lesson belongs to **Advanced String Processing** in Computer Science Algorithms. We will establish exact definitions, learn how to compare two suffixes, study the **prefix doubling** algorithm with rank pairs `(rank[i], rank[i+len])`, prove why the ordering is correct, analyze complexity, compute LCP via **Kasai's algorithm**, search patterns using binary search on the suffix array, and implement a **standalone Java 17** program. The code operates on **Unicode code points** and is verified against naive brute-force methods across thousands of strings.

## 1. Suffixes and Lexicographic Order

Given a string S of length n, **0-indexed**. The **suffix starting at i** is:

\[
suffix(i)=S[i..n-1],\quad 0\le i<n.
\]

For example, `S="banana"` has n=6:

| Position i | Suffix S[i..n−1] |
| ---: | --- |
| 0 | banana |
| 1 | anana |
| 2 | nana |
| 3 | ana |
| 4 | na |
| 5 | a |

A string of length n has **n nonempty suffixes**. Some definitions/libraries also include the empty suffix `S[n..n-1]`, but **this lesson places only the n nonempty suffixes into SA**. We handle the empty pattern separately.

### Lexicographic Order

When comparing two strings X and Y:
1. Examine characters in both strings from left to right.
2. At the first differing character, the string with the smaller character comes first.
3. If every character of the shorter string matches the start of the longer string, **the shorter string comes first**.

Examples:
- `"a" < "ana"` because `"a"` is a proper prefix of `"ana"`.
- `"ana" < "anana"` because `"ana"` is a prefix of `"anana"`.
- `"banana" < "na"` because the first character `b` precedes `n`.
- `"na" < "nana"` because `"na"` is shorter and a prefix of `"nana"`.

**This order is not ordered by length, starting position, or frequency.** It compares character by character from left to right, considering length only when one string is a prefix of the other.

### Unicode in This Lesson

To establish a clear convention, the programs here compare **Unicode code point values** at each position. For example, the emoji `🍎` counts as **one code point**. This does not always match Java's `String.compareTo`, because `String.compareTo` compares **UTF-16 code units**. Nor is it natural-language dictionary order (such as Vietnamese collation). For algorithmic problems, you must **fix the same comparison rule across all steps**.

Precomposed accented characters and base letters + combining marks can have different code points despite looking identical. The code does not perform automatic Unicode normalization or accent stripping. If a problem requires NFC normalization, case-insensitive comparison, or locale collation, preprocess consistently and reconsider what output indices represent.

## 2. What Is a Suffix Array SA?

A suffix array `SA` of length n is a permutation of `[0,1,...,n-1]` such that:

\[
suffix(SA[0]) < suffix(SA[1]) < \dots < suffix(SA[n-1]).
\]

Suffixes at different starting positions have different lengths, so when compared as full strings, the ordering is **strict**.

For `S="banana"`, sorting the suffixes:

| Rank r in SA | SA[r] | Suffix | Why it belongs here |
| ---: | ---: | --- | --- |
| 0 | 5 | a | Shortest among suffixes starting with a |
| 1 | 3 | ana | After "a", before "anana" |
| 2 | 1 | anana | Starts with a |
| 3 | 0 | banana | b comes after a, before n |
| 4 | 4 | na | Prefix of "nana" |
| 5 | 2 | nana | Starts with n |

Result:

\[
\boxed{SA=[5,3,1,0,4,2].}
\]

**Index meaning:** `SA[r]` is the **starting position of the suffix with lexicographic rank r**. It is **not** the character at r, not the occurrence count, and not the suffix length.

The inverse rank array `rank[pos]` tells which rank in SA the suffix starting at `pos` holds. For `"banana"`, `rank[5]=0`, `rank[3]=1`, `rank[1]=2`, `rank[0]=3`, `rank[4]=4`, `rank[2]=5`. The inverse rank array is useful for computing LCP with Kasai and answering position-based queries.

## 3. Simple Approach: Sorting Suffixes Directly

A first idea:
1. Create the list `0,1,...,n−1`.
2. Sort the indices with a comparator comparing `S[i..]` and `S[j..]` character by character.
3. Return the sorted positions.

This approach is **correct by definition**, yet the comparator may have to compare **O(n)** characters per comparison. With a comparison sort needing O(n log n) comparisons, worst-case time can reach **O(n² log n)**. Creating new `substring(i)` objects each time also causes unnecessary memory copying and temporary objects.

For instance, `S="aaaaaaaa..."` has many suffixes sharing long prefixes; the comparator must scan far before distinguishing them because the shorter suffix comes first. Therefore, we need a way to **reuse comparison results**.

## 4. Prefix Doubling — Ranking Progressively Longer Prefixes

The **prefix doubling** algorithm builds the suffix ordering by doubling the length of distinguished prefixes: 1, 2, 4, 8, 16, … characters. After about O(log n) rounds, the compared length covers the entire suffix.

The central idea is to **replace long string comparisons with comparisons of pairs of integer ranks**.

### Initial Rank of a Single Character

Set `rank[i]` to the code point value at index i, or a compressed code for that character. Comparing `rank[i]` then compares length-1 prefixes of suffixes starting at i.

In the Java code of this lesson:
- `int[] codePoints` stores each code point of the string.
- `rank[i]` starts as the code point at i, without prior coordinate compression.
- The sentinel rank for **beyond the end of the string** is `−1`, smaller than every nonnegative code point.

If two suffixes reach the end of a comparison window and one ends earlier, **−1** ensures the shorter suffix comes first.

### From len Characters to 2×len Characters

Suppose `rank[i]` currently encodes the order of the segment of **at most len characters** starting at i; if the string ends early, the shorter segment is ordered by the end-of-string rule. We want to sort by segments of length at most 2×len:

\[
\boxed{key(i)=(rank[i],\ rank[i+len]).}
\]

If `i+len\ge n`, the second rank is **−1**.

Reason: the prefix of length 2×len splits into two halves:
- The first half starts at i, ordered by `rank[i]`.
- The second half starts at i+len, ordered by `rank[i+len]`.
- Lexicographically comparing the pair compares the first half first, breaking ties using the second half.

After sorting indices by pairs, **compress equal pairs into the same new rank** 0,1,2,... All suffixes sharing the same prefix of length up to 2×len and the same termination status receive the same rank.

You must **not immediately use the new rank** to compare subsequent pairs **within the same pass**; every comparison in a round must read from the `oldRank` snapshot. Only after all `newRank` values are assigned do you replace the old ranks.

### Why Use −1 Beyond the End?

Consider comparing suffixes `"a"` and `"ana"`. After sharing the initial `a`, suffix `"a"` has ended; its second half has rank −1, while `"ana"` still has a next character. Because −1 is smaller than any valid character rank, `"a"` precedes `"ana"`. If 0 were carelessly used when valid ranks also start at 0, end-of-string could accidentally be **treated as equal to a valid character rank**, resulting in wrong ordering. Choosing −1 separates them cleanly.

### Tracing Two Passes on "banana"

In pass `len=1`, compare pairs (current character, next character) with out-of-bounds set to −1:

| i | 1+1 Character Pair | Interpretation |
| ---: | --- | --- |
| 0 | (b,a) | "ba" |
| 1 | (a,n) | "an" |
| 2 | (n,a) | "na" |
| 3 | (a,n) | "an" |
| 4 | (n,a) | "na" |
| 5 | (a,−1) | "a" has ended |

The order by pairs after the first pass can be `[5,1,3,0,2,4]`: suffixes at 1 and 3 tie because both start with `"an"`; 2 and 4 tie on `"na"`. New ranks by position:

~~~text
i:          0 1 2 3 4 5
rank after: 2 1 3 1 3 0
~~~

In pass `len=2`, consider pairs of ranks of two length-2 blocks:
- i=1: (rank[1],rank[3])=(1,1).
- i=3: (rank[3],rank[5])=(1,0). Thus suffix i=3 precedes i=1.
- i=2: (3,3).
- i=4: (3,−1). Thus suffix i=4 precedes i=2.

After sorting, the complete order is:

\[
\boxed{SA=[5,3,1,0,4,2].}
\]

Since all ranks are distinct (0..n−1), we **stop early** without extra rounds.

## 5. Prefix Doubling Pseudocode

~~~text
buildSuffixArray(codePoints):
    n = length(codePoints)
    if n == 0: return []

    SA = [0,1,...,n-1]
    rank = copy(codePoints)

    len = 1
    while len < n:
        sort SA by pair:
            (rank[i], rank[i+len] if i+len<n else -1)

        newRank[SA[0]] = 0
        for r = 1 .. n-1:
            prev = SA[r-1]
            now = SA[r]
            if pair(prev) != pair(now):
                newRank[now] = newRank[prev] + 1
            else:
                newRank[now] = newRank[prev]

        rank = newRank
        if rank[SA[n-1]] == n-1:
            break
        len *= 2

    return SA
~~~

In the Java code, we use `Arrays.sort(Integer[],Comparator)` to sort indices by pairs; `rank[]` is replaced **after** sorting and rank compression finish. Each round's `step` and `oldRank` reference are `final`, preventing the comparator from accidentally reading a rank modified mid-pass.

### When Can We Stop?

If the last rank after sorting is `n−1`, we already have **n distinct rank classes**. Every suffix has been distinguished, so the current order is the complete lexicographic order.

If not all are distinct yet, double `len`. In the worst case, after O(log n) rounds, the considered prefix length is at least n, so all suffixes differ due to differing end positions. For n=0 or n=1, no sorting is needed.

### Complexity of the Java Implementation in This Lesson

Per round:
- `Arrays.sort` performs O(n log n) pair comparisons.
- Each pair comparison takes **O(1)** rank accesses.
- Rank compression takes O(n).

There are O(log n) rounds, giving:

\[
\boxed{O(n\log^2 n)\text{ time, }O(n)\text{ auxiliary space}.}
\]

This is the complexity of **this comparator-sort implementation**, not the tightest bound across all suffix array construction algorithms.

It can be improved to **O(n log n)** by sorting integer pairs with counting/radix sort in each round, or by using linear-time suffix array algorithms in suitable models (such as SA-IS or DC3). Those algorithms are more complex; the comparator version is easier for Java learners to read and prove.

**Contrast with direct suffix sorting:** the prefix-doubling comparator compares **two integers**, without scanning entire suffixes, thereby avoiding the O(n² log n) worst-case bound of full-string comparisons inside every comparison.

## 6. Proof That the SA Construction Algorithm Is Correct

We prove correctness via an invariant after each round.

**Invariant:** once `rank[i]` has been built for length `len`, comparing `rank[i]` and `rank[j]` yields the exact lexicographic order of **up to the first len characters** of the two suffixes, accounting for whichever suffix ends earlier.

**Base case:** initially len=1, `rank[i]` is the first character's code point. Different characters are ordered by code point, and identical characters receive equal ranks. The invariant holds.

**Inductive step:** assume correctness for len. A prefix of length at most 2len consists of two consecutive blocks of length len. The pair `(rank[i],rank[i+len])` encodes the order of the first block and the order of the second block. Lexicographically comparing the pair compares prefixes of length 2len, because the second block is consulted only if the first blocks tie. If a suffix ends before the second block exists, rank −1 places it before any longer suffix. Sorting pairs and compressing equal pairs into identical new ranks preserves the invariant for 2len.

When all suffixes have distinct ranks, the current order is the **complete lexicographic order**, so we may stop. Otherwise, after enough rounds for len≥n, no two suffixes can still tie because their lengths differ, so the algorithm terminates.

**Common mistakes:** accessing `rank[i+len]` for the second half without checking i+len<n causes out-of-bounds access. If sentinel −1 is not separated from valid ranks, prefix-suffix comparisons fail. Updating `rank` in place before finishing compression causes late comparisons in the pass to use inconsistent information, breaking the invariant.

## 7. The LCP Array Between Adjacent Suffixes

Once we have the suffix array, we often want to know **how long a common prefix two adjacent suffixes in lexicographic order share**.

Definition:

\[
LCP[r]=\operatorname{lcp}(suffix(SA[r-1]),suffix(SA[r]))
\quad\text{for }r\ge1.
\]

Set `LCP[0]=0` by convention. The LCP array has the same n elements as SA.

For `"banana"`:

| r | SA[r] | Suffix | LCP with immediately preceding suffix |
| ---: | ---: | --- | ---: |
| 0 | 5 | a | 0 |
| 1 | 3 | ana | 1 (a) |
| 2 | 1 | anana | 3 (ana) |
| 3 | 0 | banana | 0 |
| 4 | 4 | na | 0 |
| 5 | 2 | nana | 2 (na) |

Result:

\[
\boxed{LCP=[0,1,3,0,0,2].}
\]

Note that `LCP[r]` is **not** the length of suffix SA[r], nor is it the LCP of suffixes at adjacent positions in the text. It compares **two adjacent suffixes in SA**.

### Computing LCP with Kasai's Algorithm in O(n)

Kasai uses `rank[pos]`, the **final** rank of suffix `pos` in SA. Iterating original position i from 0 to n−1, compare against the suffix immediately preceding it in SA:

~~~text
rank[SA[r]] = r

k = 0
for i = 0 .. n-1:
    r = rank[i]
    if r == 0:
        k = 0
        continue

    j = SA[r-1]
    while i+k<n and j+k<n and S[i+k]==S[j+k]:
        k++
    LCP[r] = k

    if k > 0:
        k--
~~~

**Why can k−1 be retained?** If the two suffixes starting at i and j share k characters, then dropping the first character leaves suffixes at i+1 and j+1 sharing at least k−1 characters. In lexicographic order, the LCP of the suffix at i+1 with its **true immediate predecessor** cannot be smaller than k−1, because suffixes lying between a pair share their common prefix. Thus, when i increments by one, comparison can start at k−1 instead of 0. Each increment of k advances past a previously unmatched character, so total increments over the entire loop are O(n); each iteration decreases k by at most 1.

Result: **Kasai takes O(n) time and O(n) space** (inverse rank and LCP).

### Longest Repeated Substring

The maximum value in LCP is the length of a longest **substring occurring at least twice**. For `"banana"`, `max(LCP)=3`, and a longest repeated substring is `"ana"`. For `"aaaa"`, `max(LCP)=3`, and a longest repeated substring is `"aaa"` (occurrences may overlap).

If the problem requires **non-overlapping** occurrences, taking the max LCP alone is insufficient; distance constraints between starting positions must also be checked.

## 8. Counting Distinct Substrings Using SA and LCP

A string of length n has `n(n+1)/2` **nonempty positional substrings** (possibly with duplicate content). We want to count the number of **distinct substring contents**.

Iterating suffixes in SA order:
- The suffix starting at SA[r] has `n−SA[r]` nonempty prefixes, each being a substring of S.
- Its first `LCP[r]` prefixes already appeared in earlier suffixes; by lexicographic order, the number of **new** distinct contents this suffix contributes is `(n−SA[r])−LCP[r]`.

Therefore:

\[
\boxed{\operatorname{distinctSubstrings}(S)=
\sum_{r=0}^{n-1}(n-SA[r]-LCP[r])
=\frac{n(n+1)}{2}-\sum_{r=0}^{n-1}LCP[r].}
\]

Example `S="banana"`:
- Total positional substrings: `6×7/2=21`.
- Sum of LCP: `0+1+3+0+0+2=6`.
- Distinct nonempty substrings: **21−6=15**.

For `S="aaaa"`:
- Total positional substrings = 10.
- LCP `[0,1,2,3]`, sum = 6.
- There are **4** distinct substrings: `"a"`, `"aa"`, `"aaa"`, `"aaaa"`.

For the empty string, by convention only **nonempty** substrings are counted, so the result is 0. If the empty substring is included, add 1.

### Why Is Subtracting Just the Preceding Neighbor's LCP Enough?

In the sorted list of suffixes, all suffixes starting with the same prefix form a **contiguous range**. When examining a new suffix SA[r], the longest prefix already seen in earlier suffixes equals its LCP with the **immediately preceding** suffix SA[r−1]. Hence we only need to subtract LCP[r], without comparing the new suffix against every earlier suffix.

That is the core payoff of **sorting suffixes lexicographically**.

## 9. Searching a Pattern P via Binary Search on SA

Suppose we have built SA for text S and are given pattern P. We want to find all positions j such that:

\[
S[j..j+|P|-1]=P.
\]

All suffixes starting with P form **one contiguous range in SA**, since they cluster together lexicographically.

We can use **two binary searches** to find that range:
- `lowerBound`: first suffix **not less than P** under prefix matching.
- `upperBound`: first position **greater than P** under the same comparison.

The special comparison between a suffix and the pattern:
1. Compare code points from the start of both strings.
2. At the first differing character, return the sign of the order at that character.
3. If the entire pattern P is matched without a mismatch, return **0 (the pattern is a prefix of the suffix)**.
4. If the suffix ends before P finishes, the suffix is smaller than the pattern (return −1).

Thus all suffixes having P as a prefix evaluate to 0 under the comparator, forming the range `[lowerBound,upperBound)` in SA.

### In What Order Are Occurrence Positions Returned?

SA sorts **by suffix lexicographic order**, so taking `SA[lo..hi)` directly may not be sorted by position in the text. This lesson's program **sorts the matched positions in ascending order** before returning them.

For example, with `S="banana"`, pattern `P="ana"` occurs at **[1,3]** in text order. In SA, the two matching suffixes are `SA[1]=3` (`"ana"`) and `SA[2]=1` (`"anana"`), so the raw slice has order **[3,1]**. After sorting ascending by position, the result is `[1,3]`.

Examples:
- `find("ana", "banana")=[1,3]`.
- `find("na", "banana")=[2,4]`.
- `find("aa", "aaaa")=[0,1,2]` — **overlapping** matches are valid.
- `find("x", "banana")=[]`.

### Empty Pattern

This lesson defines `SA` to hold only the n **nonempty** suffixes. By string-search convention, however, an empty pattern can match at **n+1 boundaries** `0,1,...,n`, including after the last character. Therefore, the program handles `P=""` separately rather than searching SA directly.

### Search Complexity

If each comparison between a suffix and pattern P of length m takes at most O(m):
- Two binary searches over n suffixes: **O(m log n)**.
- With k matches, collecting k positions and sorting them **by text position** takes O(k log k) using comparison sort.

Thus the API returning **ascending text positions** has bound:

\[
\boxed{O(m\log n+k\log k)\text{ time per query}.}
\]

If you only need to know whether P occurs, you can stop after checking whether the matched range is nonempty in O(m log n). If suffix-lexicographic order is acceptable, returning all k results adds only O(k) without sorting. When n=0, a nonempty pattern has no results; the empty pattern returns `[0]`.

Binary search can be accelerated using LCP information, though those optimizations require separate implementation and proof; do not claim the simple comparator search here runs in O(m+log n).

## 10. Reference Examples Across String Types

### The String "mississippi"

0-based suffix array:

~~~text
SA  = [10,7,4,1,0,9,8,6,3,5,2]
LCP = [0,1,1,4,0,0,1,0,2,1,3]
~~~

Here n=11, total positional substrings `11×12/2=66`; sum of LCP is 13, giving **53** distinct nonempty substrings. The longest repeated segment has length 4, with `"issi"` as an answer. Pattern `"issi"` occurs at positions **[1,4]**.

### The String "aaaa"

~~~text
SA  = [3,2,1,0]
LCP = [0,1,2,3]
~~~

A shorter suffix always precedes a longer one when it is a prefix of the longer suffix. This is a good counterexample against comparing rank pairs without sentinel −1. Pattern `"aa"` occurs at `[0,1,2]`.

### The String "abab"

~~~text
SA  = [2,0,3,1]
LCP = [0,2,0,1]
~~~

Suffix `"ab"` at position 2 precedes `"abab"` at position 0. Total positional segments is 10, sum of LCP is 3, leaving **7** distinct substrings.

### Strings with Non-BMP Unicode

For `S="🍎a🍎a"`, by **code points** S has length 4:

~~~text
Code point positions: [🍎, a, 🍎, a]
SA  = [3,1,2,0]
LCP = [0,1,0,2]
~~~

Pattern `"🍎a"` occurs at code point positions **[0,2]**. However, because the first emoji occupies **2 UTF-16 code units**, the corresponding offsets in Java `String` are **[0,3]**, not `[0,2]`. To call `String.substring`, you must convert code point positions to UTF-16 offsets rather than using SA indices directly.

## 11. Java 17: Suffix Array, Kasai, Pattern Search, and Testing

This program is **standalone**, requiring nothing beyond the JDK:
- `Index` takes a `String` and converts it into `int[] codePoints`.
- `buildSuffixArray` sorts ranks by **old rank pairs** in each doubling pass.
- `buildLcp` implements linear-time Kasai over the code point array.
- `occurrences` uses **two binary searches** to find suffixes starting with pattern P, returning **ascending code point** positions.
- `toUtf16Offsets` converts those positions to UTF-16 offsets if needed for `String` APIs.
- `distinctSubstrings` counts distinct nonempty substrings using SA/LCP.
- `longestRepeated` retrieves a longest repeated substring from max LCP, allowing overlapping occurrences.
- `naiveSuffixArray`, `naiveLcp`, `naiveOccurrences`, and `naiveDistinct` act as small oracles **without using prefix doubling/Kasai/binary search**.
- `verify` tests deterministic binary, ternary, and Unicode string sets.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public class SuffixArrayLexicographicDemo {
    static final class Index {
        final String source;
        final int[] codePoints;
        final int[] sa;
        final int[] lcp;
        final int[] utf16Offset;

        Index(String source) {
            this.source = Objects.requireNonNull(
                    source, "source");
            this.codePoints = source.codePoints().toArray();
            this.sa = buildSuffixArray(codePoints);
            this.lcp = buildLcp(codePoints, sa);

            utf16Offset = new int[codePoints.length + 1];
            for (int i = 0; i < codePoints.length; i++) {
                utf16Offset[i + 1] = utf16Offset[i]
                        + Character.charCount(codePoints[i]);
            }
        }

        // O(n log^2 n) with Arrays.sort(comparator).
        static int[] buildSuffixArray(int[] s) {
            int n = s.length;
            if (n == 0) return new int[0];

            Integer[] order = new Integer[n];
            int[] rank = Arrays.copyOf(s, n);
            for (int i = 0; i < n; i++) order[i] = i;

            for (int len = 1; len < n;
                    len = len >= n / 2 ? n : len * 2) {
                final int step = len;
                final int[] oldRank = rank;

                // Every comparator in THIS round must read
                // the same oldRank snapshot.
                Arrays.sort(order, (a, b) -> {
                    int first = Integer.compare(
                            oldRank[a], oldRank[b]);
                    if (first != 0) return first;

                    int a2 = step < n - a
                            ? oldRank[a + step] : -1;
                    int b2 = step < n - b
                            ? oldRank[b + step] : -1;
                    return Integer.compare(a2, b2);
                });

                int[] nextRank = new int[n];
                nextRank[order[0]] = 0;

                for (int r = 1; r < n; r++) {
                    int a = order[r - 1];
                    int b = order[r];

                    int a2 = step < n - a
                            ? oldRank[a + step] : -1;
                    int b2 = step < n - b
                            ? oldRank[b + step] : -1;
                    boolean different =
                            oldRank[a] != oldRank[b]
                            || a2 != b2;

                    nextRank[b] = nextRank[a]
                            + (different ? 1 : 0);
                }

                rank = nextRank;
                if (rank[order[n - 1]] == n - 1) {
                    break;
                }
            }

            int[] result = new int[n];
            for (int i = 0; i < n; i++) {
                result[i] = order[i];
            }
            return result;
        }

        // Kasai O(n), lcp[0]=0.
        static int[] buildLcp(int[] s, int[] sa) {
            int n = s.length;
            int[] lcp = new int[n];
            int[] rank = new int[n];
            for (int r = 0; r < n; r++) {
                rank[sa[r]] = r;
            }

            int common = 0;
            for (int i = 0; i < n; i++) {
                int r = rank[i];
                if (r == 0) {
                    common = 0;
                    continue;
                }

                int j = sa[r - 1];
                while (i + common < n && j + common < n
                        && s[i + common] == s[j + common]) {
                    common++;
                }
                lcp[r] = common;
                if (common > 0) common--;
            }
            return lcp;
        }

        // Compare suffix S[start..] with PATTERN.
        // 0 means pattern is a prefix of suffix.
        private int compareSuffixPrefix(int start, int[] p) {
            int suffixLength = codePoints.length - start;
            for (int j = 0; j < p.length; j++) {
                if (j >= suffixLength) return -1;
                int compare = Integer.compare(
                        codePoints[start + j], p[j]);
                if (compare != 0) return compare;
            }
            return 0;
        }

        // 0-based positions by Unicode CODE POINT;
        // output sorted ascending by text position.
        int[] occurrences(String pattern) {
            Objects.requireNonNull(pattern, "pattern");
            int[] p = pattern.codePoints().toArray();
            int n = sa.length;

            // Empty suffix is excluded from SA, yet empty pattern
            // matches at all n+1 boundaries.
            if (p.length == 0) {
                int[] result = new int[n + 1];
                for (int i = 0; i <= n; i++) result[i] = i;
                return result;
            }
            if (p.length > n) return new int[0];

            int lo = 0, hi = n;
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                if (compareSuffixPrefix(sa[mid], p) < 0) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }
            int first = lo;

            hi = n;
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                if (compareSuffixPrefix(sa[mid], p) <= 0) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }

            int[] hits = Arrays.copyOfRange(sa, first, lo);
            Arrays.sort(hits); // Return in text order.
            return hits;
        }

        int[] toUtf16Offsets(int[] codePointPositions) {
            int[] out = new int[codePointPositions.length];
            for (int i = 0; i < out.length; i++) {
                int position = codePointPositions[i];
                if (position < 0
                        || position >= utf16Offset.length) {
                    throw new IllegalArgumentException(
                            "Invalid code point position");
                }
                out[i] = utf16Offset[position];
            }
            return out;
        }

        // SA excludes empty suffix. Empty substring is not counted.
        long distinctSubstrings() {
            long n = codePoints.length;
            long total = n * (n + 1L) / 2L;
            for (int value : lcp) total -= value;
            return total;
        }

        String suffixAt(int rankIndex) {
            int start = sa[rankIndex];
            return new String(codePoints, start,
                    codePoints.length - start);
        }

        int longestRepeatedLength() {
            int best = 0;
            for (int x : lcp) best = Math.max(best, x);
            return best;
        }

        // Return one longest repeated substring, "" if none.
        String longestRepeated() {
            int best = longestRepeatedLength();
            if (best == 0) return "";

            for (int r = 1; r < lcp.length; r++) {
                if (lcp[r] == best) {
                    return new String(
                            codePoints, sa[r], best);
                }
            }
            throw new AssertionError("Broken LCP array");
        }
    }

    // Oracle: directly compare two suffixes code point by code point.
    static int compareSuffixes(int[] s, int a, int b) {
        while (a < s.length && b < s.length) {
            if (s[a] != s[b]) {
                return Integer.compare(s[a], s[b]);
            }
            a++;
            b++;
        }
        if (a == s.length && b == s.length) return 0;
        return a == s.length ? -1 : 1;
    }

    static int[] naiveSuffixArray(int[] s) {
        Integer[] order = new Integer[s.length];
        for (int i = 0; i < s.length; i++) order[i] = i;
        Arrays.sort(order,
                (a, b) -> compareSuffixes(s, a, b));
        int[] result = new int[s.length];
        for (int i = 0; i < result.length; i++) {
            result[i] = order[i];
        }
        return result;
    }

    static int[] naiveLcp(int[] s, int[] sa) {
        int[] result = new int[sa.length];
        for (int r = 1; r < sa.length; r++) {
            int i = sa[r - 1], j = sa[r];
            while (i + result[r] < s.length
                    && j + result[r] < s.length
                    && s[i + result[r]] == s[j + result[r]]) {
                result[r]++;
            }
        }
        return result;
    }

    static int[] naiveOccurrences(int[] s, int[] p) {
        List<Integer> positions = new ArrayList<>();
        for (int i = 0; i + p.length <= s.length; i++) {
            boolean equal = true;
            for (int j = 0; j < p.length; j++) {
                if (s[i + j] != p[j]) {
                    equal = false;
                    break;
                }
            }
            if (equal) positions.add(i);
        }
        int[] result = new int[positions.size()];
        for (int i = 0; i < result.length; i++) {
            result[i] = positions.get(i);
        }
        return result;
    }

    static long naiveDistinctSubstrings(int[] s) {
        Set<String> seen = new HashSet<>();
        for (int start = 0; start < s.length; start++) {
            for (int len = 1; start + len <= s.length; len++) {
                seen.add(new String(s, start, len));
            }
        }
        return seen.size();
    }

    static List<String> allWords(
            String[] alphabet, int maxLength) {
        List<String> out = new ArrayList<>();
        List<String> layer = new ArrayList<>();
        out.add("");
        layer.add("");

        for (int len = 1; len <= maxLength; len++) {
            List<String> next = new ArrayList<>();
            for (String prefix : layer) {
                for (String symbol : alphabet) {
                    next.add(prefix + symbol);
                }
            }
            out.addAll(next);
            layer = next;
        }
        return out;
    }

    static final class Counter {
        int strings, patternQueries;
    }
    record Stats(int strings, int patternQueries) {}

    static void check(
            String text, List<String> patterns, Counter c) {
        Index index = new Index(text);
        int[] s = text.codePoints().toArray();

        int[] expectedSa = naiveSuffixArray(s);
        if (!Arrays.equals(index.sa, expectedSa)) {
            throw new AssertionError("Suffix array: " + text);
        }
        if (!Arrays.equals(
                index.lcp, naiveLcp(s, expectedSa))) {
            throw new AssertionError("LCP: " + text);
        }
        if (index.distinctSubstrings()
                != naiveDistinctSubstrings(s)) {
            throw new AssertionError(
                    "Distinct substrings: " + text);
        }
        c.strings++;

        for (String pattern : patterns) {
            int[] actual = index.occurrences(pattern);
            int[] expected = naiveOccurrences(
                    s, pattern.codePoints().toArray());
            if (!Arrays.equals(actual, expected)) {
                throw new AssertionError(
                        "Pattern " + pattern + " in " + text);
            }

            // UTF-16 offsets must work with Java String API.
            int[] offsets = index.toUtf16Offsets(actual);
            for (int offset : offsets) {
                if (!text.startsWith(pattern, offset)) {
                    throw new AssertionError(
                            "Bad UTF-16 offset");
                }
            }
            c.patternQueries++;
        }
    }

    static int randomState = 3802026;
    static int randomInt(int bound) {
        randomState = randomState * 1664525
                + 1013904223;
        return (int) (Integer.toUnsignedLong(randomState)
                % bound);
    }

    static Stats verify() {
        Counter c = new Counter();

        List<String> binaryTexts =
                allWords(new String[]{"a", "b"}, 8);
        List<String> binaryPatterns =
                allWords(new String[]{"a", "b"}, 5);
        for (String text : binaryTexts) {
            check(text, binaryPatterns, c);
        }

        List<String> ternaryTexts =
                allWords(new String[]{"a", "b", "c"}, 6);
        List<String> ternaryPatterns =
                allWords(new String[]{"a", "b", "c"}, 4);
        for (String text : ternaryTexts) {
            check(text, ternaryPatterns, c);
        }

        String[] symbols = {
            "a", "b", "🙂", "🍎", "é", "ắ", "#", "𝄞"
        };
        for (int test = 0; test < 2000; test++) {
            int n = randomInt(15);
            int m = randomInt(7);
            StringBuilder text = new StringBuilder();
            StringBuilder pat = new StringBuilder();
            for (int i = 0; i < n; i++) {
                text.append(symbols[randomInt(symbols.length)]);
            }
            for (int i = 0; i < m; i++) {
                pat.append(symbols[randomInt(symbols.length)]);
            }
            check(text.toString(),
                    List.of(pat.toString()), c);
        }

        // 511 + 1093 + 2000 = 3604 texts.
        // 511*63 + 1093*121 + 2000 = 166446 queries.
        if (c.strings != 3604 || c.patternQueries != 166446) {
            throw new AssertionError("Unexpected test count");
        }
        return new Stats(c.strings, c.patternQueries);
    }

    public static void main(String[] args) {
        Index banana = new Index("banana");
        System.out.println("banana.sa="
                + Arrays.toString(banana.sa));
        System.out.println("banana.lcp="
                + Arrays.toString(banana.lcp));
        System.out.println("banana.distinct="
                + banana.distinctSubstrings());
        System.out.println("banana.longestRepeated="
                + banana.longestRepeated());
        System.out.println("banana.find(ana)="
                + Arrays.toString(banana.occurrences("ana")));
        System.out.println("banana.find(na)="
                + Arrays.toString(banana.occurrences("na")));
        System.out.println("banana.find(x)="
                + Arrays.toString(banana.occurrences("x")));

        System.out.println("banana suffixes:");
        for (int rank = 0; rank < banana.sa.length; rank++) {
            System.out.println(rank + ": " + banana.sa[rank]
                    + " -> " + banana.suffixAt(rank)
                    + " (LCP=" + banana.lcp[rank] + ")");
        }

        Index mississippi = new Index("mississippi");
        System.out.println("mississippi.sa="
                + Arrays.toString(mississippi.sa));
        System.out.println("mississippi.lcp="
                + Arrays.toString(mississippi.lcp));
        System.out.println("mississippi.distinct="
                + mississippi.distinctSubstrings());
        System.out.println("mississippi.longestRepeated="
                + mississippi.longestRepeated());
        System.out.println("mississippi.find(issi)="
                + Arrays.toString(
                    mississippi.occurrences("issi")));

        Index repeated = new Index("aaaa");
        System.out.println("aaaa.sa="
                + Arrays.toString(repeated.sa));
        System.out.println("aaaa.lcp="
                + Arrays.toString(repeated.lcp));
        System.out.println("aaaa.distinct="
                + repeated.distinctSubstrings());
        System.out.println("aaaa.find(aa)="
                + Arrays.toString(repeated.occurrences("aa")));

        Index empty = new Index("");
        System.out.println("empty.sa="
                + Arrays.toString(empty.sa));
        System.out.println("empty.find(empty)="
                + Arrays.toString(empty.occurrences("")));

        Index unicode = new Index("🍎a🍎a");
        System.out.println("unicode.sa="
                + Arrays.toString(unicode.sa));
        System.out.println("unicode.lcp="
                + Arrays.toString(unicode.lcp));
        int[] hits = unicode.occurrences("🍎a");
        System.out.println("unicode.codePointMatches="
                + Arrays.toString(hits));
        System.out.println("unicode.utf16Matches="
                + Arrays.toString(
                    unicode.toUtf16Offsets(hits)));

        Stats stats = verify();
        System.out.println("testedStrings=" + stats.strings());
        System.out.println(
                "testedPatternQueries=" + stats.patternQueries());
    }
}
~~~

Save the program in **`SuffixArrayLexicographicDemo.java`**. Run with **JDK 17 or newer**:

~~~bash
javac SuffixArrayLexicographicDemo.java
java SuffixArrayLexicographicDemo
~~~

**Exact expected output:**

~~~text
banana.sa=[5, 3, 1, 0, 4, 2]
banana.lcp=[0, 1, 3, 0, 0, 2]
banana.distinct=15
banana.longestRepeated=ana
banana.find(ana)=[1, 3]
banana.find(na)=[2, 4]
banana.find(x)=[]
banana suffixes:
0: 5 -> a (LCP=0)
1: 3 -> ana (LCP=1)
2: 1 -> anana (LCP=3)
3: 0 -> banana (LCP=0)
4: 4 -> na (LCP=0)
5: 2 -> nana (LCP=2)
mississippi.sa=[10, 7, 4, 1, 0, 9, 8, 6, 3, 5, 2]
mississippi.lcp=[0, 1, 1, 4, 0, 0, 1, 0, 2, 1, 3]
mississippi.distinct=53
mississippi.longestRepeated=issi
mississippi.find(issi)=[1, 4]
aaaa.sa=[3, 2, 1, 0]
aaaa.lcp=[0, 1, 2, 3]
aaaa.distinct=4
aaaa.find(aa)=[0, 1, 2]
empty.sa=[]
empty.find(empty)=[0]
unicode.sa=[3, 1, 2, 0]
unicode.lcp=[0, 1, 0, 2]
unicode.codePointMatches=[0, 2]
unicode.utf16Matches=[0, 3]
testedStrings=3604
testedPatternQueries=166446
~~~

### Reading the Output

- `banana.sa` is the sequence of **starting positions** of the sorted suffixes, not character indices.
- `banana.lcp` is the common prefix length with the suffix **immediately preceding it in SA**, so the first element is 0.
- `banana.distinct=15` is computed from `n(n+1)/2−sum(LCP)`.
- `banana.longestRepeated=ana` is a longest repeated segment of length 3; occurrences may overlap.
- `banana.find(ana)=[1,3]` is **sorted by text position**; within SA itself, the order of the two matching suffixes is `[3,1]`.
- `mississippi.distinct=53` and `aaaa.distinct=4` serve as useful theoretical cross-checks.
- `empty.find(empty)=[0]` reflects the convention that the empty pattern matches at every boundary; an empty text has one boundary.
- `unicode.codePointMatches=[0,2]` versus `unicode.utf16Matches=[0,3]` highlights the **difference between code points and UTF-16 offsets**.

### API Scope Notes

`Index` assumes the string data is **immutable** after construction; Java `String` is immutable. If text T changes, `Index` must be rebuilt or a structure tailored for dynamic updates must be used. The program does not apply to using a stale suffix array built from an older text as if T had been updated.

The program does not insert a sentinel into the input string itself for sorting. It uses **−1 as an out-of-bounds rank** when comparing rank pairs; every code point from `String` is nonnegative, so there is no collision. Note that this is an **internal comparator sentinel**, not a character appended to the text.

For massive datasets, boxing indices into `Integer[]` and calling `Arrays.sort` can incur noticeable overhead; switching to two-key radix/counting sort reduces object allocation and improves speed. Essentially, O(n log²n) suffices for many learning examples and medium exercises, but should not be assumed to meet every tight constraint on very large n.

## 12. Independent Testing

The code includes several simple oracles:
- `naiveSuffixArray` sorts suffixes via a comparator reading code points directly from both starting positions until a mismatch or end of string.
- `naiveLcp` directly compares each pair of adjacent suffixes after sorting.
- `naiveOccurrences` scans every position and directly compares the pattern against the substring.
- `naiveDistinctSubstrings` inserts every nonempty substring into a `HashSet<String>` and counts distinct contents.

These oracles are slower than the optimized algorithms yet **do not use rank pairs, Kasai, LCP-based counting, or binary search**, making them valuable for catching bugs independently.

### Exhaustive Test Suite

| Group | Text strings | Patterns per text | Pattern queries |
| --- | ---: | ---: | ---: |
| Alphabet {a,b}, texts length 0..8 | 511 | 63 patterns length 0..5 | 32,193 |
| Alphabet {a,b,c}, texts length 0..6 | 1,093 | 121 patterns length 0..4 | 132,253 |
| Deterministic pseudo-random Unicode, length 0..14 | 2,000 | 1 pattern length 0..6 | 2,000 |
| **Total** | **3,604** | | **166,446** |

Unicode symbols in the last group include ASCII letters, `#`, accented letters like `é` and `ắ`, emoji `🙂` and `🍎`, and non-BMP character `𝄞`. The program uses a deterministic number generator for reproducible results.

For **each** of the 3,604 texts:
1. Compare the entire `SA` against directly sorted suffixes.
2. Compare the entire `LCP` against direct common-prefix counting.
3. Compare distinct substring count from SA/LCP against building a `Set<String>` from all slices.
4. For each assigned pattern, compare the **entire list of matched positions** across both methods.
5. Convert code point positions to UTF-16 offsets and verify `text.startsWith(pattern,offset)`.

A total of **166,446 pattern queries** were cross-checked. The Java code also asserts exact expected counts to detect if generation loops are modified without updating QA checks.

**Testing limitations:** This is not a proof for every possible string; general correctness rests on the prefix doubling invariant, Kasai's correctness, and the monotonicity of prefix-sharing suffixes in SA. The Java program is reasoned through and checked against an independent algorithmic model; in production, you should still compile, run unit tests, and benchmark in the target deployment environment.

## 13. Common Mistakes and How to Avoid Them

| Mistake | Harm | Fix |
|---|---|---|
| Storing SA as String suffixes | Wastes memory, hard to map back to positions | Store **starting positions** |
| Interpreting SA[r] as the rank of suffix r | Swaps SA and rank | SA[rank]=position, rank[position]=rank |
| Comparing suffixes by length | Breaks lexicographic order | Compare at first differing character |
| Placing a shorter prefix suffix after a longer suffix | Reverses `"a"` and `"ana"` | End of string comes first |
| Sentinel colliding with a valid rank | Misgroups suffixes that end early | Use −1 with nonnegative ranks |
| Sorting pairs while mutating rank inside the comparator | Comparisons read inconsistent ranks | Use `oldRank` snapshot |
| Not compressing equal pairs into the same rank | Breaks prefix rank invariant | Equal pairs get equal rank |
| Failing to double len | Fails to inspect full suffixes | len: 1,2,4,8,... |
| Not checking i+len<n | Out-of-bounds access | Second rank is −1 when out of bounds |
| Mistaking O(n log²n) for O(n log n) with comparator sort | Wrong time complexity analysis | Use counting/radix sort for O(n log n) |
| Computing LCP between adjacent text positions | Not SA LCP | Compare suffixes SA[r−1] and SA[r] |
| Forgetting LCP[0]=0 | Leaves first entry ambiguous | State the convention |
| Not decrementing k in Kasai when i increases | Wrong LCP and loses linear bound | Decrement k by at most 1 after iteration i |
| Counting distinct substrings without subtracting LCP | Double-counts duplicate contents | Use `n(n+1)/2−sum(LCP)` |
| Binary search using full suffix comparator with wrong match check | Search range is wrong | Use comparator stopping when pattern ends |
| Returning SA order while claiming text-position order | Results not increasing by text position | Sort matched positions if needed |
| Ignoring the empty pattern | Misses boundary n | Return n+1 positions per contract |
| Treating `String.length` as code point count | Misaligned on emoji | Explicitly choose code points or UTF-16 |
| Using different Unicode rules between build and search | Inconsistent results | Unify comparison order |
| Using `int` for substring count on large n | Possible overflow | Use `long` for `n(n+1)/2` |

### Memory and Arithmetic Constraints

A Java `String`'s UTF-16 length differs from its code point count when non-BMP characters are present. `codePoints().toArray()` allocates an `int[]`, and `Index` also requires SA, LCP, temporary ranks, and temporary orders. All are O(n) elements, yet the memory constant is nontrivial. Check heap limits and element counts before running on very long texts.

The substring count formula must multiply using `long`, e.g. `((long)n*(n+1L))/2`. The code uses `long` for the total and distinct substring count; using `int` on large n can overflow.

For applications requiring **natural-language lexicographic order**, this lesson's code-point suffix array is a **different** model. Normalization/collation can alter continuity or prefix relationships; never plug a different order into the pattern-search comparator when SA was built by code point.

## 14. Exercises with Answers

**Exercise 1 — Listing suffixes.** For `S="abc"`, what are the nonempty suffixes?

*Answer:* `"abc"` at 0, `"bc"` at 1, `"c"` at 2.

**Exercise 2 — Ordering.** For `S="aba"`, what is the 0-based suffix array?

*Answer:* Suffix `"a"` at 2, `"aba"` at 0, `"ba"` at 1. `SA=[2,0,1]`.

**Exercise 3 — Prefix suffix.** Between `"a"` and `"anana"`, which comes first?

*Answer:* `"a"`, because it is a prefix of `"anana"` and shorter.

**Exercise 4 — banana.** For `S="banana"`, what is SA and the suffix at rank 2?

*Answer:* `SA=[5,3,1,0,4,2]`. Rank 2 is `SA[2]=1`, suffix `"anana"`.

**Exercise 5 — Inverse rank.** With SA of `"banana"`, what is `rank[4]`?

*Answer:* The suffix starting at 4 (`"na"`) has rank 4, so `rank[4]=4`.

**Exercise 6 — Rank pair.** If len=2, i=4, and n=6, where does the second rank come from?

*Answer:* `i+len=6` is out of bounds, so use `−1`.

**Exercise 7 — Two halves.** Why does the pair `(rank[i],rank[i+len])` describe a prefix of up to 2len?

*Answer:* The prefix splits into two blocks of length len: compare the first block, and break ties using the second block; `rank` accurately encodes each block's order by the invariant.

**Exercise 8 — Tied ranks.** If multiple suffixes still share the same rank after pass len=1, can we stop because SA already has an ordering?

*Answer:* No. Doubling must continue until all suffixes have distinct ranks or sufficient length is covered; internal order within tied groups is not yet determined.

**Exercise 9 — banana LCP.** What is the LCP of `"ana"` and `"anana"`?

*Answer:* 3, because the first three characters `"ana"` match.

**Exercise 10 — LCP array.** Given `SA=[5,3,1,0,4,2]` on `"banana"`, what is LCP?

*Answer:* `[0,1,3,0,0,2]`.

**Exercise 11 — Repeated segment.** For `S="aaaa"`, how long is the longest repeated substring (overlapping allowed)?

*Answer:* 3, namely `"aaa"` at positions 0 and 1.

**Exercise 12 — Substring count.** How many distinct nonempty substrings does `S="banana"` have?

*Answer:* `n(n+1)/2−sum(LCP)=21−6=15`.

**Exercise 13 — Empty string.** What is the SA of `S=""`? What does searching the empty pattern in the empty string return here?

*Answer:* `SA=[]`, and the empty pattern matches at the single boundary `[0]`.

**Exercise 14 — Pattern positions.** `S="banana"`, `P="ana"`. Why are the two suffixes containing the pattern adjacent even though text positions `[1,3]` do not appear in that order in SA?

*Answer:* Because all suffixes starting with the same prefix P form a contiguous lexicographic range; SA holds `[3,1]` in that range, and the API sorts results to `[1,3]`.

**Exercise 15 — Overlapping matches.** For `S="aaaa"`, `P="aa"`, what are the positions?

*Answer:* `[0,1,2]`. No match is skipped even though slices overlap.

**Exercise 16 — Unicode.** `S="🍎a🍎a"`, `P="🍎a"`. What are the code point and UTF-16 indices?

*Answer:* `[0,2]` by code point; `[0,3]` by UTF-16 `String`.

**Exercise 17 — Complexity.** What is the time complexity of prefix doubling using `Arrays.sort` with a comparator per round?

*Answer:* `O(n log²n)`. Kasai adds `O(n)`. `O(n log n)` can be reached by sorting integer rank pairs properly with counting/radix sort.

**Exercise 18 — Pattern search.** Given SA and a pattern of length m, if we need to find and output k positions in ascending text order, what is the lesson's time bound?

*Answer:* `O(m log n + k log k)` with two binary searches and sorting the k result positions.

**Exercise 19 — Distinct formula.** Why don't we need to compare a new suffix against all earlier suffixes to subtract duplicate substrings?

*Answer:* Because suffixes sharing a prefix form a contiguous segment in SA; the maximum prefix shared with the earlier set is determined by the immediately preceding suffix.

**Exercise 20 — Unicode normalization.** Two strings can look identical yet have different code points. Does this algorithm automatically treat them as equal?

*Answer:* No. To treat them as equal, consistent normalization must be defined and applied before building the index and searching, along with mapping positions back to the original text.

## 15. Checklist Before Using a Suffix Array

1. Decide clearly whether suffixes include the **empty** suffix; this lesson excludes it.
2. Lock down **0-based** indexing and the exact definition `SA[rank]=startPosition`.
3. Fix the comparison order: the code uses **code point lexicographic**, not Java UTF-16 `compareTo` or Vietnamese collation.
4. In prefix doubling, keep an `oldRank` snapshot, compare `(oldRank[i],oldRank[i+len])`, using −1 out of bounds.
5. Compress equal pairs into equal ranks; stop only once n suffixes have distinct ranks.
6. Distinguish the comparator-sort bound `O(n log²n)` from the radix-sort bound `O(n log n)`.
7. When LCP is needed, build inverse rank then run **Kasai O(n)**; `LCP[0]=0`.
8. Count distinct substrings with `n(n+1)/2−sum(LCP)`, using `long`.
9. When searching a pattern, remember suffixes with prefix P form **a contiguous segment in SA**; find both bounds.
10. Comparing a suffix to P stops **as soon as P ends**, counting that as a match; return all positions, including overlaps.
11. If results must be in ascending text order, sort the found start positions separately.
12. Empty pattern and empty text need explicit contracts rather than inferring from an SA lacking the empty suffix.
13. For Unicode, distinguish code point offsets from UTF-16 String offsets; normalize only if required.
14. Test on `"banana"`, `"aaaa"`, `"mississippi"`, empty string, repeated characters, emoji, and non-occurring patterns.
15. Cross-check SA/LCP/occurrences/distinct against naive oracles on small strings before optimizing performance.

## Key Takeaways

- `SA` is a **permutation of suffix starting positions** such that the suffixes are sorted **in lexicographic order**.
- If one suffix is a **prefix** of another, the shorter suffix must come first.
- **Prefix doubling** compares two ranks of consecutive blocks, doubling block lengths 1→2→4→8…; the Java comparator-sort version takes **O(n log²n)** time and O(n) auxiliary space.
- **Kasai** computes the LCP between adjacent suffixes in SA in **O(n)**.
- The **number of distinct nonempty substrings** is `n(n+1)/2−sum(LCP)`.
- **All suffixes starting with pattern P** form one contiguous range in SA; use **two binary searches** to locate the range, then sort result positions if text order is required.
- For Unicode, the program returns **code point** indices, which can be converted to **UTF-16 offsets** for use with Java `String` APIs.
- Independent test suites across **3,604 strings** and **166,446 pattern queries** help catch bugs in ranks, sentinels, LCP, ordering, and index conversion.
